"""Lane QA verdict parts -> results/phase_q/verdict_parts/{q0,q1,q2}.md, regenerated from the aggregates on every analyze.
Each states coverage first; a verdict is 'interim' until every gated model/depth has its blind rows."""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import RES  # noqa: E402


def rcsv(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def fmt(r):
    return f"{r['estimate']} [{r['lo']}, {r['hi']}] (n={r['n']}, p={r['p']})" if r.get("estimate") not in ("", None) else "-"


def main():
    os.makedirs(f"{RES}/verdict_parts", exist_ok=True)
    cov = rcsv(f"{RES}/coverage.csv")
    q1cov = [c for c in cov if c["part"] == "q1" and c["set"] == "blind"]
    complete = [c for c in q1cov if c["expected"] and int(c["done"]) >= int(c["expected"])]
    man = json.load(open(f"{RES}/manifest/q0_manifest.json"))
    join = rcsv(f"{RES}/q0/join.csv")
    L = ["### Q0", "", f"- Frozen {man['frozen_at']}: {man['n_units_nonpilot']} non-pilot units ({man['n_units_synthetic']} synthetic = "
         f"{man['n_bases_synthetic']} bases x worlds A/B; {man['n_units_natural']} natural), heavy sub25 {man['n_heavy_units']} units / "
         f"{man['n_heavy_bases']} bases; label {man['analysis_label']}. Ledger verification: {man['verify']['all_ok']}.",
         "- Join with O2 / P (results/phase_q/q0/join.csv, unmatched_counts.csv): " +
         "; ".join(f"{r['model']} d{r['depth']}: Q1 {r['q1_rows']}, O2 matched {r['o2_matched']} (median |dm| {r['o2_margin_absdiff_median']}), P matched {r['p_matched']}"
                   for r in join if r.get("model")), "", "### Verdicts", "",
         "- Q0: units frozen and verified before outcomes (available)."]
    open(f"{RES}/verdict_parts/q0.md", "w").write("\n".join(L) + "\n")
    iv = [r for r in rcsv(f"{RES}/q1/intervals.csv") if r.get("set") == "blind" and r.get("kind") == "synthetic"]
    L = ["### Q1", "", f"- Blind coverage: {len(complete)} of {len(q1cov)} model x depth cells complete (results/phase_q/coverage.csv). "
         "Status: " + ("final" if q1cov and len(complete) == len(q1cov) else "interim"), "",
         "| model | interval | mean g | mean abs g | d log p(correct) | d log p(foil) | cross up | cross down |", "|---|---|---|---|---|---|---|---|"]
    by = {}
    for r in iv:
        by.setdefault((r["model"], r["interval"]), {})[r["measure"]] = r
    for (m, i), d in sorted(by.items()):
        L.append(f"| {m} | {i} | {fmt(d.get('g', {}))} | {fmt(d.get('abs_g', {}))} | {fmt(d.get('d_lc', {}))} | {fmt(d.get('d_lf', {}))} | "
                 f"{fmt(d.get('cross_up', {}))} | {fmt(d.get('cross_down', {}))} |")
    tele = rcsv(f"{RES}/q1/telescoping.csv")
    L += ["", "- Telescoping sum g = m_D - m_S: " + "; ".join(f"{r['model']} {r['kind']} {r['set']} max err {r['tele_err_max']}" for r in tele if r.get("model")),
          "- Depth curves (all units in grey): results/phase_q/q1/depth_curves_{synthetic,natural}.png; first stable correct depth: "
          "results/phase_q/q1/first_stable.csv; correct-rose / foil-fell categories: categories.csv.", "", "### Verdicts", "",
          "- Q1 is descriptive (no primary test); BH within lane in results/phase_q/q1/intervals.csv (q_bh). "
          + ("Interim: not all cells complete." if len(complete) < len(q1cov) else "")]
    open(f"{RES}/verdict_parts/q1.md", "w").write("\n".join(L) + "\n")
    sp = [r for r in rcsv(f"{RES}/q2/spearman.csv") if r.get("set") == "blind" and r.get("kind") == "synthetic"]
    hc = [r for r in rcsv(f"{RES}/q2/head_check.csv") if r.get("model")]
    L = ["### Q2", "", "| model | interval | x | y | Spearman [95% CI] | matched | q_bh |", "|---|---|---|---|---|---|---|"]
    for r in sp:
        L.append(f"| {r['model']} | {r['interval']} | {r['x']} | {r['y']} | {r['rho']} [{r['lo']}, {r['hi']}] | {r['matched_rho']} | {r.get('q_bh', '')} |")
    L += ["", "- Final-head algebra (dvec . dz vs readout logit gap; algebraic, not causal): " +
          ("; ".join(f"{r['model']} {r['interval']} {r['set']} max err {r['head_err_max']}" for r in hc) or "no state captures yet"),
          "- Quadrants (dev-frozen motion/JS quartiles x gain/loss/within-noise): results/phase_q/q2/quadrants.csv; tiny updates: tiny.csv.",
          "- TML: output-distribution measures only (no validated TML state path). Internal-layer / K / V measures: not implemented "
          "in this wave (deviations_parts/qa.md).", "", "### Verdicts", "", "- Q2 interim (descriptive; final-head check is an algebraic identity)."]
    open(f"{RES}/verdict_parts/q2.md", "w").write("\n".join(L) + "\n")
    print("[q_verdict] wrote q0/q1/q2")


if __name__ == "__main__":
    main()
