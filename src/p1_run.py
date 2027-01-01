"""Phase P lane PB GPU runner: P1 (current computation vs historical KV) and the shared unit loop used by p2_run.

Every outcome runs on lane PA's validated path (src/p0_backend.py: Backend.prefill / rolled / branch / next_dist,
rollback_ops / prev_pass_ops / single_pass_ops / edit_kv, QSwap) at B = 1, with the contract conventions
(results/phase_p/primary_parts/CONTRACT.md): prefix ids = ctx + probe/cue, history ids[:-1], query = the last cue
token, candidates " " + value + delimiter on independent copies. Lane PB's own engine (src/p1_engine.py) is used
(a) as an independent second implementation in the gate and (b) as a pass-through attention recorder for P2.

P1 arms at depth D (p1_common.p1_arms): native D; k = 1..D (pass p reads immutable native pass min(p, k) history at
the same core layer and position; k = D identity through the same path); prev (p <- p-1); q_only / r_only (k = 1 on
the question / prior-reasoning slots). Plus native S on the same ids. Both worlds of every synthetic base.

Tasks
  gate   excluded items only (O1 pilot rows + first N3 dev bases; never blind): PA path vs lane PB engine vs the
         in-forward reference (all P1 arms + P2 reference arms); identity exact; repeat exact; no aliasing; recorder
         pass-through bitwise; Q-swap position embeddings equal; timing.      -> outputs/phase_p/pb/gate/{m}_d{D}.json
  run    --set n3|o1 [--split pilot|dev|blind] [--kind natural|synthetic] [--shard i/n] [--limit N]
         -> outputs/phase_p/pb/{p1|p2}/{m}_d{D}_{set}[_split][_s..].jsonl (resume by key; atomic appends)
  bash script/run_hf.sh GPU phasep_p1_gate_dory 'p1_run.py --model dory --task gate'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p1_common import (OUT, SD, Builder, append, done_keys, frozen_layers, in_shard, key, n3_items,  # noqa: E402
                       o1_items, p1_arms, p2_arms)

BLOCKS = {"b10": (0, 10), "b25": (10, 35), "b50": (35, 85), "rest": (85, 10 ** 9)}
TH = dict(cross_median=1e-4, cross_max=2e-3, ref_median=0.002, ref_p99=0.02)


def visible_in(v, text):
    from o3_common import visible
    return bool(visible(str(v).strip(), text))


def unit_cuts(B, set_, r, task):
    """-> list of (world, cut_name, spec) for one unit (N3 base or O1 item)."""
    out = []
    if set_ == "n3":
        for w in ("A", "B"):
            T = B.n3_text(r, w)
            steps = range(1, r["length"] + 1) if task == "p1" else [r["counterfactual"]["mid_step"]]
            for i in steps:
                c = B.n3_cut(r, w, i, T)
                shown = "".join(T["mp_text"][t] + " " + T["states"][t + 1] + ".\n" for t in range(i - 1))
                c["visible"] = visible_in(T["states"][i], shown)
                out.append((w, i, c))
    else:
        c = B.o1_cut(r)
        c["visible"] = visible_in(r["value"], r["prefix"] or "")
        out.append((r["world"] or "A", "pre", c))
    return out


def meta(set_, r):
    if set_ == "n3":
        return dict(qid=r["qid"], base=r["base"], family=r["family"], length=r["length"], cell=f"{r['family']}_{r['length']}",
                    dataset=r["dataset"], domain="synthetic", split=r["split"], mid_step=r["counterfactual"]["mid_step"],
                    kind="synthetic")
    return dict(qid=r["qid"], base=r["base"], family=r.get("family"), length=r.get("length"), cell=r["stratum"],
                dataset=r["dataset"], domain=r["domain"], split=r["split"], kind="synthetic" if r["synthetic"] else "natural",
                audit=(r["_row"].get("audit") or {}).get("label"), rank=r.get("rank"))


def select(a):
    if a.set == "n3":
        U = n3_items()
        if a.split:
            U = [r for r in U if r["split"] == a.split]
        uid = lambda r: r["qid"]  # noqa: E731
    else:
        by = {}
        for it in o1_items(split=a.split, kind=a.kind):  # unit = ledger row (both worlds together)
            by.setdefault(it["qid"], []).append(it)
        # balanced: rank-major across strata (blocks of 10/25/50 per stratum fill evenly if a lane is interrupted)
        U = sorted(by.values(), key=lambda u: (u[0]["split"], u[0]["rank"] or 0, u[0]["stratum"], u[0]["qid"]))
        uid = lambda u: u[0]["qid"]  # noqa: E731
        if getattr(a, "blocks", None):  # frozen ledger rank blocks per stratum (CONTRACT / lanes_op.json pairing)
            lo, hi = BLOCKS[a.blocks]
            U = [u for u in U if lo <= (u[0]["rank"] or 0) < hi]
    U = [u for u in U if in_shard(uid(u), a.shard)]
    return (U[:a.limit] if a.limit else U), uid


# ------------------------------------------------------------------ arm -> PA ops
def spans_of(pos, n, n_prompt):
    q = min(n_prompt, n)  # the actual-next-token prefix of an item with an empty derivation ends inside the prompt
    return {"all": range(0, n), "question": range(0, q), "reasoning": range(q, n)}[pos]


def ops_for(m, D, spec, n, n_prompt):
    """arm spec -> (ops, donor) on p0_backend. donor 'alt' = the matched other world's native prefix cache."""
    import p0_backend as PB
    if spec is None or spec["kind"] == "q":
        return None, None
    if spec["kind"] == "qk":
        return PB.single_pass_ops(m, D, spec["dst"], spec["src"], range(n), layers=[spec["layer"]], kv="k"), None
    pos = tuple(spans_of(spec.get("pos", "all"), n, n_prompt))
    kv = "kv" if (spec["k"] and spec["v"]) else ("k" if spec["k"] else "v")
    layers = spec.get("layers")
    ops, alt = [], False
    core = PB.core_layers(m, layers)
    for p, src in sorted(spec["src"].items()):
        if isinstance(src, (tuple, list)):
            alt, sp = True, src[1]
        else:
            sp = src
        for l_ in core:
            ops.append(PB.EditOp(l_, p, sp, pos, "k" in kv, "v" in kv))
    return ops, ("alt" if alt else None)


class Runner:
    """one (model, D) on lane PA's Backend + lane PB's recorder / second implementation on the same weights."""

    def __init__(self, m, D, be=None):
        import p0_backend as PB
        from p1_engine import Engine
        self.m, self.D, self.S = m, D, SD[m][0]
        self.PB = PB
        self.be = be or PB.Backend(m)
        self.E = Engine(m, runner=self.be.R)
        self.qs = {}

    def qswap(self, layer):
        if layer not in self.qs:
            self.qs[layer] = self.PB.QSwap(self.be, layer)
        return self.qs[layer]

    def arm_branches(self, pre, c, cands, spec, donor_alt=None, rec=None, pre0=None, n0_prompt=None):
        """score every candidate under one arm. -> dict(lp, dist (query row), d0 (actual next-token dist), att, pe_ok)."""
        import torch
        be, m, D = self.be, self.m, self.D
        ops, dn = ops_for(m, D, spec, pre.n, c["n_prompt"])
        cache = None
        if ops is not None:
            donor = donor_alt if dn == "alt" else None
            cache = be.rolled(pre, ops, donor=donor)
        q = None
        if spec is not None and spec["kind"] in ("q", "qk"):
            q = self.qswap(spec["layer"])
        T = self.E.tap
        lp, dist, att, pe_ok = {}, None, None, None
        for j, (nm, ids) in enumerate(cands.items()):
            if q is not None:
                q.arm(replace={spec["dst"]: spec["src"]})
            T.reset_modes()
            if j == 0:
                T.begin_forward()
                if rec is not None:
                    T.rec = dict(rows={"q": 0}, spans=rec, n_before=pre.n)
                T._pe_on = q is not None
            try:
                b = be.branch(pre, ids, cache=cache, want_dist=(j == 0))
            finally:
                if q is not None:
                    q.disarm()
            if j == 0:
                dist = b["dist"]
                att = dict(T.out) if rec is not None else None
                if q is not None:
                    a_, b_ = T.pe.get((spec["layer"], spec["src"])), T.pe.get((spec["layer"], spec["dst"]))
                    pe_ok = bool(a_ is not None and b_ is not None and all(torch.equal(x, y) for x, y in zip(a_, b_)))
                T.rec, T._pe_on = None, False
            lp[nm] = b["lp"]
        d0 = None
        if pre0 is not None:
            ops0, dn0 = ops_for(m, D, spec, pre0.n, n0_prompt)
            c0 = None
            if ops0 is not None and dn0 != "alt":
                c0 = be.rolled(pre0, ops0)
            if dn0 != "alt":
                if q is not None:
                    q.arm(replace={spec["dst"]: spec["src"]})
                try:
                    d0 = be.next_dist(pre0, cache=c0)
                finally:
                    if q is not None:
                        q.disarm()
        del cache
        return dict(lp=lp, dist=dist, d0=d0, att=att, pe_ok=pe_ok)


def summarize(b, nat, c):
    from p1_engine import js
    lp = b["lp"]
    cr, fo = c["correct"], c["foil"]
    r = dict(lp=lp)
    if not c["tie"].get(fo, False):
        from p1_common import first_div
        r["margin"] = sum(lp[cr]) - sum(lp[fo])
        nc, nf = c["core_len"][cr], c["core_len"][fo]
        r["margin_nodelim"] = sum(lp[cr][:nc]) - sum(lp[fo][:nf])
        t = first_div(c["cands"][cr], c["cands"][fo])
        r["margin_firstdiv"] = (lp[cr][t] - lp[fo][t]) if t < min(len(lp[cr]), len(lp[fo])) else None
        r["margin_pertok"] = sum(lp[cr]) / len(lp[cr]) - sum(lp[fo]) / len(lp[fo])
    r["top1_q"] = int(b["dist"].argmax())
    if b["d0"] is not None:
        r["lp_next_actual"] = float(b["d0"][c["next_actual"]])
        r["top1_next"] = int(b["d0"].argmax())
    if nat is not None:
        r["js_q"] = js(nat["dist"], b["dist"])
        if b["d0"] is not None and nat["d0"] is not None:
            r["js_next"] = js(nat["d0"], b["d0"])
    if b.get("pe_ok") is not None:
        r["pe_ok"] = b["pe_ok"]
    return r


def run_units(R, a, task, arms_fn, rec_spans=False, with_S=True):
    """shared loop. arms_fn(D, core, alt_ok) -> ordered arm dict."""
    from p1_engine import att_compact
    m, D, S = R.m, R.D, R.S
    be = R.be
    B = Builder(m, be.tok)
    U, uid = select(a)
    path = out_path_(task, m, D, a)
    done = done_keys(path)
    core = R.E.g.core
    sites = frozen_layers(core)
    t0, nd = time.time(), 0
    for u in U:
        items = [u] if a.set == "n3" else u
        cuts = [(r, w, cut, c) for r in items for w, cut, c in unit_cuts(B, a.set, r, task)]
        if all(key(task, m, D, a.set, r["qid"], w, cut) in done for r, w, cut, c in cuts):
            continue
        bycut = {}
        for r, w, cut, c in cuts:
            bycut.setdefault(cut, {})[w] = (r, c)
        for cut, W in bycut.items():
            if all(key(task, m, D, a.set, r["qid"], w, cut) in done for w, (r, c) in W.items()):
                continue
            pres = {w: be.prefill(c["ids"], D) for w, (r, c) in W.items()}
            for w, (r, c) in W.items():
                k_ = key(task, m, D, a.set, r["qid"], w, cut)
                if k_ in done:
                    continue
                t1 = time.time()
                pre = pres[w]
                n, n_prompt = pre.n, c["n_prompt"]
                o = "B" if w == "A" else "A"
                alt_ok = o in W and pres[o].n == n and W[o][1]["n_prompt"] == n_prompt
                arms = arms_fn(D, core, alt_ok)
                pre0 = be.prefill(c["ctx"], D)
                spans = None
                if rec_spans:
                    spans = {"hist": list(range(n)), "question": list(range(n_prompt)),
                             "reasoning": list(range(n_prompt, n))}
                    if c.get("dep"):
                        spans.update(dep=c["dep"], dep_rule=c["dep_rule"] or [], dep_prev=c["dep_prev"] or [])
                res, nat = {}, None
                for nm, spec in arms.items():
                    b = R.arm_branches(pre, c, c["cands"], spec, donor_alt=pres[o].cache if alt_ok else None,
                                       rec=spans, pre0=pre0, n0_prompt=n_prompt)
                    if nm == "native":
                        nat = b
                    sm = summarize(b, None if nm == "native" else nat, c)
                    if spans is not None:
                        sm["att"] = att_compact(b["att"], core, D, sites)
                    res[nm] = sm
                rowS = None
                if with_S:
                    preS, pre0S = be.prefill(c["ids"], S), be.prefill(c["ctx"], S)
                    lpS, distS = {}, None
                    for j, (nm_, ids) in enumerate(c["cands"].items()):
                        bS = be.branch(preS, ids, want_dist=(j == 0))
                        lpS[nm_] = bS["lp"]
                        distS = bS["dist"] if j == 0 else distS
                    rowS = summarize(dict(lp=lpS, dist=distS, d0=be.next_dist(pre0S)), nat, c)
                    del preS, pre0S
                row = dict(key=k_, model=m, depth=D, S=S, set=a.set, world=w, cut=cut, **meta(a.set, r),
                           n_hist=n, n_prompt=n_prompt, n_probe=len(c["probe"]), visible=c["visible"], tie=c["tie"],
                           alt_ok=alt_ok, boundary_ok=c["boundary_ok"], cand_ntok={kk: len(v) for kk, v in c["cands"].items()},
                           core_len=c["core_len"], dep_ok=bool(c.get("dep")), arms=res, native_S=rowS,
                           runtime=f"{m}_hf_fp32_B1_p0backend", sec=round(time.time() - t1, 2))
                append(path, row)
                done.add(k_)
                nd += 1
                if nd % 25 == 0:
                    print(f"[{task} {m}{D} {a.set}] {nd} rows {(time.time() - t0) / 60:.1f} min", flush=True)
            del pres
    print(f"[{task} {m}{D} {a.set}] done {nd} new rows in {(time.time() - t0) / 60:.1f} min", flush=True)
    return 0


def out_path_(task, m, D, a):
    sp = f"_{a.split}" if getattr(a, "split", None) else ""
    kd = f"_{a.kind}" if getattr(a, "kind", None) else ""
    sh = "" if not getattr(a, "shard", None) else "_s" + a.shard.replace("/", "of")
    bl = f"_{a.blocks}" if getattr(a, "blocks", None) else ""
    return f"{OUT}/{task}/{m}_d{D}_{a.set}{sp}{kd}{bl}{sh}.jsonl"


# ---------------------------------------------------------------------------------------------------- gate
def gate(R, a):
    import numpy as np
    import torch
    m, D = R.m, R.D
    be, E = R.be, R.E
    B = Builder(m, be.tok)
    seen, pick = set(), []
    for it in sorted(o1_items(split="pilot"), key=lambda x: (x["stratum"], x["qid"], x["world"] or "")):
        if (it["stratum"], it["world"]) not in seen:
            seen.add((it["stratum"], it["world"]))
            pick.append(("o1", it))
    pick += [("n3", r) for r in [r for r in n3_items() if r["split"] == "dev"][:a.n_n3]]
    if a.limit:
        pick = pick[:a.limit]
    A1 = p1_arms(D)
    A2 = {k: v for k, v in p2_arms(D, E.g.core, alt=False).items() if k != "native"}
    REF = ("native", "k1", "k2", "prev", "q_only", "r_only", "g_K1", "g_V1", "lfirst_Q1", "lmid_Q1", "llast_Q1",
           "llast_KV1", "lmid_QK1", "lfirst_Qadj")
    cross, ref_err, ident, rep, alias, pe, t_arm, nh, passthru, bnd = [], [], [], [], [], [], [], [], [], []
    per_arm = {}
    t0 = time.time()
    for st, r in pick:
        w, cut, c = unit_cuts(B, st, r, "p2")[0]
        pre = be.prefill(c["ids"], D)
        n, n_prompt = pre.n, c["n_prompt"]
        nh.append(n)
        bnd.append(all(c["boundary_ok"].values()))
        fp = R.PB.storage_fingerprint(pre.cache, m, D)
        cn = c["correct"]
        out = {}
        for nm, spec in {**A1, **A2}.items():
            t1 = time.time()
            b = R.arm_branches(pre, c, c["cands"], spec)
            t_arm.append(time.time() - t1)
            out[nm] = b["lp"]
            if b["pe_ok"] is not None:
                pe.append(b["pe_ok"])
            # lane PB engine (independent implementation: own cache edit + own Q swap in the attention wrapper)
            qs = spec if spec is not None and spec["kind"] in ("q", "qk") else None
            mine = E.branch(E.edit_copy(pre.cache, spec, n, n_prompt), n, [pre.last], {cn: c["cands"][cn]}, D, qspec=qs)
            e = [abs(x - y) for x, y in zip(b["lp"][cn], mine["lp"][cn])]
            cross.extend(e)
            per_arm.setdefault(nm, {}).setdefault("cross", []).extend(e)
            if nm in REF:
                ref = E.reference(c["ids"], [], c["cands"][cn], D, spec, n_prompt)
                e2 = [abs(x - y) for x, y in zip(b["lp"][cn], ref)]
                ref_err.extend(e2)
                per_arm[nm].setdefault("ref", []).extend(e2)
            if nm in ("k1", "lmid_Q1", "g_V1"):
                b2 = R.arm_branches(pre, c, c["cands"], spec)
                rep.append(max(abs(x - y) for kk in b["lp"] for x, y in zip(b["lp"][kk], b2["lp"][kk])))
        for nm in [f"k{D}", "lfirst_KVid", "lmid_KVid", "llast_KVid", "lfirst_Qid", "lmid_Qid", "llast_Qid"]:
            ident.append(max(abs(x - y) for kk in out[nm] for x, y in zip(out[nm][kk], out["native"][kk])))
        alias.append(0.0 if R.PB.storage_fingerprint(pre.cache, m, D) == fp else 1.0)
        # recorder pass-through: native scores with the wrapper removed are bitwise identical
        from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS as AF
        AF["sdpa"] = E.tap.orig
        try:
            raw = be.branch(pre, c["cands"][cn])["lp"]
        finally:
            AF["sdpa"] = E.tap
        passthru.append(max(abs(x - y) for x, y in zip(raw, out["native"][cn])))
        del pre
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    q = lambda x, p: float(np.percentile(x, p)) if x else None  # noqa: E731
    o = dict(model=m, depth=D, n_cuts=len(nh), n_hist_max=max(nh) if nh else None, n_hist_median=q(nh, 50),
             minutes=(time.time() - t0) / 60, sec_per_arm=q(t_arm, 50), boundary_ok_frac=float(np.mean(bnd)) if bnd else None,
             cross_median=q(cross, 50), cross_p99=q(cross, 99), cross_max=max(cross) if cross else None,
             ref_err_median=q(ref_err, 50), ref_err_p99=q(ref_err, 99), ref_err_max=max(ref_err) if ref_err else None,
             by_arm={k: {kk: dict(median=q(vv, 50), max=max(vv)) for kk, vv in v.items()} for k, v in per_arm.items()},
             identity_max=max(ident) if ident else None, repeat_max=max(rep) if rep else None,
             alias_max=max(alias) if alias else None, passthrough_max=max(passthru) if passthru else None,
             pe_all_equal=all(pe) if pe else None, thresholds=TH,
             pa_intervention_ok=bool(R.PB.intervention_ok(m, D)))
    o["gate_pass"] = bool(o["n_cuts"] > 0 and o["identity_max"] == 0 and o["repeat_max"] == 0 and o["alias_max"] == 0
                          and o["passthrough_max"] == 0 and o["pe_all_equal"]
                          and o["cross_median"] <= TH["cross_median"] and o["cross_max"] <= TH["cross_max"]
                          and o["ref_err_median"] <= TH["ref_median"] and o["ref_err_p99"] <= TH["ref_p99"])
    os.makedirs(f"{OUT}/gate", exist_ok=True)
    json.dump(o, open(f"{OUT}/gate/{m}_d{D}.json", "w"), indent=1)
    print(json.dumps(o, indent=1), flush=True)
    return 0 if o["gate_pass"] else 3


def gate_ok(m, D):
    p = f"{OUT}/gate/{m}_d{D}.json"
    return os.path.exists(p) and json.load(open(p)).get("gate_pass") is True


def guard(a):
    """intervention outcomes only after this lane's gate AND lane PA's P0 intervention gate pass for (model, D)."""
    import p0_backend as PB
    if not gate_ok(a.model, a.depth):
        print(f"[pb] refusing: lane PB gate for {a.model} d{a.depth} has not passed", flush=True)
        return False
    if not PB.intervention_ok(a.model, a.depth) and not (a.no_pa_check and a.split == "pilot"):
        print(f"[pb] refusing: p0_backend.intervention_ok({a.model}, {a.depth}) is False", flush=True)
        return False
    return True


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=("dory", "ouro"))
    ap.add_argument("--depth", type=int, default=None)
    ap.add_argument("--task", default="run", choices=("gate", "run"))
    ap.add_argument("--set", default="n3", choices=("n3", "o1"))
    ap.add_argument("--split", default=None)
    ap.add_argument("--kind", default=None, choices=(None, "natural", "synthetic"))
    ap.add_argument("--shard", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n_n3", type=int, default=16)
    ap.add_argument("--blocks", default=None, choices=(None, "b10", "b25", "b50", "rest"))
    ap.add_argument("--no_pa_check", action="store_true", help="pilot split only (excluded items)")
    return ap


def main(task="p1"):
    a = parser().parse_args()
    a.depth = a.depth or SD[a.model][1]
    R = Runner(a.model, a.depth)
    if a.task == "gate":
        return gate(R, a)
    if not guard(a):
        return 4
    if task == "p1":
        return run_units(R, a, "p1", lambda D, core, alt_ok: p1_arms(D), rec_spans=False, with_S=True)
    return run_units(R, a, "p2", lambda D, core, alt_ok: p2_arms(D, core, alt=alt_ok), rec_spans=True, with_S=False)


if __name__ == "__main__":
    raise SystemExit(main("p1"))
