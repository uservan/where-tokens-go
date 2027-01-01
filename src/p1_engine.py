"""Phase P lane PB intervention engine (Dory / Ouro fp32 HF; the Phase M/N validated jkl_hf.Runner path).

Two independent implementations of every K/V edit:
  cache path       (used for all outcomes) deep copy of the native prefix cache, in-place slot writes from the
                   IMMUTABLE native cache (or the matched other-world native cache), then the branch forward.
                   Sources are never edited, so there is no cascading overwrite whatever the pass map.
  in-forward path  (reference, gate only) one uncached forward of the full sequence; an attention wrapper replaces
                   the K/V rows of history positions at (layer, pass p) by the rows the same forward produced at
                   (layer, source pass). No cache is involved.
Query swaps (P2) run only through the attention wrapper: at one (layer, pass dst) call the branch query rows are
replaced by the same rows of the (layer, pass src) call of the SAME forward (same positions -> same RoPE, same per-
layer query scale; position embeddings of the two calls are compared and recorded).

The wrapper replaces transformers' "sdpa" entry of ALL_ATTENTION_FUNCTIONS (local mapping of the shared instance, the
one Dory (transformers 5) and Ouro remote code (4.56) both look up at call time) and passes through unchanged when
idle. Calls are counted per physical layer within one model forward; the n-th call of a shared layer is pass n.
Geometry (core range, cache index) is read from the loaded config, so tiny random fixtures exercise the same code.
"""
import copy
import math

import torch
import torch.nn.functional as F

from p1_common import first_div

try:
    from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS
except ImportError:  # pragma: no cover
    from transformers.integrations.sdpa_attention import ALL_ATTENTION_FUNCTIONS  # type: ignore


class Geom:
    def __init__(self, m, text_model):
        c = text_model.config
        self.m = m
        self.n_layers = c.num_hidden_layers
        if m == "dory":
            s = c.n_input_layers
            self.core = (s, s + c.n_recurrent_layers)
        elif m == "ouro":
            self.core = (0, self.n_layers)
        else:
            raise ValueError(f"{m}: no validated P1/P2 intervention path (TML HF edit paths failed N1)")

    def idx(self, layer, p):
        s, e = self.core
        if self.m == "ouro":
            return (p - 1) * self.n_layers + layer
        if p == 1:
            return layer
        assert s <= layer < e, (layer, p)
        return self.n_layers + (p - 2) * (e - s) + (layer - s)

    def kv(self, cache, layer, p):
        i = self.idx(layer, p)
        if self.m == "ouro" or not hasattr(cache, "layers"):  # UniversalTransformerCache: flat key/value lists
            return cache.key_cache[i], cache.value_cache[i]
        if True:
            L = cache.layers[i]
            return L.keys, L.values

    def n_cached(self, cache):
        K, _ = self.kv(cache, self.core[0], 1)
        return None if K is None else K.shape[-2]


def _repeat_kv(x, n):
    if n == 1:
        return x
    b, h, s, d = x.shape
    return x[:, :, None].expand(b, h, n, s, d).reshape(b, h * n, s, d)


class Tap:
    """State machine behind the attention wrapper. Idle unless a mode is set."""

    def __init__(self, geom, layers_mod):
        self.g = geom
        self.orig = ALL_ATTENTION_FUNCTIONS["sdpa"]
        ALL_ATTENTION_FUNCTIONS["sdpa"] = self
        self.reset_modes()
        self.pe = {}
        self._pe_on = False
        for li, lay in enumerate(layers_mod):
            lay.self_attn.register_forward_pre_hook(self._mk_pe(li), with_kwargs=True)

    def reset_modes(self):
        self.q = None        # dict(layer, src, dst, row0)
        self.capture = False  # store every call's K/V (reference pass 1: native history)
        self.replay = None   # dict(nat, src={p: q}, n_hist, rng, k, v, layers): history rows <- native (or source pass)
        self.rec = None      # dict(rows=[...], dep=..., spans=..., n_before, T) -> self.out
        self.out = {}
        self.calls = {}
        self.store = {}

    def begin_forward(self):
        self.calls = {}
        self.store = {}
        self.pe = {}

    def _mk_pe(self, li):
        def h(mod, args, kwargs):
            if self._pe_on:
                pe = kwargs.get("position_embeddings")
                if pe is None and len(args) > 1:
                    pe = args[1]
                n = sum(1 for (l_, _p) in self.pe if l_ == li) + 1
                self.pe[(li, n)] = tuple(t.detach().clone() for t in pe) if pe is not None else None
        return h

    def __call__(self, module, query, key, value, attention_mask, *a, **kw):
        lay = module.layer_idx
        p = self.calls.get(lay, 0) + 1
        self.calls[lay] = p
        s, e = self.g.core
        shared = s <= lay < e
        if self.capture:
            self.store[("kv", lay, p)] = (key.detach().clone(), value.detach().clone())
        if self.replay is not None:
            R = self.replay
            n = R["n_hist"]
            nk, nv = R["nat"][("kv", lay, p)]
            key, value = key.clone(), value.clone()
            key[:, :, :n], value[:, :, :n] = nk[:, :, :n], nv[:, :, :n]
            if shared and p in R["src"] and (R["layers"] is None or lay in R["layers"]):
                sk, sv = R["nat"][("kv", lay, R["src"][p])]
                lo, hi = R["rng"]
                if R["k"]:
                    key[:, :, lo:hi] = sk[:, :, lo:hi]
                if R["v"]:
                    value[:, :, lo:hi] = sv[:, :, lo:hi]
        if self.q and lay == self.q["layer"]:
            Q = self.q
            if p == Q["src"]:
                self.store[("q", p)] = query.detach().clone()
            if p == Q["dst"]:
                src = self.store[("q", Q["src"])]
                r0 = Q["row0"]
                query = query.clone()
                query[:, :, r0:] = src[:, :, r0:]
        out = self.orig(module, query, key, value, attention_mask, *a, **kw)
        if self.rec is not None and shared:
            self._record(module, lay, p, query, key, attention_mask, out[0], kw)
        return out

    @torch.no_grad()
    def _record(self, module, lay, p, query, key, mask, o, kw):
        R = self.rec
        Lk = key.shape[-2]
        nq = query.shape[-2]
        total = R["n_before"] + nq
        off = total - Lk  # absolute position of key slot 0
        scaling = kw.get("scaling") or module.scaling
        k = _repeat_kv(key, query.shape[1] // key.shape[1])
        res = {}
        for name, row in R["rows"].items():
            ql = query[:, :, row:row + 1].float()
            lg = (ql @ k.float().transpose(-1, -2)) * scaling  # [B, H, 1, Lk]
            qpos = R["n_before"] + row
            vis = torch.arange(Lk, device=key.device) + off <= qpos
            sw = getattr(module, "sliding_window", None)
            if sw:
                vis &= torch.arange(Lk, device=key.device) + off > qpos - sw
            if mask is not None and mask.dim() == 4:
                mr = mask[0, 0, min(row, mask.shape[2] - 1), :Lk]
                vis &= (mr if mr.dtype == torch.bool else mr > -1e30)
            lg = lg.masked_fill(~vis, float("-inf"))
            pr = lg.softmax(-1)[0, :, 0]  # [H, Lk]
            d = {}
            for span, pos in R["spans"].items():
                sl = [a - off for a in pos if 0 <= a - off < Lk]
                d[span] = float(pr[:, sl].sum(-1).mean()) if sl else 0.0
            d["onorm"] = float(o[0, row].float().norm())
            res[name] = d
        self.out[(lay, p)] = res


class Engine:
    def __init__(self, m, runner=None):
        if runner is None:
            from jkl_hf import Runner
            runner = Runner(m, dtype=torch.float32)
        self.R = runner
        self.m = m
        self.tok = runner.tok
        self.g = Geom(m, runner.text)
        self.tap = Tap(self.g, runner.loc["layers"])
        self.dev = runner.model.device

    # ---------------------------------------------------------------- forwards
    def fwd(self, ids, P, cache=None, chunk=2048):
        self.tap.begin_forward()
        H, cache, _ = self.R.forward(ids, P, cache=cache, chunk=chunk)
        return H, cache

    def logp(self, H):
        return self.R.logp(H.float())

    def prefill(self, ids, P, cache=None):
        if not ids:
            return cache
        _, cache = self.fwd(ids, P, cache=cache)
        return cache

    # ---------------------------------------------------------------- cache edits
    def edit_copy(self, native, spec, n_hist, n_prompt, alt=None):
        """deep copy of `native` with K/V of history slots replaced per spec (kind kv / qk). Sources: the untouched
        native cache (or `alt` for ("alt", p) sources). -> edited copy."""
        c = copy.deepcopy(native)
        if spec is None or spec["kind"] == "q":
            return c
        s, e = self.g.core
        layers = spec.get("layers") or ([spec["layer"]] if spec["kind"] == "qk" else list(range(s, e)))
        pos = spec.get("pos", "all")
        rng = {"all": (0, n_hist), "question": (0, n_prompt), "reasoning": (n_prompt, n_hist)}[pos]
        src_map = spec["src"] if spec["kind"] == "kv" else {spec["dst"]: spec["src"]}
        kk, vv = (spec.get("k", True), spec.get("v", True)) if spec["kind"] == "kv" else (True, False)
        for lay in layers:
            for p, src in src_map.items():
                Kd, Vd = self.g.kv(c, lay, p)
                donor, sp = (alt, src[1]) if isinstance(src, (tuple, list)) else (native, src)
                Ks, Vs = self.g.kv(donor, lay, sp)
                if Ks.shape != Kd.shape:
                    raise ValueError(f"donor/recipient slot mismatch {tuple(Ks.shape)} vs {tuple(Kd.shape)}")
                off = n_hist - Kd.shape[-2]  # sliding layers keep only the last slots
                lo, hi = max(rng[0] - off, 0), max(rng[1] - off, 0)
                if hi <= lo:
                    continue
                if kk:
                    Kd[..., lo:hi, :] = Ks[..., lo:hi, :]
                if vv:
                    Vd[..., lo:hi, :] = Vs[..., lo:hi, :]
        return c

    # ---------------------------------------------------------------- branch
    @torch.no_grad()
    def branch(self, cache, n_hist, qprobe, cands, P, qspec=None, rec=None):
        """cache: an independent copy holding n_hist slots (consumed). qprobe = [query token] + probe ids.
        -> dict(lp={cand: [per-token lp]}, lq (log-probs at the query row), le (at the probe end), att, pe_ok)."""
        T = self.tap
        T.reset_modes()
        if qspec is not None:
            T.q = dict(layer=qspec["layer"], src=qspec["src"], dst=qspec["dst"], row0=0)
        if rec is not None:
            T.rec = dict(rows={"q": 0, "e": len(qprobe) - 1}, spans=rec, n_before=n_hist)
            T.out = {}
        T._pe_on = qspec is not None
        Hp, c1 = self.fwd(qprobe, P, cache=cache)
        pe_ok = None
        if qspec is not None:
            a, b = T.pe.get((qspec["layer"], qspec["src"])), T.pe.get((qspec["layer"], qspec["dst"]))
            pe_ok = bool(a is not None and b is not None and all(torch.equal(x, y) for x, y in zip(a, b)))
        att = T.out if rec is not None else None
        T.rec = None
        lpr = self.logp(Hp[[0, len(qprobe) - 1]])
        lq, le = lpr[0], lpr[1]
        out = {}
        names = list(cands)
        for j, nm in enumerate(names):
            ids = cands[nm]
            cc = c1 if j == len(names) - 1 else copy.deepcopy(c1)
            Hc, _ = self.fwd(ids, P, cache=cc)
            X = torch.cat([Hp[-1:], Hc[:-1]]) if len(ids) > 1 else Hp[-1:]
            lp = self.logp(X).gather(1, torch.as_tensor(ids, device=X.device)[:, None])[:, 0]
            out[nm] = [float(x) for x in lp]
            del cc
        T.reset_modes()
        T._pe_on = False
        return dict(lp=out, lq=lq, le=le, att=att, pe_ok=pe_ok)

    # ---------------------------------------------------------------- reference (gate only)
    @torch.no_grad()
    def reference(self, ctx, probe, cand, P, spec, n_prompt):
        """independent in-forward implementation (no cache). Forward 1: uncached native forward of the history
        ctx[:-1], capturing K/V of every attention call. Forward 2: uncached forward of ctx + probe + cand in which every
        attention call's history rows [0, n_hist) are replayed from forward 1 (so history positions never feed their
        own deviated K/V downstream, exactly like a frozen prefix cache), with edited (layer, pass) rows taken from the
        source pass. Q swaps act on rows >= n_hist. -> per-token lp of cand."""
        T = self.tap
        T.reset_modes()
        n_hist = len(ctx) - 1
        T.capture = True
        self.fwd(ctx[:-1], P, cache=None, chunk=n_hist + 1)
        nat = {k: v for k, v in T.store.items() if k[0] == "kv"}
        T.reset_modes()
        src, rng, kk, vv, layers = {}, (0, 0), True, True, None
        if spec is not None and spec["kind"] in ("kv", "qk"):
            src = spec["src"] if spec["kind"] == "kv" else {spec["dst"]: spec["src"]}
            if any(isinstance(v, (tuple, list)) for v in src.values()):
                raise ValueError("alt-world donors have no in-forward reference")
            rng = {"all": (0, n_hist), "question": (0, n_prompt), "reasoning": (n_prompt, n_hist)}[spec.get("pos", "all")]
            kk = spec.get("k", True) if spec["kind"] == "kv" else True
            vv = spec.get("v", True) if spec["kind"] == "kv" else False
            layers = set(spec["layers"]) if spec.get("layers") else (
                {spec["layer"]} if spec["kind"] == "qk" else None)
        ids = ctx + probe + cand
        q = dict(layer=spec["layer"], src=spec["src"], dst=spec["dst"], row0=n_hist) \
            if spec is not None and spec["kind"] in ("q", "qk") else None
        self.tap.begin_forward()
        T.replay = dict(nat=nat, src=src, n_hist=n_hist, rng=rng, k=kk, v=vv, layers=layers)
        T.q = q
        H, _, _ = self.R.forward(ids, P, cache=None, chunk=len(ids) + 1)
        T.reset_modes()
        n0 = len(ctx) + len(probe)
        lp = self.logp(H[n0 - 1:len(ids) - 1]).gather(1, torch.as_tensor(cand, device=H.device)[:, None])[:, 0]
        return [float(x) for x in lp]


def js(lp, lq):
    """exact JS (nats) between two log-prob vectors, float64. Bitwise-identical inputs -> exactly 0 (float32
    log(exp(lp)) != lp would otherwise leave ~1e-8 of round-off for an identity arm)."""
    if torch.equal(lp, lq):
        return 0.0
    lp, lq = lp.double(), lq.double()
    p, q = lp.exp(), lq.exp()
    lm = torch.logaddexp(lp, lq) - math.log(2.0)
    v = 0.5 * ((p * (lp - lm)).nan_to_num().sum() + (q * (lq - lm)).nan_to_num().sum())
    return max(0.0, float(v))


def summarize_branch(b, nat, cut, next_actual):
    """compact record of one arm at one cut. nat = native branch result (for JS) or None (this is native)."""
    lp = b["lp"]
    c, f = cut["correct"], cut["foil"]
    r = dict(lp=lp)
    tie = cut["tie"].get(f, False)
    if not tie:
        sc, sf = sum(lp[c]), sum(lp[f])
        r["margin"] = sc - sf
        nc, nf = cut["core_len"][c], cut["core_len"][f]
        r["margin_nodelim"] = sum(lp[c][:nc]) - sum(lp[f][:nf])
        t = first_div(cut["cands"][c], cut["cands"][f])
        r["margin_firstdiv"] = (lp[c][t] - lp[f][t]) if t < min(len(lp[c]), len(lp[f])) else None
        r["len_matched"] = len(cut["cands"][c]) == len(cut["cands"][f])
    r["lp_next_actual"] = float(b["lq"][next_actual])
    r["top1_q"] = int(b["lq"].argmax())
    r["top1_e"] = int(b["le"].argmax())
    if nat is not None:
        r["js_q"] = js(nat["lq"], b["lq"])
        r["js_e"] = js(nat["le"], b["le"])
    if b.get("att") is not None:
        r["att"] = b["att"]
    if b.get("pe_ok") is not None:
        r["pe_ok"] = b["pe_ok"]
    return r


def att_compact(att, core, D, sites):
    """{(layer, pass): {row: {span: mass, onorm}}} -> per pass mean over core layers + the frozen site layers."""
    if not att:
        return None
    out = {}
    s, e = core
    for p in range(1, D + 1):
        rows = {}
        for row in ("q", "e"):
            vals = [att[(l, p)][row] for l in range(s, e) if (l, p) in att and row in att[(l, p)]]
            if not vals:
                continue
            keys = vals[0].keys()
            rows[row] = {k: float(sum(v[k] for v in vals) / len(vals)) for k in keys}
            for nm, l in sites.items():
                if (l, p) in att and row in att[(l, p)]:
                    rows[row + "_" + nm] = att[(l, p)][row]
        out[str(p)] = rows
    return out


def is_finite(x):
    return x is not None and not (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))
