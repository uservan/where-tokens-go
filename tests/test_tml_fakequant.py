"""CPU tests for src/tml_fakequant.py (SGLang NVFP4 / MXFP8 activation fake-quant emulation for TML experts).
  PYTHONPATH=src .venv/bin/python tests/test_tml_fakequant.py
If the SGLang container and singularity are available, the Triton kernels of the server are run on CPU through the
Triton interpreter (TRITON_INTERPRET=1) and compared bit for bit.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import torch

sys.path.insert(0, "src")

import tml_fakequant as Q  # noqa: E402

GRID = torch.tensor(Q.E2M1_GRID)
SIF = "/scratch/pioneer/jobs/wxy320/containers/sglang_inkling2.sif"
SING = shutil.which("singularity") or "/usr/local/software/singularity/4.3.4/bin/singularity"


def _ckpt():
    try:
        return Q.find_checkpoint_dir()
    except FileNotFoundError:
        return None


def _rows(n=6, w=2304, seed=0):
    g = torch.Generator().manual_seed(seed)
    x = torch.randn(n, w, generator=g) * torch.logspace(-3, 2, n)[:, None]
    x[0, 5] = 40.0  # an outlier row
    x[1, 16:32] = 0.0  # a zero block
    return x.to(torch.bfloat16).float()


def test_e2m1_grid_and_ties():
    # exact grid points are fixed, both signs
    for v in Q.E2M1_GRID:
        for s in (1.0, -1.0):
            assert Q.e2m1_round(torch.tensor([s * v])).item() == s * v
    # midpoints go to the even code (codes 0,2,4,6 = 0,1,2,4)
    mids = torch.tensor([0.25, 0.75, 1.25, 1.75, 2.5, 3.5, 5.0])
    exp = torch.tensor([0.0, 1.0, 1.0, 2.0, 2.0, 4.0, 4.0])
    assert torch.equal(Q.e2m1_round(mids), exp)
    assert torch.equal(Q.e2m1_round(-mids), -exp)
    # saturation and nearest rounding on a dense sweep vs a brute-force reference
    a = torch.linspace(-9, 9, 20001)
    r = Q.e2m1_round(a)
    assert r.abs().max() == 6.0
    full = torch.cat([-GRID.flip(0), GRID])
    d = (a[:, None] - full[None]).abs()
    best = d.min(1).values
    assert torch.all((r - a).abs() <= best + 1e-6)


def test_block_scale_rounding_and_grid():
    x = _rows()
    y, amax = Q.nvfp4_fake_quant_raw(x)
    assert torch.equal(amax, x.abs().amax(1))
    # independent reference (float64 for encoder math is not used: the kernel is fp32, recompute the same way)
    enc = torch.clamp(1536.0 / amax.double(), max=3.4028234663852886e38).float()
    xb = x.view(x.shape[0], -1, 16)
    bm = xb.abs().amax(-1)
    s6 = torch.clamp(bm * (enc[:, None] * torch.tensor(1 / 6.0)), max=448).to(torch.float8_e4m3fn).float()
    s4 = torch.clamp(bm * (enc[:, None] * 0.25), max=448).to(torch.float8_e4m3fn).float()
    yb = y.view_as(xb)
    for s in (s6, s4):
        assert torch.all(s <= 448) and torch.all(s >= 0)
    # every output block is (grid value) x (one of the two e4m3 scales)
    ok6 = torch.isin((yb / s6.clamp(min=1e-30)[..., None]).abs(), GRID).all(-1) | (s6 == 0)
    ok4 = torch.isin((yb / s4.clamp(min=1e-30)[..., None]).abs(), GRID).all(-1) | (s4 == 0)
    assert torch.all(ok6 | ok4)
    # bf16-exact (the server stores them as bf16 and runs a bf16 MMA)
    assert torch.equal(y.to(torch.bfloat16).float(), y)
    # scale range: with per-token encoder 1536/amax, scale6 <= 256 and scale4 <= 384
    assert s6.max() <= 256 and s4.max() <= 384


def test_four_over_six_choice():
    amax_el = 1536.0  # encoder = decoder = outer = 1
    # block A: /4 is exact ({4,3,2,1} * 384/... ) -> choose 4
    a = torch.tensor([4.0, 3.0, 2.0, 1.0] * 4) * 96.0  # max 384 = 4 * 96; scale4 = 96, scale6 = 64
    # block B: values {6,1}*s exact only with /6 -> choose 6
    b = torch.tensor([6.0, 1.0] * 8) * 64.0
    head = torch.zeros(16)
    head[0] = amax_el
    x = torch.cat([head, a, b])[None]
    y, ch = Q.nvfp4_values(x.view(1, -1, 16), x.abs().amax(1), return_choice=True)
    assert ch[0].tolist() == [False, True, False]
    assert torch.equal(y.view(-1)[16:32], a)
    assert torch.equal(y.view(-1)[32:], b)
    # ties in the MAE go to /6 (strict "<"): a zero block has zero error under both
    z = torch.zeros(1, 2, 16)
    z[0, 0, 0] = 1.0
    _, ch = Q.nvfp4_values(z, torch.tensor([1.0]), return_choice=True)
    assert ch[0, 1].item() is False


def test_representable_fixed_points_and_idempotence():
    g = torch.Generator().manual_seed(1)
    rows = []
    for _ in range(8):
        blocks = []
        head = torch.zeros(16)
        head[3] = -1536.0  # row amax 1536 -> encoder/decoder/outer exactly 1
        blocks.append(head)
        for _ in range(143):
            s = torch.randint(1, 121, (1,), generator=g).to(torch.uint8).view(torch.float8_e4m3fn).float()  # (0, 256]
            s = torch.clamp(s, max=256.0)
            v = GRID[torch.randint(0, 8, (16,), generator=g)] * torch.where(torch.rand(16, generator=g) < .5, -1, 1)
            v[torch.randint(0, 16, (1,), generator=g)] = 6.0
            blocks.append(v * s)
        rows.append(torch.cat(blocks))
    x = torch.stack(rows)
    q = Q.nvfp4_fake_quant(x)
    assert torch.equal(q, x)
    # idempotence on random data with an exact outer scale, while block scales stay e4m3-normal (>= 2^-6)
    r = torch.randn(6, 2304, generator=g) * 100
    r[:, 7] = 1536.0
    q1 = Q.nvfp4_fake_quant(r)
    assert torch.equal(Q.nvfp4_fake_quant(q1), q1)
    # ...but NOT in general: with a subnormal e4m3 block scale, the /4 scale can round up so far that the block
    # max maps to 3, and a second pass re-picks the scale (a real property of the server quantizer)
    r = _rows(seed=3)
    r[:, 7] = 1536.0
    q1 = Q.nvfp4_fake_quant(r)
    assert not torch.equal(Q.nvfp4_fake_quant(q1), q1)
    # MXFP8: idempotent on anything, fixed points on e4m3 x 2^k
    m1 = Q.mxfp8_fake_quant(_rows(seed=4))
    assert torch.equal(Q.mxfp8_fake_quant(m1), m1)
    e4 = torch.arange(0, 127, dtype=torch.uint8).view(torch.float8_e4m3fn).float()  # 0..448 positive
    k = 2.0 ** torch.randint(-20, 10, (4, 72, 1), generator=g).float()
    fx = e4[torch.randint(0, 127, (4, 72, 32), generator=g)] * k
    fx[..., 0] = 448.0 * k[..., 0]  # block max 448 * 2^k sets the e8m0 scale to 2^k
    fx = fx.view(4, 2304)
    assert torch.equal(Q.mxfp8_fake_quant(fx), fx)


def test_mxfp8_scale_rule():
    # e8m0 scale = 2^ceil(log2(amax/448)); a block with amax 448*2^k keeps scale 2^k, slightly above doubles it
    for k in (-10, 0, 3):
        x = torch.zeros(1, 32)
        x[0, 0] = 448.0 * 2.0 ** k
        vals, e = Q.mxfp8_block(x.view(1, 1, 32))
        assert e.item() == 127 + k and vals.float()[0, 0, 0].item() == 448.0
        x[0, 0] = 449.0 * 2.0 ** k
        _, e = Q.mxfp8_block(x.view(1, 1, 32))
        assert e.item() == 128 + k
    # zero block: exponent 0, values 0
    v, e = Q.mxfp8_block(torch.zeros(1, 1, 32))
    assert e.item() == 0 and torch.all(v.float() == 0)


def test_zero_rows_and_blocks():
    x = torch.zeros(3, 64)
    x[1, 20] = 2.5
    y = Q.nvfp4_fake_quant(x)
    assert torch.isfinite(y).all()
    assert torch.all(y[0] == 0) and torch.all(y[2] == 0)
    assert torch.all(y[1, :16] == 0) and torch.all(y[1, 32:] == 0)
    assert abs(y[1, 20].item() - 2.5) < 1e-6
    m = Q.mxfp8_fake_quant(x)
    assert torch.isfinite(m).all() and torch.all(m[0] == 0) and m[1, 20].item() == 2.5


def test_quant_error_magnitudes():
    x = torch.randn(64, 2304).to(torch.bfloat16).float()
    e4 = ((Q.nvfp4_fake_quant(x) - x).norm() / x.norm()).item()
    e8 = ((Q.mxfp8_fake_quant(x) - x).norm() / x.norm()).item()
    assert 0.04 < e4 < 0.12, e4  # NVFP4 ~8% rms on gaussians
    assert 0.01 < e8 < 0.04, e8  # MXFP8 ~2-3%
    # four-over-six beats always-/6
    y, ch = Q.nvfp4_values(x.view(64, -1, 16), x.abs().amax(1), return_choice=True)
    assert 0.05 < ch.float().mean() < 0.95


def _toy_layer(scheme, E=4, H=64, I=32, seed=0):
    g = torch.Generator().manual_seed(seed)
    if scheme == "nvfp4":
        def raw(shape):
            v = GRID[torch.randint(0, 8, shape, generator=g)] * torch.where(torch.rand(shape, generator=g) < .5, -1, 1)
            s = torch.randint(40, 127, (*shape[:-1], shape[-1] // 16), generator=g).to(torch.uint8)
            return (v.view(*s.shape, 16) * s.view(torch.float8_e4m3fn).float()[..., None]).view(shape)
        w13, w2 = raw((E, 2 * I, H)), raw((E, H, I))
        a13, a2 = torch.rand(E, generator=g) * .3 + .1, torch.rand(E, generator=g) * .3 + .1
        den = torch.tensor([2688.0])
        return dict(w13=w13, w2=w2, w13_amax=a13, w13_den=den, w2_amax=a2, w2_den=den,
                    deq13=w13 * (a13 / den)[:, None, None], deq2=w2 * (a2 / den)[:, None, None])
    w13 = Q.mxfp8_fake_quant(torch.randn(E, 2 * I, H, generator=g) * .05)
    w2 = Q.mxfp8_fake_quant(torch.randn(E, H, I, generator=g) * .05)
    return dict(w13=w13, w2=w2, deq13=w13, deq2=w2)


def _plain_moe(x, ids, wts, deq13, deq2, gc, uc, fq=None):
    """float64 MoE on dequantized weights; fq = activation fake-quant (input and gamma-scaled hidden) or None."""
    out = torch.zeros_like(x, dtype=torch.float64)
    xq = fq(x) if fq else x
    for t in range(x.shape[0]):
        for k in range(ids.shape[1]):
            e = ids[t, k]
            gu = deq13[e].double() @ xq[t].double()
            gt, up = gu.chunk(2)
            h = gc * torch.tanh(gt / gc) * torch.sigmoid(gt) * uc * torch.tanh(up / uc) * wts[t, k]
            if fq:
                h = fq(h.float()[None])[0].double()
            out[t] += deq2[e].double() @ h
    return out


def test_server_expert_forward_close_to_unquantized():
    g = torch.Generator().manual_seed(5)
    for scheme in ("nvfp4", "mxfp8"):
        L = _toy_layer(scheme)
        x = torch.randn(10, 64, generator=g).to(torch.bfloat16).float()
        ids = torch.stack([torch.randperm(4, generator=g)[:2] for _ in range(10)])
        wts = torch.rand(10, 2, generator=g) * 2
        y = Q.server_expert_forward(x, ids, wts, L["w13"], L["w2"], scheme, 4.0, 25.0, L.get("w13_amax"),
                                    L.get("w13_den"), L.get("w2_amax"), L.get("w2_den"))
        fq = Q.nvfp4_fake_quant if scheme == "nvfp4" else Q.mxfp8_fake_quant
        # same quantizers in float64 without the bf16 roundings: agreement to bf16-level error
        ref = _plain_moe(x, ids, wts, L["deq13"], L["deq2"], 4.0, 25.0, fq).float()
        rel = ((y - ref).norm() / ref.norm()).item()
        assert rel < 0.02, (scheme, rel)
        # vs no activation quantization at all (toy weights, H=64): W4A4 / W8A8-sized error
        ref0 = _plain_moe(x, ids, wts, L["deq13"], L["deq2"], 4.0, 25.0).float()
        rel0 = ((y - ref0).norm() / ref0.norm()).item()
        assert rel0 < (0.35 if scheme == "nvfp4" else 0.08), (scheme, rel0)
        assert torch.equal(y.to(torch.bfloat16).float(), y)


def test_router_matches_hf_semantics():
    g = torch.Generator().manual_seed(7)
    x = torch.randn(32, 64, generator=g).to(torch.bfloat16).float()
    w = (torch.randn(16, 64, generator=g) * .1).to(torch.bfloat16).float()
    b = torch.randn(16, generator=g) * .01
    logits, wts, ids = Q.server_route(x, w, b, 8, 8.0)
    sc = torch.sigmoid(x @ w.t())
    hid = torch.topk(sc + b, 8, dim=-1).indices  # sorted descending
    assert torch.equal(ids, hid)
    hw = sc.gather(1, hid)
    hw = hw / hw.sum(-1, keepdim=True) * 8.0
    assert torch.allclose(wts, hw, rtol=1e-5, atol=1e-6)


def test_layer_schemes_and_checkpoint_weights():
    ck = _ckpt()
    if ck is None:
        print("  (skip: checkpoint not found)")
        return
    sch = Q.layer_schemes(json.load(open(os.path.join(ck, "hf_quant_config.json"))))
    assert sch == {**{i: "nvfp4" for i in range(20)}, **{i: "mxfp8" for i in range(20, 24)}}
    # raw decode + HF factor == HF's own Inkling2LoopDequantizeExperts + Interleave (bit-exact), 2 experts
    from transformers.core_model_loading import Inkling2LoopDequantizeExperts, Interleave
    c = Q._Ckpt(ck)
    p = "model.llm.layers.3.mlp.experts."
    sl = slice(0, 2)
    t = {k: c.get(p + k, sl) if k.endswith(("weight", "scale")) else c.get(p + k)
         for k in ("w13_weight", "w13_weight_scale", "w13_weight_amax", "w13_weight_outer_scale_denominator")}
    t["w13_weight_amax"] = t["w13_weight_amax"][sl]
    srcs = list(t)
    for dtype in (torch.float32, torch.bfloat16):
        class M:
            def get_parameter(self, n):
                return torch.empty(0, dtype=dtype)
        hf = Inkling2LoopDequantizeExperts().convert({k: [v] for k, v in t.items()}, srcs, ["g"], model=M(),
                                                     full_layer_name="g")["g"]
        hf = Interleave(dim=1).convert({"g": hf}, ["g"], ["g"])["g"]
        raw = Q._raw_nvfp4(t["w13_weight"], t["w13_weight_scale"], True)
        assert torch.equal(raw.to(torch.bfloat16).float(), raw)  # raw codes are bf16-exact
        f = t["w13_weight_amax"] / t["w13_weight_outer_scale_denominator"]
        assert torch.equal((raw * f[:, None, None]).to(dtype), hf)
        if dtype == torch.bfloat16:  # HF bf16 dequant is lossy vs the server's raw weights + fp32 epilogue factor
            rel = ((hf.float() - raw * f[:, None, None]).abs() / (raw * f[:, None, None]).abs().clamp(min=1e-30))
            print(f"  HF bf16 NVFP4 weight rel err: max {rel.max():.2e}, frac inexact {(rel > 0).float().mean():.2f}")


def test_patch_mini_model_real_experts():
    """patch_tml_experts on HF Inkling2LoopSparseMoeBlocks holding the first 8 real experts of layers 3 (NVFP4) and
    21 (MXFP8), loaded through HF's own dequant ops: weight checks pass, the patched forward equals
    server_expert_forward + server_route, and .remove() restores weights and outputs bit-exactly."""
    ck = _ckpt()
    if ck is None:
        print("  (skip: checkpoint not found)")
        return
    from transformers.core_model_loading import Inkling2LoopDequantizeExperts, Interleave
    from transformers.models.inkling2_loop import modeling_inkling2_loop as M
    from transformers.models.inkling2_loop.configuration_inkling2_loop import Inkling2LoopTextConfig
    c = Q._Ckpt(ck)
    E = 8
    cfg = Inkling2LoopTextConfig(n_routed_experts=E)
    m = torch.nn.Module()
    m.layers = torch.nn.ModuleList([torch.nn.Module() for _ in range(22)])
    m.config = cfg

    class _P:
        def get_parameter(self, n):
            return torch.empty(0, dtype=torch.float32)
    for L in (3, 21):
        m.layers[L].mlp = M.Inkling2LoopSparseMoeBlock(cfg)
        ex, p = m.layers[L].mlp.experts, f"model.llm.layers.{L}.mlp.experts."
        for w, pname, inter in (("w13", "gate_up_proj", True), ("w2", "down_proj", False)):
            keys = [p + w + s for s in ("_weight", "_weight_scale", "_weight_amax", "_weight_outer_scale_denominator")]
            t = {}
            for k in keys:
                if k in c.wm:
                    v = c.get(k)
                    t[k] = v[:E] if v.ndim and v.shape[0] == 128 else v
            hf = Inkling2LoopDequantizeExperts().convert({k: [v] for k, v in t.items()}, keys, ["g"], model=_P(),
                                                         full_layer_name="g")["g"]
            if inter:
                hf = Interleave(dim=1).convert({"g": hf}, ["g"], ["g"])["g"]
            getattr(ex, pname).data = hf.float()
        gate = m.layers[L].mlp.gate
        gate.weight.data = c.get(p.replace("experts.", "gate.weight"))[:E].float()
        gate.e_score_correction_bias.data = c.get(p.replace("experts.", "gate.bias"))[:E].float()
    orig = {n: q.data.clone() for n, q in m.named_parameters()}
    x = (torch.randn(1, 12, 2304, generator=torch.Generator().manual_seed(0)) * 0.6).to(torch.bfloat16).float()
    with torch.no_grad():
        base = {L: m.layers[L].mlp(x) for L in (3, 21)}
        h = Q.patch_tml_experts(m, checkpoint_dir=ck)
        assert h.report[3]["scheme"] == "nvfp4" and h.report[21]["scheme"] == "mxfp8"
        assert h.report[3]["w13_hf_mismatch"] == 0 and h.report[21]["w13_not_bf16_exact"] == 0
        pat = {L: m.layers[L].mlp(x) for L in (3, 21)}
        for L in (3, 21):
            mlp, info = m.layers[L].mlp, m.layers[L].mlp.experts._tmlfq
            _, wts, ids = Q.server_route(x[0], mlp.gate.weight, mlp.gate.e_score_correction_bias, 8, 8.0)
            direct = Q.server_expert_forward(x[0], ids, wts, mlp.experts.gate_up_proj, mlp.experts.down_proj,
                                             info["scheme"], 4.0, 25.0, info.get("w13_amax"), info.get("w13_den"),
                                             info.get("w2_amax"), info.get("w2_den"))
            assert torch.equal(direct, pat[L][0])
        h.remove()
        back = {L: m.layers[L].mlp(x) for L in (3, 21)}
    assert all(torch.equal(orig[n], q.data) for n, q in m.named_parameters())
    for L, lim in ((3, (0.05, 0.3)), (21, (0.01, 0.1))):
        assert torch.equal(back[L], base[L])
        rel = ((pat[L] - base[L]).norm() / base[L].norm()).item()
        print(f"  layer {L}: |server-emulated - HF| / |HF| MoE output = {rel:.3f}")
        assert lim[0] < rel < lim[1], rel


_CONTAINER_SCRIPT = r'''
import os, sys, numpy as np, torch, triton, triton.language as tl, inspect, textwrap
from sglang.kernels.ops.moe import inkling2_experts_sm90 as e
from sglang.kernels.ops.moe import inkling2_moe as m
d = sys.argv[1]
# The interpreter's numpy fp32->fp8 cast rounds ties away and truncates subnormals; the SM90 lowering is
# cvt.rn.satfinite.e4m3x2.f32 (RNE, subnormals kept). Swap in an RNE cast (torch) so the rest of the kernel logic
# is what is compared. Set TMLFQ_RAW_INTERP=1 to keep the interpreter's cast.
import triton.runtime.interpreter as I
_orig = I._convert_float
def _conv(inp, in_dt, out_dt, mode):
    if out_dt == tl.float8e4nv and in_dt == tl.float32 and not os.environ.get("TMLFQ_RAW_INTERP"):
        t = torch.from_numpy(np.ascontiguousarray(inp)).to(torch.float8_e4m3fn)
        return t.view(torch.uint8).numpy().reshape(inp.shape)
    return _orig(inp, in_dt, out_dt, mode)
I._convert_float = _conv
x = torch.from_numpy(np.load(os.path.join(d, "x.npy"))).to(torch.bfloat16)
y, amax = e.fake_quantize(x.contiguous())
np.save(os.path.join(d, "nv_y.npy"), y.float().numpy()); np.save(os.path.join(d, "nv_amax.npy"), amax.numpy())
# fp32 input path (the kernel loads .to(float32) of any dtype)
xf = torch.from_numpy(np.load(os.path.join(d, "xf.npy")))
y2, a2 = e.fake_quantize(xf.contiguous())
np.save(os.path.join(d, "nv_yf.npy"), y2.float().numpy())
# e2m1 rounding on a raw vector
@triton.jit
def _k(X, Y, N: tl.constexpr):
    c = tl.arange(0, N)
    tl.store(Y + c, e._e2m1_round(tl.load(X + c)))
v = torch.from_numpy(np.load(os.path.join(d, "v.npy")))
out = torch.empty_like(v)
_k[(1,)](v, out, v.numel())
np.save(os.path.join(d, "e2m1.npy"), out.numpy())
# MXFP8: libdevice.rcp_rn has no interpreter binding; a copy of _mxfp8_block with tl.div_rn(1.0, scale)
# (identical for the power-of-two scales) is executed instead.
src = textwrap.dedent(inspect.getsource(m._mxfp8_block.fn)).replace("libdevice.rcp_rn(scale)", "tl.div_rn(1.0, scale)")
assert "div_rn(1.0, scale)" in src
open(os.path.join(d, "mxref.py"), "w").write(
    "import triton\nimport triton.language as tl\nfrom sglang.kernels.ops.moe.inkling2_experts_sm90 import _ue8m0\n\n" +
    src.replace("def _mxfp8_block", "def _mx_block_src") + """

@triton.jit
def _mx(X, Y, N: tl.constexpr, BLOCK: tl.constexpr):
    row = tl.program_id(0).to(tl.int64)
    cols = tl.program_id(1) * BLOCK + tl.arange(0, BLOCK)
    x = tl.load(X + row * N + cols, cols < N, other=0).to(tl.float32)
    values, exponent = _mx_block_src(tl.reshape(x, (BLOCK // 32, 32)))
    y = values.to(tl.float32) * _ue8m0(exponent)[:, None]
    tl.store(Y + row * N + cols, tl.reshape(y, (BLOCK,)).to(tl.bfloat16), cols < N)
""")
sys.path.insert(0, d)
from mxref import _mx
ym = torch.empty_like(x)
_mx[(x.shape[0], triton.cdiv(x.shape[1], 256))](x, ym, x.shape[1], 256)
np.save(os.path.join(d, "mx_y.npy"), ym.float().numpy())
print("container ok")
'''


def test_against_sglang_triton_interpreter():
    if not (os.path.exists(SIF) and os.path.exists(SING)) or os.environ.get("TMLFQ_SKIP_CONTAINER"):
        print("  (skip: container/singularity not available)")
        return
    d = tempfile.mkdtemp(prefix="tmlfq_", dir=os.environ.get("TMPDIR", "/tmp"))
    x = torch.cat([_rows(6, 2304, 11), _rows(4, 2304, 12) * 1e-30, torch.zeros(1, 2304)])
    x[7, :] = 0
    x[8, 100] = 3.0e38
    x = x.to(torch.bfloat16)
    xf = torch.randn(4, 1152) * 3
    v = torch.cat([torch.linspace(-8, 8, 4087), torch.tensor([.25, .75, 1.25, 1.75, 2.5, 3.5, 5.0, -.25, -5.0])])  # 4096
    np.save(os.path.join(d, "x.npy"), x.float().numpy())
    np.save(os.path.join(d, "xf.npy"), xf.numpy())
    np.save(os.path.join(d, "v.npy"), v.numpy())
    scr = os.path.join(d, "ref.py")
    open(scr, "w").write(_CONTAINER_SCRIPT)
    env = dict(os.environ, TRITON_INTERPRET="1", CUDA_VISIBLE_DEVICES="")
    r = subprocess.run([SING, "exec", "-B", d, SIF, "python3", scr, d], env=env, capture_output=True, text=True,
                       timeout=1800, cwd=d)
    if r.returncode != 0:
        raise AssertionError(r.stderr[-3000:])
    ld = lambda n: torch.from_numpy(np.load(os.path.join(d, n)))  # noqa: E731
    y, amax = Q.nvfp4_fake_quant_raw(x)
    assert torch.equal(amax, ld("nv_amax.npy"))
    ry = ld("nv_y.npy")
    nbad = int((y != ry).sum())
    assert nbad == 0, f"NVFP4 mismatches: {nbad} / {y.numel()}"
    yf, _ = Q.nvfp4_fake_quant_raw(xf)
    assert torch.equal(yf.to(torch.bfloat16).float(), ld("nv_yf.npy"))
    assert torch.equal(Q.e2m1_round(v), ld("e2m1.npy"))
    mx = Q.mxfp8_fake_quant(x)
    rm = ld("mx_y.npy")
    nbad = int((mx != rm).sum())
    assert nbad == 0, f"MXFP8 mismatches: {nbad} / {mx.numel()}"
    print(f"  bit-exact vs SGLang Triton (interpreter): NVFP4 {y.numel()} + {yf.numel()} elems, "
          f"MXFP8 {mx.numel()} elems, e2m1 {v.numel()} values")
    shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    n = 0
    for name, f in sorted(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")
