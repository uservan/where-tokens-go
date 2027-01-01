"""Phase P lane PC, P4: follow one state from encoding to use (docs/phase-p-kv-information-flow.md, P4).

Items: lane PA's frozen P4 subset (outputs/phase_p/manifest/p_ids.jsonl, `p4` = first 25 per stratum x split in hash
order), replication set, world A (natural: the item), same canonical prefix / query / candidates as P3.
Followed units (same prefix): the direct parents of the next update (state, operator / operands), their first matched
P3 control set (frozen calipers), and single positions chosen from the question + reasoning region by within-question
quartiles of last-pass motion (cosine distance of loop-end states, passes D-1 -> D) and S-vs-D next-token JS
(teacher forced, native S and native D): high-motion / low-JS and low-motion / high-JS (up to 2 each, hash order),
each with a matched middle-quartile control in the same native-D entropy tertile nearest in offset.
Per unit and pass p (core layers l):
  disp_loop[p]      normalized loop-end residual displacement |h_p - h_{p-1}| / |h_{p-1}| (p >= 2), mean over tokens
  disp[l][p]        the same at every core layer output (all-layer map)
  kd1/vd1[l][p]     stored K / V drift vs pass 1 |K_p - K_1| / |K_1|; kdp/vdp vs the previous pass
  attn[l][p]        attention mass from the query (last cue token) onto the unit's slots (eager attention on the same
                    cache; mean over query heads), native D
Query: qchange[l][p] = |q_p - q_{p-1}| / |q_{p-1}| of the query position's q_proj output (pre-norm, pre-RoPE).
Readout: margin (log p value - log p foil) of native depth-k readers, k in the validated depths.
Causal (native D reader, independent cache copies): roll_all (passes 2..D <- pass 1 at the unit's slots), swap_p
(pass p <- p-1 only), roll1_p (pass p <- 1 only, p >= 3): delta margin vs native and query next-token JS.
Scalars are streamed to outputs/phase_p/p4/run_<m>.jsonl (private; no vectors kept).
  PYTHONPATH=src .venv/bin/python src/p4_run.py --model dory [--set blind] [--limit N]
"""
import argparse
import contextlib
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p3_graph as G  # noqa: E402
import p3_run as R3  # noqa: E402

CFG = "phase-p4-v1"
OUT = "outputs/phase_p/p4"
PIDS = "outputs/phase_p/manifest/p_ids.jsonl"
N_QUAD = 2


def hsh(*x):
    return hashlib.sha256(json.dumps(x).encode()).hexdigest()


def p4_ids(split):
    rows = R3.load_jsonl(PIDS)
    return {(r["id"], r["world"]) for r in rows if r.get("p4") and r["set"] == "replication" and r["split"] == split
            and r["world"] in ("A", "nat")}


@contextlib.contextmanager
def eager(model):
    """temporarily switch every attention config to eager (weights returned), restoring afterwards."""
    cfgs, seen = [], set()
    for mod in model.modules():
        c = getattr(mod, "config", None)
        if c is not None and id(c) not in seen and hasattr(c, "_attn_implementation"):
            seen.add(id(c))
            cfgs.append((c, c._attn_implementation))
    try:
        for c, _ in cfgs:
            c._attn_implementation = "eager"
        yield
    finally:
        for c, v in cfgs:
            c._attn_implementation = v


class Taps:
    """forward hooks on every core layer: layer output (all positions, per call = pass), attention weights and the
    q_proj output at the last fed position. Armed only inside `with taps.on(kind)`."""

    def __init__(self, K):
        self.K, self.kind, self.h = K, None, []
        self.out, self.att, self.q = {}, {}, {}
        L = K.R.loc["layers"]
        for l in K.core:
            lay = L[l]
            att = getattr(lay, "self_attn", None)
            self.h.append(lay.register_forward_hook(self._mk_out(l)))
            if att is not None:
                self.h.append(att.register_forward_hook(self._mk_att(l)))
                if hasattr(att, "q_proj"):
                    self.h.append(att.q_proj.register_forward_hook(self._mk_q(l)))

    @contextlib.contextmanager
    def on(self, kind):
        self.kind = kind
        self.out, self.att, self.q = {}, {}, {}
        try:
            yield self
        finally:
            self.kind = None

    def _mk_out(self, l):
        def f(mod, inp, out):
            if self.kind == "layers":
                t = out[0] if isinstance(out, tuple) else out
                self.out.setdefault(l, []).append(t[0].detach().float().clone())
        return f

    def _mk_att(self, l):
        def f(mod, inp, out):
            if self.kind == "query" and isinstance(out, tuple) and len(out) > 1 and out[1] is not None:
                self.att.setdefault(l, []).append(out[1][0, :, -1].detach().float().clone())  # [H, kv_len]
        return f

    def _mk_q(self, l):
        def f(mod, inp, out):
            if self.kind == "query":
                self.q.setdefault(l, []).append(out[0, -1].detach().double().clone())
        return f

    def remove(self):
        for x in self.h:
            x.remove()


def rel(a, b):
    import torch
    return float((a - b).norm() / b.norm().clamp_min(1e-30)) if isinstance(a, torch.Tensor) else None


def quartile_units(motion, jsd, ent, lo, hi, uid):
    """single-position units by within-question quartiles over positions lo..hi-1."""
    import numpy as np
    pos = np.arange(lo, hi)
    mo, js_, en = motion[lo:hi], jsd[lo:hi], ent[lo:hi]
    q25m, q75m = np.quantile(mo, [.25, .75])
    q25j, q75j = np.quantile(js_, [.25, .75])
    t1, t2 = np.quantile(en, [1 / 3, 2 / 3])
    tert = lambda e: int(e > t1) + int(e > t2)  # noqa: E731
    mid = [i for i in range(len(pos)) if q25m < mo[i] < q75m and q25j < js_[i] < q75j]
    out, used = [], set()
    for name, sel in (("hm_lj", lambda i: mo[i] >= q75m and js_[i] <= q25j), ("lm_hj", lambda i: mo[i] <= q25m and js_[i] >= q75j)):
        cand = sorted([i for i in range(len(pos)) if sel(i)], key=lambda i: hsh("p4q", uid, name, int(pos[i])))[:N_QUAD]
        for k, i in enumerate(cand):
            used.add(i)
            out.append(dict(name=f"{name}{k}", kind=name, tok=[int(pos[i])]))
            ctl = [j for j in mid if j not in used and tert(en[j]) == tert(en[i])]
            if ctl:
                j = min(ctl, key=lambda j: (abs(int(pos[j]) - int(pos[i])), hsh("p4c", uid, int(pos[j]))))
                used.add(j)
                out.append(dict(name=f"{name}{k}_ctl", kind=f"{name}_ctl", tok=[int(pos[j])], ctl_of=f"{name}{k}"))
    return out, dict(q25m=float(q25m), q75m=float(q75m), q25j=float(q25j), q75j=float(q75j), n_pos=int(len(pos)))


def run_item(K, it, g, B, cal, taps, DEP):
    import numpy as np
    import torch
    import jkl_arch as A
    import p0_backend as PB
    from p3_kv import ops_rollback, ops_single
    m, D, ids, cands = K.m, K.D, B["ids"], B["cand"]
    n = len(ids) - 1
    # 1. teacher-forced full forwards: S (logits) and D (logits, loop-end states, all core layer outputs)
    R = K.R
    HS, _, _ = R.forward(ids[:-1], K.S)
    with taps.on("layers"):
        HD, _, loops = R.forward(ids[:-1], D, loop=True)
        layer_out = {l: v for l, v in taps.out.items()}
    jsd, ent = np.zeros(n), np.zeros(n)
    for s in range(0, n, 256):
        lpS, lpD = R.logp(HS[s:s + 256].float()), R.logp(HD[s:s + 256].float())
        mm = torch.logsumexp(torch.stack([lpS, lpD]), 0) - np.log(2)
        jsd[s:s + 256] = (0.5 * ((lpS.exp() * (lpS - mm)).sum(1) + (lpD.exp() * (lpD - mm)).sum(1))).clamp_min(0).cpu().numpy()
        ent[s:s + 256] = (-(lpD.exp() * lpD).nan_to_num().sum(1)).cpu().numpy()
        del lpS, lpD, mm
    a_, b_ = loops[-2].float(), loops[-1].float()
    motion = (1 - (a_ * b_).sum(1) / (a_.norm(dim=1) * b_.norm(dim=1)).clamp_min(1e-12)).cpu().numpy()
    del HS, HD
    # 2. units
    par = [x for x in g["spans"] if x["role"] == "parent"]
    sets, _ = G.match(g, cal, it["uid"])
    U = [dict(name=x["name"], kind="parent", tok=x["tok"], type=x["type"]) for x in par]
    if sets:
        U += [dict(name=f"ctl0:{c['name']}", kind="control", tok=c["tok"], type=c["type"], ctl_of=p["name"])
              for p, c in zip(par, sets[0])]
    qstart = min(min(x["tok"]) for x in g["spans"])
    qu, qinfo = quartile_units(motion, jsd, ent, qstart, n, it["uid"])
    U += qu
    # 3. per-unit encoding metrics
    pre = K.prefill(ids, D)
    for u in U:
        T = u["tok"]
        u["offset"] = int(min(T))
        u["rec"] = int(n - 1 - max(T))
        u["ntok"] = len(T)
        u["motion"] = float(np.mean(motion[T]))
        u["js_sd"] = float(np.mean(jsd[T]))
        u["entropy"] = float(np.mean(ent[T]))
        u["disp_loop"] = [None] + [float(np.mean([rel(loops[p][t].float(), loops[p - 1][t].float()) for t in T]))
                                   for p in range(1, D)]
        u["disp"] = {str(l): [None] + [float(np.mean([rel(layer_out[l][p][t], layer_out[l][p - 1][t]) for t in T]))
                                       for p in range(1, D)] for l in K.core if l in layer_out and len(layer_out[l]) == D}
        kd1, vd1, kdp, vdp = {}, {}, {}, {}
        for l in K.core:
            Ks = [PB.kv_at(pre.cache, m, A.cache_index(m, l, p)) for p in range(1, D + 1)]
            sl = PB.slots_of(Ks[0][0], n, T)
            if not sl:
                continue
            ix = torch.as_tensor(sl, device=Ks[0][0].device)
            f = lambda X: X[0][:, ix, :].double()  # noqa: E731
            kk = [f(k) for k, _ in Ks]
            vv = [f(v) for _, v in Ks]
            kd1[str(l)] = [None] + [rel(kk[p], kk[0]) for p in range(1, D)]
            vd1[str(l)] = [None] + [rel(vv[p], vv[0]) for p in range(1, D)]
            kdp[str(l)] = [None] + [rel(kk[p], kk[p - 1]) for p in range(1, D)]
            vdp[str(l)] = [None] + [rel(vv[p], vv[p - 1]) for p in range(1, D)]
        u.update(kd1=kd1, vd1=vd1, kdp=kdp, vdp=vdp)
    del layer_out, loops
    # 4. query forward with eager attention (weights) and q_proj taps on a copy of the native cache
    c = PB.clone(pre.cache)
    with eager(R.model), taps.on("query"):
        H, _ = K.be.forward_feed(pre, [pre.last], c)
        att = {l: v for l, v in taps.att.items()}
        qv = {l: v for l, v in taps.q.items()}
    lq_eager = R.logp(H[-1:].float())[0]
    del c
    q_sdpa = K.be.next_dist(pre)
    eager_js = R3.js(lq_eager, q_sdpa)
    qchange = {str(l): [None] + [rel(v[p], v[p - 1]) for p in range(1, len(v))] for l, v in qv.items() if len(v) == D}
    for u in U:
        am = {}
        for l, v in att.items():
            if len(v) != D:
                continue
            row = []
            for p in range(D):
                w = v[p]   # [H, kv_len] over slots of the cache incl. the query itself
                off = n + 1 - w.shape[-1]   # sliding layers: only the last slots are visible
                sl = [a - off for a in u["tok"] if 0 <= a - off < w.shape[-1]]
                row.append(float(w[:, sl].sum(-1).mean()) if sl else 0.0)
            am[str(l)] = row
        u["attn"] = am
        u["attn_mean"] = [float(np.mean([am[l][p] for l in am])) for p in range(D)] if am else None
    # 5. readout per depth and causal swaps
    a0, q0 = R3.run_arm(K, pre, cands)
    readout = {str(D): a0["margin"]}
    for k in DEP:
        if k == D:
            continue
        pk = K.prefill(ids, k)
        lp, _ = K.score(pk, pk.cache, cands)
        readout[str(k)] = round(R3.margin(lp), 6)
        del pk
    for u in U:
        ca = {}
        r, _ = R3.run_arm(K, pre, cands, ops_rollback(m, D, u["tok"]), q0=q0)
        ca["roll_all"] = dict(dm=round(r["margin"] - a0["margin"], 6), js=r["js"])
        for p in range(2, D + 1):
            r, _ = R3.run_arm(K, pre, cands, ops_single(m, D, p, p - 1, u["tok"]), q0=q0)
            ca[f"swap_{p}"] = dict(dm=round(r["margin"] - a0["margin"], 6), js=r["js"])
            if p >= 3:
                r, _ = R3.run_arm(K, pre, cands, ops_single(m, D, p, 1, u["tok"]), q0=q0)
                ca[f"roll1_{p}"] = dict(dm=round(r["margin"] - a0["margin"], 6), js=r["js"])
        u["causal"] = ca
    del pre
    return dict(units=U, qchange=qchange, readout=readout, native_margin=a0["margin"], quart=qinfo,
                eager_vs_sdpa_js=eager_js, n_ids=len(ids))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=["dory", "ouro", "tml"])
    ap.add_argument("--set", default="blind", choices=["dev", "blind", "pilot"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--no-pa-gate", action="store_true")
    a = ap.parse_args()
    if a.model == "tml":
        print("[p4] TML: no validated intervention / hook path; P4-tml not run")
        return 0
    import torch
    from p3_kv import KV, DEPTHS, gate
    K = KV(a.model)
    ok, why = gate(a.model, K.D)
    if not ok and not a.no_pa_gate and a.set != "pilot":
        print(f"[p4 {a.model}] refusing: {why}", flush=True)
        return 3
    cp = R3.calipers_path(a.model)
    if not os.path.exists(cp):
        print(f"[p4 {a.model}] calipers missing {cp}", flush=True)
        return 2
    cal = json.load(open(cp))["calipers"]
    path = f"{OUT}/run_{a.model}.jsonl"
    have = R3.done(path)
    want = p4_ids(a.set) if a.set != "pilot" else None
    taps = Taps(K)
    t0, nu = time.time(), 0
    for base, r, its in R3.units(R3.ledger_rows(a.set)):
        it = its[0]
        if want is not None and (it["qid"], "A" if it["synthetic"] else "nat") not in want:
            continue
        if a.set == "pilot" and nu >= (a.limit or 4):
            break
        k = R3.sha([CFG, a.model, K.D, it["uid"]])
        if k in have:
            continue
        gb, why2 = R3.prep(K, it)
        base_rec = dict(key=k, uid=it["uid"], qid=it["qid"], base=base, split=it["split"], stratum=it["stratum"],
                        kind="synthetic" if it["synthetic"] else "natural", model=a.model, D=K.D, runtime=K.runtime,
                        pa_gate=why, cfg=CFG)
        if gb is None:
            R3.append(path, dict(base_rec, eligible=False, reason=why2))
            continue
        with torch.no_grad():
            res = run_item(K, it, gb[0], gb[1], cal, taps, DEPTHS[a.model])
        R3.append(path, dict(base_rec, eligible=True, **res))
        nu += 1
        torch.cuda.empty_cache()
        print(f"[p4 {a.model}] {nu} items {(time.time() - t0) / nu:.1f}s/item", flush=True)
        if a.limit and nu >= a.limit:
            break
    print(f"[p4 {a.model} {a.set}] done {nu} items {(time.time() - t0) / 3600:.2f} h", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
