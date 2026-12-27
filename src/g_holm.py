"""Holm correction over the four preregistered primary tests (G2 and G4 held-out, x 2 models).

A test with no evaluable held-out data keeps p = 1 (not rejected) but still counts toward m = 4,
as specified in docs/phase-g-experiments.md.  A sensitivity row with m = number of testable tests is
also written."""
import csv

def g2(model):
    for r in csv.DictReader(open("results/phase_g/g2/contrasts.csv")):
        if r["model"] == model and r["split"] == "heldout" and r["contrast"] == "primary_hint_benefit_S_minus_D":
            return r
def g4(model):
    for r in csv.DictReader(open("results/phase_g/g4/contrasts.csv")):
        if r["model"] == model and r["split"] == "heldout" and r["allowance"] == "2048" and r["contrast"] == "main_D_interaction":
            return r

def holm(ps):
    m, order = len(ps), sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * m, 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (m - k) * ps[i]))
        adj[i] = run
    return adj

rows = []
for m in ("tml", "dory"):
    r = g2(m)
    rows.append(dict(test=f"G2_hint_benefit_S_minus_D_{m}", n=r["n"] if "n" in r else r.get("n_bases", ""), estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=float(r["p"]), testable=1))
for m in ("tml", "dory"):
    r = g4(m)
    ok = r["p"] not in ("", None)
    rows.append(dict(test=f"G4_D_prefix_interaction_{m}", n=r["n_q"], estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=float(r["p"]) if ok else 1.0, testable=int(ok)))
for r, a in zip(rows, holm([r["p"] for r in rows])):
    r["p_holm_m4"] = round(a, 4); r["reject_m4"] = int(a < .05)
t = [r for r in rows if r["testable"]]
for r, a in zip(t, holm([r["p"] for r in t])):
    r["p_holm_testable_only"] = round(a, 4)
with open("results/phase_g/primary_holm.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
    w.writeheader(); w.writerows(rows)
for r in rows: print(r)
