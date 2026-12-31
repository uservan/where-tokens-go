"""N0 figures (paper quality, static PNG + PDF) from results/phase_n/n0/*.csv.

Forest plots: point = estimate, line = 95% cluster-bootstrap CI, dashed zero line. Colors are the validated
categorical slots 1-3 (blue, orange, aqua) in fixed order; identity is also carried by marker shape and a legend.
  n0_l1_lodo         L1 writer effect at 1,024 (blind): overall, by set, leave-one-dataset-out; full vs answer-free
  n0_l1_decomposition completion-strata components of the writer gain by set (blind)
  n0_m0_lodo         M0 matched JS-motion Spearman (natural): overall, LODO, LODomain; legacy statistic for contrast
  n0_m7_cells        M7 rollback contrasts by family x length (block B blind, failure-penalized cost @2,048)
"""
import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES = "results/phase_n/n0"
C = ["#257de0", "#f47230", "#00b894"]
MK = ["o", "s", "D"]
TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": TXT2, "axes.labelcolor": TXT, "xtick.color": TXT2,
                     "ytick.color": TXT, "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 200,
                     "font.family": "DejaVu Sans"})


def rd(n):
    p = f"{RES}/{n}.csv"
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def forest(ax, labels, series, xlabel, title):
    """series: list of (name, [row or None per label]); rows have estimate / lo / hi."""
    n = len(labels)
    k = len(series)
    off = [(i - (k - 1) / 2) * 0.26 for i in range(k)]
    for si, (name, rows) in enumerate(series):
        for li, r in enumerate(rows):
            if not r or f(r.get("estimate")) is None:
                continue
            y = n - 1 - li + off[si]
            lo, hi = f(r.get("lo")), f(r.get("hi"))
            if lo is not None and hi is not None:
                ax.plot([lo, hi], [y, y], color=C[si], lw=2, solid_capstyle="round", zorder=2)
            ax.plot(f(r["estimate"]), y, MK[si], color=C[si], ms=6, mec="white", mew=1.2, zorder=3,
                    label=name if li == next(i for i, x in enumerate(rows) if x) else None)
    ax.axvline(0, color=TXT2, lw=1, ls="--", zorder=1)
    ax.set_yticks(range(n))
    ax.set_yticklabels(labels[::-1])
    ax.set_ylim(-0.7, n - 0.3)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel(xlabel)
    ax.set_title(title, loc="left", color=TXT, fontsize=10)


def save(fig, name):
    ax0 = fig.axes[0]
    h, l = ax0.get_legend_handles_labels()
    if h:
        fig.legend(h, l, loc="lower center", ncol=len(h), frameon=False, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(f"{RES}/{name}.png", facecolor="white")
    fig.savefig(f"{RES}/{name}.pdf", facecolor="white")
    plt.close(fig)


def fig_l1():
    lo = [r for r in rd("l1_lodo") if r["split"] == "blind"]
    if not lo:
        return
    models = [m for m in ("tml", "dory") if any(r["model"] == m for r in lo)]
    fig, axs = plt.subplots(1, len(models), figsize=(5.2 * len(models), 4.2), squeeze=False)
    for ax, m in zip(axs[0], models):
        sets = sorted({r["set"] for r in lo if r["model"] == m and r["view"] == "by_set"})
        labels = ["all sets"] + sets + [f"without {s}" for s in sets]
        ser = []
        for pi, (pol, name) in enumerate((("full", "full policy"), ("both_live_noans", "both live, no explicit answer"))):
            g = lambda **kw: next((r for r in lo if r["model"] == m and r["policy"] == pol and
                                  all(r.get(k) == v for k, v in kw.items())), None)
            ser.append((name, [g(view="overall")] + [g(view="by_set", set=s) for s in sets] +
                        [g(view="LODO", left_out=s) for s in sets]))
        forest(ax, labels, ser, "D writer − S writer, P(correct by 1,024 tokens)",
               f"L1 writer effect, {m.upper() if m == 'tml' else m.capitalize()} (blind)")
    save(fig, "n0_l1_lodo")


def fig_dec():
    dec = [r for r in rd("l1_decomposition") if r["split"] == "blind"]
    if not dec:
        return
    models = [m for m in ("tml", "dory") if any(r["model"] == m for r in dec)]
    fig, axs = plt.subplots(1, len(models), figsize=(5.2 * len(models), 3.6), squeeze=False)
    for ax, m in zip(axs[0], models):
        sets = sorted({r["set"] for r in dec if r["model"] == m and r["view"] == "by_set"})
        labels = ["all sets"] + sets
        ser = []
        for comp, name in (("both_finished", "both writers finished by the cut"), ("one_finished", "one finished"),
                           ("both_live", "both still reasoning")):
            g = lambda **kw: next((r for r in dec if r["model"] == m and r["component"] == comp and
                                  all(r.get(k) == v for k, v in kw.items())), None)
            ser.append((name, [g(view="overall")] + [g(view="by_set", set=s) for s in sets]))
        forest(ax, labels, ser, "contribution to the writer gain at 1,024 (components sum to the total)",
               f"Writer gain by completion stratum, {m.upper() if m == 'tml' else m.capitalize()}")
    save(fig, "n0_l1_decomposition")


def fig_m0():
    lo = [r for r in rd("m0_lodo") if r["kind"] == "natural"]
    if not lo:
        return
    models = [m for m in ("tml", "dory", "ouro") if any(r["model"] == m for r in lo)]
    fig, axs = plt.subplots(1, len(models), figsize=(4.4 * len(models), 6.2), squeeze=False)
    for ax, m in zip(axs[0], models):
        lods = sorted({r["left_out"] for r in lo if r["model"] == m and r["view"] == "LODO"})
        dms = sorted({r["left_out"] for r in lo if r["model"] == m and r["view"] == "LODomain"})
        labels = ["all (domain-weighted)"] + [f"without {d}" for d in lods] + [f"without {d} domain" for d in dms]
        ser = []
        for meas, name in (("sp_final_cosdist_SD", "matched interval (final S vs D)"),
                           ("legacy_spearman_lastpass", "legacy last-pass (cross-interval)")):
            g = lambda **kw: next((r for r in lo if r["model"] == m and r["measure"] == meas and
                                  all(r.get(k) == v for k, v in kw.items())), None)
            ser.append((name, [g(view="overall")] + [g(view="LODO", left_out=d) for d in lods] +
                        [g(view="LODomain", left_out=d) for d in dms]))
        tag = {"tml": "TML (diagnostic runtime)", "dory": "Dory", "ouro": "Ouro (exploratory)"}[m]
        forest(ax, labels, ser, "Spearman(JS, state motion), question mean", f"M0, {tag}")
    save(fig, "n0_m0_lodo")


def fig_m7():
    rows = [r for r in rd("m7_by_cell_seed_cap") if r["block"] == "B" and r["split"] == "blind" and
            r["measure"] == "fp_cost@2048" and r["seed"] == "both (mean)"]
    if not rows:
        return
    models = [m for m in ("dory", "tml") if any(r["model"] == m for r in rows)]
    fig, axs = plt.subplots(1, len(models), figsize=(4.8 * len(models), 6.0), squeeze=False)
    for ax, m in zip(axs[0], models):
        cells = sorted({r["set"] for r in rows if r["model"] == m and r["view"] == "by_set"},
                       key=lambda s: (s.split("_")[0], int(s.split("_")[1]) if s.split("_")[-1].isdigit() else 0))
        labels = ["all cells"] + [c.replace("_", ", L") for c in cells]
        ser = []
        for c, name in (("rollback_minus_random", "rollback − random"), ("rollback_minus_native", "rollback − native"),
                        ("random_minus_native", "random − native")):
            g = lambda **kw: next((r for r in rows if r["model"] == m and r["contrast"] == c and
                                  all(r.get(k) == v for k, v in kw.items())), None)
            ser.append((name, [g(view="overall")] + [g(view="by_set", set=s) for s in cells]))
        forest(ax, labels, ser, "Δ suffix tokens to correct (failures = 2,048)",
               "M7 block B, " + ("Dory" if m == "dory" else "TML (diagnostic)"))
    save(fig, "n0_m7_cells")


def main():
    for fn in (fig_l1, fig_dec, fig_m0, fig_m7):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            print(f"[n0 fig] {fn.__name__} failed: {e!r}")
    print("[n0 fig] done")


if __name__ == "__main__":
    main()
