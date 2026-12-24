"""Exp 1 step 3 report: same questions across depths.

For each model x dataset x depth (vs 1 pass), pairing within (qid, seed):
  - all pairs, and split by transition: cc (correct->correct), wc, cw, ww; cc_eos = cc with both traces finished
  - mean reasoning-token saving (1 pass minus p passes) with a bootstrap CI clustered by question
Also: questions correct at every tested depth (per seed) with mean reasoning tokens at each depth.
Reads graded.jsonl files from analyze.py (first record per key kept).
"""
import argparse
import collections
import json
import random
import statistics as st

DEPTHS = {"tml": [1, 2, 3, 4, 5], "dory": [1, 2, 4], "sensenova": [1, 2]}


def cluster_ci(groups, iters=2000, seed=0):
    ks = list(groups)
    if len(ks) < 2:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    ms = []
    for _ in range(iters):
        s = [d for k in rng.choices(ks, k=len(ks)) for d in groups[k]]
        ms.append(st.mean(s))
    ms.sort()
    return ms[int(0.025 * iters)], ms[int(0.975 * iters) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graded", nargs="+", required=True)
    ap.add_argument("--seeds", default="", help="comma list to keep (default all)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    keep = {int(s) for s in a.seeds.split(",") if s}
    rows = {}
    for f in a.graded:
        for l in open(f):
            r = json.loads(l)
            if keep and r["seed"] not in keep:
                continue
            rows.setdefault((r["model"], r["dataset"], r["passes"], r["qid"], r["seed"]), r)
    combos = sorted({(k[0], k[1]) for k in rows})
    out = []
    print(f"{'model':10s}{'dataset':9s}{'p':>3s} {'subset':7s}{'n':>6s}{'q':>5s}{'tok@1':>8s}{'tok@p':>8s}{'saving':>8s}  95% CI")
    for m, ds in combos:
        for p in DEPTHS[m][1:]:
            subs = collections.defaultdict(lambda: collections.defaultdict(list))
            tok = collections.defaultdict(lambda: ([], []))
            for (mm, d, pp, q, s), r in rows.items():
                if mm != m or d != ds or pp != p:
                    continue
                b = rows.get((m, ds, 1, q, s))
                if b is None:
                    continue
                t = {(True, True): "cc", (False, True): "wc", (True, False): "cw", (False, False): "ww"}[(b["correct"], r["correct"])]
                names = ["all", t] + (["cc_eos"] if t == "cc" and b["stop"] == r["stop"] == "eos" else [])
                for nm in names:
                    subs[nm][q].append(b["n_reason"] - r["n_reason"])
                    tok[nm][0].append(b["n_reason"]), tok[nm][1].append(r["n_reason"])
            for nm in ["all", "cc", "cc_eos", "wc", "cw", "ww"]:
                g = subs.get(nm)
                if not g:
                    continue
                vals = [x for v in g.values() for x in v]
                lo, hi = cluster_ci(g)
                rec = {"model": m, "dataset": ds, "passes": p, "subset": nm, "n": len(vals), "n_q": len(g),
                       "tok_1": st.mean(tok[nm][0]), "tok_p": st.mean(tok[nm][1]), "saving": st.mean(vals),
                       "ci_lo": lo, "ci_hi": hi}
                out.append(rec)
                sig = "*" if lo > 0 or hi < 0 else " "
                print(f"{m:10s}{ds:9s}{p:>3d} {nm:7s}{rec['n']:>6d}{rec['n_q']:>5d}{rec['tok_1']:>8.0f}{rec['tok_p']:>8.0f}"
                      f"{rec['saving']:>8.0f}  [{lo:.0f}, {hi:.0f}] {sig}")
        # questions correct at every tested depth (within seed)
        seeds = sorted({k[4] for k in rows if k[0] == m and k[1] == ds})
        allc = collections.defaultdict(list)
        n_total = 0
        for s in seeds:
            qs = {k[3] for k in rows if k[0] == m and k[1] == ds and k[4] == s}
            for q in qs:
                rs = [rows.get((m, ds, p, q, s)) for p in DEPTHS[m]]
                if any(r is None for r in rs):
                    continue
                n_total += 1
                if all(r["correct"] and r["stop"] == "eos" for r in rs):
                    for p, r in zip(DEPTHS[m], rs):
                        allc[p].append(r["n_reason"])
        if allc:
            n = len(allc[1])
            line = " ".join(f"p{p}={st.mean(allc[p]):.0f}" for p in DEPTHS[m])
            print(f"{m:10s}{ds:9s} correct at every depth: {n}/{n_total}  mean reasoning: {line}")
            out.append({"model": m, "dataset": ds, "subset": "all_depth_correct", "n": n, "n_total": n_total,
                        "tok": {p: st.mean(allc[p]) for p in DEPTHS[m]}})
        print()
    with open(a.out, "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
