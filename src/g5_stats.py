"""Phase G §G5 statistics (CPU). Arms per (model, question, seed) are reconstructed from the staged files: prefix
(early finish -> every arm shares the prefix outcome), ALL_S, ALL_D, deepW = deep window W then shallow, shamW =
shallow window W then shallow, with the identical replay boundary. Measures: accuracy, cap (allowance exhausted
without closing the answer), repeated word 8-gram fraction of the reasoning, generated tokens, realized core passes
(sum over segments of depth x (replayed context + decoded tokens)) and decode-only passes. Unit = question (seeds
averaged), equal weight per question then per set; stratified bootstrap (10,000, seed 417). Contrasts: deepW - shamW
for each W, ALL_D - ALL_S. Effects are mediated through generated text after re-encoding; no equal-compute claim.
  python src/g5_stats.py -> results/phase_g/g5/*.csv, accuracy_cost.png
"""
import collections
import json
import os

import numpy as np

from g2_stats import strat_boot, wcsv
from g5_run import CAP, WINDOWS, items

OUT = "results/phase_g/g5"
DEEP = {"tml": 5, "dory": 4}
END = {"tml": "<|end_message|>", "dory": "</think>"}


def grade(it, m, text):
    from analyze import grade as g0, last_boxed
    from g_grade import grade as g1
    if END[m] not in text:
        return False
    pred = last_boxed(text.split(END[m], 1)[1])
    return bool(g0(it["dataset"], pred, it["gold"])) if it["which"] == "g0" else bool(g1(it["kind"], pred, it["gold"]))


def main():
    from c_run import sha
    from e2_stats import rep8
    os.makedirs(OUT, exist_ok=True)
    its = {it["qid"]: it for it in items()}
    rows = []
    for m, D in DEEP.items():
        ld = lambda n: {r["key"]: r for r in map(json.loads, open(f"outputs/phase_g/g5/{n}_{m}.jsonl"))} if os.path.exists(f"outputs/phase_g/g5/{n}_{m}.jsonl") else {}
        pre, s1, dd, s2 = ld("prefix"), ld("s1"), ld("dd"), ld("s2")
        if not pre:
            continue
        for p in pre.values():
            it = its[p["qid"]]
            s = p["seed"]
            k = lambda arm: sha([m, p["qid"], s, arm])
            npr = len(p["prompt_ids"])
            arms = {}
            if p["early"]:
                for arm in ["all_S", "all_D"] + [f"{x}{W}" for W in WINDOWS for x in ("deep", "sham")]:
                    arms[arm] = ([p], [(1, npr, len(p["ids"]))])
            else:
                for arm, src, dep in (("all_S", s1, 1), ("all_D", dd, D)):
                    r = src.get(k(arm))
                    if r:
                        arms[arm] = ([p, r], [(1, npr, len(p["ids"])), (dep, r["n_ctx"], r["n_gen"])])
                for W in WINDOWS:
                    for x, src, dep in (("deep", dd, D), ("sham", s1, 1)):
                        w = src.get(k(f"{x}{W}_win"))
                        if not w:
                            continue
                        segs = [(1, npr, len(p["ids"])), (dep, w["n_ctx"], w["n_gen"])]
                        if w["early"]:
                            arms[f"{x}{W}"] = ([p, w], segs)
                        else:
                            f = s2.get(k(f"{x}{W}"))
                            if f:
                                arms[f"{x}{W}"] = ([p, w, f], segs + [(1, f["n_ctx"], f["n_gen"])])
            for arm, (parts, segs) in arms.items():
                text = "".join(x["text"] for x in parts)
                reason = text.split(END[m], 1)[0]
                rows.append(dict(model=m, qid=p["qid"], dataset=it["dataset"], which=it["which"], seed=s, arm=arm,
                                 correct=float(grade(it, m, text)), cap=float(END[m] not in text and parts[-1]["finish"] == "length"),
                                 rep8=rep8("", reason), gen_tokens=sum(x[2] for x in segs),
                                 passes=sum(d * (c + n) for d, c, n in segs), decode_passes=sum(d * n for d, c, n in segs),
                                 early_prefix=p["early"]))
    out, con = [], []
    for m in DEEP:
        R = [r for r in rows if r["model"] == m]
        if not R:
            continue
        q = collections.defaultdict(lambda: collections.defaultdict(list))
        meta = {}
        for r in R:
            for meas in ("correct", "cap", "rep8", "gen_tokens", "passes", "decode_passes"):
                q[(r["qid"], meas)][r["arm"]].append(r[meas])
            meta[r["qid"]] = r["dataset"]
        qids = sorted(meta)
        for arm in sorted({r["arm"] for r in R}):
            row = dict(model=m, arm=arm)
            for meas in ("correct", "cap", "rep8", "gen_tokens", "passes", "decode_passes"):
                v = [np.mean(q[(x, meas)][arm]) for x in qids if arm in q[(x, meas)]]
                row[meas] = round(float(np.mean(v)), 4)
                row["n_q"] = len(v)
            out.append(row)
        pairs = [(f"deep{W}", f"sham{W}") for W in WINDOWS] + [("all_D", "all_S")] + [(f"deep{W}", "all_S") for W in WINDOWS]
        for a, b in pairs:
            for meas in ("correct", "cap", "rep8"):
                sub = [x for x in qids if a in q[(x, meas)] and b in q[(x, meas)]]
                if len(sub) < 5:
                    continue
                v = [np.mean(q[(x, meas)][a]) - np.mean(q[(x, meas)][b]) for x in sub]
                pt, lo, hi, p = strat_boot(v, [(meta[x],) for x in sub])
                con.append(dict(model=m, contrast=f"{a}-{b}", measure=meas, estimate=round(pt, 4), lo=round(lo, 4), hi=round(hi, 4),
                                p=round(p, 5), n_q=len(sub)))
    wcsv(f"{OUT}/arms.csv", out)
    wcsv(f"{OUT}/contrasts.csv", con)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(1, 2, figsize=(8, 3.2))
        for ax, m in zip(axs, DEEP):
            pts = [r for r in out if r["model"] == m]
            for r in pts:
                c = "#2f5f98" if r["arm"].startswith("deep") or r["arm"] == "all_D" else "#c0504d"
                ax.scatter(r["passes"] / 1000, r["correct"], color=c, s=30)
                ax.annotate(r["arm"], (r["passes"] / 1000, r["correct"]), fontsize=7, xytext=(3, 3), textcoords="offset points")
            ax.set_title(m)
            ax.set_xlabel("realized core passes (k token-passes)")
            ax.grid(alpha=.3)
        axs[0].set_ylabel("accuracy")
        fig.tight_layout()
        fig.savefig(f"{OUT}/accuracy_cost.png", dpi=150)
    except ImportError:
        pass


if __name__ == "__main__":
    main()
