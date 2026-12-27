"""Phase G §G2 statistics (CPU).

Per scored condition: prediction = argmax over the four labels (vLLM labels missing from the top-4096 list count as
-inf; their share is reported); margin = log p(gold) - log p(counterfactual answer label).
Unit = base instance (both worlds averaged); equal weight per instance then per family (held-out primary).
Primary contrast per model (held-out): H(S) - H(D), H(depth) = acc(correct hint) - acc(irrelevant hint), averaged over
worlds, lengths and families; S = 1, D = 5 (TML) / 4 (Dory). 10,000 stratified (family x length) cluster bootstrap
draws over base instances, seed 417, percentile 95% CI, centered p with plus-one correction; Holm with the G4 tests
is applied in g_report.py. Also: no-hint depth gain, wrong-hint susceptibility (acc none - acc counterfactual,
and the share of predictions equal to the counterfactual answer), margins, ceiling rates (share of instances with
accuracy 1 at the given depth/condition), input-change tracking without hints (both worlds correct), and the same
contrast within difficulty strata frozen from development (dev no-hint shallow accuracy of the family x length cell:
low < .4 <= high). Natural CoT: accuracy, length and explicit midpoint mentions (mentioned / not / unknown).
  python src/g2_stats.py -> results/phase_g/g2/*.csv, depth_curves.png
"""
import collections
import csv
import json
import os
import re

import numpy as np

OUT = "results/phase_g/g2"
DEEP = {"tml": 5, "dory": 4}
DEPTHS = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4)}
LAB = "ABCD"
B, SEED = 10000, 417
CONDS = ("none", "correct", "counterfactual", "irrelevant")


def wcsv(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def strat_boot(values, strata, b=B, seed=SEED):
    """values: per-instance array; strata: per-instance stratum key. Equal weight per family (first key element).
    -> (point, lo, hi, p) with stratified resampling within each stratum."""
    values = np.asarray(values, float)
    groups = collections.defaultdict(list)
    for i, s in enumerate(strata):
        groups[s].append(i)
    fams = sorted({s[0] for s in groups})

    def stat(idx_by_group):
        per_f = collections.defaultdict(list)
        for s, idx in idx_by_group.items():
            per_f[s[0]].extend(values[idx])
        return np.mean([np.mean(per_f[f]) for f in fams])
    point = stat({s: np.array(v) for s, v in groups.items()})
    rng = np.random.default_rng(seed)
    bs = np.empty(b)
    for t in range(b):
        bs[t] = stat({s: rng.choice(v, len(v)) for s, v in groups.items()})
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = (1 + np.sum(np.abs(bs - point) >= abs(point))) / (b + 1)
    return float(point), float(lo), float(hi), float(p)


def load_scores():
    S = {}
    miss = collections.Counter()
    for m, Ps in DEPTHS.items():
        for P in Ps:
            fn = f"outputs/phase_g/g2/scores_{m}_p{P}.jsonl"
            if not os.path.exists(fn):
                continue
            for r in map(json.loads, open(fn)):
                lp = {k: (v if v is not None else -1e9) for k, v in r["lp"].items()}
                miss[(m, P)] += bool(r["missing"])
                pred = max(LAB, key=lambda k: lp[k])
                S[(m, P, r["base"], r["world"], r["cond"])] = dict(
                    acc=float(pred == r["gold"]), cfpred=float(pred == r["cf"]),
                    margin=lp[r["gold"]] - lp[r["cf"]] if r["lp"][r["gold"]] is not None and r["lp"][r["cf"]] is not None else np.nan)
    return S, miss


def main():
    os.makedirs(OUT, exist_ok=True)
    inst = {r["base"]: r for r in map(json.loads, open("outputs/phase_g/g2/instances.jsonl"))}
    S, miss = load_scores()
    rows, prim, strata_rows, ceil_rows, track = [], [], [], [], []
    # frozen difficulty strata from development: no-hint shallow accuracy per family x length cell (per model)
    diff = {}
    for m in DEPTHS:
        for fam in ("modaff", "swap", "pointer", "bool"):
            for L in (2, 4, 6, 8):
                v = [S[(m, 1, b, w, "none")]["acc"] for b, r in inst.items() if r["split"] == "dev" and r["family"] == fam
                     and r["length"] == L for w in "AB" if (m, 1, b, w, "none") in S]
                if v:
                    diff[(m, fam, L)] = "low" if np.mean(v) < .4 else "high"
    for m, Ps in DEPTHS.items():
        if not any((m, Ps[0], b, "A", "none") in S for b in inst):
            continue
        for split in ("heldout", "dev"):
            bases = [b for b, r in inst.items() if r["split"] == split and all((m, P, b, w, c) in S for P in Ps for w in "AB" for c in CONDS)]
            st_ = [(inst[b]["family"], inst[b]["length"]) for b in bases]
            for P in Ps:
                for c in CONDS:
                    for meas in ("acc", "cfpred", "margin"):
                        v = [np.nanmean([S[(m, P, b, w, c)][meas] for w in "AB"]) for b in bases]
                        pt = float(np.mean([np.mean([x for x, s in zip(v, st_) if s[0] == f]) for f in sorted({s[0] for s in st_})]))
                        rows.append(dict(model=m, split=split, depth=P, cond=c, measure=meas, value=round(pt, 4), n=len(bases)))
                    for fam in ("modaff", "swap", "pointer", "bool"):
                        for L in (2, 4, 6, 8):
                            v = [np.mean([S[(m, P, b, w, c)]["acc"] for w in "AB"]) for b, s in zip(bases, st_) if s == (fam, L)]
                            if v:
                                ceil_rows.append(dict(model=m, split=split, depth=P, cond=c, family=fam, length=L, n=len(v),
                                                      acc=round(float(np.mean(v)), 4), ceiling=round(float(np.mean([x == 1 for x in v])), 4),
                                                      floor=round(float(np.mean([x == 0 for x in v])), 4)))
                # input-change tracking without hints: both worlds correct
                v = [float(all(S[(m, P, b, w, "none")]["acc"] for w in "AB")) for b in bases]
                track.append(dict(model=m, split=split, depth=P, both_worlds_correct=round(float(np.mean(v)), 4), n=len(v)))
            Dp = DEEP[m]

            def acc(b, P, c):
                return np.mean([S[(m, P, b, w, c)]["acc"] for w in "AB"])
            contrasts = {
                "primary_hint_benefit_S_minus_D": lambda b: (acc(b, 1, "correct") - acc(b, 1, "irrelevant")) - (acc(b, Dp, "correct") - acc(b, Dp, "irrelevant")),
                "hint_benefit_S": lambda b: acc(b, 1, "correct") - acc(b, 1, "irrelevant"),
                "hint_benefit_D": lambda b: acc(b, Dp, "correct") - acc(b, Dp, "irrelevant"),
                "nohint_depth_gain": lambda b: acc(b, Dp, "none") - acc(b, 1, "none"),
                "wrong_hint_susceptibility_S": lambda b: acc(b, 1, "none") - acc(b, 1, "counterfactual"),
                "wrong_hint_susceptibility_D": lambda b: acc(b, Dp, "none") - acc(b, Dp, "counterfactual"),
                "wrong_hint_S_minus_D": lambda b: (acc(b, 1, "none") - acc(b, 1, "counterfactual")) - (acc(b, Dp, "none") - acc(b, Dp, "counterfactual")),
                "irrelevant_vs_none_S": lambda b: acc(b, 1, "irrelevant") - acc(b, 1, "none"),
                "irrelevant_vs_none_D": lambda b: acc(b, Dp, "irrelevant") - acc(b, Dp, "none"),
            }
            for name, f in contrasts.items():
                v = [f(b) for b in bases]
                pt, lo, hi, p = strat_boot(v, st_)
                prim.append(dict(model=m, split=split, contrast=name, S=1, D=Dp, estimate=round(pt, 4), lo=round(lo, 4),
                                 hi=round(hi, 4), p=round(p, 5), n=len(bases)))
                if name == "primary_hint_benefit_S_minus_D":
                    for lev in ("low", "high"):
                        idx = [i for i, b in enumerate(bases) if diff.get((m, inst[b]["family"], inst[b]["length"])) == lev]
                        if len(idx) > 10:
                            pt, lo, hi, p = strat_boot([v[i] for i in idx], [st_[i] for i in idx])
                            strata_rows.append(dict(model=m, split=split, stratum=lev, estimate=round(pt, 4), lo=round(lo, 4),
                                                    hi=round(hi, 4), p=round(p, 5), n=len(idx)))
    # direct model comparison on shared ids (held-out primary contrast)
    wcsv(f"{OUT}/conditions.csv", rows)
    wcsv(f"{OUT}/contrasts.csv", prim)
    wcsv(f"{OUT}/difficulty_strata.csv", strata_rows)
    wcsv(f"{OUT}/cells.csv", ceil_rows)
    wcsv(f"{OUT}/tracking.csv", track)
    wcsv(f"{OUT}/missing_labels.csv", [dict(model=k[0], depth=k[1], rows_with_missing_label=v) for k, v in sorted(miss.items())])
    cot()
    plot(rows)


def mid_mention(fam, text, r):
    W = r["worlds"]["A"]
    mid = W["mid"]
    L = r["length"]
    if fam in ("modaff", "pointer"):
        return "mentioned" if re.search(rf"(?<![\w.]){re.escape(mid)}(?![\w.])", text) else "not_mentioned"
    if fam == "swap":
        objs = [x.split(": ")[1] for x in mid.split(", ")]
        pat = r".{0,40}".join(re.escape(o) for o in objs)
        return "mentioned" if re.search(pat, text, re.S) else "unknown"
    name = re.search(r"The value of (\w+) is", W["hints"]["correct"]).group(1)
    # conditional restatements of the rules ("if x is true ...", "when x is false") are not mentions of the state
    m_ = re.findall(rf"(?<!if )(?<!If )(?<!when )(?<!When )(?<!whether )(?<!then )(?<!Then )\b{name}\b\s*(?:is|=|:)\s*(true|false|True|False|T|F)\b", text)
    if not m_:
        return "unknown"
    return "mentioned" if m_[-1].lower().startswith(mid[0]) else "contradicted"


def cot():
    from g_grade import extract, grade
    inst = {r["base"]: r for r in map(json.loads, open("outputs/phase_g/g2/instances.jsonl"))}
    rows = []
    for m, Dp in DEEP.items():
        for P in (1, Dp):
            fn = f"outputs/phase_g/g2/cot_{m}_p{P}.jsonl"
            if not os.path.exists(fn):
                continue
            g = collections.defaultdict(list)
            for r in map(json.loads, open(fn)):
                pred = extract(m, r["out"])
                ok = grade("mc", pred, r["gold"], 4)
                reason = r["out"].split({"tml": "<|end_message|>", "dory": "</think>"}[m], 1)[0]
                mm = mid_mention(r["family"], reason, inst[r["base"]])
                g[(r["family"], r["length"])].append((ok, r["n_reason"], mm, r["finish"] == "length"))
                g[("_all", 0)].append((ok, r["n_reason"], mm, r["finish"] == "length"))
            for (fam, L), v in sorted(g.items()):
                c = collections.Counter(x[2] for x in v)
                rows.append(dict(model=m, depth=P, family=fam, length=L, n=len(v), acc=round(np.mean([x[0] for x in v]), 4),
                                 reason_tokens=round(np.mean([x[1] for x in v]), 1), cap=round(np.mean([x[3] for x in v]), 4),
                                 **{f"mid_{k}": round(c[k] / len(v), 4) for k in ("mentioned", "not_mentioned", "unknown", "contradicted")}))
    wcsv(f"{OUT}/cot.csv", rows)


def plot(rows):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    col = {"none": "#7f7f7f", "correct": "#2f5f98", "counterfactual": "#c0504d", "irrelevant": "#d4a017"}
    fig, axs = plt.subplots(1, 2, figsize=(8, 3.2), sharey=True)
    for ax, m in zip(axs, DEEP):
        for c in CONDS:
            pts = sorted((r["depth"], r["value"]) for r in rows if r["model"] == m and r["split"] == "heldout" and r["cond"] == c and r["measure"] == "acc")
            if pts:
                ax.plot(*zip(*pts), marker="o", lw=2, ms=5, color=col[c], label=c)
        ax.set_title(m)
        ax.set_xlabel("loop depth")
        ax.axhline(.25, color="#bbb", lw=1, ls=":")
        ax.grid(alpha=.3)
    axs[0].set_ylabel("4-way accuracy (held-out)")
    axs[1].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{OUT}/depth_curves.png", dpi=150)


if __name__ == "__main__":
    main()
