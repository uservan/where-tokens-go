"""Figures for the expanded Phase C (results/prob_v3) and D2 (results/phase_d/d2).

  python src/v3_figures.py --c results/prob_v3 --d2 results/phase_d/d2
v3_c2_stop_{m}.png     deep-minus-shallow stop-marker log-prob by site, per dataset; series = source trace depth
v3_c1_ready_{m}.png    deep-minus-shallow answer readiness (MC gold margin / closed-gold seq lp) by site
v3_stop_opportunity.png log p_stop(candidate-answer boundary) - log p_stop(matched nonfinal boundary), both depths
d2_remaining.png       deep-minus-shallow remaining reasoning tokens by prefix fraction / absolute offset
d2_accuracy.png        continuation accuracy at both depths by prefix fraction
"""
import argparse
import csv
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from force_answer import DEEP
from tf_figures import C, GRID, INK, INK2

DSS = ["math500", "gpqa", "gsm8k", "olympiad", "mmlupro", "aime"]
DSL = {"math500": "MATH-500", "gpqa": "GPQA", "gsm8k": "GSM8K", "olympiad": "OlympiadBench", "mmlupro": "MMLU-Pro",
       "aime": "AIME"}
CS = ["frac_0", "frac_25", "frac_50", "frac_75", "frac_90", "end"]
CSL = ["0", "25", "50", "75", "90", "end"]
MODEL = {"tml": "TML (1 vs 5 passes)", "dory": "Dory (1 vs 4 loops)"}


def rows(path):
    if not os.path.exists(path):
        return []
    out = []
    for r in csv.DictReader(open(path)):
        for c in ("value", "lo", "hi"):
            r[c] = float(r[c]) if r[c] not in ("", "nan") else math.nan
        out.append(r)
    return out


def style(ax, title):
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_title(title, color=INK, loc="left", fontsize=9)


def series(ax, xs, pts, color, label, dx):
    x = [i + dx for i, p in enumerate(pts) if p]
    y = [p[0] for p in pts if p]
    lo = [p[0] - p[1] for p in pts if p]
    hi = [p[2] - p[0] for p in pts if p]
    ax.errorbar(x, y, yerr=[lo, hi], color=color, marker="o", ms=4, lw=2, capsize=2, label=label)
    ax.set_xticks(range(len(xs)))
    ax.set_xticklabels(xs)


def c_panels(R, m, metric_of, ylabel, fname, out):
    fig, axs = plt.subplots(2, 3, figsize=(11, 5.6), sharex=True)
    for ax, ds in zip(axs.flat, DSS):
        met = metric_of(ds)
        for src, col, dx in ((1, C["1"], -0.08), (DEEP[m], C["D"], 0.08)):
            pts = []
            for s in CS:
                r = next((r for r in R if r["model"] == m and r["dataset"] == ds and r["src"] == str(src) and
                          r["population"] == "all" and r["site"] == s and r["metric"] == met), None)
                pts.append((r["value"], r["lo"], r["hi"]) if r and not math.isnan(r["value"]) else None)
            if any(pts):
                series(ax, CSL, pts, col, f"source trace: {src} pass{'es' if src > 1 else ''}", dx)
        style(ax, DSL[ds])
    axs[0, 0].set_ylabel(ylabel)
    axs[1, 0].set_ylabel(ylabel)
    for ax in axs[1]:
        ax.set_xlabel("prefix site (% of source reasoning)")
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper right", frameon=False, ncol=2)
    fig.suptitle(f"{MODEL[m]}: {ylabel}", x=0.01, ha="left", color=INK, fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(f"{out}/{fname}", dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--c", default="results/prob_v3")
    ap.add_argument("--d2", default="results/phase_d/d2")
    a = ap.parse_args()
    S, Rd = rows(f"{a.c}/stopping.csv"), rows(f"{a.c}/readiness.csv")
    for m in ("tml", "dory"):
        if S:
            c_panels(S, m, lambda ds: "dlogp_D_minus_1", "Δ log p(stop), deep − shallow", f"v3_c2_stop_{m}.png", a.c)
        if Rd:
            c_panels(Rd, m, lambda ds: "gold_margin_gap" if ds in ("gpqa", "mmlupro") else "gold_seq_lp_gap",
                     "readiness gap, deep − shallow (nats)", f"v3_c1_ready_{m}.png", a.c)
    O = rows(f"{a.c}/stop_opportunity.csv")
    if O:
        fig, axs = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
        for ax, m in zip(axs, ("tml", "dory")):
            for met, col, dx, lab in (("logp_stop_1_diff", C["1"], -0.1, "1 pass"), ("logp_stop_D_diff", C["D"], 0.1, "deep")):
                pts = []
                for ds in DSS:
                    r = next((r for r in O if r["model"] == m and r["dataset"] == ds and r["src"] == "1" and r["population"] == "all"
                              and r["contrast"] == "cand1_minus_nonfinal" and r["metric"] == met), None)
                    pts.append((r["value"], r["lo"], r["hi"]) if r and not math.isnan(r["value"]) else None)
                if any(pts):
                    series(ax, [DSL[d] for d in DSS], pts, col, lab, dx)
            style(ax, f"{MODEL[m]} (shallow source)")
            ax.tick_params(axis="x", labelrotation=30)
        axs[0].set_ylabel("log p(stop): candidate-answer − nonfinal boundary")
        axs[0].legend(frameon=False)
        fig.tight_layout()
        fig.savefig(f"{a.c}/v3_stop_opportunity.png", dpi=150)
        plt.close(fig)
    P = rows(f"{a.d2}/d2_paired.csv")
    if P:
        cells = sorted({(r["model"], r["dataset"]) for r in P}, key=lambda x: (x[0] != "tml", DSS.index(x[1])))
        fr = ["frac_0", "frac_10", "frac_25", "frac_50", "frac_75", "frac_90"]
        off = ["off_128", "off_512", "off_1024"]
        for fname, metric, stat, ylab in (("d2_remaining.png", "rem_reason", "deep_minus_shallow", "Δ remaining reasoning tokens (deep − shallow cont.)"),
                                          ("d2_accuracy.png", "correct", None, "continuation accuracy")):
            fig, axs = plt.subplots(len(cells), 2, figsize=(10, 2.8 * len(cells)), squeeze=False,
                                    gridspec_kw={"width_ratios": [2, 1]})
            for i, (m, ds) in enumerate(cells):
                for j, sites in enumerate((fr, off)):
                    ax = axs[i, j]
                    for src, col, dx in ((1, C["1"], -0.08), (DEEP[m], C["D"], 0.08)):
                        if stat:
                            pts = []
                            for s in sites:
                                r = next((r for r in P if r["model"] == m and r["dataset"] == ds and r["src_passes"] == str(src)
                                          and r["site"] == s and r["population"] == "all" and r["metric"] == metric and r["stat"] == stat), None)
                                pts.append((r["value"], r["lo"], r["hi"]) if r else None)
                            if any(pts):
                                series(ax, [s.split("_")[1] for s in sites], pts, col, ("shallow-source prefix" if src == 1 else "deep-source prefix"), dx)
                        else:
                            for st, ls, ddx in (("shallow", "--", -0.04), ("deep", "-", 0.04)):
                                pts = []
                                for s in sites:
                                    r = next((r for r in P if r["model"] == m and r["dataset"] == ds and r["src_passes"] == str(src)
                                              and r["site"] == s and r["population"] == "all" and r["metric"] == metric and r["stat"] == st), None)
                                    pts.append((r["value"], r["lo"], r["hi"]) if r else None)
                                if any(pts):
                                    series(ax, [s.split("_")[1] for s in sites], pts, col, f"{'shallow' if src == 1 else 'deep'}-source prefix, {st} cont.", dx + ddx)
                                    ax.lines[-1].set_linestyle(ls)
                    style(ax, f"{MODEL[m]} · {DSL[ds]} · {'fraction (%)' if j == 0 else 'offset (tokens)'}")
                    if not stat:
                        ax.axhline(0, color="none")
                axs[i, 0].set_ylabel(ylab if i == 0 else "")
            h, l = axs[0, 0].get_legend_handles_labels()
            fig.legend(h, l, loc="upper right", frameon=False, ncol=4)
            fig.tight_layout(rect=(0, 0, 1, 0.97))
            fig.savefig(f"{a.d2}/{fname}", dpi=150)
            plt.close(fig)
    print("[v3_figures] done")


if __name__ == "__main__":
    main()
