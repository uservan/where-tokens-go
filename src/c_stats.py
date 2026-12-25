"""Phase C aggregates: readiness (C1), stopping (C2), next action (C3).

  python src/c_stats.py --raw outputs/prob_v2/raw --labels outputs/prob_v2/c3_labels_*.jsonl --out results/prob_v2

Paired deep-minus-shallow contrasts on identical prefixes; sites/replicates averaged within question
first; question-clustered bootstrap (2000). Grading of forced answers happens here, in the main thread.
"""
import argparse
import collections
import csv
import glob
import json
import math
import os

import numpy as np

from analyze import grade, last_boxed
from force_answer import DEEP

B = 2000
FRAC = ["frac_0", "frac_25", "frac_50", "frac_75", "frac_90", "end"]
LABELS = ["Read", "Analyze", "Plan", "Implement", "Explore", "Verify", "Monitor", "Answer"]


def boot(byq, seed=0):
    qs = sorted(byq)
    if not qs:
        return float("nan"), float("nan"), float("nan"), 0
    v = np.array([byq[q] for q in qs], float)
    rng = np.random.default_rng(seed)
    bs = [np.nanmean(v[rng.integers(0, len(v), len(v))]) for _ in range(B)]
    return float(np.nanmean(v)), float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5)), len(qs)


def lse(x):
    mx = max(x)
    return mx + math.log(sum(math.exp(v - mx) for v in x))


def write(path, rows):
    if rows:
        with open(path, "w") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


def row(**kw):
    for k, v in kw.items():
        if isinstance(v, float):
            kw[k] = round(v, 4)
    return kw


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="outputs/prob_v2/raw")
    ap.add_argument("--labels", nargs="*", default=sorted(glob.glob("outputs/prob_v2/c3_labels_*.jsonl")))
    ap.add_argument("--primary", default="qwen", help="primary C3 annotator name")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    S = collections.defaultdict(dict)        # (m, ds, qid, site, kind, cand) -> {depth: rec}
    for f in glob.glob(f"{a.raw}/*_score.jsonl"):
        for l in open(f):
            r = json.loads(l)
            S[(r["model"], r["dataset"], r["qid"], r["site"], r["kind"], r.get("cand"))].setdefault(r["depth"], r)
    G = collections.defaultdict(dict)        # (m, ds, qid, site, replicate) -> {depth: rec}
    for f in glob.glob(f"{a.raw}/*_sample.jsonl"):
        for l in open(f):
            r = json.loads(l)
            G[(r["model"], r["dataset"], r["qid"], r["site"], r["replicate"])].setdefault(r["depth"], r)
    models = sorted({k[0] for k in S} | {k[0] for k in G})
    cov, ready, stop, nxt, agree = [], [], [], [], []
    for m in models:
        D = DEEP[m]
        for ds in ("math500", "gpqa"):
            qs = sorted({k[2] for k in S if k[0] == m and k[1] == ds})
            # ---------- C2 stopping ----------
            for site in FRAC:
                dl, dp, b1, bD = {}, {}, {}, {}
                for q in qs:
                    x = S.get((m, ds, q, site, "stop", None), {})
                    if 1 in x and D in x:
                        l1, lD = x[1]["lp"], x[D]["lp"]
                        dl[q], dp[q], b1[q], bD[q] = lD - l1, math.exp(lD) - math.exp(l1), math.exp(l1), math.exp(lD)
                for metric, vals in (("p_stop_1", b1), ("p_stop_D", bD), ("dlogp_D_minus_1", dl), ("dp_D_minus_1_pp", {k: 100 * v for k, v in dp.items()})):
                    mu, lo, hi, n = boot(vals)
                    stop.append(row(model=m, dataset=ds, site=site, metric=metric, value=mu, lo=lo, hi=hi, n_q=n))
            # ---------- C1 readiness ----------
            f0 = {}
            for site in FRAC:
                per = collections.defaultdict(dict)   # metric -> q -> value
                for q in qs:
                    if ds == "gpqa":
                        xs = {c: S.get((m, ds, q, site, "ans", c), {}) for c in "ABCD"}
                        if not all(1 in x and D in x for x in xs.values()):
                            continue
                        gold = xs["A"][1]["gold"]
                        vals = {}
                        for d in (1, D):
                            lp = {c: xs[c][d]["lp"] for c in "ABCD"}
                            margin = lp[gold] - lse([lp[c] for c in "ABCD" if c != gold])
                            pnorm = math.exp(lp[gold] - lse(list(lp.values())))
                            acc = float(max(lp, key=lp.get) == gold)
                            vals[d] = (margin, pnorm, acc, lp[gold])
                        for i, nm in enumerate(("gold_margin", "gold_p4", "argmax_acc", "gold_lp_raw")):
                            per[f"{nm}_1"][q], per[f"{nm}_D"][q] = vals[1][i], vals[D][i]
                            per[f"{nm}_gap"][q] = vals[D][i] - vals[1][i]
                    else:
                        # primary: closed gold (gold + box '}'); open variant kept for transparency
                        for kind, nm in (("ansc", "gold_seq_lp"), ("ans", "gold_seq_lp_open")):
                            x = next((v for k, v in S.items() if k[:5] == (m, ds, q, site, kind)), {})
                            if 1 in x and D in x:
                                per[f"{nm}_1"][q], per[f"{nm}_D"][q] = x[1]["lp"], x[D]["lp"]
                                per[f"{nm}_gap"][q] = x[D]["lp"] - x[1]["lp"]
                    g = S.get((m, ds, q, site, "greedy", None), {})
                    if 1 in g and D in g:
                        acc = {}
                        for d in (1, D):
                            pred = last_boxed("\\boxed{" + g[d]["out"])
                            acc[d] = float(bool(pred) and grade(ds, pred, g[d]["gold"]))
                        per["forced_acc_1"][q], per["forced_acc_D"][q] = acc[1], acc[D]
                        per["forced_acc_gap"][q] = acc[D] - acc[1]
                for metric, vals in per.items():
                    mu, lo, hi, n = boot(vals)
                    ready.append(row(model=m, dataset=ds, site=site, metric=metric, value=mu, lo=lo, hi=hi, n_q=n))
                    if metric.endswith("_gap"):
                        if site == "frac_0":
                            f0[metric] = vals
                        elif metric in f0:
                            ch = {q: vals[q] - f0[metric][q] for q in vals if q in f0[metric]}
                            mu, lo, hi, n = boot(ch)
                            ready.append(row(model=m, dataset=ds, site=site, metric=metric + "_minus_f0", value=mu, lo=lo, hi=hi, n_q=n))
            # ---------- C3 next action ----------
            labs = {}
            for f in a.labels:
                for l in open(f):
                    r = json.loads(l)
                    labs.setdefault(r["annotator"], {})[r["key"]] = r
            prim = labs.get(a.primary, {})
            gq = sorted({k[2] for k in G if k[0] == m and k[1] == ds})
            share = collections.defaultdict(lambda: collections.defaultdict(dict))   # (site, outcome) -> depth -> q -> share
            for site in ("explore_onset", "control_matched", "control_epstart"):
                for q in gq:
                    recs = {d: [G[(m, ds, q, site, s)][d] for s in range(4) if d in G.get((m, ds, q, site, s), {})] for d in (1, D)}
                    for d in (1, D):
                        L = [prim.get(r["key"]) for r in recs[d]]
                        L = [x for x in L if x]
                        if not L:
                            continue
                        for lab in LABELS:
                            share[(site, lab)][d][q] = np.mean([x["first_action"] == lab and not x["unresolved"] for x in L])
                        for flag in ("enters_final_answer", "corrects_error", "unresolved"):
                            share[(site, flag)][d][q] = np.mean([bool(x[flag]) for x in L])
                        share[(site, "hit_cap")][d][q] = np.mean([r["finish"] == "length" for r in recs[d]])
            outcomes = LABELS + ["enters_final_answer", "corrects_error", "unresolved", "hit_cap"]
            for site in ("explore_onset", "control_matched", "control_epstart"):
                for o in outcomes:
                    s1, sD = share[(site, o)][1], share[(site, o)][D]
                    dd = {q: sD[q] - s1[q] for q in s1 if q in sD}
                    for metric, vals in (("rate_1", s1), ("rate_D", sD), ("change_D_minus_1", dd)):
                        mu, lo, hi, n = boot({k: 100 * v for k, v in vals.items()})
                        nxt.append(row(model=m, dataset=ds, site=site, outcome=o, metric=metric + "_pp", value=mu, lo=lo, hi=hi, n_q=n))
            for ctrl in ("control_matched", "control_epstart"):
                for o in outcomes:
                    t1, tD = share[("explore_onset", o)][1], share[("explore_onset", o)][D]
                    c1, cD = share[(ctrl, o)][1], share[(ctrl, o)][D]
                    did = {q: (tD[q] - t1[q]) - (cD[q] - c1[q]) for q in t1 if q in tD and q in c1 and q in cD}
                    mu, lo, hi, n = boot({k: 100 * v for k, v in did.items()})
                    nxt.append(row(model=m, dataset=ds, site=f"onset_vs_{ctrl}", outcome=o, metric="diff_in_change_pp", value=mu, lo=lo, hi=hi, n_q=n))
            # agreement on the double-labeled subset
            names = [n for n in labs if n != a.primary]
            for other in names:
                keys = [k for k in labs[other] if k in prim and any(k == G[g][d]["key"] for g in G if g[0] == m and g[1] == ds for d in G[g])]
                if keys:
                    po = np.mean([labs[other][k]["first_action"] == prim[k]["first_action"] for k in keys])
                    ca = collections.Counter(prim[k]["first_action"] for k in keys)
                    cb = collections.Counter(labs[other][k]["first_action"] for k in keys)
                    pe = sum(ca[x] * cb[x] for x in LABELS) / len(keys) ** 2
                    agree.append(row(model=m, dataset=ds, primary=a.primary, other=other, n=len(keys), agreement=float(po),
                                     kappa=float((po - pe) / (1 - pe)) if pe < 1 else float("nan")))
            cov.append(dict(model=m, dataset=ds, questions_scored=len(qs), questions_sampled=len(gq),
                            stop_pairs=sum(1 for q in qs for s in FRAC if len(S.get((m, ds, q, s, "stop", None), {})) == 2),
                            samples=sum(len(G[k]) for k in G if k[0] == m and k[1] == ds),
                            labeled_primary=sum(1 for k in G if k[0] == m and k[1] == ds for d in G[k] if G[k][d]["key"] in prim)))
    write(f"{a.out}/coverage.csv", cov)
    write(f"{a.out}/readiness.csv", ready)
    write(f"{a.out}/stopping.csv", stop)
    write(f"{a.out}/next_action.csv", nxt)
    write(f"{a.out}/c3_agreement.csv", agree)
    print("[c_stats] wrote", a.out, {k: len(v) for k, v in (("ready", ready), ("stop", stop), ("next", nxt))})


if __name__ == "__main__":
    main()
