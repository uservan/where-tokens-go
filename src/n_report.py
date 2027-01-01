"""Phase N report -> results/phase_n/{REPORT.md, primary.csv, validation.csv, coverage.csv, deviations.md, claims.csv}.

CPU; partial allowed; reads whatever exists and never reports queued work as complete. Lane contracts (all optional):
  results/phase_n/validation_parts/<lane>.csv  gate rows: model, variant, depth, metric, value, threshold, passes, source
  results/phase_n/deviations_parts/<lane>.md   timestamped deviation bullets
  results/phase_n/verdict_parts/<lane>.md      '### <Nx>' measured-fact sections and a '### Verdicts' section
  results/phase_n/primary_parts/<lane>.csv     primaries only: test, model, contrast, measure, n, estimate, lo, hi, p,
                                               status (available / interim / diagnostic / unavailable), runtime
  results/phase_n/claims_parts/<lane>.csv      optional claim-matrix rows: claim, model, dataset, n, estimate, lo, hi,
                                               status, limitation, source
Primary family (six, two-sided Holm; unavailable, interim, diagnostic, pending-gate or ambiguous rows count p = 1 for
the adjustment only). A row is picked ONLY by exact (test, measure) match - never "the first cost row" (Phase M bug):
  N2-<m>  contrast D_writer_minus_S_writer     measure p_correct@1024          N2 natural, equal reader weight
  N5-<m>  contrast rollback32_minus_random32   measure fp_suffix_tokens@2048   N5 synthetic blind, failures = 2048
for m in tml, dory, ouro. Backend gate (N5 only; N2 uses native serving generation, the validated reference):
diagnostic if any validation_parts row for that model and the row's runtime has passes=False, or (TML) the Phase M
manifest outputs/phase_m/manifest/tml_backend.json has pass=false unless lane B's N1 rows for TML (validation_parts/
n1*.csv or b*.csv) exist and all pass. No validation row for the runtime -> 'pending gate'. A lane's own status is
never upgraded. Lanes of the test's group (n2 / n5) whose tag names the model and that are not completed -> interim.
  python src/n_report.py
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
from n_status import BUDGET, N5_RESERVE, lane_rows  # noqa: E402

RESN = "results/phase_n"
MODELS = ("tml", "dory", "ouro")
SPEC = {}
for _m in MODELS:
    SPEC[f"N2-{_m}"] = dict(model=_m, group="n2", contrast="D_writer_minus_S_writer", measure="p_correct@1024",
                            needs_gate=False,
                            desc="natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight")
    SPEC[f"N5-{_m}"] = dict(model=_m, group="n5", contrast="rollback32_minus_random32", measure="fp_suffix_tokens@2048",
                            needs_gate=True,
                            desc="synthetic blind 32-site rollback minus matched random, suffix tokens to correct "
                                 "(wrong/unfinished = 2048)")
ORDER = [f"N2-{m}" for m in MODELS] + [f"N5-{m}" for m in MODELS]


def rcsv(p):
    try:
        return list(csv.DictReader(open(p)))
    except (OSError, csv.Error):
        return []


def fnum(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def truthy(v):
    s = str(v).strip().lower()
    return True if s in ("true", "1", "pass", "yes") else False if s in ("false", "0", "fail", "no") else None


def merged_validation():
    rows = []
    for f in sorted(glob.glob(f"{RESN}/validation_parts/*.csv")):
        lane = os.path.basename(f)[:-4]
        for r in rcsv(f):
            rows.append(dict(lane=lane, **r))
    wcsv(f"{RESN}/validation.csv", rows)
    return rows


def tml_manifest_pass():
    f = "outputs/phase_m/manifest/tml_backend.json"
    try:
        return bool(json.load(open(f)).get("pass"))
    except (OSError, ValueError):
        return False


def n1_tml_pass(val, runtime=""):
    rows = [r for r in val if r.get("lane", "").lower().startswith(("n1", "b")) and
            r.get("model", "").lower().startswith("tml")]
    if runtime:
        rr = [r for r in rows if r.get("variant") and (r["variant"] in runtime or runtime in r["variant"])]
        rows = rr or rows
    return bool(rows) and all(truthy(r.get("passes")) is True for r in rows)


def gate(model, runtime, val):
    """True (validated) / False (failed) / None (no validation row for this runtime yet)."""
    rows = [r for r in val if r.get("model", "").lower().split("_")[0] == model]
    if runtime:
        rr = [r for r in rows if r.get("variant") and (r["variant"] in runtime or runtime in r["variant"])]
        rows = rr
    if any(truthy(r.get("passes")) is False for r in rows):
        return False
    if model == "tml" and not tml_manifest_pass() and not n1_tml_pass(val, runtime):
        return False
    if not rows:
        return None
    return True


def lanes_running(group, model, lanes):
    sel = [r for r in lanes if r.get("group") == group and model in r["lane"]]
    # a lane held as superseded will never run and carries no pending work for the test
    return [r["lane"] for r in sel if r["status"] != "completed" and not r["status"].startswith("held (superseded")]


def primary(val, lanes):
    parts = []
    for f in sorted(glob.glob(f"{RESN}/primary_parts/*.csv")):
        for r in rcsv(f):
            parts.append(dict(r, _file=os.path.relpath(f, RESN)))
    out = []
    for t in ORDER:
        sp = SPEC[t]
        cand = [r for r in parts if r.get("test", "").strip() == t and r.get("measure", "").strip() == sp["measure"]]
        same_test = [r for r in parts if r.get("test", "").strip() == t]
        base = dict(test=t, model=sp["model"], contrast=sp["contrast"], measure=sp["measure"], description=sp["desc"])
        if len(cand) > 1:
            out.append(dict(base, n=0, estimate=None, lo=None, hi=None, p=None, runtime="",
                            status=f"ambiguous ({len(cand)} rows with the exact test and measure; fix the part)",
                            source=";".join(r["_file"] for r in cand)))
            continue
        if not cand:
            st = "unavailable (not yet run)"
            if same_test:
                st = ("unavailable (rows for this test exist but none with the exact primary measure "
                      f"{sp['measure']}: found {sorted(set(r.get('measure', '') for r in same_test))})")
            out.append(dict(base, n=0, estimate=None, lo=None, hi=None, p=None, runtime="", status=st,
                            source=";".join(sorted(set(r["_file"] for r in same_test)))))
            continue
        r = cand[0]
        lane_st = (r.get("status") or "").strip().lower()
        if r.get("contrast", "").strip() and r["contrast"].strip() != sp["contrast"]:
            st = f"unavailable (contrast '{r['contrast']}' is not the primary contrast {sp['contrast']})"
        elif not lane_st.startswith("available"):
            st = r.get("status") or "unavailable (no status)"
        else:
            st = "available"
            run = lanes_running(sp["group"], sp["model"], lanes)
            if run:
                st = f"interim ({', '.join(run)} not completed; not a final result)"
            if sp["needs_gate"]:
                g = gate(sp["model"], r.get("runtime", ""), val)
                if g is False:
                    st = "diagnostic (backend gate failed)"
                elif g is None and st == "available":
                    st = "pending gate (no validation row for this runtime)"
        if fnum(r.get("p")) is None and st == "available":
            st = "unavailable (no p value)"
        out.append(dict(base, n=r.get("n", ""), estimate=fnum(r.get("estimate")), lo=fnum(r.get("lo")),
                        hi=fnum(r.get("hi")), p=fnum(r.get("p")), runtime=r.get("runtime", ""), status=st,
                        source=r["_file"]))
    ps = [x["p"] if (x["p"] is not None and x["status"] == "available") else 1.0 for x in out]
    for x, pf, a in zip(out, ps, holm(ps)):
        x["p_for_holm"] = round(pf, 5)
        x["p_holm"] = round(a, 5)
    wcsv(f"{RESN}/primary.csv", out)
    return out


def merged_deviations():
    parts = sorted(glob.glob(f"{RESN}/deviations_parts/*.md"))
    with open(f"{RESN}/deviations.md.tmp", "w") as fh:
        fh.write("# Phase N deviations from docs/phase-n-cross-model-evidence.md\n\n")
        fh.write("Merged from results/phase_n/deviations_parts/<lane>.md (one section per lane).\n\n")
        for p in parts:
            fh.write(f"## {os.path.basename(p)[:-3]}\n\n{open(p).read().strip()}\n\n")
        if not parts:
            fh.write("None recorded yet.\n")
    os.replace(f"{RESN}/deviations.md.tmp", f"{RESN}/deviations.md")
    return parts


def merged_coverage():
    rows = [dict(kind="output_keys", **r) for r in rcsv(f"{RESN}/coverage_keys.csv")]
    rows += [dict(kind="availability", **r) for r in rcsv(f"{RESN}/n0/availability.csv")]
    for f in sorted(glob.glob(f"{RESN}/coverage_parts/*.csv")):
        rows += [dict(kind="lane:" + os.path.basename(f)[:-4], **r) for r in rcsv(f)]
    wcsv(f"{RESN}/coverage.csv", rows)
    return rows


def part_sections(path):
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


def claims(prim):
    rows = []
    for r in prim:
        sig = r["status"] == "available" and r["p_holm"] < .05
        if r["status"] == "available":
            verdict = "supported (Holm p < .05)" if sig else "not supported (Holm p >= .05; not equivalence)"
        else:
            verdict = "untested: " + r["status"]
        rows.append(dict(claim=f"{r['test']}: {r['description']}", model=r["model"],
                         dataset="natural panel (equal dataset then domain weight)" if r["test"].startswith("N2")
                         else "synthetic blind (equal family x length)", n=r["n"], estimate=r["estimate"], lo=r["lo"],
                         hi=r["hi"], p_holm=r["p_holm"], status=verdict,
                         limitation=("serving runtime; behavior only" if r["test"].startswith("N2") else
                                     "single layer; 32 consecutive sites; " + (r["runtime"] or "runtime n/a")),
                         source=f"primary.csv ({r['source']})"))
    for f in sorted(glob.glob(f"{RESN}/claims_parts/*.csv")):
        for r in rcsv(f):
            rows.append(dict(r, source=r.get("source") or os.path.relpath(f, RESN)))
    wcsv(f"{RESN}/claims.csv", rows)
    return rows


def f3(v, d=3):
    v = fnum(v)
    return "" if v is None else f"{v:.{d}f}"


def forest(prim, path=f"{RESN}/fig_primary_forest.png"):
    """Two small multiples (N2 in pp, N5 in tokens; never one shared axis): estimate and 95% CI per model, Holm p in
    the label; untested rows are listed without a mark."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    ink, mute = "#257de0", "#8a8a8a"
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.2))
    for ax, fam, scale, unit in ((axs[0], "N2", 100.0, "D writer − S writer, P(correct@1024), pp"),
                                 (axs[1], "N5", 1.0, "rollback32 − random32, suffix tokens@2048")):
        rows = [r for r in prim if r["test"].startswith(fam)]
        for i, r in enumerate(rows):
            y = len(rows) - 1 - i
            ok = r["status"] == "available" and r["estimate"] is not None
            if ok:
                ax.plot([r["lo"] * scale, r["hi"] * scale], [y, y], color=ink, lw=2, solid_capstyle="round")
                ax.plot([r["estimate"] * scale], [y], "o", color=ink, ms=8, mec="white", mew=2)
                lab = f"{r['model']}  n={r['n']}  Holm p={r['p_holm']:.3g}"
            else:
                lab = f"{r['model']}  {r['status'].split(' (')[0]}"
            ax.text(0.01, y + 0.22, lab, transform=ax.get_yaxis_transform(), fontsize=8,
                    color="#222222" if ok else mute)
        ax.axvline(0, color=mute, lw=1)
        ax.set_yticks([])
        ax.set_ylim(-0.6, len(rows) - 0.2)
        ax.set_xlabel(unit, fontsize=9)
        ax.set_title(f"{fam} primary (95% CI)", fontsize=10, loc="left")
        for sp in ("top", "right", "left"):
            ax.spines[sp].set_visible(False)
        ax.grid(axis="x", color="#e6e6e6", lw=0.8)
        ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    fig.savefig(path[:-4] + ".pdf")
    plt.close(fig)
    return path


def main():
    os.makedirs(RESN, exist_ok=True)
    lanes, cost = lane_rows()
    val = merged_validation()
    prim = primary(val, lanes)
    devs = merged_deviations()
    cov = merged_coverage()
    cl = claims(prim)
    costs = rcsv(f"{RESN}/costs.csv")
    alloc = next((fnum(r.get("allocated_gpu_hours")) for r in costs if r.get("lane", "").startswith("ALLOCATED")), None)
    act = next((fnum(r.get("active_gpu_hours")) for r in costs if r.get("lane", "").startswith("ACTIVE Phase N")), None)
    parts = sorted(glob.glob(f"{RESN}/verdict_parts/*.md"))
    secs = {os.path.basename(p)[:-3]: part_sections(p) for p in parts}
    with open(f"{RESN}/REPORT.md.tmp", "w") as fh:
        w = lambda s="": fh.write(s + "\n")
        w("# Phase N | Can a recurrent update change the cost of correct reasoning?")
        w()
        w(f"Generated {time.strftime('%Y-%m-%d %H:%M %Z')} by src/n_report.py from whatever has finished "
          "([STATUS](STATUS.md), [deviations](deviations.md), [validation](validation.csv), [coverage](coverage.csv), "
          "[costs](costs.csv), [primary](primary.csv), [claims](claims.csv)). Plan: "
          "docs/phase-n-cross-model-evidence.md. Prior phases (I, J-L, M) are read-only and exploratory here.")
        w()
        n = {}
        for r in lanes:
            k = r["status"].split(" ")[0]
            n[k] = n.get(k, 0) + 1
        w("Lanes: " + (", ".join(f"{v} {k}" for k, v in sorted(n.items())) if n else "no Phase N GPU lanes yet") + ". "
          f"Budget: {f3(alloc, 1) or '?'} of {BUDGET:.0f} allocated GPU-hours used since the Phase N start (all wtg_i_* "
          f"holders, idle included, kept on purpose); active Phase N runner hours {f3(act, 1) or '?'}; N5 reserve "
          f"{BUDGET * N5_RESERVE:.1f} h.")
        w()
        w("## Primary contrasts (six; two-sided Holm)")
        w()
        w("| test | contrast | measure | n | estimate | 95% CI | p | Holm p | status | runtime |")
        w("|---|---|---|---|---|---|---|---|---|---|")
        for r in prim:
            ci = f"[{f3(r['lo'])}, {f3(r['hi'])}]" if r["lo"] is not None else ""
            w(f"| {r['test']} | {r['contrast']} | {r['measure']} | {r['n']} | {f3(r['estimate'])} | {ci} | "
              f"{f3(r['p'], 4)} | {r['p_holm']} | {r['status']} | {r['runtime']} |")
        w()
        w("Rows are matched by exact test and measure (N2: P(correct by 1,024 total tokens), D writer minus S writer; "
          "N5: suffix tokens to a correct finish with wrong or unfinished charged 2,048, 32-site rollback minus matched "
          "random). Unavailable, interim, diagnostic, pending-gate and ambiguous tests enter Holm as p = 1. "
          "Non-significance is not equivalence. A negative N5 contrast is not a benefit without the native comparison.")
        w()
        fp = forest(prim)
        if fp:
            w(f"![primary forest plot]({os.path.relpath(fp, RESN)})")
            w()
        bl = [s["Bottom line"] for s in secs.values() if s.get("Bottom line")]
        if bl:
            w("## Bottom line")
            w()
            for b in bl:
                w(b)
                w()
        w("## Budget")
        w()
        a5 = next((fnum(r.get("active_gpu_hours")) for r in costs if r.get("lane", "").startswith("ACTIVE N5")), None)
        w("| quantity | GPU-hours |\n|---|---|")
        w(f"| first-wave ceiling (allocated basis) | {BUDGET:.0f} |")
        w(f"| allocated to all wtg_i_* holders since the Phase N start (idle holders included) | {f3(alloc, 1) or '?'} |")
        w(f"| active Phase N runner hours (all n* lanes) | {f3(act, 1) or '?'} |")
        w(f"| of which N5 | {f3(a5, 1) or '?'} (reserve {BUDGET * N5_RESERVE:.1f}) |")
        w()
        w("Allocated hours exceed the ceiling because the idle GPU holders were kept running on the user's instruction "
          "(they also served Phase I / J-L / M lanes); the active Phase N work is what the ceiling was planned for. "
          "Per-lane rows: [costs.csv](costs.csv); lane states: [STATUS.md](STATUS.md).")
        w()
        w("## Claim matrix (paper-ready)")
        w()
        w("| claim | model | dataset | n | estimate [95% CI] | status | limitation | source |\n|---|---|---|---|---|---|---|---|")
        for r in cl:
            ci = f"{f3(r.get('estimate'))} [{f3(r.get('lo'))}, {f3(r.get('hi'))}]" if fnum(r.get("estimate")) is not None else ""
            w(f"| {r.get('claim', '')} | {r.get('model', '')} | {r.get('dataset', '')} | {r.get('n', '')} | {ci} | "
              f"{r.get('status', '')} | {r.get('limitation', '')} | {r.get('source', '')} |")
        w()
        w("## Measured facts by experiment")
        w()
        for nx, title in (("N0", "N0 — evidence matrix (CPU, existing outputs)"), ("N1", "N1 — repair and validation"),
                          ("N2", "N2 — writer benefit outside logic"), ("N3", "N3 — intermediate states"),
                          ("N4", "N4 — top-K concentration in dense models"), ("N5", "N5 — continuous intervention"),
                          ("N6", "N6 — linking findings")):
            w(f"### {title}")
            w()
            got = [(lane, s[nx]) for lane, s in secs.items() if nx in s and s[nx]]
            for lane, body in got:
                w(f"*(from verdict_parts/{lane}.md)*")
                w()
                w(body)
                w()
            d = f"{RESN}/{nx.lower()}"
            files = sorted(glob.glob(f"{d}/**/*.csv", recursive=True)) + sorted(glob.glob(f"{d}/**/*.png", recursive=True))
            if files:
                w("Tables and figures: " + ", ".join(f"[{os.path.relpath(f, d)}]({os.path.relpath(f, RESN)})"
                                                  for f in files) + ".")
                w()
            if not got and not files:
                w(f"No {nx} results yet.")
                w()
        w("## Verdicts")
        w()
        for lane, s in secs.items():
            if "Verdicts" in s:
                head = "" if (s.get("_head") or "").startswith("<!--") else s.get("_head")
                w(f"- **{lane}**" + (f": {head}" if head else ""))
                for l in s["Verdicts"].splitlines():
                    w("  " + l if l.strip() else "")
        if not any("Verdicts" in s for s in secs.values()):
            w("- No verdict parts yet.")
        w()
        w("## Diagnostic runs and failed gates")
        w()
        fails = [r for r in val if truthy(r.get("passes")) is False]
        byv = {}
        for r in fails:
            byv.setdefault((r.get("lane", ""), r.get("model", ""), r.get("variant", "")), []).append(
                f"{r.get('metric', '')} {r.get('value', '')} (threshold {r.get('threshold', '')})")
        for (lane, m, v), ms in byv.items():
            w(f"- {lane}: {m} {v} failed {'; '.join(ms[:6])}{' ...' if len(ms) > 6 else ''}. Results on this backend "
              "are diagnostic.")
        if not tml_manifest_pass():
            w("- TML: the Phase M backend manifest (outputs/phase_m/manifest/tml_backend.json) records pass = false "
              "(every HF variant below the .99 greedy gate). TML intervention results stay diagnostic unless lane B's "
              "N1 validation rows for the runtime used all pass" +
              (" (they do)." if n1_tml_pass(val) else " (no passing N1 TML rows yet)."))
        w()
        w("## Figures")
        w()
        figs = sorted(glob.glob(f"{RESN}/**/*.png", recursive=True))
        for f in figs:
            w(f"- [{os.path.relpath(f, RESN)}]({os.path.relpath(f, RESN)})")
        if not figs:
            w("- None yet.")
        w()
        w("## Deviations (all lanes, verbatim from deviations_parts)")
        w()
        for p in devs:
            w(f"### {os.path.basename(p)[:-3]}")
            w()
            # demote the part's own headings below this section so the report outline stays intact
            w("\n".join(("####" + l.lstrip("#")) if l.startswith("#") else l for l in open(p).read().strip().splitlines()))
            w()
        if not devs:
            w("None recorded.")
            w()
        w("## Unsupported and untested hypotheses")
        w()
        for r in prim:
            if r["status"] == "available" and r["p_holm"] >= .05:
                w(f"- {r['test']} ({r['description']}): not supported at Holm .05 (not evidence of absence).")
            elif r["status"] != "available":
                w(f"- {r['test']}: untested as a confirmatory test — {r['status']}.")
        for lane, s in secs.items():
            for k in [k for k in s if k.startswith(("Untested", "Unsupported"))]:
                if s.get(k):
                    body = [l for l in s[k].splitlines() if l.strip()]
                    if all(l.lstrip().startswith("- ") for l in body[1:]) and len(body) > 1:
                        w(f"- {lane}: {body[0].lstrip('- ')}")
                        for l in body[1:]:
                            w("  " + l.strip())
                    else:
                        w(f"- {lane}: " + " ".join(l.strip() for l in body))
        w("- A null N5 cannot establish absence of a distributed mechanism; N6 associations are not mediation.")
        w()
        w("## Outstanding keys and resume commands")
        w()
        pend = [r for r in cov if r.get("kind") == "output_keys" and str(r.get("pending", "")).strip() not in ("", "0")]
        for r in pend:
            w(f"- {r['file']}: {r['unique_keys']} of {r['target']} keys ({r['pending']} pending)")
        out = [r for r in lanes if r["status"] != "completed"]
        for r in out:
            w(f"- `{r['lane']}` — {r['status']}; resume: `bash script/phase_n.sh resume` (lane cmd `{r['cmd']}`)")
        if not out and not pend:
            w("- No outstanding Phase N lanes." if lanes else "- No Phase N GPU lanes submitted yet.")
        w("- CPU analyses: `bash script/phase_n.sh analyze`; report: `bash script/phase_n.sh report` (the wtgn_report "
          "job does both every 4 h and pushes results/phase_n).")
        w()
        w(f"Deviation sections merged: {len(devs)}.")
    os.replace(f"{RESN}/REPORT.md.tmp", f"{RESN}/REPORT.md")
    print(f"[n report] wrote {RESN}/REPORT.md; primary: " + ", ".join(f"{r['test']}={r['status'].split(' ')[0]}" for r in prim))


if __name__ == "__main__":
    main()
