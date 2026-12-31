"""Phase N5 figures from results/phase_n/n5/effects.csv (CPU):
  n5_core.png  per model: rollback32 - random32, rollback32 - native, random32 - native (fp suffix tokens @2048, 95% CI)
  n5_dose.png  per model: dose curve of rollback vs matched random (failure-penalized cost and success@2048 vs number
               of consecutive edited sites 1 / 8 / 32 / 128; native level as a band; 32 from block core)
  .venv/bin/python src/n5_fig.py
"""
import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES5 = "results/phase_n/n5"
C_ROLL, C_RAND, C_NAT = "#1f6fb4", "#d9822b", "#555555"


def rows():
    p = f"{RES5}/effects.csv"
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def pick(R, m, blk, meas, con, split="blind", sample="all"):
    for r in R:
        if (r["model"], r["block"], r["split"], r.get("sample", "all"), r["measure"], r["contrast"]) == (m, blk, split, sample, meas, con):
            return r
    return None


def main():
    R = rows()
    models = sorted({r["model"] for r in R if r["block"] == "core"})
    if not models:
        print("[n5 fig] no core rows yet")
        return
    split = "blind" if any(r["split"] == "blind" and r["block"] == "core" for r in R) else "dev"
    fig, axs = plt.subplots(1, len(models), figsize=(4.2 * len(models), 3.4), squeeze=False)
    for ax, m in zip(axs[0], models):
        cons = [("rollback32_minus_random32", "rollback − random", C_ROLL), ("rollback32_minus_native", "rollback − native", C_ROLL),
                ("random32_minus_native", "random − native", C_RAND), ("identity_minus_native", "identity − native", C_NAT)]
        for i, (c, lab, col) in enumerate(cons):
            r = pick(R, m, "core", "fp_suffix_tokens@2048", c, split)
            if r and f(r["estimate"]) is not None:
                e, lo, hi = f(r["estimate"]), f(r["lo"]), f(r["hi"])
                ax.errorbar([e], [i], xerr=[[e - (lo if lo is not None else e)], [(hi if hi is not None else e) - e]],
                            fmt="o", color=col, capsize=3)
                ax.text(e, i + .22, f"{e:+.1f} (n={r['n']}, p={r['p']})", ha="center", fontsize=7)
        ax.axvline(0, color="#999", lw=.8)
        ax.set_yticks(range(len(cons)), [c[1] for c in cons], fontsize=8)
        ax.set_title(f"{m}: 32-site edit ({split})", fontsize=9)
        ax.set_xlabel("Δ suffix tokens to correct finish (fail = 2048)", fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{RES5}/n5_core.png", dpi=150)
    dm = sorted({r["model"] for r in R if r["block"] == "dose"})
    if dm:
        fig, axs = plt.subplots(2, len(dm), figsize=(4.4 * len(dm), 6), squeeze=False)
        for j, m in enumerate(dm):
            sp = "blind" if any(r["model"] == m and r["block"] == "dose" and r["split"] == "blind" for r in R) else "dev"
            for i, meas in enumerate(("fp_suffix_tokens@2048", "success@2048")):
                ax = axs[i][j]
                for kind, col in (("rollback", C_ROLL), ("random", C_RAND)):
                    xs, ys, lo, hi = [], [], [], []
                    for k in (1, 8, 32, 128):
                        r = pick(R, m, "core" if k == 32 else "dose", meas, f"{kind}{k}_minus_native", sp)
                        if r and f(r["estimate"]) is not None:
                            xs.append(k)
                            ys.append(f(r["estimate"]))
                            lo.append(f(r["lo"]) if f(r["lo"]) is not None else ys[-1])
                            hi.append(f(r["hi"]) if f(r["hi"]) is not None else ys[-1])
                    if xs:
                        ax.plot(xs, ys, "o-", color=col, label=f"{kind} − native")
                        ax.fill_between(xs, lo, hi, color=col, alpha=.15)
                ax.axhline(0, color=C_NAT, lw=.8, label="native")
                ax.set_xscale("log", base=2)
                ax.set_xticks([1, 8, 32, 128], ["1", "8", "32", "128"])
                ax.set_xlabel("consecutive edited sites", fontsize=8)
                ax.set_ylabel(("Δ cost (tokens)" if i == 0 else "Δ success@2048"), fontsize=8)
                ax.set_title(f"{m} dose ({sp})", fontsize=9)
                ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(f"{RES5}/n5_dose.png", dpi=150)
    print("[n5 fig] wrote", [p for p in ("n5_core.png", "n5_dose.png") if os.path.exists(f"{RES5}/{p}")])


if __name__ == "__main__":
    main()
