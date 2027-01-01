"""Phase R report (lane RA): assembles results/phase_r/REPORT.md from both lanes' parts.

Inputs: lane RA tables (r1/, r2/, r7/, r8/, decomposition.csv, coverage.csv, costs.csv) and every
results/phase_r/{primary,validation,verdict,deviations,coverage}_parts/<lane>.* (lane RB writes rb.*).
Writes: primary_parts/ra.csv (R2 + R8 rows; BH across model x endpoint over available / interim rows of lane RA),
verdict_parts/ra.md, validation_parts/ra.csv, validation.csv (all lanes), deviations.md (all lanes), evidence.csv
(final evidence table over both lanes), REPORT.md. Status values are never upgraded: unavailable stays unavailable.
  PYTHONPATH=src .venv/bin/python src/r_report.py
"""
import collections
import csv
import glob
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r_common import RES, wcsv  # noqa: E402


def rcsv(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def f(x, nd=3):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "NA"
    if math.isnan(v):
        return "NA"
    return f"{v:.{nd}f}"


def ci(r, nd=3):
    if not r or r.get("estimate") in (None, ""):
        return "missing"
    s = f(r["estimate"], nd)
    if r.get("lo") not in (None, ""):
        s += f" [{f(r['lo'], nd)}, {f(r['hi'], nd)}]"
    return s


def primary():
    from i_boot import add_bh
    rows = rcsv(f"{RES}/r2/primary_r2.csv") + rcsv(f"{RES}/r8/primary_r8.csv")
    for r in rows:
        for k in ("estimate", "lo", "hi", "p"):
            r[k] = float(r[k]) if r.get(k) not in (None, "") else None
    main = [r for r in rows if r["status"] in ("available", "interim") and r.get("p") is not None]
    add_bh(main)
    os.makedirs(f"{RES}/primary_parts", exist_ok=True)
    cols = ["test", "model", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "q_bh", "status", "runtime"]
    wcsv(f"{RES}/primary_parts/ra.csv", [{c: r.get(c) for c in cols} for r in rows])
    return rows


def validation():
    rows = []
    T = rcsv(f"{RES}/r2/transitions.csv")
    ge = [float(r["estimate"]) for r in T if r["measure"] == "g_identity_err" and r.get("estimate") not in (None, "")]
    rows.append(dict(model="all", variant="R2", depth="-", metric="max |g - Daccuracy| (e*c-(1-e)*r identity)", value=max(ge) if ge else None,
                     threshold=1e-9, passes=bool(ge) and max(ge) < 1e-9, source="results/phase_r/r2/transitions.csv"))
    D = rcsv(f"{RES}/decomposition.csv")
    re_ = [float(r["estimate"]) for r in D if r["measure"] == "recon_err" and r.get("estimate") not in (None, "")]
    rows.append(dict(model="all", variant="R2", depth="-", metric="max midpoint decomposition reconstruction error", value=max(re_) if re_ else None,
                     threshold=1e-12, passes=bool(re_) and max(re_) < 1e-12, source="results/phase_r/decomposition.csv"))
    # reproduction of the published I7 adjacent gains
    i7 = {(r["model"], r["kind"], r["step"]): float(r["estimate"]) for r in rcsv("results/phase_i/i7/adjacent.csv") if r["measure"] == "correct"}
    for r in T:
        if r["cohort"] == "gen_i7mc" and r["rule"] == "strict" and r["measure"] == "dacc":
            ref = i7.get((r["model"], "mc", r["interval"]))
            if ref is not None:
                d = abs(float(r["estimate"]) - ref)
                rows.append(dict(model=r["model"], variant="gen_i7mc", depth=r["interval"], metric="|Daccuracy - Phase I I7 adjacent.csv|",
                                 value=round(d, 6), threshold=1e-4, passes=d < 1e-4, source="results/phase_i/i7/adjacent.csv"))
    # same-seed sampling baselines exist where two seeds exist
    S = rcsv(f"{RES}/r2/sampling_baselines.csv")
    for coh in sorted({r["cohort"] for r in S}):
        rows.append(dict(model="-", variant=coh, depth="-", metric="same-depth cross-seed baseline rows", value=sum(r["cohort"] == coh for r in S),
                         threshold=">0", passes=True, source="results/phase_r/r2/sampling_baselines.csv"))
    rows.append(dict(model="ouro", variant="gen_ouro_*", depth="-", metric="same-depth cross-seed baseline", value=None, threshold="2 seeds",
                     passes=os.path.exists("outputs/phase_r/gen/ouro_syn_p1.jsonl"),
                     source="single Ouro seed in Phase I; lane RA seed-9102 lanes (script/lanes_ora.json)"))
    p = f"{RES}/pilot/ouro_pilot.json"
    if os.path.exists(p):
        pj = json.load(open(p))
        rows.append(dict(model="ouro", variant="pilot b8 vs b1", depth=pj.get("depth"), metric="mean token agreement (sampled)",
                         value=pj.get("mean_token_agreement"), threshold="report", passes=None, source=p))
    os.makedirs(f"{RES}/validation_parts", exist_ok=True)
    wcsv(f"{RES}/validation_parts/ra.csv", rows)
    allv = []
    for q in sorted(glob.glob(f"{RES}/validation_parts/*.csv")):
        lane = os.path.basename(q)[:-4]
        allv += [dict(lane=lane, **r) for r in rcsv(q)]
    wcsv(f"{RES}/validation.csv", allv)
    return rows


def get(rows, **kw):
    for r in rows:
        if all(str(r.get(k)) == str(v) for k, v in kw.items()):
            return r
    return None


MAIN = [("gen_h2", "tml", "synthetic", "blind"), ("gen_h2", "dory", "synthetic", "blind"), ("gen_i7syn", "tml", "synthetic", "all"),
        ("gen_i7syn", "dory", "synthetic", "all"), ("gen_i7mc", "tml", "natural", "all"), ("gen_i7mc", "dory", "natural", "all"),
        ("gen_ouro_nat", "ouro", "natural", "all"), ("gen_ouro_syn", "ouro", "synthetic", "all"), ("gen_ouro_syn2", "ouro", "synthetic", "all"), ("gen_ouro_nat2", "ouro", "natural", "all"),
        ("pre_q1", "tml", "synthetic", "blind"), ("pre_q1", "tml", "natural", "blind"), ("pre_q1", "dory", "synthetic", "blind"),
        ("pre_q1", "dory", "natural", "blind"), ("pre_q1", "ouro", "synthetic", "blind"), ("pre_q1", "ouro", "natural", "blind"),
        ("pre_o2", "tml", "synthetic", "dev"), ("pre_o2", "tml", "synthetic", "blind"), ("pre_o2", "tml", "natural", "dev"),
        ("pre_o2", "dory", "synthetic", "pilot"), ("pre_o2", "ouro", "synthetic", "pilot")]


def tables():
    T = rcsv(f"{RES}/r2/transitions.csv")
    D = rcsv(f"{RES}/decomposition.csv")
    S = rcsv(f"{RES}/r2/sampling_baselines.csv")
    cov = rcsv(f"{RES}/r2/cohort_coverage.csv")
    out = ["### Adjacent native intervals (strict convention; common IDs; 95% CI)", "",
           "| cohort | model | kind | split | n | interval | acc_a | Daccuracy | per pass | churn | e | c = P(WC)/P(W) | r = P(CW)/P(C) |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for co, m, k, sp in MAIN:
        ivs = sorted({r["interval"] for r in T if (r["cohort"], r["model"], r["kind"], r["split"]) == (co, m, k, sp)},
                     key=lambda s: int(s.split("->")[0]))
        for iv in ivs:
            g = lambda meas: get(T, cohort=co, model=m, kind=k, split=sp, interval=iv, rule="strict", measure=meas)  # noqa: E731
            a = g("acc_a")
            out.append(f"| {co} | {m} | {k} | {sp} | {a['n'] if a else ''} | {iv} | {ci(a)} | {ci(g('dacc'))} | {ci(g('dacc_per_pass'))} | "
                       f"{ci(g('churn'))} | {ci(g('e'))} | {ci(g('c'))} | {ci(g('r'))} |")
    miss = [c for c in cov if c["status"] == "unavailable"]
    if miss:
        out += ["", "Unavailable (fewer than 10 common IDs over all native depths): " +
                "; ".join(f"{c['cohort']}/{c['model']}/{c['kind']}/{c['split']} ({c['units_common']})" for c in miss)]
    out += ["", "### Early vs late decomposition (strict; Dg = De(cbar+rbar) + ebar Dc - (1-ebar) Dr; results/phase_r/decomposition.csv)", "",
            "| cohort | model | kind | split | early -> late | g early | g late | Dg | error-mix term | correction term | regression term | "
            "late - early Dacc per pass | recon err |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for co, m, k, sp in MAIN:
        for con in ("first_vs_last", "sens_2to3_vs_3to4"):
            g = lambda meas: get(D, cohort=co, model=m, kind=k, split=sp, rule="strict", contrast=con, measure=meas)  # noqa: E731
            e = g("g_early")
            if not e:
                continue
            dg = None
            ge, gl = g("g_early"), g("g_late")
            if ge and gl and ge.get("estimate") not in (None, "") and gl.get("estimate") not in (None, ""):
                dg = float(gl["estimate"]) - float(ge["estimate"])
            rec = g("recon_err")
            out.append(f"| {co} | {m} | {k} | {sp} | {e['early']} -> {e['late']}{' (sens)' if con != 'first_vs_last' else ''} | {ci(ge)} | {ci(gl)} | "
                       f"{f(dg) if dg is not None else 'NA'} | {ci(g('term_error_mix'))} | {ci(g('term_correction'))} | {ci(g('term_regression'))} | "
                       f"{ci(g('late_minus_early_dacc_per_pass'))} | {rec.get('estimate') if rec else ''} |")
    out += ["", "### Sampling baselines (free generation; a sampled flip is never a deterministic correction)", "",
            "| cohort | model | interval | churn same-seed pairing | churn all cross-seed pairings | same-depth seed churn (mean of a, b) | excess |",
            "|---|---|---|---|---|---|---|"]
    for co, m, k, sp in MAIN:
        for iv in sorted({r["interval"] for r in S if (r["cohort"], r["model"], r["split"]) == (co, m, sp) and "->" in r["interval"] and "seed" not in r["interval"]},
                         key=lambda s: int(s.split("->")[0])):
            g = lambda meas: get(S, cohort=co, model=m, split=sp, interval=iv, measure=meas)  # noqa: E731
            out.append(f"| {co} | {m} | {iv} | {ci(g('churn_same_seed_pairing'))} | {ci(g('churn_all_cross_seed_pairings'))} | "
                       f"{ci(g('same_depth_seed_churn_baseline_mean_ab'))} | {ci(g('excess_churn_same_seed_minus_baseline'))} |")
    return out


def r7_tables():
    O = rcsv(f"{RES}/r7/outcomes.csv")
    Cc = rcsv(f"{RES}/r7/costs_by_depth.csv")
    R8 = rcsv(f"{RES}/r8/standardized.csv")
    out = ["### R7 late rescues / regressions (whole cohort; W -> C / C -> W between the last two native depths)", "",
           "| cohort | model | kind | split | late rescue | late regression | never correct | always correct | oracle any depth |", "|---|---|---|---|---|---|---|---|---|"]
    for co, m, k, sp in MAIN:
        g = lambda meas: get(O, cohort=co, model=m, kind=k, split=sp, stratifier="all", measure=meas)  # noqa: E731
        if g("late_rescue"):
            out.append(f"| {co} | {m} | {k} | {sp} | {ci(g('late_rescue'))} | {ci(g('late_regression'))} | {ci(g('never_correct'))} | "
                       f"{ci(g('always_correct'))} | {ci(g('oracle_any_depth'))} |")
    out += ["", "Per-stratum rows (family, length = solver steps, dataset / domain, dev difficulty, O1 n_steps / step_index): "
            "results/phase_r/r7/outcomes.csv.", "", "### R7 costs by fixed depth (reported separately, never combined)", "",
            "| cohort | model | depth | accuracy | mean generated tokens | success / 1k tokens | success / 1k pass-tokens | est. GPU-s / problem (b32 decode) |",
            "|---|---|---|---|---|---|---|---|"]
    for co, m, k, sp in MAIN:
        for d in sorted({int(r["depth"]) for r in Cc if (r["cohort"], r["model"], r["split"]) == (co, m, sp)}):
            g = lambda meas: get(Cc, cohort=co, model=m, split=sp, depth=d, measure=meas)  # noqa: E731
            out.append(f"| {co} | {m} | {d} | {ci(g('acc'))} | {f(g('n_gen')['estimate'], 0) if g('n_gen') else ''} | "
                       f"{ci(g('success_per_1k_generated_tokens'))} | {ci(g('success_per_1k_pass_tokens'))} | "
                       f"{ci(g('gpu_sec_est_per_problem_decode_b32'), 2)} |")
    out += ["", "### R8 raw vs standardized late - early correction and regression (dev-frozen gold-free cells; descriptive)", "",
            "| cohort | model | kind | split | rate | D raw | D standardized | pooled overlap | excluded support early / late |", "|---|---|---|---|---|---|---|---|---|"]
    for co, m, k, sp in MAIN:
        for rate in ("c", "r"):
            raw = next((r for r in R8 if (r["cohort"], r["model"], r["kind"], r["split"], r.get("rate")) == (co, m, k, sp, rate)
                        and r["measure"] == f"delta_{rate}_raw"), None)
            if not raw:
                continue
            std = next((r for r in R8 if (r["cohort"], r["model"], r["kind"], r["split"], r.get("rate")) == (co, m, k, sp, rate)
                        and r["measure"] == f"delta_{rate}_standardized"), None)
            ov = next((r for r in R8 if (r["cohort"], r["model"], r["kind"], r["split"], r.get("rate")) == (co, m, k, sp, rate)
                       and r["measure"] == "overlap_share_pooled"), None)
            ex = [r["estimate"] for r in R8 if (r["cohort"], r["model"], r["kind"], r["split"], r.get("rate")) == (co, m, k, sp, rate)
                  and r["measure"] == "excluded_support_share"]
            out.append(f"| {co} | {m} | {k} | {sp} | {rate} | {ci(raw)} | {ci(std)} | {f(ov['estimate']) if ov else ''} | {' / '.join(f(x) for x in ex)} |")
    un = [r for r in R8 if r["measure"] == "status"]
    if un:
        out += ["", "R8 unavailable: " + "; ".join(f"{r['cohort']}/{r['model']}/{r['kind']}/{r['split']}" for r in un)]
    return out


def verdict(prim):
    """lane RA verdict part (descriptive; claims limited to what the tables show)."""
    T = rcsv(f"{RES}/r2/transitions.csv")
    D = rcsv(f"{RES}/decomposition.csv")
    L = ["<!-- lane RA, generated by src/r_report.py -->", "", "### R1"]
    L.append("Per-depth levels and adjacent native pairs on common IDs for every cohort (results/phase_r/r1/levels.csv, adjacent.csv; "
             "figures r1/depth_curves_{model}.png). Pre-mention entropy / JS / top-1 change wait for Q1 rows (O2 carries none).")
    L += ["", "### R2"]
    for co, m, k, sp in MAIN:
        g = lambda meas, con="first_vs_last": get(D, cohort=co, model=m, kind=k, split=sp, rule="strict", contrast=con, measure=meas)  # noqa: E731
        e = g("g_early")
        if not e or e.get("estimate") in (None, ""):
            continue
        terms = {t: g(t) for t in ("term_error_mix", "term_correction", "term_regression")}
        vals = {t: float(r["estimate"]) for t, r in terms.items() if r and r.get("estimate") not in (None, "")}
        big = max(vals, key=lambda t: abs(vals[t])) if vals else None
        ce, cl = g("c_early"), g("c_late")
        re_, rl = g("r_early"), g("r_late")
        L.append(f"- {co}/{m}/{k}/{sp} ({e['early']} vs {e['late']}): g {ci(g('g_early'))} -> {ci(g('g_late'))}; e {ci(g('e_early'))} -> "
                 f"{ci(g('e_late'))}; c {ci(ce)} -> {ci(cl)}; r {ci(re_)} -> {ci(rl)}. Largest-magnitude term: "
                 f"{(big or 'NA').replace('term_', '')} ({f(vals.get(big)) if big else 'NA'}). Per-pass late - early: "
                 f"{ci(g('late_minus_early_dacc_per_pass'))}.")
    L += ["", "### R7", "Late rescues, late regressions, never / always correct, first stable correct depth, oracle any-depth "
          "accuracy (descriptive) and per-stratum rows in results/phase_r/r7/outcomes.csv; costs by fixed depth in r7/costs_by_depth.csv.",
          "", "### R8", "Raw vs standardized late - early c and r with overlap and excluded support in results/phase_r/r8/standardized.csv. "
          "Composition adjustment only (not causal).", "", "### Verdicts"]
    avail = [r for r in prim if r["status"] == "available" and r["measure"] in ("term_error_mix", "term_correction", "term_regression")]
    bym = collections.defaultdict(dict)
    for r in avail:
        if r.get("estimate") is not None:
            bym[(r["model"], r["contrast"])][r["measure"]] = (r["estimate"], r.get("q_bh"))
    for (m, con), d in sorted(bym.items()):
        mx = max(d, key=lambda t: abs(d[t][0]))
        L.append(f"- {m} {con}: net late-vs-early change dominated by the {mx.replace('term_', '')} term ({f(d[mx][0])}, BH q "
                 f"{f(d[mx][1]) if d[mx][1] is not None else 'NA'}); other terms: " +
                 ", ".join(f"{t.replace('term_', '')} {f(v[0])}" for t, v in d.items() if t != mx) + ".")
    L.append("- The O1 pre-mention primary endpoint (pre_q1) is unavailable until Phase Q1 rows land; O2-based rows are interim / "
             "pilot diagnostics only. Free-generation results are on historical cohorts (exploratory reuse, not new blind evidence).")
    L.append("- Untested is not negative: cohorts marked unavailable carry no verdict.")
    os.makedirs(f"{RES}/verdict_parts", exist_ok=True)
    open(f"{RES}/verdict_parts/ra.md", "w").write("\n".join(L) + "\n")
    _ = T
    return L


def evidence(prim):
    rows = []
    for p in sorted(glob.glob(f"{RES}/primary_parts/*.csv")):
        lane = os.path.basename(p)[:-4]
        for r in rcsv(p):
            rows.append(dict(lane=lane, test=r.get("test"), model=r.get("model"), contrast=r.get("contrast"), measure=r.get("measure"),
                             n=r.get("n"), estimate=r.get("estimate"), lo=r.get("lo"), hi=r.get("hi"), p=r.get("p"), q_bh=r.get("q_bh", ""),
                             status=r.get("status")))
    wcsv(f"{RES}/evidence.csv", rows)
    return rows


def main():
    prim = primary()
    validation()
    V = verdict(prim)
    ev = evidence(prim)
    devs = []
    for p in sorted(glob.glob(f"{RES}/deviations_parts/*.md")):
        devs.append(f"## {os.path.basename(p)[:-3]}\n\n" + open(p).read())
    open(f"{RES}/deviations.md", "w").write("# Phase R deviations (all lanes)\n\n" + "\n".join(devs))
    st = open(f"{RES}/STATUS.md").read() if os.path.exists(f"{RES}/STATUS.md") else "(no STATUS.md yet)"
    cnt = collections.Counter((r["lane"], r["status"]) for r in ev)
    R = [f"# Phase R report: why do the gains from more loops diminish? ({time.strftime('%Y-%m-%d %H:%M %Z')})", "",
         "Generated by `src/r_report.py` (lane RA) from both lanes' parts. Plan: docs/phase-r-diminishing-returns.md. Definitions frozen in "
         "results/phase_r/manifest/definitions.json before new contrasts were inspected. Descriptive / BH within lane; no Holm-six. "
         "Free-generation cohorts are reused historical traces (exploratory); the O1 pre-mention endpoint binds to Phase Q1 rows as they land.", "",
         "Evidence rows by lane and status: " + ", ".join(f"{a}/{b} {n}" for (a, b), n in sorted(cnt.items())) +
         " (results/phase_r/evidence.csv).", "", "## R1-R2 (lane RA)", ""]
    R += tables()
    R += ["", "## R7-R8 (lane RA)", ""]
    R += r7_tables()
    R += ["", "## Lane RA verdicts", ""] + V[2:]
    for p in sorted(glob.glob(f"{RES}/verdict_parts/*.md")):
        if os.path.basename(p) != "ra.md":
            R += ["", f"## Lane {os.path.basename(p)[:-3].upper()} verdicts (R3-R6)", "", open(p).read()]
    R += ["", "## Evidence table (primary rows, both lanes)", "", "| lane | test | model | contrast | measure | n | estimate [95% CI] | p | q_bh | status |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in ev:
        if r["status"] == "diagnostic":
            continue
        R.append(f"| {r['lane']} | {r['test']} | {r['model']} | {r['contrast']} | {r['measure']} | {r['n']} | {ci(r)} | {f(r['p'], 4)} | "
                 f"{f(r['q_bh'], 4)} | {r['status']} |")
    R += ["", "Diagnostic rows (dev / pilot splits) are in results/phase_r/evidence.csv.", "", "## Validation", "",
          "results/phase_r/validation.csv (all lanes). Lane RA checks: net-gain identity, exact midpoint reconstruction, reproduction of "
          "Phase I I7 adjacent gains, sampling-baseline availability.", "", "## Status, job IDs and pending dependencies", "",
          st.split("\n", 2)[-1] if st else "", "", "## Deviations", "", "results/phase_r/deviations.md (all lanes).", "",
          "## Exact resume commands", "", "```", "bash script/phase_r.sh status     # STATUS.md, costs.csv", "bash script/phase_r.sh resume     "
          "# validate lane files, RA pilot release, RB releases, status", "bash script/phase_r.sh analyze    # inventory + RA R1/R2/R7/R8 + RB R3-R6",
          "bash script/phase_r.sh report     # analyze + REPORT.md", "sbatch script/r_reporter_job.sh   # periodic status / report / commit loop "
          "(only if not already queued: squeue -n wtgr_report)", "```"]
    open(f"{RES}/REPORT.md", "w").write("\n".join(R) + "\n")
    print(f"[r_report] primary={len(prim)} evidence={len(ev)}")


if __name__ == "__main__":
    main()
