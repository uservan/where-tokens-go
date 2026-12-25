"""Phase C figures from results/prob_v2/*.csv.

  python src/c_figures.py --dir results/prob_v2
c1_readiness.png  answer readiness by prefix site, 1-loop vs deep (GPQA gold margin, MATH gold log-prob)
c1_forced_acc.png forced-answer accuracy by site
c2_stopping.png   stop-marker log-prob difference (deep - 1) by site
c3_actions.png    first-action shares of fresh continuations, 1-loop vs deep, per C3 site
"""
import argparse
import csv
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from force_answer import DEEP
from tf_figures import BEHAV, C, GRID, INK, INK2

SITES = ["frac_0", "frac_25", "frac_50", "frac_75", "frac_90", "end"]
XL = ["0%", "25%", "50%", "75%", "90%", "end"]
C3 = ["explore_onset", "control_matched", "control_epstart"]
C3L = {"explore_onset": "Explore onset", "control_matched": "matched control", "control_epstart": "other episode start"}
PANELS = [("tml", "math500"), ("tml", "gpqa"), ("dory", "math500"), ("dory", "gpqa")]


def load(path):
    out = {}
    for r in csv.DictReader(open(path)):
        k = tuple(r[c] for c in ("model", "dataset", "site", "outcome", "metric") if c in r)
        out[k] = tuple(float(r[c]) if r[c] not in ("", "nan") else math.nan for c in ("value", "lo", "hi"))
    return out


def style(ax, title):
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, color=INK, loc="left", fontsize=10)


def pair_plot(R, metric_of, ylabel, fname, out):
    fig, axs = plt.subplots(1, 4, figsize=(13, 3.2))
    for ax, (m, ds) in zip(axs, PANELS):
        met = metric_of(ds)
        note = ""
        if all(math.isnan(R.get((m, ds, st, f"{met}_1"), (math.nan,))[0]) for st in SITES) and \
                any(k[:2] == (m, ds) and k[-1] == f"{met}_open_1" for k in R):
            met, note = met + "_open", " (open gold, pending)"
        for s, lab in (("1", "1 loop"), ("D", f"{DEEP[m]} loops")):
            v = [R.get((m, ds, st, f"{met}_{s}"), (math.nan,) * 3) for st in SITES]
            x = [i + (-0.08 if s == "1" else 0.08) for i in range(len(SITES))]
            ax.errorbar(x, [t[0] for t in v], yerr=[[t[0] - t[1] for t in v], [t[2] - t[0] for t in v]], fmt="-o",
                        ms=5, lw=2, color=C[s], elinewidth=1.2, capsize=0, mec="white", label=lab)
        ax.set_xticks(range(len(SITES)), XL)
        style(ax, f"{m.upper()} · {ds}{note}")
        ax.set_ylabel(ylabel(ds), color=INK2)
        ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(f"{out}/{fname}", dpi=160)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="results/prob_v2")
    a = ap.parse_args()
    R = load(f"{a.dir}/readiness.csv")
    pair_plot(R, lambda ds: "gold_margin" if ds == "gpqa" else "gold_seq_lp",
              lambda ds: "gold − best other (nats)" if ds == "gpqa" else "log p(gold answer)", "c1_readiness.png", a.dir)
    pair_plot(R, lambda ds: "forced_acc", lambda ds: "forced-answer accuracy", "c1_forced_acc.png", a.dir)

    S = load(f"{a.dir}/stopping.csv")
    fig, axs = plt.subplots(1, 4, figsize=(13, 3.2), sharey=True)
    for ax, (m, ds) in zip(axs, PANELS):
        v = [S.get((m, ds, st, "dlogp_D_minus_1"), (math.nan,) * 3) for st in SITES]
        ax.errorbar(range(len(SITES)), [t[0] for t in v], yerr=[[t[0] - t[1] for t in v], [t[2] - t[0] for t in v]],
                    fmt="-o", ms=5, lw=2, color=C["D"], elinewidth=1.2, capsize=0, mec="white")
        ax.axhline(0, color=INK2, lw=1, ls="--")
        e1, eD = S.get((m, ds, "end", "p_stop_1")), S.get((m, ds, "end", "p_stop_D"))
        if e1 and eD:
            ax.text(len(SITES) - 1, 0.25, f"p_stop@end\n{e1[0]:.2f} → {eD[0]:.2f}", ha="center", va="bottom", fontsize=7.5,
                    color=INK2)
        ax.set_xticks(range(len(SITES)), XL)
        style(ax, f"{m.upper()} · {ds}")
    axs[0].set_ylabel(f"Δ log p(end-of-thinking)\n(deep − 1 loop)", color=INK2)
    fig.tight_layout()
    fig.savefig(f"{a.dir}/c2_stopping.png", dpi=160)
    plt.close(fig)

    N = load(f"{a.dir}/next_action.csv")
    if not any(not math.isnan(v[0]) for k, v in N.items() if k[4] == "rate_1_pp"):
        print("[c_figures] no C3 labels yet; skipped c3_actions.png")
        return
    fig, axs = plt.subplots(4, 3, figsize=(12, 11), sharex=True)
    y = range(len(BEHAV))
    for r, (m, ds) in enumerate(PANELS):
        for c, site in enumerate(C3):
            ax = axs[r][c]
            for s, off, lab in (("1", -0.2, "1 loop"), ("D", 0.2, f"{DEEP[m]} loops")):
                v = [N.get((m, ds, site, b, f"rate_{s}_pp"), (math.nan,) * 3) for b in BEHAV]
                ax.barh([i + off for i in y], [t[0] for t in v], height=0.38, color=C[s], label=lab,
                        xerr=[[t[0] - t[1] for t in v], [t[2] - t[0] for t in v]], error_kw=dict(ecolor=INK2, lw=0.8))
            ax.set_yticks(list(y), BEHAV if c == 0 else [""] * len(BEHAV))
            ax.invert_yaxis()
            ax.grid(axis="x", color=GRID, lw=0.8)
            ax.set_axisbelow(True)
            ax.set_title(f"{m.upper()} · {ds} · {C3L[site]}", color=INK, loc="left", fontsize=9)
            if r == 3:
                ax.set_xlabel("first action of continuation (%)", color=INK2)
        axs[r][0].legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(f"{a.dir}/c3_actions.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    main()
