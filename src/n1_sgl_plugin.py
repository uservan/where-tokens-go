"""Phase N1: native hooks INSIDE the SGLang serving engine for TML (Inkling2 loop), loaded in the scheduler process
through SGLang's own `--forward-hooks` mechanism (hook_manager.register_forward_hooks imports `hook_factory`; the
factory patches Inkling2DecoderLayer.forward / Inkling2Gate.forward once and returns a no-op hook).

Hooks fire only on the eager path (SGLang registers forward hooks after CUDA-graph capture, and graph replay never runs
Python), so the hooked server runs with --disable-cuda-graph and --disable-radix-cache (an edited request's KV must
never be shared with another request through the prefix cache).

Per-request directives travel in the request id (GenerateReqInput.rid), so requests without a directive run the
unmodified native computation (the wrapper returns before touching anything):
  rid = "n1|op=edit;kind=identity|rollback|random;q0=<abs pos>;n=<sites>;alpha=<float>;seed=<int>;item=<str>|<uuid>"
        edits the residual stream (state.partial) leaving the middle physical core layer (11) at the LAST pass for the
        tokens at absolute positions q0 .. q0+n-1:  h_D - alpha * dir, u = h_D - h_1 measured in the same forward
        (dir = u; random: ||u|| * fixed isotropic unit vector per (seed, item, position)). Everything downstream in
        that forward (layers 12-17 of the last pass, coda, head, and all KV / conv state they write) is computed from
        the edited state, so the edit persists into decoding. Norms are logged to $N1_SGL_DIR/edits/<uuid>.jsonl.
  rid = "n1|op=dump;lo=<pos>;hi=<pos>|<uuid>"
        captures, for this request, state.partial after EVERY layer visit (layer, pass) at absolute positions [lo, hi)
        (exact bf16 bit patterns as int16; float32 state stored as float32) and the router decision of every MoE call at every position of the request
        (top-8 ids, routing weights, score margin 8th - 9th of sigmoid(logit) + bias) ->
        $N1_SGL_DIR/dump/<uuid>/<call>.npz
Hidden-state numerics of directive-free requests are untouched; identity edits must reproduce them bit for bit
(checked by n1_tml_native.py).
"""
import json
import os
import threading
import traceback

import numpy as np
import torch

DIR = os.environ.get("N1_SGL_DIR", "/tmp/n1_sgl")
MID = int(os.environ.get("N1_SGL_MID", "11"))
_ctx = threading.local()
_parsed = {}


def parse(rid):
    if not isinstance(rid, str) or not rid.startswith("n1|"):
        return None
    if rid in _parsed:
        return _parsed[rid]
    try:
        _, body, uid = rid.split("|", 2)
        d = dict(kv.split("=", 1) for kv in body.split(";") if kv)
        d["uid"] = uid.split("|")[0].split("_")[0]
        for k in ("q0", "n", "lo", "hi", "seed"):
            if k in d:
                d[k] = int(d[k])
        if "alpha" in d:
            d["alpha"] = float(d["alpha"])
    except Exception:  # noqa: BLE001
        d = None
    _parsed[rid] = d
    return d


def unit_random(dim, seed, item, site):
    import hashlib
    s = int(hashlib.sha256("|".join(map(str, ("n1_rand", seed, item, site))).encode()).hexdigest()[:12], 16)
    g = torch.Generator().manual_seed(s)
    v = torch.randn(dim, generator=g, dtype=torch.float64)
    return v / v.norm()


def _bits(x):
    x = x.detach()
    if x.dtype == torch.bfloat16:
        return x.contiguous().view(torch.int16).cpu().numpy()
    return x.float().cpu().numpy()


def _segments(fb, T):
    """-> list of (directive or None, token slice) for the tokens of this forward."""
    rids = fb.rids or []
    if fb.forward_mode.is_decode():
        lens = [1] * len(rids)
    else:
        lens = list(fb.extend_seq_lens_cpu or [])
    if sum(lens) != T or len(lens) != len(rids):
        return None
    out, s = [], 0
    for r, n in zip(rids, lens):
        out.append((parse(r), slice(s, s + n)))
        s += n
    return out


def _begin(fb, T):
    c = getattr(_ctx, "c", None)
    if c is None or c["fb"] is not fb:
        segs = _segments(fb, T)
        act = [(d, sl) for d, sl in segs or [] if d]
        c = dict(fb=fb, segs=segs, act=act, h1={}, dump={}, gate=[], call=_ctx.__dict__.get("ncall", 0) + 1)
        _ctx.ncall = c["call"]
        _ctx.c = c
    return c


def _layer_after(layer, state, positions, fb, pass_idx):
    T = state.partial.shape[0]
    c = _begin(fb, T)
    if not c["act"]:
        return
    _ctx.where = (layer.layer_id, pass_idx)
    P = layer.config.loop_config["num_passes"] if layer.config.loop_config else 1
    pos = positions
    for d, sl in c["act"]:
        op = d.get("op")
        if op == "dump":
            p = pos[sl]
            m = (p >= d["lo"]) & (p < d["hi"])
            if bool(m.any()):
                c["dump"].setdefault(d["uid"], {})[f"h_l{layer.layer_id}_p{pass_idx}"] = _bits(state.partial[sl][m])
                c["dump"][d["uid"]]["pos"] = p[m].cpu().numpy()
        elif op == "edit" and layer.layer_id == MID:
            p = pos[sl]
            m = (p >= d["q0"]) & (p < d["q0"] + d["n"])
            if not bool(m.any()):
                continue
            idx = torch.nonzero(m)[:, 0] + sl.start
            if pass_idx == 0:
                c["h1"][d["uid"]] = state.partial[idx].detach().clone()
            if pass_idx == P - 1:
                hD = state.partial[idx].double()
                u = hD - c["h1"][d["uid"]].double()
                k = d["kind"]
                if k in ("identity", "rollback"):
                    dv = u
                elif k == "random":
                    R = torch.stack([unit_random(hD.shape[-1], d.get("seed", 417001), d.get("item", ""), int(q))
                                     for q in pos[idx].tolist()]).to(hD.device)
                    dv = R * u.norm(dim=-1, keepdim=True)
                else:
                    raise ValueError(k)
                new = hD - d.get("alpha", 1.0) * dv
                part = state.partial.clone()
                part[idx] = new.to(part.dtype)
                state.partial = part
                st = torch.stack([u.norm(dim=-1), hD.norm(dim=-1), (new - hD).norm(dim=-1), new.norm(dim=-1)], 1).cpu().tolist()
                os.makedirs(f"{DIR}/edits", exist_ok=True)
                with open(f"{DIR}/edits/{d['uid']}.jsonl", "a") as fh:
                    for q, x in zip(pos[idx].tolist(), st):
                        fh.write(json.dumps(dict(pos=q, u=x[0], h=x[1], delta=x[2], new=x[3], P=P, kind=k)) + "\n")
    if layer.layer_id == getattr(layer.config, "num_hidden_layers", 24) - 1 and (c["dump"] or c["gate"]):
        uids = set(c["dump"]) | {x[0] for x in c["gate"]}
        for uid in uids:
            arrs = dict(c["dump"].get(uid, {}))
            for u_, (lid, pi), ids, w, mg, gp in c["gate"]:
                if u_ == uid:
                    arrs[f"g_ids_l{lid}_p{pi}"] = ids
                    arrs[f"g_w_l{lid}_p{pi}"] = w
                    arrs[f"g_margin_l{lid}_p{pi}"] = mg
                    arrs[f"g_pos_l{lid}_p{pi}"] = gp
            os.makedirs(f"{DIR}/dump/{uid}", exist_ok=True)
            np.savez_compressed(f"{DIR}/dump/{uid}/{c['call']:06d}.npz", **arrs)
        c["dump"] = {}
        c["gate"] = []


def _gate_after(gate, x, weights, ids):
    c = getattr(_ctx, "c", None)
    if c is None or not c["act"] or ids.shape[0] != x.shape[0]:
        return
    where = getattr(_ctx, "where_pre", None)
    for d, sl in c["act"]:
        if d.get("op") != "dump":
            continue
        xs = x[sl].float()
        sc = torch.sigmoid(xs @ gate.weight.float().t())
        if gate.bias is not None:
            sc = sc + gate.bias.float()
        t9 = torch.topk(sc, 9, dim=-1).values
        c["gate"].append((d["uid"], where, ids[sl].to(torch.int16).cpu().numpy(), weights[sl].float().cpu().numpy(),
                          (t9[:, 7] - t9[:, 8]).cpu().numpy(), c["pos_cur"][sl].cpu().numpy()))


def patch():
    import sglang.srt.models.inkling2 as M
    from sglang.srt.models.inkling_common import inkling2_moe as MO
    L = M.Inkling2DecoderLayer
    if getattr(L, "_n1_patched", False):
        return
    orig = L.forward

    def forward(self, state, positions, forward_batch, *, pass_idx=0, messages=None):
        c = _begin(forward_batch, state.partial.shape[0])
        if c["act"]:
            _ctx.where_pre = (self.layer_id, pass_idx)
            c["pos_cur"] = positions
        r = orig(self, state, positions, forward_batch, pass_idx=pass_idx, messages=messages)
        if c["act"]:
            try:
                _layer_after(self, state, positions, forward_batch, pass_idx)
            except Exception:
                os.makedirs(DIR, exist_ok=True)
                with open(f"{DIR}/plugin_errors.log", "a") as fh:
                    fh.write(traceback.format_exc() + "\n")
                raise
        return r
    L.forward = forward
    G = MO.Inkling2Gate
    gorig = G.forward

    def gforward(self, x):
        w, ids = gorig(self, x)
        c = getattr(_ctx, "c", None)
        if c is not None and c["act"]:
            _gate_after(self, x, w, ids)
        return w, ids
    G.forward = gforward
    L._n1_patched = True
    os.makedirs(DIR, exist_ok=True)
    with open(f"{DIR}/plugin.log", "a") as fh:
        fh.write(f"patched pid={os.getpid()} mid={MID}\n")


def factory(config):
    patch()

    def hook(mod, inp, out):
        return None
    return hook
