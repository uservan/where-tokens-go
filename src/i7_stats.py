"""Phase I §I7: marginal loop gains across every depth (CPU; exploratory).

MC: 300 frozen historical IDs, natural generation at every depth (TML 1-5, Dory 1/2/4), seeds 9101/9102, cap 8192
(lane mc8192: S/D depths share keys with the I6 'none' arm). Synthetic: 300 H2 IDs balanced over the 16 cells, seeds
8101/8102, cap 8192 (identical Phase H keys reused for TML 1/3/5 and Dory 1/2/4; TML 2/4 newly generated with the
Phase H key scheme), explicit intermediate coverage from the H1 accounting. Readouts: I3 label scoring at cuts
0/128/512 on the fixed shallow (depth-1) historical writer by every reader depth. Latency: matched batching bench
(32 concurrent requests). Adjacent-depth deltas (regressions kept), joint question bootstrap; matched measured compute
vs shallow inference where budgets overlap (shallow accuracy at the I5 full-policy cut whose token budget does not
exceed depth x mean generated tokens of the deeper run).
  python src/i7_stats.py -> results/phase_i/i7/*.csv, depth_curves.png
"""
import collections
import json
import math
import os

import numpy as np

from i_boot import Joint, add_bh, row
from i_common import GEN, MAN, RES, load_jsonl, wcsv

DEPTHS = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4)}


def syn_coverage(m, P, keys_wanted):
    """H1 accounting rows for the I7 synthetic traces at depth P (existing Phase H rows or computed now)."""
    acct = {}
    for r in load_jsonl("outputs/phase_h/h1/acct.jsonl"):
        if r["model"] == m and r["P"] == P and r["task"] == "h2" and r["base"] in keys_wanted:
            acct[(r["base"], r["seed"])] = r
    path = f"{GEN}/h2mid/h2_{m}_p{P}.jsonl"
    if os.path.exists(path):
        import h1_account as HA
        HA._init()
        for r in load_jsonl(path):
            if r["base"] in keys_wanted and (r["base"], r["seed"]) not in acct:
                acct[(r["base"], r["seed"])] = HA.one(r)
    return acct


def main():
    os.makedirs(f"{RES}/i7", exist_ok=True)
    from g_grade import extract, mc_pick
    sub = json.load(open(f"{MAN}/subsets.json"))
    Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/panel.jsonl")) if q["qid"] in set(sub["i7_mc"])}
    man = {r["base"]: r for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl"))}
    syn = set(sub["i7_syn"])
    Jm = Joint(sorted(Q), lambda q: Q[q]["dataset"], lambda q: (Q[q]["dataset"], Q[q]["group"]))
    Js = Joint(sorted(syn), lambda b: (man[b]["family"], man[b]["length"]), lambda b: b)
    desc, adj, lat, comp = [], [], [], []
    for m, depths in DEPTHS.items():
        U = {}  # (unit, P) -> metrics
        for P in depths:
            per = collections.defaultdict(list)
            for r in load_jsonl(f"{GEN}/mc8192_{m}_p{P}.jsonl"):
                if r["qid"] in Q and r["arm"] == "none" and r["seed"] in (9101, 9102):
                    q = Q[r["qid"]]
                    pred = extract(m, r["out"])
                    per[r["qid"]].append(dict(correct=float((mc_pick(pred, q["n_options"]) if pred else None) == q["gold"]),
                                              log_len=math.log(max(1, r["n_gen"])), n_gen=r["n_gen"], cap=float(r["finish"] == "length")))
            for q, v in per.items():
                U[("mc", q, P)] = {k: float(np.mean([x[k] for x in v])) for k in v[0]}
            # synthetic
            rows = []
            if os.path.exists(f"outputs/phase_h/gen/h2_{m}_p{P}.jsonl"):
                rows = [r for r in load_jsonl(f"outputs/phase_h/gen/h2_{m}_p{P}.jsonl") if r["base"] in syn and r["seed"] in (8101, 8102)]
            rows += [r for r in load_jsonl(f"{GEN}/h2mid/h2_{m}_p{P}.jsonl") if r["base"] in syn and r["seed"] in (8101, 8102)]
            acct = syn_coverage(m, P, syn)
            per = collections.defaultdict(list)
            seen = set()
            for r in rows:
                if r["key"] in seen:
                    continue
                seen.add(r["key"])
                a = acct.get((r["base"], r["seed"]))
                pred = extract(m, r["out"])
                per[r["base"]].append(dict(correct=float((mc_pick(pred, 4) if pred else None) == r["gold"]), log_len=math.log(max(1, r["n_gen"])),
                                           n_gen=r["n_gen"], cap=float(r["finish"] == "length"),
                                           coverage=a["cov_lo"] if a else np.nan))
            for b, v in per.items():
                U[("syn", b, P)] = {k: float(np.nanmean([x[k] for x in v])) if not all(np.isnan(x[k]) for x in v) else None for k in v[0]}
            # readouts on the fixed shallow writer
            for f in (f"{GEN}/i3_hist_{m}_r{P}.jsonl", f"{GEN}/i3_hist_i7_mc_{m}_r{P}.jsonl"):
                for r in load_jsonl(f):
                    if r["qid"] in Q and r["arm"] == "cue" and r["cut"] in (0, 128, 512) and (r["cut"] == 0 or r.get("writer") == 1):
                        d = U.setdefault(("mc", r["qid"], P), {})
                        if r.get("survived", True) and r.get("brier") is not None:
                            d[f"brier_cut{r['cut']}"] = r["brier"]
                            d[f"top1_cut{r['cut']}"] = float(r["top1"] == r["gold"])
                        elif not r.get("survived", True):
                            d[f"top1_cut{r['cut']}"] = float(r["natural_correct"])
            for r in load_jsonl(f"{GEN}/bench_{m}_p{P}.jsonl"):
                lat.append(r)
        meas = ["correct", "log_len", "cap", "coverage"] + [f"{a}_cut{c}" for a in ("brier", "top1") for c in (0, 128, 512)]
        for kind, J in (("mc", Jm), ("syn", Js)):
            for P in depths:
                for k in meas:
                    vals = {u: U.get((kind, u, P), {}).get(k) for u in J.units}
                    pt, bs, n, nds = J.stat(vals)
                    if n:
                        desc.append(row(dict(model=m, kind=kind, depth=P, measure=k), pt, bs, n, None))
            for a, b in zip(depths, depths[1:]):
                for k in meas:
                    vals = {}
                    for u in J.units:
                        x, y = U.get((kind, u, b), {}).get(k), U.get((kind, u, a), {}).get(k)
                        vals[u] = (x - y) if x is not None and y is not None and not np.isnan(x) and not np.isnan(y) else None
                    pt, bs, n, nds = J.stat(vals)
                    if n:
                        r_ = row(dict(model=m, kind=kind, step=f"{a}->{b}", measure=k), pt, bs, n, None)
                        r_["regression"] = bool(k == "correct" and pt is not None and pt < 0)
                        adj.append(r_)
        # matched measured compute vs shallow inference (MC)
        i5 = {}
        for r in load_jsonl(f"{GEN}/i5_hist_{m}_r1.jsonl"):
            if r["qid"] in Q and (r["cut"] == 0 or r.get("writer") == 1):
                i5.setdefault(r["cut"], {})[r["qid"]] = float(r["correct"]) if r.get("survived", True) else float(r["natural_correct"])
        for P in depths[1:]:
            ng = [U[("mc", q, P)]["n_gen"] for q in Q if ("mc", q, P) in U and "n_gen" in U[("mc", q, P)]]
            if not ng:
                continue
            budget = P * float(np.mean(ng))
            cuts = [c for c in sorted(i5) if c <= budget]
            accD = float(np.mean([U[("mc", q, P)]["correct"] for q in Q if ("mc", q, P) in U and "correct" in U[("mc", q, P)]]))
            if cuts:
                c = cuts[-1]
                comp.append(dict(model=m, depth=P, mean_gen_tokens=round(float(np.mean(ng)), 1), core_pass_token_budget=round(budget, 1),
                                 shallow_cut_used=c, shallow_full_policy_acc=round(float(np.mean(list(i5[c].values()))), 4),
                                 deep_natural_acc=round(accD, 4), overlap=budget <= max(i5) if i5 else False))
            else:
                comp.append(dict(model=m, depth=P, core_pass_token_budget=round(budget, 1), note="no overlapping shallow budget"))
    wcsv(f"{RES}/i7/depth_levels.csv", desc)
    wcsv(f"{RES}/i7/adjacent.csv", add_bh(adj))
    wcsv(f"{RES}/i7/latency.csv", lat)
    wcsv(f"{RES}/i7/matched_compute.csv", comp)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 4, figsize=(17, 3.6))
        for m, col in (("tml", "#4C78A8"), ("dory", "#E45756")):
            for i, (kind, k, lab) in enumerate((("mc", "correct", "MC accuracy"), ("syn", "correct", "synthetic accuracy"),
                                                ("syn", "coverage", "explicit coverage (syn)"), ("mc", "log_len", "log generated tokens (MC)"))):
                rr = [r for r in desc if r["model"] == m and r["kind"] == kind and r["measure"] == k]
                if rr:
                    ax[i].errorbar([r["depth"] for r in rr], [r["estimate"] for r in rr],
                                   yerr=[[r["estimate"] - r["lo"] for r in rr], [r["hi"] - r["estimate"] for r in rr]], color=col, marker="o",
                                   capsize=3, label=m)
                ax[i].set_title(lab, fontsize=10)
                ax[i].set_xlabel("loop depth")
                ax[i].grid(alpha=.3)
        ax[0].legend()
        fig.tight_layout()
        fig.savefig(f"{RES}/i7/depth_curves.png", dpi=150)
    except Exception as e:
        print("figure failed", e)


if __name__ == "__main__":
    main()
