"""M7 summary figure from results/phase_m/m7/effects.csv (blind; failure-penalized cost at cap 2048).
Left: arm contrasts per block and model. Right: Dory and TML dose (block C)."""
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

R = [r for r in csv.DictReader(open("results/phase_m/m7/effects.csv"))
     if r["split"] == "blind" and r["measure"] == "fp_cost@2048"]
get = lambda m, b, c: next((r for r in R if r["model"] == m and r["block"] == b and r["contrast"] == c), None)
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
rows = [(m, b, c) for m in ("dory", "tml") for b in ("B", "N", "L") for c in ("rollback_minus_native", "rollback_minus_random")]
rows += [(m, "C", c) for m in ("dory", "tml") for c in ("donor_minus_native", "fixed_next_minus_native",
                                                       "ord_rollback_minus_ord_native", "S_inject_a1.0_minus_S_random")]
lab, y = [], 0
for m, b, c in rows:
    r = get(m, b, c)
    if not r or not r["lo"]:
        continue
    e, lo, hi = float(r["estimate"]), float(r["lo"]), float(r["hi"])
    col = "#1f5fa8" if m == "dory" else "#9a9a9a"
    ax[0].errorbar(e, y, xerr=[[e - lo], [hi - e]], fmt="o", color=col, capsize=3)
    lab.append(f"{m.upper() if m == 'tml' else 'Dory'} {b}: {c.replace('_minus_', ' − ').replace('_', ' ')} (n={r['n']})")
    y += 1
ax[0].axvline(0, color="k", lw=.8)
ax[0].set_yticks(range(len(lab)), lab, fontsize=7)
ax[0].invert_yaxis()
ax[0].set_xlabel("Δ failure-penalized tokens (cap 2048), 95% cluster CI")
ax[0].set_title("M7 contrasts (blue Dory validated; grey TML diagnostic)", fontsize=9)
for m, col in (("dory", "#1f5fa8"), ("tml", "#9a9a9a")):
    xs, es, los, his = [], [], [], []
    for a, c in ((.25, "rollback_a0.25_minus_native"), (.5, "rollback_a0.5_minus_native"),
                 (.75, "rollback_a0.75_minus_native"), (1.0, "rollback_minus_native")):
        r = get(m, "C", c)
        if r and r["lo"]:
            xs.append(a); es.append(float(r["estimate"])); los.append(float(r["lo"])); his.append(float(r["hi"]))
    ax[1].errorbar(xs, es, yerr=[[e - l for e, l in zip(es, los)], [h - e for e, h in zip(es, his)]], fmt="o-",
                   color=col, capsize=3, label="Dory" if m == "dory" else "TML (diagnostic)")
ax[1].axhline(0, color="k", lw=.8)
ax[1].set_xlabel("rollback α (block C, frozen 25% subset)")
ax[1].set_ylabel("Δ tokens vs native")
ax[1].set_title("M7 dose: no dose response", fontsize=9)
ax[1].legend(fontsize=8)
fig.tight_layout()
fig.savefig("results/phase_m/m7/m7_contrasts.png", dpi=150)
print("wrote results/phase_m/m7/m7_contrasts.png")
