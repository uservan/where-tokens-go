"""Phase R lane RB, R5 GPU runner: relevant vs matched-irrelevant history dependence at EARLIER validated intervals.

Plan R5: "If P3 spans exist only at the final interval, extend to earlier validated intervals using the identical spans
and controls." Lane PC's P3 rolls parents / matched controls back to pass 1 at native D only; lane QB's Q3 `spans`
task caps them at (b, a) on the final interval only. This runner applies exactly the same operation (Q3's code path,
reused read-only: q3_run.Q3 / p3_records / units, p0_backend.rollback_ops, immutable donor, independent cache copies)
at every other native reader depth r whose P0 intervention gate passed (p0_backend.intervention_ok(m, r)):
  cap (r, prev(r))   parents K+V, K-only, V-only; each matched control set K+V     (interval prev(r) -> r)
  cap (r, 1)         parents K+V; each matched control set K+V                     (P3-style rollback at depth r)
Cells already produced elsewhere are never recomputed (dry-run anti-join): (D, prev(D)) = Q3 spans, (D, 1) = P3 arms.
With the current P0 depth grid (Dory 1/4, Ouro 1/3/4) the only reachable new reader depth is Ouro r = 3; Dory 2 and
Ouro 2 have no P0 intervention verdict (never invented), TML has no validated intervention path.
Same layers (all core layers), same positions (P3 token spans incl. subwords), same head groups / RoPE (stored
post-RoPE K as cached by the backend; the query is recomputed natively at r), same query / candidates as P3 / Q3.
Tasks
  dryrun  print the anti-join (cells wanted / already covered by Q3 spans or P3 / already done here / missing)
  pilot   8 units (dev, in Q3 hash order; the pilot split has no P3 spans): identity cap (r, r) at parents == native
          exactly, repeat exact, donor fingerprint unchanged, and (if Q3 spans rows exist) reproduction of Q3's
          final-interval dep_kv cap by this code path -> outputs/phase_r/rb/r5_gate_{m}.json
  run     --set dev|blind (refuses unless the pilot gate passed) -> outputs/phase_r/rb/r5_spans_{m}_{set}.jsonl
  bash script/run_hf_ouro.sh {gpu} phaser_b_r5_ouro 'r5_run.py --model ouro --task pilot' 'r5_run.py --model ouro --task run --set dev'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb_common as RB  # noqa: E402

CFG = "phase-r-rb-r5-v1"
OUT = RB.OUT
NATIVE = RB.NATIVE


def key(m, qid, world, r, p3key):
    import q3_core as C
    return C.sha([CFG, m, qid, world, r, p3key])


def prev_depth(m, r):
    ds = NATIVE[m]
    i = ds.index(r)
    return ds[i - 1] if i > 0 else None


def wanted_depths(m, gate=None):
    """reader depths r (>= 2, native) to extend to: not the final depth D (Q3 spans + P3 cover it), P0 intervention
    gate passed. gate: callable (m, r) -> bool (default p0_backend.intervention_ok)."""
    if m == "tml":
        return []
    if gate is None:
        import p0_backend as B
        gate = B.intervention_ok
    D = NATIVE[m][-1]
    return [r for r in NATIVE[m] if 2 <= r < D and gate(m, r)]


def blocked_depths(m, gate=None):
    if m == "tml":
        return {r: "no validated TML intervention path" for r in NATIVE[m] if r >= 2}
    if gate is None:
        import p0_backend as B
        gate = B.intervention_ok
    D = NATIVE[m][-1]
    return {r: "P0 intervention gate not passed / no P0 verdict at this depth" for r in NATIVE[m] if 2 <= r < D and not gate(m, r)}


def out_path(m, which):
    return f"{OUT}/r5_spans_{m}_{which}.jsonl"


def antijoin(m, which, items, p3recs, rs):
    """-> (todo list of (it, r), counts). Covered elsewhere: nothing at r < D is produced by P3 / Q3 (checked: Q3
    spans rows carry b == D only; P3 rows are native D only); done here: keys already in our output."""
    import q3_core as C
    done = C.done_keys(out_path(m, which))
    q3 = C.load_jsonl(f"{C.OUT}/spans_{m}_{which}.jsonl")
    q3_cover = {(r["qid"], r["world"], r.get("b"), r.get("a")) for r in q3 if r.get("ok")}
    todo, cnt = [], dict(wanted=0, covered_q3=0, done_here=0, missing=0)
    for it in items:
        r3 = p3recs[(it["qid"], it["world"])]
        for r in rs:
            cnt["wanted"] += 1
            if (it["qid"], it["world"], r, prev_depth(m, r)) in q3_cover:
                cnt["covered_q3"] += 1
                continue
            if key(m, it["qid"], it["world"], r, r3.get("key")) in done:
                cnt["done_here"] += 1
                continue
            cnt["missing"] += 1
            todo.append((it, r))
    return todo, cnt


def unit_cells(Q, it, r3, r, pre=None):
    """one unit at reader depth r: native, parents capped at (r, prev) K+V/K/V and (r, 1) K+V, each control set
    capped at (r, prev) and (r, 1) K+V. Independent copies; donor = native depth-r prefix cache (immutable)."""
    m, B = Q.m, Q.B
    pre, cv, cf, rec = pre or Q.unit_seqs(it)
    P = Q.hist(pre, r)
    fp0 = B.storage_fingerprint(P.cache, m, r)
    a = prev_depth(m, r)
    par = sorted({t for x in r3["parents"] for t in x["tok"]})
    o = dict(native=Q.margin(P, None, cv, cf)["m"])
    for kv in ("kv", "k", "v"):
        c = Q.be.rolled(P, B.rollback_ops(m, r, a, par, kv=kv))
        o[f"dep_{kv}"] = Q.margin(P, c, cv, cf)["m"]
        del c
    if a != 1:
        c = Q.be.rolled(P, B.rollback_ops(m, r, 1, par))
        o["dep1_kv"] = Q.margin(P, c, cv, cf)["m"]
        del c
    ctl = []
    for cs in r3.get("controls") or []:
        T = sorted({t for x in cs for t in x["tok"]})
        d = dict(ntok=len(T))
        c = Q.be.rolled(P, B.rollback_ops(m, r, a, T))
        d["m"] = Q.margin(P, c, cv, cf)["m"]
        del c
        if a != 1:
            c = Q.be.rolled(P, B.rollback_ops(m, r, 1, T))
            d["m1"] = Q.margin(P, c, cv, cf)["m"]
            del c
        ctl.append(d)
    o["ctl_kv"] = ctl
    o["donor_immutable"] = B.storage_fingerprint(P.cache, m, r) == fp0
    o["n_par_tok"] = len(par)
    del P
    if Q.torch.cuda.is_available():
        Q.torch.cuda.empty_cache()
    return o


def items_for(which, m, limit=0, shard=None):
    import q3_core as C
    from q3_run import p3_records, units
    P3 = p3_records(m, which)
    its = [it for it in units(which, 0, shard) if (it["qid"], it["world"]) in P3 and C.sub25(it)]
    return (its[:limit] if limit else its), P3


def run_pilot(Q, a):
    import numpy as np
    import q3_core as C
    m, B = Q.m, Q.B
    rs = wanted_depths(m)
    its, P3 = items_for("dev", m, limit=8)
    D = NATIVE[m][-1]
    q3 = {(r["qid"], r["world"]): r for r in C.load_jsonl(f"{C.OUT}/spans_{m}_dev.jsonl") if r.get("ok")}
    o = dict(identity_err=[], repeat_err=[], immutable=[], q3_repro_err=[], len_mismatch=0)
    t0 = time.time()
    for it in its:
        r3 = P3[(it["qid"], it["world"])]
        pre, cv, cf, rec = Q.unit_seqs(it)
        if r3.get("n_ids") != len(pre):
            o["len_mismatch"] += 1
            continue
        par = sorted({t for x in r3["parents"] for t in x["tok"]})
        for r in rs + [D]:
            P = Q.hist(pre, r)
            fp0 = B.storage_fingerprint(P.cache, m, r)
            nat = Q.margin(P, None, cv, cf)["m"]
            o["repeat_err"].append(abs(nat - Q.margin(P, None, cv, cf)["m"]))
            c = Q.be.rolled(P, B.rollback_ops(m, r, r, par))
            o["identity_err"].append(abs(Q.margin(P, c, cv, cf)["m"] - nat))
            del c
            if r == D and (it["qid"], it["world"]) in q3:
                c = Q.be.rolled(P, B.rollback_ops(m, D, prev_depth(m, D), par))
                o["q3_repro_err"].append(abs(Q.margin(P, c, cv, cf)["m"] - q3[(it["qid"], it["world"])]["dep_kv"]))
                del c
            o["immutable"].append(B.storage_fingerprint(P.cache, m, r) == fp0)
            del P
        if rs:
            unit_cells(Q, it, r3, rs[0], pre=(pre, cv, cf, rec))   # exercise the full arm path once per unit
    mx = lambda v: float(np.max(v)) if v else None  # noqa: E731
    s = dict(model=m, depths=rs, n_units=len(its), minutes=round((time.time() - t0) / 60, 2),
             identity_err_max=mx(o["identity_err"]), repeat_err_max=mx(o["repeat_err"]),
             donor_immutable=all(o["immutable"]) if o["immutable"] else None, q3_repro_err_max=mx(o["q3_repro_err"]),
             q3_repro_n=len(o["q3_repro_err"]), p3_len_mismatch=o["len_mismatch"],
             blocked=blocked_depths(m))
    s["gate_pass"] = bool(len(its) >= 1 and rs and s["identity_err_max"] == 0 and s["repeat_err_max"] == 0
                          and s["donor_immutable"] and (s["q3_repro_err_max"] is None or s["q3_repro_err_max"] <= 1e-4))
    os.makedirs(OUT, exist_ok=True)
    json.dump(s, open(f"{OUT}/r5_gate_{m}.json", "w"), indent=1)
    print(json.dumps(s, indent=1), flush=True)
    return 0 if s["gate_pass"] else 3


def run(Q, a):
    import q3_core as C
    m = Q.m
    g = json.load(open(f"{OUT}/r5_gate_{m}.json")) if os.path.exists(f"{OUT}/r5_gate_{m}.json") else {}
    if not g.get("gate_pass"):
        print(f"[r5 {m}] refused: pilot gate not passed ({OUT}/r5_gate_{m}.json)", flush=True)
        return 4
    rs = wanted_depths(m)
    its, P3 = items_for(a.set, m, a.limit, a.shard)
    todo, cnt = antijoin(m, a.set, its, P3, rs)
    print(f"[r5 {m} {a.set}] depths {rs} anti-join {cnt}", flush=True)
    path = out_path(m, a.set)
    t0, n = time.time(), 0
    for it, r in todo:
        r3 = P3[(it["qid"], it["world"])]
        k = key(m, it["qid"], it["world"], r, r3.get("key"))
        pre = Q.unit_seqs(it)
        base = dict(key=k, cfg=CFG, model=m, qid=it["qid"], world=it["world"], base=it["base"], stratum=it["stratum"],
                    family=it["family"], length=it["length"], split=it["split"], r=r, a=prev_depth(m, r),
                    p3_key=r3.get("key"), valid=bool(Q.B.intervention_ok(m, r)))
        if r3.get("n_ids") != len(pre[0]):
            C.append(path, dict(base, ok=False, reason="p3_ids_length_mismatch"))
            continue
        t1 = time.time()
        o = unit_cells(Q, it, r3, r, pre=pre)
        C.append(path, dict(base, ok=True, sec=round(time.time() - t1, 2), **o))
        n += 1
        if n % 25 == 0:
            print(f"[r5 {m}] {n}/{len(todo)} {(time.time() - t0) / 60:.1f} min", flush=True)
    print(f"[r5 {m} {a.set}] done {n} new cells in {(time.time() - t0) / 60:.1f} min", flush=True)
    return 0


def dryrun(a):
    out = {}
    for m in ("dory", "ouro"):
        try:
            rs = wanted_depths(m)
            bl = blocked_depths(m)
        except Exception as e:  # noqa: BLE001
            out[m] = dict(error=repr(e))
            continue
        cand = wanted_depths(m, gate=lambda m_, r_: True)   # prospective (ungated) reader depths, for sizing only
        d = dict(depths_gated=rs, depths_prospective=cand, blocked=bl)
        for which in ("dev", "blind"):
            try:
                its, P3 = items_for(which, m)
                _, cnt = antijoin(m, which, its, P3, cand)
                d[which] = dict(p3_units=len(its), **cnt)
            except Exception as e:  # noqa: BLE001
                d[which] = dict(error=repr(e))
        out[m] = d
    out["tml"] = dict(depths=[], blocked=blocked_depths("tml"))
    print(json.dumps(out, indent=1, default=str), flush=True)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(f"{OUT}/r5_dryrun.json", "w"), indent=1, default=str)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="ouro", choices=("tml", "dory", "ouro"))
    ap.add_argument("--task", default="dryrun", choices=("dryrun", "pilot", "run"))
    ap.add_argument("--set", default="dev", choices=("dev", "blind"))
    ap.add_argument("--depth", type=int, default=0)   # runner compatibility only
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None)
    a, _ = ap.parse_known_args()
    if a.task == "dryrun":
        return dryrun(a)
    if a.model == "tml":
        print("[r5 tml] no validated TML intervention path: R5 extension unavailable for TML", flush=True)
        return 0
    if not wanted_depths(a.model):
        print(f"[r5 {a.model}] VALIDATION-BLOCKED: no earlier reader depth with a passed P0 intervention gate "
              f"({blocked_depths(a.model)})", flush=True)
        return 0 if a.model == "dory" else 4
    from q3_run import Q3
    Q = Q3(a.model)
    return {"pilot": run_pilot, "run": run}[a.task](Q, a)


if __name__ == "__main__":
    raise SystemExit(main())
