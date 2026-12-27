"""Phase H §H0: reanalysis of the existing corpus (CPU, no generation).

Corpus: Phase F D2 f = 0 S/D pairs (6 original sets, via g_baseline.load_g0) and G1 trajectories (6 new sets, depths
TML 1/3/5, Dory 1/2/4), G2 natural CoTs and G5 arms. Validation against published totals (G0 9,348 pairs; G1 39,600
rows; G2 CoT 6,400; G5 5,760 paths per model for 6 arms). Unclosed reasoning is counted from raw ids (censored at the
cap); an unclosed or unparsable answer counts as incorrect but keeps its full token count (never zero work).
Outputs (results/phase_h/h0/):
  validation.csv            totals vs published, unclosed counts
  corpus12/{summary,strata}.csv  S/D (1 vs deepest) over all 12 sets: accuracy, cap, generated / reasoning tokens,
                            both-correct uncapped pairs, all-seeds-correct sensitivity, cap-status contributions
                            (negative terms kept, sum to the unconditional gap)
  adjacent/{summary,strata}.csv  G1 adjacent depths (TML 1-3, 3-5; Dory 1-2, 2-4) on the identical question cohort
                            (questions observed at every depth)
  g1_time.csv               completion wall time per depth (measured for G1 only)
  g2cot.csv                 G2 natural CoT accuracy / tokens by family x length x depth
  g5_strata.csv             G5 arms by post-treatment stratum: answer ended inside the window, shallow suffix generated
"""
import collections
import json
import os

import numpy as np

import g_baseline as GB
from g_baseline import wcsv

OUT = "results/phase_h/h0"


def g5_strata():
    from g5_run import items
    from g5_stats import grade
    from h5_run import ARMS
    its = {it["qid"]: it for it in items()}
    out = []
    import h5_run
    for m in ("tml", "dory"):
        ld = lambda n: {r["key"]: r for r in h5_run.load_jsonl(f"{h5_run.G5}/{n}_{m}.jsonl")}
        pre, s1, dd, s2 = ld("prefix"), ld("s1"), ld("dd"), ld("s2")
        from c_run import sha as csha
        agg = collections.defaultdict(list)
        for p in pre.values():
            it = its[p["qid"]]
            for arm in ARMS:
                k = lambda a: csha([m, p["qid"], p["seed"], a])
                if p["early"]:
                    parts, stratum = [p], "ended_in_prefix"
                elif arm in ("all_S", "all_D"):
                    r = (s1 if arm == "all_S" else dd).get(k(arm))
                    if not r:
                        continue
                    parts, stratum = [p, r], "no_window"
                else:
                    W = arm[4:]
                    w = (dd if arm.startswith("deep") else s1).get(k(f"{arm[:4]}{W}_win"))
                    if w is None:
                        continue
                    if w["early"]:
                        parts, stratum = [p, w], "ended_in_window"
                    else:
                        f = s2.get(k(arm))
                        if f is None:
                            continue
                        parts = [p, w, f]
                        stratum = "suffix_generated" if f["n_gen"] > 0 else "suffix_empty"
                text = "".join(x["text"] for x in parts)
                agg[(m, arm, stratum)].append((float(grade(it, m, text)), sum(len(x["ids"]) for x in parts),
                                               float(parts[-1]["finish"] == "length")))
        for (mm, arm, st), v in sorted(agg.items()):
            a = np.array(v)
            out.append(dict(model=mm, arm=arm, stratum=st, n_paths=len(v), correct=round(a[:, 0].mean(), 4),
                            gen_tokens=round(a[:, 1].mean(), 1), cap=round(a[:, 2].mean(), 4)))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    val = []
    g0, meta = GB.load_g0()
    g1 = GB.load_g1()
    val.append(dict(item="G0 S/D pairs", published=9348, found=meta.get("pairs")))
    val.append(dict(item="G1 trajectories", published=39600, found=len(g1)))
    for r in g0:
        r.setdefault("split", "phase_f")
    # 12-set corpus, S vs deepest
    rows12 = [dict(r, wall=None) for r in g0] + [r for r in g1 if r["P"] in (1, GB.DEEP[r["model"]])]
    GB.run(rows12, f"{OUT}/corpus12", {m: [(1, GB.DEEP[m])] for m in GB.DEEP})
    # adjacent depths on the identical cohort (G1: every question observed at all three depths, all seeds)
    have = collections.defaultdict(set)
    for r in g1:
        have[(r["model"], r["qid"])].add(r["P"])
    coh = [r for r in g1 if have[(r["model"], r["qid"])] >= set(GB.DEPTHS[r["model"]])]
    GB.run(coh, f"{OUT}/adjacent", {"tml": [(1, 3), (3, 5), (1, 5)], "dory": [(1, 2), (2, 4), (1, 4)]})
    unc = collections.Counter((r["model"], r["P"], r["closed"], r["capped"]) for r in rows12 + g1)
    for (m, P, cl, cp), n in sorted(unc.items()):
        val.append(dict(item=f"rows model={m} P={P} closed={cl} capped={cp}", published="", found=n))
    # completion time (G1 only)
    tm = []
    for (m, P, ds), g in sorted(GB._group(g1, ("model", "P", "dataset")).items()):
        w = [r["wall"] for r in g]
        tm.append(dict(model=m, P=P, dataset=ds, n=len(g), wall_sec_mean=round(float(np.mean(w)), 2),
                       wall_sec_median=round(float(np.median(w)), 2),
                       tok_per_sec=round(float(np.sum([r["n_gen"] for r in g]) / max(1e-9, np.sum(w))), 1)))
    wcsv(f"{OUT}/g1_time.csv", tm)
    # G2 natural CoT
    cot = []
    from g_grade import extract, mc_pick
    import glob
    n_cot = 0
    for fn in sorted(glob.glob("outputs/phase_g/g2/cot_*_p*.jsonl")):
        R = [json.loads(l) for l in open(fn)]
        n_cot += len(R)
        for (fam, L), g in sorted(GB._group(R, ("family", "length")).items()):
            m, P = g[0]["model"], g[0]["P"]
            acc = [(extract(m, r["out"]) is not None and mc_pick(extract(m, r["out"]), 4) == r["gold"]) for r in g]
            cot.append(dict(model=m, P=P, family=fam, length=L, n=len(g), correct=round(float(np.mean(acc)), 4),
                            cap=round(float(np.mean([r["finish"] == "length" for r in g])), 4),
                            gen_tokens=round(float(np.mean([r["n_gen"] for r in g])), 1),
                            reason_tokens=round(float(np.mean([r["n_reason"] for r in g])), 1)))
    val.append(dict(item="G2 natural CoTs", published=6400, found=n_cot))
    wcsv(f"{OUT}/g2cot.csv", cot)
    st = g5_strata()
    val.append(dict(item="G5 paths (6 arms, both models)", published=11520,
                    found=sum(r["n_paths"] for r in st)))
    wcsv(f"{OUT}/g5_strata.csv", st)
    wcsv(f"{OUT}/validation.csv", val)
    print(json.dumps(val[:4] + val[-2:]))


if __name__ == "__main__":
    main()
