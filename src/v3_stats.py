"""Phase C expansion C1/C2 aggregation (results/prob_v3/).

Inputs: frozen frame (outputs/prob_v3/frame_{m}.jsonl) and v3_score outputs. Kept separate by model, dataset
and SOURCE depth. Populations (§0): all sampled, cc_eos (both originally correct and naturally ended),
c3_old (old C3-eligible questions), src_complete (excludes partial prefixes from truncated source traces).
MATH-500 is additionally stratified by difficulty level (1-2 / 3 / 4-5).
C2: p_stop at both depths, deep-minus-shallow log and absolute (pp) differences.
    Opportunity contrasts within question: cand1 - nonfinal and verify1 - nonfinal (boundary sites).
C1: multiple choice (GPQA, MMLU-Pro over the options actually offered): gold margin, normalized gold
    probability, argmax accuracy; free-form: closed-gold sequence logprob; forced accuracy on the greedy subset;
    every gap also relative to f=0.
Unit = question, 2000 bootstrap draws.

  python src/v3_stats.py --out results/prob_v3
"""
import argparse
import collections
import glob
import json
import math
import os

import numpy as np

from analyze import grade, last_boxed
from c_stats import boot, lse, row, write
from force_answer import DEEP

SITES = ["frac_0", "frac_25", "frac_50", "frac_75", "frac_90", "end", "bnd_25", "bnd_50", "bnd_75", "cand1", "verify1",
         "nonfinal"]
MC = {"gpqa", "mmlupro"}
GRADED = ["outputs/summary_32k/graded.jsonl", "outputs/summary_newds/graded.jsonl"]


def level_group(lv):
    if lv is None:
        return None
    return "L1-2" if lv <= 2 else ("L3" if lv == 3 else "L4-5")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="outputs/prob_v3/raw")
    ap.add_argument("--frames", nargs="+", default=[f"outputs/prob_v3/frame_{m}.jsonl" for m in ("tml", "dory") if os.path.exists(f"outputs/prob_v3/frame_{m}.jsonl")])
    ap.add_argument("--out", default="results/prob_v3")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    F = {}
    for f in a.frames:
        for l in open(f):
            r = json.loads(l)
            F[(r["model"], r["dataset"], r["qid"], r["source_passes"], r["site"])] = r
    level = {}
    for f in GRADED:
        for l in open(f):
            r = json.loads(l)
            if r["dataset"] == "math500":
                level[r["qid"]] = r.get("level")
    S = collections.defaultdict(dict)  # (m, ds, q, src, site, kind, cand) -> {depth: rec}
    for f in glob.glob(f"{a.raw}/*_score.s*.jsonl"):
        for l in open(f):
            r = json.loads(l)
            S[(r["model"], r["dataset"], r["qid"], r["source_passes"], r["site"], r["kind"], r.get("cand"))].setdefault(r["depth"], r)
    # f=0 is a prompt-only site shared by both sources
    for k in list(S):
        if k[4] == "frac_0":
            m = k[0]
            S.setdefault(k[:3] + (DEEP[m],) + k[4:], S[k])
            fk = (k[0], k[1], k[2], 1, "frac_0")
            if fk in F:
                F.setdefault((k[0], k[1], k[2], DEEP[m], "frac_0"), F[fk])
    ANS = collections.defaultdict(dict)  # (m, ds, q, src, site) -> {cand: {depth: rec}}
    for k, v in S.items():
        if k[5] == "ans":
            ANS[k[:5]][k[6]] = v
    cells = sorted({(k[0], k[1], k[3]) for k in S})
    stop, ready, opp, cov = [], [], [], []
    for m, ds, src in cells:
        D = DEEP[m]
        qs = sorted({k[2] for k in S if k[:2] == (m, ds) and k[3] == src})
        pops = {"all": lambda f: True, "cc_eos": lambda f: f["cc_eos"], "c3_old": lambda f: f["c3_old"],
                "src_complete": lambda f: not f["src_trunc"]}
        if ds == "math500":
            for g in ("L1-2", "L3", "L4-5"):
                pops[f"level_{g}"] = (lambda g: lambda f: level_group(level.get(f["qid"])) == g)(g)
        for pop, keep in pops.items():
            stopv = {}
            f0 = {}
            for site in SITES:
                # ---- C2 ----
                dl, dp, b1, bD = {}, {}, {}, {}
                for q in qs:
                    fr = F.get((m, ds, q, src, site))
                    if fr is None or not keep(fr):
                        continue
                    x = S.get((m, ds, q, src, site, "stop", None), {})
                    if 1 in x and D in x:
                        l1, lD = x[1]["lp"], x[D]["lp"]
                        dl[q], dp[q], b1[q], bD[q] = lD - l1, 100 * (math.exp(lD) - math.exp(l1)), math.exp(l1), math.exp(lD)
                stopv[site] = (dl, b1, bD)
                for metric, vals in (("p_stop_1", b1), ("p_stop_D", bD), ("dlogp_D_minus_1", dl), ("dp_D_minus_1_pp", dp)):
                    mu, lo, hi, n = boot(vals)
                    stop.append(row(model=m, dataset=ds, src=src, population=pop, site=site, metric=metric, value=mu, lo=lo,
                                    hi=hi, n_q=n))
                # ---- C1 ----
                per = collections.defaultdict(dict)
                for q in qs:
                    fr = F.get((m, ds, q, src, site))
                    if fr is None or not keep(fr):
                        continue
                    if ds in MC:
                        xs = ANS.get((m, ds, q, src, site), {})
                        cands = sorted(xs)
                        if not cands or not all(1 in x and D in x for x in xs.values()):
                            continue
                        gold = fr["gold"]
                        if gold not in xs:
                            continue
                        vals = {}
                        for d in (1, D):
                            lp = {c: xs[c][d]["lp"] for c in cands}
                            margin = lp[gold] - lse([lp[c] for c in cands if c != gold])
                            pn = math.exp(lp[gold] - lse(list(lp.values())))
                            vals[d] = (margin, pn, float(max(lp, key=lp.get) == gold))
                        for i, nm in enumerate(("gold_margin", "gold_pnorm", "argmax_acc")):
                            per[f"{nm}_1"][q], per[f"{nm}_D"][q] = vals[1][i], vals[D][i]
                            per[f"{nm}_gap"][q] = vals[D][i] - vals[1][i]
                    else:
                        x = next(iter(ANS.get((m, ds, q, src, site), {}).values()), {})
                        if 1 in x and D in x:
                            per["gold_seq_lp_1"][q], per["gold_seq_lp_D"][q] = x[1]["lp"], x[D]["lp"]
                            per["gold_seq_lp_gap"][q] = x[D]["lp"] - x[1]["lp"]
                    g = S.get((m, ds, q, src, site, "greedy", None), {})
                    if 1 in g and D in g:
                        acc = {d: float(grade(ds, last_boxed("\\boxed{" + g[d]["out"]), fr["gold"])) for d in (1, D)}
                        per["forced_acc_1"][q], per["forced_acc_D"][q] = acc[1], acc[D]
                        per["forced_acc_gap"][q] = acc[D] - acc[1]
                for metric, vals in per.items():
                    mu, lo, hi, n = boot(vals)
                    ready.append(row(model=m, dataset=ds, src=src, population=pop, site=site, metric=metric, value=mu, lo=lo,
                                     hi=hi, n_q=n))
                    if metric.endswith("_gap"):
                        if site == "frac_0":
                            f0[metric] = vals
                        elif metric in f0:
                            ch = {q: vals[q] - f0[metric][q] for q in vals if q in f0[metric]}
                            mu, lo, hi, n = boot(ch)
                            ready.append(row(model=m, dataset=ds, src=src, population=pop, site=site,
                                             metric=metric + "_minus_f0", value=mu, lo=lo, hi=hi, n_q=n))
            # ---- C2 opportunity contrasts (within question) ----
            for tgt in ("cand1", "verify1"):
                dl_t, b1_t, bD_t = stopv.get(tgt, ({}, {}, {}))
                dl_c, b1_c, bD_c = stopv.get("nonfinal", ({}, {}, {}))
                common = set(dl_t) & set(dl_c)
                for metric, vals in (
                        ("dlogp_D_minus_1_diff", {q: dl_t[q] - dl_c[q] for q in common}),
                        ("logp_stop_1_diff", {q: math.log(max(b1_t[q], 1e-300)) - math.log(max(b1_c[q], 1e-300)) for q in common}),
                        ("logp_stop_D_diff", {q: math.log(max(bD_t[q], 1e-300)) - math.log(max(bD_c[q], 1e-300)) for q in common})):
                    mu, lo, hi, n = boot(vals)
                    opp.append(row(model=m, dataset=ds, src=src, population=pop, contrast=f"{tgt}_minus_nonfinal",
                                   metric=metric, value=mu, lo=lo, hi=hi, n_q=n))
        cov.append(dict(model=m, dataset=ds, src=src, questions=len(qs),
                        stop_pairs=sum(1 for k, v in S.items() if k[:2] == (m, ds) and k[3] == src and k[5] == "stop" and len(v) == 2),
                        greedy_pairs=sum(1 for k, v in S.items() if k[:2] == (m, ds) and k[3] == src and k[5] == "greedy" and len(v) == 2)))
    write(f"{a.out}/coverage.csv", cov)
    write(f"{a.out}/stopping.csv", stop)
    write(f"{a.out}/readiness.csv", ready)
    write(f"{a.out}/stop_opportunity.csv", opp)
    print(f"[v3_stats] stop={len(stop)} ready={len(ready)} opp={len(opp)} -> {a.out}")


if __name__ == "__main__":
    main()
