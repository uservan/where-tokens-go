"""Phase F §2: D2 three-seed analysis of R(.25) - R(.75), using the F1 per-continuation feature cache (no re-tokenizing).

Pairs: same model / dataset / source / site / qid / replicate / prefix hash, equal seeds across continuation depths.
R(f) = 1 - mean_q(deep rem) / mean_q(shallow rem), replicates averaged within question first; both sites are kept in
every bootstrap draw (5000 paired question draws). Two-sided p from the centered bootstrap distribution, Holm across the
24 cells (2 models x 6 datasets x 2 source depths). Populations:
  complete3   primary: questions with replicates 0, 1, 2 paired at both f = .25 and .75
  all         sensitivity: every available pair
  seed0       replicate 0 only, on the complete3 questions (single-seed vs three-seed on identical qids)
  src_complete  complete3 restricted to sources that closed their reasoning block
Also: within-question (across replicates) vs between-question variance of the per-question saving, CI width change,
unstable-denominator flag (mean shallow remaining < 500 tokens, or > 5% of draws with |R| > 2).
New seeds are repeated measurements of the same prefixes, not independent replication.
  python src/f_d2_stats.py -> results/phase_f/d2_3seeds/{ratio,variance,coverage}.csv
"""
import argparse
import collections
import csv
import glob
import json
import os
import random

from c_run import sha
from d2_reanalysis import DEEP
from f_e2_stats import holm

B = 5000
SITES = ("frac_25", "frac_75")


def R(tab, qs, st):
    s = sum(tab[q][st][0] for q in qs) / len(qs)
    d = sum(tab[q][st][1] for q in qs) / len(qs)
    return float("nan") if s == 0 else 1 - d / s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="outputs/phase_f/decomposition/features.jsonl")
    ap.add_argument("--raw", nargs="+", default=["outputs/phase_d/d2", "outputs/phase_d_v2/d2", "outputs/phase_d_v2/d2_seeds",
                                                 "outputs/phase_d_v2/d2_smoke", "outputs/phase_f/d2_3seeds"])
    ap.add_argument("--out", default="results/phase_f/d2_3seeds")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    srct, keep = {}, set()
    for d in a.raw:
        for f in glob.glob(f"{d}/*_cont*.jsonl"):
            for l in open(f):
                r = json.loads(l)
                u = r.get("key2") or r.get("key")
                srct[u] = r.get("src_trunc", False)
                keep.add(u)
    pairs = collections.defaultdict(dict)
    for l in (l for cf_ in [a.cache] + sorted(glob.glob(a.cache + ".s*")) if os.path.exists(cf_) for l in open(cf_)):
        r = json.loads(l)
        if r["uid"] in keep and r["site"] in SITES:
            pairs[(r["model"], r["dataset"], r["src"], r["site"], r["qid"], r["rep"], r["ph"])].setdefault(r["P"], r)
    cell = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
    for k, v in pairs.items():
        m = k[0]
        if 1 in v and DEEP[m] in v and v[1]["seed"] == v[DEEP[m]]["seed"]:
            cell[k[:3]][k[4]][k[3]].append((k[5], v[1]["rem"], v[DEEP[m]]["rem"], srct.get(v[1]["uid"], False)))
    out, var, cov, ps = [], [], [], []
    for ck in sorted(cell):
        m, ds, src = ck
        Q = cell[ck]
        comp = sorted(q for q, st in Q.items() if all(sorted({x[0] for x in st.get(s, [])}) == [0, 1, 2] for s in SITES))
        allq = sorted(q for q, st in Q.items() if all(st.get(s) for s in SITES))
        cov.append(dict(model=m, dataset=ds, src=src, q_any=len(Q), q_both_sites=len(allq), q_complete3=len(comp)))

        def table(qs, reps=None, complete_src=False):
            tab = {}
            for q in qs:
                tab[q] = {}
                for s in SITES:
                    xs = [x for x in Q[q][s] if (reps is None or x[0] in reps) and (not complete_src or not x[3])]
                    if not xs:
                        return None, []
                    tab[q][s] = (sum(x[1] for x in xs) / len(xs), sum(x[2] for x in xs) / len(xs))
            return tab, qs

        pops = [("complete3", comp, None, False), ("all", allq, None, False), ("seed0", comp, {0}, False)]
        src_ok = [q for q in comp if not any(x[3] for s in SITES for x in Q[q][s])]
        pops.append(("src_complete", src_ok, None, True))
        for pop, qs, reps, cs in pops:
            if len(qs) < 5:
                continue
            tab, qs = table(qs, reps, cs)
            if tab is None:
                continue
            rng = random.Random(int(sha([m, ds, src, pop])[:6], 16))
            est = R(tab, qs, "frac_25") - R(tab, qs, "frac_75")
            bs, wild = [], 0
            for _ in range(B):
                d = [rng.choice(qs) for _ in qs]
                r25, r75 = R(tab, d, "frac_25"), R(tab, d, "frac_75")
                if r25 != r25 or r75 != r75:
                    continue
                wild += abs(r25) > 2 or abs(r75) > 2
                bs.append(r25 - r75)
            bs.sort()
            p = (sum(abs(b - est) >= abs(est) for b in bs) + 1) / (len(bs) + 1)
            ms = min(sum(tab[q][s][0] for q in qs) / len(qs) for s in SITES)
            out.append(dict(model=m, dataset=ds, src=src, population=pop, n_q=len(qs),
                            R25=round(R(tab, qs, "frac_25"), 4), R75=round(R(tab, qs, "frac_75"), 4), contrast=round(est, 4),
                            lo=round(bs[int(.025 * len(bs))], 4), hi=round(bs[int(.975 * len(bs)) - 1], 4),
                            ci_width=round(bs[int(.975 * len(bs)) - 1] - bs[int(.025 * len(bs))], 4), p=round(p, 4),
                            p_holm="", unstable=ms < 500 or wild > .05 * len(bs)))
            if pop == "complete3":
                ps.append(len(out) - 1)
        for s in SITES:  # variance decomposition of the per-question saving on complete3 questions
            per = [[x[1] - x[2] for x in Q[q][s] if x[0] in (0, 1, 2)] for q in comp]
            per = [v for v in per if len(v) == 3]
            if len(per) >= 5:
                means = [sum(v) / 3 for v in per]
                g = sum(means) / len(means)
                within = sum(sum((x - mu) ** 2 for x in v) / 2 for v, mu in zip(per, means)) / len(per)
                between = sum((mu - g) ** 2 for mu in means) / (len(means) - 1)
                var.append(dict(model=m, dataset=ds, src=src, site=s, n_q=len(per), within_q_var=round(within),
                                between_q_var_of_means=round(between),
                                share_within=round(within / 3 / max(1e-9, between), 4)))
    for i, adj in zip(ps, holm([out[i]["p"] for i in ps])):
        out[i]["p_holm"] = round(adj, 4)
    for name, data in (("ratio", out), ("variance", var), ("coverage", cov)):
        if not data:
            continue
        with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    print(f"[f_d2_stats] cells={len(cell)} -> {a.out}")


if __name__ == "__main__":
    main()
