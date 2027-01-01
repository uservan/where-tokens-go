"""Phase Q report (lane QA) -> results/phase_q/{REPORT.md, primary.csv, validation.csv, deviations.md, intervals.csv}.

Assembles every lane's parts (results/phase_q/{primary,validation,verdict,deviations}_parts/, q1/intervals.csv and
any <lane>/intervals*.csv). Holm over the six predeclared primaries of primary_parts/CONTRACT.md (per model tml, dory,
ouro: mean H and mean R on the final native interval, synthetic blind); a missing or non-`available` row enters the
correction as p = 1. Secondary BH stays within each lane's part.
  .venv/bin/python src/q_report.py
"""
import csv
import glob
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import O1_SHA, RES  # noqa: E402
from i_boot import holm  # noqa: E402
from jkl_common import wcsv  # noqa: E402

PRIMARY = [(f"Q3-{k}-{m}", m, k) for m in ("tml", "dory", "ouro") for k in ("H", "R")]


def rcsv(p):
    try:
        return list(csv.DictReader(open(p)))
    except (OSError, ValueError):
        return []


def primary():
    rows = [r for p in sorted(glob.glob(f"{RES}/primary_parts/*.csv")) for r in rcsv(p)]
    got = {}
    for r in rows:
        t = r.get("test")
        if t in {x[0] for x in PRIMARY}:
            got[t] = r
    out = []
    for t, m, k in PRIMARY:
        r = dict(got.get(t) or dict(test=t, model=m, contrast="final native interval", measure=f"mean {k}", n="",
                                    estimate="", lo="", hi="", p="", status="unavailable", runtime=""))
        try:
            p = float(r["p"]) if r.get("status") == "available" and r.get("p") not in ("", None) else 1.0
        except ValueError:
            p = 1.0
        r["p_for_holm"] = p
        out.append(r)
    for r, q in zip(out, holm([r["p_for_holm"] for r in out])):
        r["p_holm"] = round(q, 5)
    return out


def main():
    os.makedirs(RES, exist_ok=True)
    P = primary()
    wcsv(f"{RES}/primary.csv", P)
    V = [dict(r, lane=os.path.basename(p)[:-4]) for p in sorted(glob.glob(f"{RES}/validation_parts/*.csv")) for r in rcsv(p)]
    wcsv(f"{RES}/validation.csv", V or [dict(note="no validation parts yet")])
    I = [dict(r, source=os.path.relpath(p, RES)) for p in sorted(glob.glob(f"{RES}/*/intervals*.csv")) for r in rcsv(p)
         if "note" not in r]
    wcsv(f"{RES}/intervals.csv", I or [dict(note="no interval rows yet")])
    dev = ["# Phase Q deviations (assembled from deviations_parts/)", ""]
    for p in sorted(glob.glob(f"{RES}/deviations_parts/*.md")):
        dev += [f"## {os.path.basename(p)[:-3]}", "", open(p).read().strip(), ""]
    open(f"{RES}/deviations.md", "w").write("\n".join(dev) + "\n")
    L = [f"# Phase Q report: where does the gain in correct-step preference accumulate? ({time.strftime('%Y-%m-%d %H:%M %Z')})",
         "", f"Plan: docs/phase-q-loop-accumulation.md. Units: O1 ledger {O1_SHA} (commit a0cc498), frozen Q0 manifest "
         "results/phase_q/manifest/q0_manifest.json. Natural rows (ASDiv 200, SVAMP 5, MAWPS 6, BBH LD 3) are "
         "arithmetic-heavy exploratory transfer only. Status: results/phase_q/STATUS.md.", "",
         "## Primary family (Holm over six; unavailable = p 1)", "",
         "| test | model | contrast | n | estimate [95% CI] | p | p_holm | status |", "|---|---|---|---|---|---|---|---|"]
    for r in P:
        ci = f"{r['estimate']} [{r['lo']}, {r['hi']}]" if r.get("estimate") not in ("", None) else "-"
        L.append(f"| {r['test']} | {r['model']} | {r.get('contrast', '')} | {r.get('n', '')} | {ci} | {r.get('p', '')} | "
                 f"{r['p_holm']} | {r.get('status', '')} |")
    for p in sorted(glob.glob(f"{RES}/verdict_parts/*.md")):
        L += ["", open(p).read().strip()]
    figs = sorted(glob.glob(f"{RES}/**/*.png", recursive=True))
    if figs:
        L += ["", "## Figures", ""] + [f"- {os.path.relpath(f, RES)}" for f in figs]
    L += ["", "Deviations: results/phase_q/deviations.md. Validation: results/phase_q/validation.csv. Intervals: "
          "results/phase_q/intervals.csv."]
    open(f"{RES}/REPORT.md", "w").write("\n".join(L) + "\n")
    print(f"[q_report] primary rows {len(P)}; validation {len(V)}; intervals {len(I)}")


if __name__ == "__main__":
    main()
