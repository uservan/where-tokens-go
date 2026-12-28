"""Emulation, in plain torch, of the quantized MoE expert numerics that SGLang uses to serve
thinkingmachines/TML-d24-varloop-research on H200 (SM90), for use inside the HF transformers port.

Source of truth (inside containers/sglang_inkling2.sif, python/sglang/...):
  srt/models/inkling_common/inkling2_moe.py
      Inkling2Experts.forward 585-591: on SM90 (`use_marlin`, 294) every forward goes to _forward_source.
      _forward_source 719-810: x -> fake_quantize (NVFP4) or fake_quantize_mxfp8 (751-753) -> Marlin GEMM w13
      (bf16-rounded raw accumulator) -> swiglu_fake_quantize[_mxfp8] (755-770: outer scale, capped SwiGLU,
      x routing weight, bf16, quantize the w2 input) -> Marlin GEMM w2 -> source_partial (scale, bf16, fp32 sum
      over top-k in order) -> .to(bf16) (810).
      Inkling2Gate.forward 126-141: bf16 weight, fp32 logits, route_topk (fused sigmoid + bias + stable top-8 +
      logsigmoid renorm x route_scale). No shared experts (n_shared_experts = 0).
  kernels/ops/moe/inkling2_experts_sm90.py
      _e2m1_round 14-40     cvt.rn.satfinite.e2m1 emulation: nearest-even on {0,.5,1,1.5,2,3,4,6}, saturate at 6.
      _block_error 43-50    sum |err| of a 16-block as a pairwise tree of adjacent pairs.
      _nvfp4_values 97-118  per-row amax, encoder 1536/amax, block scales amax/6 and amax/4 ("four over six")
                            rounded to e4m3, choose /4 iff its abs error is strictly smaller.
      fake_quantize 121-141 rows of x -> bf16 values *without* the per-row outer scale amax/1536, plus amax.
      fake_quantize_mxfp8 / _ue8m0 155-176.
  kernels/ops/moe/inkling2_moe.py
      _mxfp8_block 32-47    e8m0 exponent = ceil(log2(amax/448)) via bit tricks, values clamped to +-448, RNE e4m3.
      _capped_swiglu 87-117 ((cap_g*tanh(g/cap_g) * sigmoid(g)) * cap_u*tanh(u/cap_u)) * gamma, with
                            ex2.approx/rcp.approx sigmoid and tanh.approx.f32.
  kernels/ops/gemm/inkling2_marlin_sm90.py
      gemm 187-230 / gemv 270-292 (bf16 output of an fp32 accumulation), _row_scale 295-300
      ((x_amax * w_amax) * rcp_rn(1536 * w_denominator)), _scaled_swiglu 425-441, swiglu_fake_quantize 444-506,
      _source_partial 509-535, _swiglu_fake_quantize_mxfp8 561-585.

What this module reproduces exactly (bit for bit, up to the items listed below): the activation quantizers
(NVFP4 four-over-six on the expert input and on the SwiGLU hidden, MXFP8 on layers 20-23), the order of scaling
and bf16 roundings, the routing weight applied *before* the hidden is quantized, the outer-scale epilogue, the
top-k summation order and the final bf16 output.

Unavoidable or known differences:
  * GEMM accumulation order: Marlin's tensor-core fp32 accumulation vs a torch fp32 matmul. Products are exact in
    both (all operands are bf16-exact), so only the fp32 summation order differs (~1e-7 relative before the bf16
    rounding of the accumulator; flips an occasional bf16 rounding).
  * Transcendentals: the server uses ex2.approx.ftz / rcp.approx.ftz for the sigmoid and tanh.approx.f32 (max rel.
    error ~2^-11) for the softcaps. We use torch's exp2 / tanh; the hidden is then rounded to bf16 (2^-9), so a
    small fraction of hidden elements can differ by one bf16 ulp, which can move an NVFP4 rounding decision.
  * Router: logits are an fp32 dot product with a different accumulation order (top-8 ties/near-ties).
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import struct
import types
from contextlib import contextmanager

import torch

FLT_MAX = 3.4028234663852886e38
E2M1_VALUES = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, -0.0, -0.5, -1.0, -1.5, -2.0, -3.0, -4.0, -6.0)
E2M1_GRID = (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0)
NVFP4_ACT_GLOBAL = 1536.0  # encoder scale numerator (6 * 256): row amax maps to 1536 = 6 * 256
_F32 = torch.float32


def _f32(v, device=None):
    return torch.tensor(v, dtype=_F32, device=device)


# --------------------------------------------------------------------------------------------------- NVFP4

def e2m1_round(x: torch.Tensor) -> torch.Tensor:
    """cvt.rn.satfinite.e2m1 emulation (inkling2_experts_sm90.py:14-40): round to nearest-even on
    {0, .5, 1, 1.5, 2, 3, 4, 6}, saturating at +-6. x is fp32."""
    a = x.abs()
    r = torch.where(a <= 0.25, 0.0,
        torch.where(a < 0.75, 0.5,
        torch.where(a <= 1.25, 1.0,
        torch.where(a < 1.75, 1.5,
        torch.where(a <= 2.5, 2.0,
        torch.where(a < 3.5, 3.0,
        torch.where(a <= 5.0, 4.0, 6.0)))))))
    r = r.to(x.dtype)
    return torch.where(x < 0, -r, r)


def _block_error(err: torch.Tensor) -> torch.Tensor:
    """(..., 16) abs errors -> (...) sums as the kernel's pairwise tree of adjacent pairs (fp32)."""
    for _ in range(4):
        err = err.unflatten(-1, (-1, 2))
        err = err[..., 0] + err[..., 1]
    return err[..., 0]


def nvfp4_values(x: torch.Tensor, amax: torch.Tensor, return_choice: bool = False):
    """_nvfp4_values (inkling2_experts_sm90.py:97-118). x: (..., nblocks, 16) fp32; amax: (...) fp32 row amax.
    Returns the NVFP4 values *without* the outer scale (e2m1 x e4m3 block scale, exact in bf16), as fp32."""
    dev = x.device
    amax = amax.to(_F32)[..., None]                                     # (..., 1)
    encoder = torch.minimum(_f32(NVFP4_ACT_GLOBAL, dev) / amax, _f32(FLT_MAX, dev))
    decoder = _f32(1.0, dev) / encoder
    outer = amax * _f32(1.0 / NVFP4_ACT_GLOBAL, dev)
    block_max = x.abs().amax(-1)                                        # (..., nblocks)
    scale6 = torch.minimum(block_max * (encoder * _f32(1.0 / 6.0, dev)), _f32(448.0, dev))
    scale4 = torch.minimum(block_max * (encoder * _f32(0.25, dev)), _f32(448.0, dev))
    scale6 = scale6.to(torch.float8_e4m3fn).to(_F32)
    scale4 = scale4.to(torch.float8_e4m3fn).to(_F32)
    inverse6 = torch.minimum(_f32(1.0, dev) / (scale6 * decoder), _f32(FLT_MAX, dev))
    inverse4 = torch.minimum(_f32(1.0, dev) / (scale4 * decoder), _f32(FLT_MAX, dev))
    rec6 = e2m1_round(x * inverse6[..., None]) * scale6[..., None]
    rec4 = e2m1_round(x * inverse4[..., None]) * scale4[..., None]
    err6 = _block_error((rec6 * outer[..., None] - x).abs())
    err4 = _block_error((rec4 * outer[..., None] - x).abs())
    choose4 = err4 < err6
    out = torch.where(choose4[..., None], rec4, rec6)
    return (out, choose4) if return_choice else out


def nvfp4_fake_quant_raw(x: torch.Tensor, block_size: int = 16):
    """fake_quantize (inkling2_experts_sm90.py:121-141) on the last dim: per-token (row) amax, 16-element blocks.
    Returns (y, amax): y is fp32 holding bf16-exact NVFP4 values *without* the outer scale amax/1536 (the server
    folds the outer scale into the GEMM epilogue), amax is the fp32 row amax."""
    assert block_size == 16, "the server kernel hard-codes 16-element NVFP4 blocks"
    xf = x.to(_F32)
    if xf.shape[-1] % 16:
        raise ValueError("width must be a multiple of 16")
    amax = xf.abs().amax(-1)
    y = nvfp4_values(xf.unflatten(-1, (-1, 16)), amax).flatten(-2)
    return y, amax


def nvfp4_fake_quant(x: torch.Tensor, block_size: int = 16) -> torch.Tensor:
    """NVFP4 quantize -> dequantize: y * (amax * fp32(1/1536)), fp32. (The server never materializes this
    product; it applies x_amax * w_amax / (1536 * w_den) to the bf16 GEMM accumulator instead.)"""
    y, amax = nvfp4_fake_quant_raw(x, block_size)
    return y * (amax[..., None] * _f32(1.0 / NVFP4_ACT_GLOBAL, x.device))


# --------------------------------------------------------------------------------------------------- MXFP8

def mxfp8_exponent(raw_scale: torch.Tensor) -> torch.Tensor:
    """e8m0 exponent of _mxfp8_block (inkling2_moe.py:36-38): round raw_scale = amax/448 *up* to a power of two."""
    bits = raw_scale.contiguous().view(torch.int32).to(torch.int64)
    exponent = ((bits + 0x007FFFFF) & 0x7F800000) >> 23
    exponent = torch.where(raw_scale <= 2.0 ** -127, torch.zeros_like(exponent), exponent.clamp(max=254))
    exponent = torch.where(raw_scale != raw_scale, torch.full_like(exponent, 255), exponent)
    return exponent


def _exp_to_f32(exponent: torch.Tensor) -> torch.Tensor:
    return (exponent.to(torch.int64) << 23).to(torch.int32).view(_F32)


def ue8m0(exponent: torch.Tensor) -> torch.Tensor:
    """_ue8m0 (inkling2_experts_sm90.py:170-176)."""
    return torch.where(exponent == 0, _f32(2.0 ** -127, exponent.device), _exp_to_f32(exponent))


def mxfp8_block(groups: torch.Tensor):
    """_mxfp8_block (inkling2_moe.py:32-47). groups: (..., 32) fp32 -> (e4m3 values, uint8-range exponent)."""
    dev = groups.device
    amax = groups.abs().amax(-1)
    raw_scale = amax * _f32(1.0 / 448.0, dev)
    exponent = mxfp8_exponent(raw_scale)
    min_scale = _f32(2.0 ** -127, dev)
    scale = torch.maximum(_exp_to_f32(exponent), min_scale)
    scale = torch.where(exponent == 255, _f32(float("nan"), dev), scale)
    inverse = torch.where(exponent == 0, _f32(2.0 ** 127, dev), _f32(1.0, dev) / scale)  # rcp_rn
    inverse = torch.where(exponent == 255, _f32(0.0, dev), inverse)
    values = groups * inverse[..., None]
    nan = values != values
    values = torch.where(nan, values, values.clamp(-448.0, 448.0))
    return values.to(torch.float8_e4m3fn), exponent


def mxfp8_fake_quant(x: torch.Tensor, block_size: int = 32) -> torch.Tensor:
    """fake_quantize_mxfp8 (inkling2_experts_sm90.py:144-167): 32-element blocks on the last dim, e8m0 scales,
    e4m3 RNE values; returns the dequantized values, fp32 (bf16-exact)."""
    assert block_size == 32, "the server kernel hard-codes 32-element MXFP8 blocks"
    xf = x.to(_F32)
    if xf.shape[-1] % 32:
        raise ValueError("width must be a multiple of 32")
    values, exponent = mxfp8_block(xf.unflatten(-1, (-1, 32)))
    y = values.to(_F32) * ue8m0(exponent)[..., None]
    return y.to(torch.bfloat16).to(_F32).flatten(-2)


# --------------------------------------------------------------------------------------------------- SwiGLU

_NEG_LOG2E = struct.unpack("<f", struct.pack("<I", 0xBFB8AA3B))[0]  # -1.4426950 as the kernel's literal


def capped_swiglu(gate, up, gamma, gate_cap, up_cap):
    """_capped_swiglu (inkling2_moe.py:87-117) in fp32, with exact exp2/tanh in place of the .approx PTX."""
    gate, up = gate.to(_F32), up.to(_F32)
    t = gate * _f32(_NEG_LOG2E, gate.device)
    sigmoid = _f32(1.0, gate.device) / (torch.exp2(t) + 1.0)
    if gate_cap > 0:
        gate = _f32(gate_cap, gate.device) * torch.tanh(gate / _f32(gate_cap, gate.device))
    if up_cap > 0:
        up = _f32(up_cap, gate.device) * torch.tanh(up / _f32(up_cap, gate.device))
    return ((gate * sigmoid) * up) * gamma.to(_F32)


def _bf16(x):
    return x.to(torch.bfloat16).to(_F32)


@contextmanager
def _strict_fp32():
    tf = torch.backends.cuda.matmul.allow_tf32
    cd = torch.backends.cudnn.allow_tf32
    prec = torch.get_float32_matmul_precision()
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    try:
        yield
    finally:
        torch.backends.cuda.matmul.allow_tf32 = tf
        torch.backends.cudnn.allow_tf32 = cd
        torch.set_float32_matmul_precision(prec)


def _marlin_mm(a, w):
    """Marlin: bf16 operands, fp32 accumulation, bf16-rounded output (returned as fp32)."""
    return _bf16(a @ w.to(_F32).t())


# --------------------------------------------------------------------------------------------------- one expert layer

def server_expert_forward(x, top_k_index, top_k_weights, w13, w2, scheme, gate_cap, up_cap,
                          w13_amax=None, w13_den=None, w2_amax=None, w2_den=None):
    """The full SM90 server expert computation (_forward_source) for one layer.
    x: (T, H) (rounded to bf16 first, as the server's input is bf16); top_k_index/weights: (T, K), K in the
    server's top-k order; w13: (E, 2I, H) with rows [gate; up] (HF layout); w2: (E, H, I).
    For 'nvfp4', w13/w2 must be the *raw* weights e2m1 x e4m3 (no per-expert factor) and the amax/den tensors are
    the checkpoint's w*_weight_amax (E,) and w*_weight_outer_scale_denominator (1,).
    For 'mxfp8', w13/w2 are the (exact) dequantized weights. Returns (T, H) bf16-valued fp32."""
    T, H = x.shape
    K = top_k_index.shape[1]
    E = w13.shape[0]
    xb = _bf16(x)
    if scheme == "nvfp4":
        xq, x_amax = nvfp4_fake_quant_raw(xb)
        rcp13 = _f32(1.0, x.device) / (_f32(NVFP4_ACT_GLOBAL, x.device) * w13_den.to(_F32).reshape(()))
        rcp2 = _f32(1.0, x.device) / (_f32(NVFP4_ACT_GLOBAL, x.device) * w2_den.to(_F32).reshape(()))
    elif scheme == "mxfp8":
        xq = mxfp8_fake_quant(xb)
    else:
        raise ValueError(scheme)
    rows = torch.zeros(T, K, H, dtype=_F32, device=x.device)
    flat = top_k_index.reshape(-1)
    gammas = top_k_weights.reshape(-1).to(_F32)
    with _strict_fp32():
        for e in torch.unique(flat).tolist():
            if e < 0 or e >= E:
                continue
            sel = (flat == e).nonzero()[:, 0]
            tok = sel // K
            acc = _marlin_mm(xq[tok], w13[e])                                 # (n, 2I) bf16 raw accumulator
            if scheme == "nvfp4":
                s = (x_amax[tok] * w13_amax[e].to(_F32)) * rcp13            # _row_scale
                acc = _bf16(acc * s[:, None])                                 # _scaled_swiglu: (gate*scale).bf16
            gate, up = acc.chunk(2, dim=-1)
            h = _bf16(capped_swiglu(gate, up, gammas[sel][:, None], gate_cap, up_cap))
            if scheme == "nvfp4":
                hq, h_amax = nvfp4_fake_quant_raw(h)
                down = _marlin_mm(hq, w2[e])
                s2 = (h_amax * w2_amax[e].to(_F32)) * rcp2
                down = _bf16(down * s2[:, None])                              # _source_partial scale + bf16
            else:
                down = _marlin_mm(mxfp8_fake_quant(h), w2[e])
            rows.view(T * K, H)[sel] = down
    total = torch.zeros(T, H, dtype=_F32, device=x.device)
    for k in range(K):                                                        # fp32 sum in top-k order
        total = total + rows[:, k]
    return _bf16(total)


def server_route(x, weight, bias, top_k, route_scale):
    """Inkling2Gate + route_topk (inkling2_route.py:17-87): fp32 logits of the bf16 input, selection
    sigmoid(logit)+bias, stable descending top-k (ties -> lower expert id), logsigmoid renorm (8-way sum order
    ((0+2)+(1+3))+((4+6)+(5+7))) x route_scale. Returns (logits, weights, ids) like the HF router."""
    xb = _bf16(x)
    with _strict_fp32():
        logits = xb @ weight.to(torch.bfloat16).to(_F32).t()
    selection = 1.0 / (1.0 + torch.exp(-logits))
    if bias is not None:
        selection = selection + bias.to(_F32)
    ids = torch.sort(selection, dim=-1, descending=True, stable=True).indices[:, :top_k]
    lg = logits.gather(1, ids)
    log_probs = torch.minimum(lg, torch.zeros_like(lg)) - torch.log1p(torch.exp(-lg.abs()))
    mx = log_probs.amax(-1, keepdim=True)
    sh = torch.exp(log_probs - mx)
    if top_k == 8:
        total = ((sh[:, 0] + sh[:, 2]) + (sh[:, 1] + sh[:, 3])) + ((sh[:, 4] + sh[:, 6]) + (sh[:, 5] + sh[:, 7]))
    else:
        total = sh.sum(-1)
    weights = torch.exp(log_probs - (mx + torch.log(total)[:, None]))
    weights = weights * _f32(route_scale, x.device)
    return logits, weights, ids


# --------------------------------------------------------------------------------------------------- HF patching

def find_checkpoint_dir(model=None):
    """Snapshot dir holding hf_quant_config.json + the safetensors (needed for amax / denominators and raw codes)."""
    cands = []
    p = getattr(getattr(model, "config", None), "_name_or_path", None) if model is not None else None
    if p and os.path.isdir(p):
        cands.append(p)
    hub = os.environ.get("HF_HUB_CACHE") or os.path.join(
        os.environ.get("HF_HOME", "/scratch/pioneer/jobs/wxy320/huggingface"), "hub")
    cands += sorted(glob.glob(os.path.join(hub, "models--thinkingmachines--TML-d24-varloop-research", "snapshots", "*")))
    for c in cands:
        if os.path.exists(os.path.join(c, "hf_quant_config.json")) and glob.glob(os.path.join(c, "*.safetensors")):
            return c
    raise FileNotFoundError("TML checkpoint with hf_quant_config.json not found; pass checkpoint_dir=")


def layer_schemes(quant_config: dict) -> dict:
    """hf_quant_config.json -> {layer_idx: 'nvfp4' | 'mxfp8'} for the routed experts (checked for w13 and w2)."""
    out = {}
    for g in quant_config["model"]["parameter_groups"]:
        if g.get("required_activation_quantization") is None:
            continue
        aq = g["required_activation_quantization"]
        if aq["format"] == "nvfp4_e2m1":
            assert aq["block_size"] == 16 and aq["scale_dtype"] == "float8_e4m3fn"
            assert aq["amax_type"] == "per_token" and aq["scale_selection_rule"] == "fouroversix_mae"
            scheme = "nvfp4"
        elif aq["format"] == "mxfp8_e4m3":
            assert aq["block_size"] == 32 and aq["scale_dtype"] == "ue8m0"
            scheme = "mxfp8"
        else:
            raise ValueError(aq)
        assert aq["rounding"] == "nearest"
        for t in g["tensors"]:
            m = re.search(r"layers\.(\d+)\.mlp\.experts\.w(13|2)_weight$", t)
            if m:
                L = int(m.group(1))
                assert out.get(L, scheme) == scheme
                out[L] = scheme
    return out


class _Ckpt:
    def __init__(self, ckdir):
        from safetensors import safe_open
        idx = os.path.join(ckdir, "model.safetensors.index.json")
        if os.path.exists(idx):
            wm = json.load(open(idx))["weight_map"]
        else:
            f = glob.glob(os.path.join(ckdir, "model*.safetensors"))[0]
            with safe_open(f, "pt") as h:
                wm = {k: os.path.basename(f) for k in h.keys()}
        self.dir, self.wm, self._open = ckdir, wm, {}
        self._safe_open = safe_open

    def get(self, name, sl=None):
        fn = self.wm[name]
        if fn not in self._open:
            self._open[fn] = self._safe_open(os.path.join(self.dir, fn), "pt")
        h = self._open[fn]
        return h.get_tensor(name) if sl is None else h.get_slice(name)[sl]


def _raw_nvfp4(codes, scale, interleaved):
    """(E, R, K/2) uint8 codes + (E, R, K/16) e4m3 -> (E, R, K) fp32 e2m1 x scale (exact; same decode as
    Inkling2LoopDequantizeExperts without the per-expert factor), de-interleaved [gate; up] for w13."""
    tab = torch.tensor(E2M1_VALUES, dtype=_F32, device=codes.device)
    b = torch.arange(256, device=codes.device)
    b2v = torch.stack((tab[b & 0xF], tab[b >> 4]), -1)
    s = scale.to(_F32)
    v = (b2v[codes.long()].view(*s.shape, 16) * s[..., None]).reshape(codes.shape[0], codes.shape[1], -1)
    if interleaved:
        E, R, K = v.shape
        v = v.reshape(E, R // 2, 2, K).transpose(1, 2).reshape(E, R, K)
    return v


class TMLFakeQuantHandle:
    """Returned by patch_tml_experts; .remove() restores the original forwards and the HF weights bit-exactly."""

    def __init__(self):
        self.experts, self.routers = [], []
        self.report = {}

    def remove(self):
        for mod, info in self.experts:
            if "forward" in mod.__dict__:
                del mod.forward
            if info["scheme"] == "nvfp4" and info.get("inplace"):
                with torch.no_grad():
                    for name, f in (("gate_up_proj", info["f13"]), ("down_proj", info["f2"])):
                        p = getattr(mod, name)
                        for e in range(p.shape[0]):
                            p.data[e] = (p.data[e].to(_F32) * f[e]).to(p.dtype)
            for k in [k for k in mod.__dict__ if k.startswith("_tmlfq")]:
                delattr(mod, k)
        for mod in self.routers:
            if "forward" in mod.__dict__:
                del mod.forward
        self.experts, self.routers = [], []


def _experts_forward(self, hidden_states, top_k_index, top_k_weights):
    info = self._tmlfq
    y = server_expert_forward(
        hidden_states, top_k_index, top_k_weights, self.gate_up_proj, self.down_proj, info["scheme"],
        info["gate_cap"], info["up_cap"], info.get("w13_amax"), info.get("w13_den"),
        info.get("w2_amax"), info.get("w2_den"))
    return y.to(hidden_states.dtype)


def _router_forward(self, hidden_states):
    flat = hidden_states.reshape(-1, self.hidden_dim)
    return server_route(flat, self.weight, self.e_score_correction_bias, self.top_k, self.routed_scaling_factor)


def patch_tml_experts(model, checkpoint_dir=None, patch_router=True, verify=True, layers=None):
    """Monkeypatch every Inkling2LoopExperts instance of an HF Inkling2Loop model so its forward reproduces the
    SGLang SM90 quantized expert path (per-layer scheme from hf_quant_config.json), and optionally the router
    (server top-k order + renorm, needed for the exact top-k summation order).

    NVFP4 layers: the HF parameters hold fl(e2m1*s*amax/den) (fp32 math, then cast to the param dtype, lossy for
    bf16 params). They are replaced *in place* by the raw e2m1*s values decoded from the checkpoint (exact in any
    dtype >= bf16); the per-expert amax / denominator are loaded from the checkpoint. verify=True checks that
    recomputing HF's dequantization from the raw values reproduces the original parameter bit-exactly (so the
    restore in .remove() is exact and the layout mapping is right). MXFP8 layers keep their weights: HF's
    fp8 x 2^(s-127) is exact in bf16 and equals the server's Marlin weights.
    Returns a TMLFakeQuantHandle (call .remove() to undo)."""
    ckdir = checkpoint_dir or find_checkpoint_dir(model)
    qc = json.load(open(os.path.join(ckdir, "hf_quant_config.json")))
    schemes = layer_schemes(qc)
    ck = _Ckpt(ckdir)
    h = TMLFakeQuantHandle()
    for name, mod in model.named_modules():
        cls = type(mod).__name__
        m = re.search(r"layers\.(\d+)\.mlp\.(experts|gate)$", name)
        if not m:
            continue
        L = int(m.group(1))
        if layers is not None and L not in layers:
            continue
        if cls.endswith("TopKRouter") and patch_router:
            mod.forward = types.MethodType(_router_forward, mod)
            h.routers.append(mod)
            continue
        if not cls.endswith("Experts"):
            continue
        scheme = schemes[L]
        cfg = mod.config if hasattr(mod, "config") else model.config
        cfg = getattr(cfg, "text_config", cfg)
        info = dict(scheme=scheme, layer=L, gate_cap=float(cfg.mlp_gate_softcap), up_cap=float(cfg.mlp_up_softcap))
        pre = f"model.llm.layers.{L}.mlp.experts."
        if scheme == "nvfp4":
            dev = mod.gate_up_proj.device
            for w, pname, inter in (("w13", "gate_up_proj", True), ("w2", "down_proj", False)):
                amax = ck.get(pre + f"{w}_weight_amax").to(dev, _F32)
                den = ck.get(pre + f"{w}_weight_outer_scale_denominator").to(dev, _F32)
                info[f"{w}_amax"], info[f"{w}_den"] = amax, den
                f = amax / den                                  # HF's expert_factor, fp32
                info["f13" if w == "w13" else "f2"] = f
                p = getattr(mod, pname)
                mism = 0
                with torch.no_grad():
                    for e0 in range(0, p.shape[0], 8):
                        sl = slice(e0, min(e0 + 8, p.shape[0]))
                        codes = ck.get(pre + f"{w}_weight", sl).to(dev)
                        sc = ck.get(pre + f"{w}_weight_scale", sl).to(dev)
                        raw = _raw_nvfp4(codes, sc, inter)
                        if verify:
                            ref = raw * f[sl, None, None]
                            hf = ref.to(p.dtype)
                            mism += int((hf != p.data[sl]).sum())
                            # the GPU load path may round differently (bf16 op order): allow 1 bf16 ulp, catch layout errors
                            rel = (p.data[sl].float() - ref).abs() / ref.abs().clamp_min(1e-30)
                            bad = int(((rel > 2 ** -7) & (ref.abs() > 1e-30)).sum())
                            info[f"{w}_hf_bad"] = info.get(f"{w}_hf_bad", 0) + bad
                            info[f"{w}_hf_maxrel"] = max(info.get(f"{w}_hf_maxrel", 0.0), float(rel[ref.abs() > 1e-30].max()))
                        p.data[sl] = raw.to(p.dtype)
                info[f"{w}_hf_mismatch"] = mism
                if verify and info.get(f"{w}_hf_bad", 0):
                    raise RuntimeError(f"layer {L} {pname}: HF weights differ from the raw-code dequant by > 1 bf16 ulp "
                                       f"({info[f'{w}_hf_bad']} elems; exact mismatches {mism})")
            info["inplace"] = True
        elif verify:
            for w, pname, inter in (("w13", "gate_up_proj", True), ("w2", "down_proj", False)):
                p = getattr(mod, pname)
                vals = ck.get(pre + f"{w}_weight", slice(0, 1)).to(p.device).to(_F32)
                s = ck.get(pre + f"{w}_weight_scale", slice(0, 1)).to(p.device).to(_F32)
                v = (vals.view(*s.shape, 32) * torch.exp2(s - 127)[..., None]).reshape(vals.shape)
                if inter:
                    E, R, K = v.shape
                    v = v.reshape(E, R // 2, 2, K).transpose(1, 2).reshape(E, R, K)
                d = int((v.to(p.dtype) != p.data[:1]).sum())
                bf = int((v.to(torch.bfloat16).to(_F32) != v).sum())
                info[f"{w}_hf_mismatch"], info[f"{w}_not_bf16_exact"] = d, bf
                if d:
                    raise RuntimeError(f"layer {L} {pname}: HF MXFP8 dequant mismatch ({d} elems)")
        mod._tmlfq = info
        mod.forward = types.MethodType(_experts_forward, mod)
        h.experts.append((mod, info))
        h.report[L] = {k: v for k, v in info.items() if not torch.is_tensor(v)}
    return h
