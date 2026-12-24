"""Three figures for the paired-score report (docs/probability-analysis.md B3).

  python src/tf_figures.py --dir outputs/prob_v1 --model tml
"""
import argparse
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from force_answer import DEEP

C = {"1": "#257de0", "D": "#f47230"}          # validated categorical slots 1-2 (dataviz default palette)
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
BEHAV = ["Read", "Analyze", "Plan", "Implement", "Explore", "Verify", "Monitor", "Answer"]
DSS = ["math500", "gpqa"]
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False})


def rows(path):
    return [r for r in csv.DictReader(open(path)) if r["split"] == "all"]


def style(ax):
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def src_label(tp, D):
    return "1-loop text" if tp == "1" else f"{D}-loop text"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--model", required=True)
    a = ap.parse_args()
    m, D = a.model, DEEP[a.model]
    srcs = [("1", "1"), (str(D), "D")]

    # Fig 1: disproportionate movement by behavior
    R = [r for r in rows(f"{a.dir}/behavior_delta_{m}.csv") if r["metric"] == "abs_share_ratio"]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.2), sharey=True)
    for ax, ds in zip(axs, DSS):
        for j, (tp, ck) in enumerate(srcs):
            pts = {r["behavior"]: r for r in R if r["dataset"] == ds and r["source_passes"] == tp}
            xs = [i + (j - 0.5) * 0.25 for i, b in enumerate(BEHAV) if b in pts]
            v = [float(pts[b]["value"]) for b in BEHAV if b in pts]
            lo = [float(pts[b]["value"]) - float(pts[b]["lo"]) for b in BEHAV if b in pts]
            hi = [float(pts[b]["hi"]) - float(pts[b]["value"]) for b in BEHAV if b in pts]
            ax.errorbar(xs, v, yerr=[lo, hi], fmt="o", ms=5, color=C[ck], ecolor=C[ck], elinewidth=1.5, capsize=0,
                        label=src_label(tp, D), mec="white", mew=1)
        ax.axhline(1, color=INK2, lw=1, ls="--")
        ax.set_xticks(range(len(BEHAV)))
        ax.set_xticklabels(BEHAV, rotation=35, ha="right")
        ax.set_title(f"{m.upper()} · {ds}", color=INK, loc="left", fontsize=10)
        style(ax)
    axs[0].set_ylabel("share of |Δ| ÷ share of tokens")
    axs[0].legend(frameon=False, loc="upper left")
    axs[1].text(-0.3, 1.02, "proportional", color=INK2, ha="left", va="bottom", fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{a.dir}/fig1_behavior_share_{m}.png", dpi=200)

    # Fig 2: delta profile around transitions into Explore / Verify
    R = [r for r in rows(f"{a.dir}/boundary_delta_{m}.csv") if r["metric"] == "profile_delta"]
    fig, axs = plt.subplots(2, 2, figsize=(9, 5.2), sharex=True)
    for i, tgt in enumerate(["Explore", "Verify"]):
        for k, ds in enumerate(DSS):
            ax = axs[i, k]
            for tp, ck in srcs:
                pts = sorted(((int(r["offset"]), float(r["value"]), float(r["lo"]), float(r["hi"])) for r in R
                              if r["dataset"] == ds and r["source_passes"] == tp and r["target"] == tgt))
                if not pts:
                    continue
                x, v, lo, hi = zip(*pts)
                ax.fill_between(x, lo, hi, color=C[ck], alpha=0.18, lw=0)
                ax.plot(x, v, color=C[ck], lw=2, label=src_label(tp, D))
            ax.axvline(0, color=INK2, lw=1, ls="--")
            ax.axhline(0, color=GRID, lw=1)
            ax.set_title(f"{ds} · into {tgt}", color=INK, loc="left", fontsize=10)
            style(ax)
    for ax in axs[1]:
        ax.set_xlabel("token offset from episode start")
    for ax in axs[:, 0]:
        ax.set_ylabel(f"Δ = log p{D} − log p1")
    axs[0, 0].legend(frameon=False, loc="lower left")
    fig.tight_layout()
    fig.savefig(f"{a.dir}/fig2_boundary_profile_{m}.png", dpi=200)

    # Fig 3: answer log-likelihood gap by reasoning fraction
    R = rows(f"{a.dir}/answer_curve_{m}.csv")
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.2), sharey=True)
    for ax, ds in zip(axs, DSS):
        for tp, ck in srcs:
            pts = sorted((float(r["frac"]), float(r["value"]), float(r["lo"]), float(r["hi"])) for r in R
                         if r["dataset"] == ds and r["source_passes"] == tp and r["metric"] == "gap_D_minus_1")
            if not pts:
                continue
            x, v, lo, hi = zip(*pts)
            ax.fill_between(x, lo, hi, color=C[ck], alpha=0.18, lw=0)
            ax.plot(x, v, color=C[ck], lw=2, marker="o", ms=4, mec="white", label=src_label(tp, D))
        ax.axhline(0, color=INK2, lw=1, ls="--")
        ax.set_xlabel("fraction of source reasoning shown")
        ax.set_title(f"{m.upper()} · {ds}", color=INK, loc="left", fontsize=10)
        style(ax)
    axs[0].set_ylabel(f"answer log p{D} − log p1")
    axs[0].legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(f"{a.dir}/fig3_answer_gap_{m}.png", dpi=200)
    print("figures written")


if __name__ == "__main__":
    main()
