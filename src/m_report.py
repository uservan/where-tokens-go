"""Phase M report -> results/phase_m/{REPORT.md, primary.csv, validation.csv, deviations.md} (CPU; partial allowed).

Reads whatever exists; never reports queued work as complete. Lane contracts (all files optional):
- results/phase_m/validation_parts/<lane>.csv   validation rows (any columns; merged with a `lane` column)
- results/phase_m/deviations_parts/<lane>.md    deviation bullets (merged under a heading per lane)
- results/phase_m/verdict_parts/<lane>.md       short measured-fact / diagnostic / untested summaries per lane
- results/phase_m/m7/*.csv                      M7 contrast rows: model, contrast (rollback vs native / random),
  measure (failure-penalized cost), split (blind), n, estimate, lo, hi, p. Primary only if the row is blind and the
  model's M7 lanes are all complete and its backend gate passed (validation_parts row with gate_pass for that model).
primary.csv: the four preregistered contrasts (full rollback - native, full rollback - random; failure-penalized cost;
fresh synthetic blind; TML and Dory). Holm over four; unavailable, interim or gate-failed tests use p = 1 for the
adjustment only. Positive = more tokens to a correct solution under rollback. Ouro is exploratory and never in Holm.
  python src/m_report.py
"""
import csv
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import holm  # noqa: E402
from jkl_common import wcsv  # noqa: E402
from m_status import lane_rows  # noqa: E402

RESM = "results/phase_m"
PRIMARY = [("tml", "rollback_minus_native"), ("tml", "rollback_minus_random"),
           ("dory", "rollback_minus_native"), ("dory", "rollback_minus_random")]


def rcsv(p):
    try:
        return list(csv.DictReader(open(p)))
    except (OSError, csv.Error):
        return []


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def merged_validation():
    rows = []
    for f in sorted(glob.glob(f"{RESM}/validation_parts/*.csv")):
        lane = os.path.basename(f)[:-4]
        for r in rcsv(f):
            rows.append(dict(lane=lane, **r))
    wcsv(f"{RESM}/validation.csv", rows)
    return rows


def gate_of(model, val):
    """True / False / None (unknown) for the backend used by M7 for this model."""
    g = None
    for r in val:
        if r.get("model", "").split("_")[0] != model:
            continue
        v = str(r.get("gate_pass", r.get("gate", ""))).strip().lower()
        if v in ("true", "pass", "1"):
            g = True if g is None else g
        elif v in ("false", "fail", "0"):
            g = False
    return g


def lanes_complete(prefix, rows):
    sel = [r for r in rows if r["file"] == "lanes_m7.json" and prefix in r["lane"]]
    return bool(sel) and all(r["status"] == "completed" for r in sel)


def m7_rows():
    out = []
    for f in sorted(glob.glob(f"{RESM}/m7/*.csv")):
        for r in rcsv(f):
            c = (r.get("contrast") or "").lower()
            meas = (r.get("measure") or "").lower()
            if "rollback" not in c or not ("cost" in meas or "failure" in meas or "penal" in meas):
                continue
            kind = "rollback_minus_native" if "native" in c else "rollback_minus_random" if "random" in c else None
            if kind is None or "alpha" in c or "dose" in c:
                continue
            if r.get("split") and r["split"].lower() != "blind":
                continue
            if r.get("block") and r["block"] != "B":  # primary = mandatory matched block B only (not C/N/L)
                continue
            if "@" in meas and not meas.endswith("@2048"):  # primary cap: wrong/unfinished = 2048 tokens
                continue
            if r.get("arm_set") and "main" not in r["arm_set"].lower():
                continue
            out.append(dict(r, _kind=kind, _file=os.path.basename(f)))
    return out


def backend_failed(m):
    """authoritative backend verdicts: the lane-B manifest (TML) and m7_stats' own primary status. A passing M7
    determinism row must never promote a backend that failed the M0 gate."""
    if m == "tml":
        f = "outputs/phase_m/manifest/tml_backend.json"
        if not os.path.exists(f) or not json.load(open(f)).get("pass"):
            return True
    f = f"{RESM}/m7/primary_rows.csv"
    if os.path.exists(f):
        for r in csv.DictReader(open(f)):
            if r.get("model") == m and r.get("status", "").startswith(("diagnostic", "unavailable")):
                return True
    return False


def primary(val, lanes):
    rows = []
    m7 = m7_rows()
    for m, kind in PRIMARY:
        r = next((x for x in m7 if x.get("model") == m and x["_kind"] == kind), None)
        g = gate_of(m, val)
        st = "unavailable (not yet run)"
        if r:
            st = "available"
            if not lanes_complete(f"_{m}", lanes):
                st = "interim (M7 lanes still running; not a final result)"
            if g is False or backend_failed(m):
                st = "diagnostic (backend gate failed)"
            elif g is None:
                st = "pending gate (no validation row for this backend)" if st == "available" else st
        rows.append(dict(test=f"M7-{m}-{kind}", model=m, contrast=kind.replace("_", " "),
                         measure="failure-penalized suffix tokens (wrong/unfinished = 2048), fresh synthetic blind",
                         n=r.get("n") if r else 0, estimate=fnum(r.get("estimate")) if r else None,
                         lo=fnum(r.get("lo")) if r else None, hi=fnum(r.get("hi")) if r else None,
                         p=fnum(r.get("p")) if r else None, status=st, source=r["_file"] if r else ""))
    ps = [x["p"] if x["p"] is not None and x["status"] == "available" else 1.0 for x in rows]
    for x, pf, a in zip(rows, ps, holm(ps)):
        x["p_for_holm"] = round(pf, 5)
        x["p_holm"] = round(a, 5)
    wcsv(f"{RESM}/primary.csv", rows)
    return rows


def merged_deviations():
    parts = sorted(glob.glob(f"{RESM}/deviations_parts/*.md"))
    with open(f"{RESM}/deviations.md.tmp", "w") as fh:
        fh.write("# Phase M deviations from docs/phase-m-representation-dynamics.md\n\n")
        fh.write("Merged from results/phase_m/deviations_parts/<lane>.md (one section per lane).\n\n")
        for p in parts:
            fh.write(f"## {os.path.basename(p)[:-3]}\n\n{open(p).read().strip()}\n\n")
        if not parts:
            fh.write("None recorded yet.\n")
    os.replace(f"{RESM}/deviations.md.tmp", f"{RESM}/deviations.md")
    return parts


def fmt(r, k="estimate"):
    v = fnum(r.get(k))
    return "" if v is None else f"{v:.3f}"


def m0_section():
    L = []
    leg = rcsv(f"{RESM}/m0/legacy_repro.csv")
    sp = rcsv(f"{RESM}/m0/spearman.csv")
    if not leg and not sp:
        return ["M0 aggregates not yet written (CPU job `wtgm_m0`; `bash script/phase_m.sh analyze`).", ""], []
    verdicts = []
    L.append("Within-trace Spearman between JS(S,D) and state motion, question means (equal writer weight, datasets "
             "equal, passage-cluster bootstrap 95% CI). Legacy = the J3 statistic (argsort ranks, last-pass motion: a "
             "cross-interval pairing). Tie-aware = average ranks. Matched = motion spans the same S -> D interval as "
             "JS. TML rows use the HF runtime that failed J0 (diagnostic); Ouro is exploratory.\n")
    L.append("| model | statistic | motion | all positions | no low-entropy | JS ≥ 1e-7 |\n|---|---|---|---|---|---|")
    for m in ("tml", "dory", "ouro"):
        lr = next((r for r in leg if r["model"] == m and r["writer"] == "equal_writer"), None)
        if lr:
            L.append(f"| {m} | legacy (reported {lr.get('reported_j3') or '?'}) | last pass | {fmt(lr)} [{fmt(lr, 'lo')}, {fmt(lr, 'hi')}] | | |")
        for mot in ("lastpass_cosdist", "final_cosdist_SD", "loopend_cosdist_1D", "net_rel", "path_rel"):
            cells = []
            for meth in ("tie_aware", "tie_aware_no_low_entropy", "tie_aware_js_ge_1e-7"):
                r = next((x for x in sp if x["model"] == m and x["writer"] == "equal_writer" and x["method"] == meth
                          and x["motion"] == mot), None)
                cells.append(f"{fmt(r)} [{fmt(r, 'lo')}, {fmt(r, 'hi')}]" if r else "")
            if any(cells):
                L.append(f"| {m} | tie-aware | {mot} | " + " | ".join(cells) + " |")
        a = next((x for x in sp if x["model"] == m and x["writer"] == "equal_writer" and x["method"] == "tie_aware"
                  and x["motion"] == "final_cosdist_SD"), None)
        b = next((x for x in sp if x["model"] == m and x["writer"] == "equal_writer" and x["method"] == "tie_aware_no_low_entropy"
                  and x["motion"] == "final_cosdist_SD"), None)
        if lr and a:
            sign = lambda v: "negative" if v < 0 else "positive"
            le, ae = fnum(lr["estimate"]), fnum(a["estimate"])
            txt = (f"{m}: legacy last-pass Spearman {le:.3f} ({sign(le)}); on the matched interval (final normalized "
                   f"states S vs D) the tie-aware value is {ae:.3f} ({sign(ae)})")
            if b:
                txt += f", and {fnum(b['estimate']):.3f} without low-entropy positions"
            tag = " [diagnostic runtime]" if m == "tml" else " [exploratory]" if m == "ouro" else ""
            verdicts.append(txt + "." + tag)
    L.append("")
    tie = rcsv(f"{RESM}/m0/ties.csv")
    if tie:
        L.append("Ties and low-entropy positions (question means, equal writer):\n")
        L.append("| model | JS exactly 0 | JS < 1e-7 | low-entropy share (both < 0.01 nats) | largest JS tie block |\n|---|---|---|---|---|")
        for m in ("tml", "dory", "ouro"):
            g = {r["measure"]: r for r in tie if r["model"] == m and r["writer"] == "equal_writer"}
            if g:
                L.append(f"| {m} | {fmt(g.get('js_zero_rate', {}))} | {fmt(g.get('js_tiny_rate', {}))} | "
                         f"{fmt(g.get('low_entropy_rate', {}))} | {fmt(g.get('js_max_tie', {}))} |")
        L.append("")
    rec = rcsv(f"{RESM}/m0/recovery.csv")
    if rec:
        mx = max((fnum(r["estimate"]) or 0) for r in rec if r["measure"] == "adj_recovery_abs_err_max")
        L.append(f"Endpoint loop-end cosine recovered from RMS norms and net displacement (law of cosines); on adjacent "
                 f"pairs, where the cosine was stored, the recovery error is " + (f"≤ {mx:.2e}" if mx > 0 else "< 1e-5 (rounded to 0)") + " (question-mean of per-trace max).\n")
    ov = rcsv(f"{RESM}/m0/overlap.csv")
    if ov:
        L.append("Top-q overlap of JS and motion (fractional tie weights) minus a within-stratum (entropy tertile × "
                 "position third) permutation control, equal writer:\n")
        L.append("| model | motion | q | observed | chance | permutation control | observed − control [95% CI] |\n|---|---|---|---|---|---|---|")
        for r in ov:
            if r["writer"] == "equal_writer":
                L.append(f"| {r['model']} | {r['motion']} | {r['q']} | {r['observed']} | {r['chance']} | {r['perm_control']} | "
                         f"{fmt(r)} [{fmt(r, 'lo')}, {fmt(r, 'hi')}] |")
        L.append("")
    L.append("Tables: [legacy_repro](m0/legacy_repro.csv), [spearman](m0/spearman.csv), [cross_interval](m0/cross_interval.csv), "
             "[strata](m0/strata.csv), [overlap](m0/overlap.csv), [ties](m0/ties.csv), [recovery](m0/recovery.csv); "
             "figure [m0_spearman.png](m0/m0_spearman.png); J4/J5 re-aggregation [m0/j45_v2](m0/j45_v2/).\n")
    return L, verdicts


def part_sections(path):
    """split a verdict part into {'_head': text before the first '### ', '<title>': body} by '### ' headings."""
    try:
        txt = open(path).read()
    except OSError:
        return {}
    out, cur, buf = {}, "_head", []
    for line in txt.splitlines():
        if line.startswith("### "):
            out[cur] = "\n".join(buf).strip()
            cur, buf = line[4:].strip(), []
        else:
            buf.append(line)
    out[cur] = "\n".join(buf).strip()
    return out


def dir_section(d, facts=None):
    files = sorted(glob.glob(f"{RESM}/{d}/**/*.csv", recursive=True)) + sorted(glob.glob(f"{RESM}/{d}/**/*.png", recursive=True))
    L = [facts, ""] if facts else []
    if not files:
        return L + [f"No {d.upper()} aggregates yet.", ""]
    links = []
    for f in files:
        rel = os.path.relpath(f, RESM)
        n = len(rcsv(f)) if f.endswith(".csv") else None
        links.append(f"[{os.path.basename(rel)}]({rel})" + (f" ({n} rows)" if n is not None else ""))
    if facts:
        return L + ["Tables and figures: " + ", ".join(links) + ".", ""]
    return L + [f"- {x}" for x in links] + [""]


def main():
    os.makedirs(RESM, exist_ok=True)
    lanes, _ = lane_rows()
    val = merged_validation()
    prim = primary(val, lanes)
    devs = merged_deviations()
    m0, m0_verdicts = m0_section()
    c_parts = part_sections(f"{RESM}/verdict_parts/m1_m6.md")
    with open(f"{RESM}/REPORT.md.tmp", "w") as fh:
        w = lambda s="": fh.write(s + "\n")
        w("# Phase M | Which recurrent updates change the cost of solving a problem?")
        w()
        w(f"Generated {time.strftime('%Y-%m-%d %H:%M %Z')} by src/m_report.py from whatever has finished "
          f"([STATUS](STATUS.md), [deviations](deviations.md), [validation](validation.csv), [coverage](coverage.csv), "
          f"[costs](costs.csv), [primary](primary.csv)). Plan: docs/phase-m-representation-dynamics.md. Historical "
          f"(J-L / I) items are exploratory; only the fresh M7 synthetic blind block is confirmatory.")
        w()
        n = {}
        for r in lanes:
            n[r["status"].split(" ")[0]] = n.get(r["status"].split(" ")[0], 0) + 1
        w("Lanes: " + (", ".join(f"{v} {k}" for k, v in sorted(n.items())) if n else "none submitted yet") + ".")
        w()
        w("## Primary contrasts (M7, fresh synthetic blind; Holm over four)")
        w()
        w("| test | n | estimate | 95% CI | p | Holm p | status |\n|---|---|---|---|---|---|---|")
        for r in prim:
            ci = f"[{r['lo']:.1f}, {r['hi']:.1f}]" if r["lo"] is not None else ""
            est = f"{r['estimate']:.2f}" if r["estimate"] is not None else ""
            pv = f"{r['p']:.4f}" if r["p"] is not None else ""
            w(f"| {r['test']} | {r['n']} | {est} | {ci} | {pv} | {r['p_holm']} | {r['status']} |")
        w()
        w("Positive = more tokens to a correct finish under rollback (wrong or unfinished counted as 2,048). "
          "Unavailable / interim / gate-failed tests enter Holm as p = 1. Non-significance is not equivalence.")
        w()
        w("## Measured facts")
        w()
        w("### M0 — measurement")
        w()
        for l in m0:
            w(l)
        for d, title in (("m1", "M1 — layer × pass map"), ("m2", "M2 — direction and trajectory"),
                         ("m3", "M3 — output-space decomposition"), ("m4", "M4 — readability of intermediate results"),
                         ("m5", "M5 — geometry"), ("m6", "M6 — attention, MLP, routing"), ("m7", "M7 — causal rollback")):
            w(f"### {title}")
            w()
            for l in dir_section(d, c_parts.get(d.upper())):
                w(l)
        w("## Verdicts per prediction")
        w()
        w("Measured facts are labelled by model and runtime; TML results come from a runtime that failed validation "
          "unless a validation row says otherwise, and are diagnostic.")
        w()
        if m0_verdicts:
            w("- **Does the negative JS–motion Spearman survive tie-aware ranks and matched intervals?** " +
              " ".join(m0_verdicts))
        else:
            w("- **Does the negative JS–motion Spearman survive tie-aware ranks and matched intervals?** Not yet measured.")
        parts = sorted(glob.glob(f"{RESM}/verdict_parts/*.md"))
        for p in parts:
            sec = part_sections(p)
            if "Verdicts" in sec:  # facts are rendered under Measured facts; only the verdict list here
                w(f"- **{os.path.basename(p)[:-3]}**: {sec['_head']}")
                for l in sec["Verdicts"].splitlines():
                    w("  " + l if l.strip() else "")
            else:
                w(f"- **{os.path.basename(p)[:-3]}**: " + open(p).read().strip().replace("\n", " "))
        if not any("m7" in os.path.basename(p).lower() for p in parts):
            w("- **Do state updates change the cost of correct reasoning (M7)?** Untested: no M7 blind result yet.")
        w()
        w("## Diagnostic runs")
        w()
        diag = [r for r in val if str(r.get("gate_pass", r.get("gate", ""))).lower() in ("false", "fail", "0")]
        fails = [r for r in val if str(r.get("passes", "")).lower() == "false"]
        if fails:
            byv = {}
            for r in fails:
                byv.setdefault((r.get("model", ""), r.get("variant", "")), []).append(
                    f"{r.get('metric', '')} {r.get('value', '')} (threshold {r.get('threshold', '')})")
            for (m, v), ms in byv.items():
                w(f"- {m} {v}: failed {'; '.join(ms)}. Every result on this backend is diagnostic.")
        if any(r["status"].startswith("diagnostic") for r in prim):
            w("- M7 TML blocks B/C/N/L ran on HF bf16 as diagnostics (lanes released 2026-12-30). bf16 batch-shape "
              "noise (max |Δlogit| 1.6–2.2) is as large as the median rollback (1.27). Both TML primaries enter "
              "Holm as p = 1; see m7/effects.csv (model = tml).")
        if diag:
            for r in diag:
                w(f"- {r.get('lane')}: {r.get('model', '')} depth {r.get('depth', '')} failed its gate "
                  f"(greedy {r.get('greedy_agreement', '')}, lp median {r.get('lp_err_median', '')}); results on this "
                  f"backend are diagnostic only.")
        elif not fails:
            w("- No gate failure recorded in validation_parts yet. Inherited from J-L: the TML HF runtime failed J0 "
              "(greedy .979/.984 < .99); M0 TML rows use it and are diagnostic.")
        w()
        w("## Untested hypotheses")
        w()
        for r in prim:
            if r["status"] != "available" and not r["status"].startswith("diagnostic"):
                w(f"- {r['test']}: {r['status']}.")
        w("- TML M1–M6: there is no validated hook backend.")
        w("- M4 solver-state readability on synthetic tasks (next / previous / foil state) was not implemented.")
        w("- M6: relating branch norms and alignment to JS, verified corrections and future text cost was not computed; "
          "routing maps do not apply (Dory and Ouro are dense).")
        w("- M7: multi-site or every-step rollback, other layers, and passes before D were not tested.")
        w()
        w("## Outstanding work and resume")
        w()
        out = [r for r in lanes if r["status"] != "completed"]
        for r in out:
            w(f"- `{r['lane']}` — {r['status']}; resume: `bash script/phase_m.sh resume` (lane cmd `{r['cmd']}`)")
        if not out:
            w("- No outstanding Phase M lanes." if lanes else "- No Phase M GPU lanes submitted yet.")
        w()
        w(f"Deviation sections merged: {len(devs)}.")
    os.replace(f"{RESM}/REPORT.md.tmp", f"{RESM}/REPORT.md")
    print(f"[m report] wrote {RESM}/REPORT.md; primary: " + ", ".join(f"{r['test']}={r['status'].split(' ')[0]}" for r in prim))


if __name__ == "__main__":
    main()
