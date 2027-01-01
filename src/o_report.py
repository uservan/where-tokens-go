"""Phase O report (CPU): assemble results/phase_o/*_parts into REPORT.md, primary.csv (Holm over the six O3/O4 primaries),
validation.csv, deviations.md, evidence_matrix.csv, forest and budget figures. Contract:
results/phase_o/primary_parts/CONTRACT.md (test names, contrasts, measures; non-matching / non-available rows -> p = 1
for the adjustment only). Never edits lane parts.
  python src/o_report.py
"""
import csv
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import holm  # noqa: E402
from jkl_common import wcsv  # noqa: E402

RES = "results/phase_o"
MODELS = ("tml", "dory", "ouro")
CONTRACT = {
    "O3": dict(contrast={"S_gain_minus_D_gain", "S_gain_minus_D_gain(correct-neutral)"}, measure={"p_correct@1024"},
               desc="[P(correct by 1024 | correct note) - P(.. | neutral)] at S minus the same at D; fresh natural blind"),
    "O4": dict(contrast={"G_neutral_minus_G_correct", "G(neutral)-G(correct)"},
               measure={"p_success@1024", "p_success@1024 D-writer minus S-writer, readers equal"},
               desc="G(neutral) - G(correct), G = P(success by 1024 | D writer) - P(.. | S writer), readers equal"),
}
PRIMARY = [f"{f}-{m}" for f in ("O3", "O4") for m in MODELS]


def rcsv(p):
    try:
        return list(csv.DictReader(open(p)))
    except OSError:
        return []


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def primary_table():
    rows = []
    for p in sorted(glob.glob(f"{RES}/primary_parts/*.csv")):
        for r in rcsv(p):
            r["source"] = os.path.relpath(p, RES)
            rows.append(r)
    out = []
    for t in PRIMARY:
        fam, m = t.split("-")
        hit = [r for r in rows if r.get("test") == t]
        c = CONTRACT[fam]
        base = dict(test=t, model=m, family=fam, description=c["desc"])
        if not hit:
            out.append(dict(base, n=0, status="unavailable (no primary row yet)", p_for_holm=1.0, source=""))
            continue
        if len(hit) > 1:
            out.append(dict(base, **{k: hit[0].get(k) for k in ("contrast", "measure", "n", "estimate", "lo", "hi", "p", "runtime")},
                            status=f"ambiguous ({len(hit)} rows)", p_for_holm=1.0, source=";".join(h["source"] for h in hit)))
            continue
        r = hit[0]
        st = r.get("status", "")
        ok_def = r.get("contrast") in c["contrast"] and r.get("measure") in c["measure"]
        if not ok_def:
            st = f"contract mismatch ({r.get('contrast')} / {r.get('measure')}); lane status: {st}"
        p = fnum(r.get("p"))
        pf = p if (ok_def and st.startswith("available") and p is not None) else 1.0
        out.append(dict(base, **{k: r.get(k) for k in ("contrast", "measure", "n", "estimate", "lo", "hi", "p", "runtime",
                                                       "n_by_dataset")}, status=st, p_for_holm=pf, source=r["source"]))
    for r, h in zip(out, holm([r["p_for_holm"] for r in out])):
        r["p_holm"] = round(h, 5)
        est = fnum(r.get("estimate"))
        if not str(r["status"]).startswith("available"):
            r["verdict"] = f"untested: {r['status']}"
        elif h < .05:
            r["verdict"] = "supported (Holm p < .05), positive" if est and est > 0 else "significant, negative direction"
        else:
            r["verdict"] = "not supported (Holm p >= .05; not equivalence)"
    return out


def evidence_matrix(prim):
    cells = []
    for p in sorted(glob.glob(f"{RES}/evidence_parts/*.csv")):
        cells += [dict(r, source=os.path.relpath(p, RES)) for r in rcsv(p)]
    if not cells:
        for r in prim:
            for kv in filter(None, str(r.get("n_by_dataset") or "").split(";")):
                ds, n = kv.split(":")
                cells.append(dict(test=r["test"], model=r["model"], dataset=ds, n=n, estimate="", status=r["status"],
                                  source="primary n_by_dataset"))
    o0 = rcsv(f"{RES}/o0/n2_coverage.csv")
    for r in o0:
        if r.get("set") == "cumulative":
            for ds, n in json.loads(r.get("by_dataset") or "{}").items():
                cells.append(dict(test="O0-N2-ouro(cumulative)", model="ouro", dataset=ds, n=n, estimate="",
                                  status="secondary (historical)", source="o0/n2_coverage.csv"))
    return cells


def forest(prim):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [(r["test"], fnum(r.get("estimate")), fnum(r.get("lo")), fnum(r.get("hi")), r["status"]) for r in prim]
    for r in rcsv(f"{RES}/o0/n2_primary.csv"):
        if r.get("writers") in ("1v4", "3v4") and r.get("set") in ("initial_132", "incremental", "cumulative", "s20_frozen20"):
            rows.append((f"O0 N2-ouro W{r['writers']} {r['set']} (secondary)", fnum(r.get("estimate")), fnum(r.get("lo")),
                         fnum(r.get("hi")), "secondary"))
    fig, ax = plt.subplots(figsize=(8, 0.45 * len(rows) + 1.2))
    for i, (t, e, lo, hi, st) in enumerate(rows):
        y = len(rows) - i
        if e is None:
            ax.text(0, y, "  untested", va="center", fontsize=8, color="0.45")
        else:
            col = "#1f5fa8" if str(st).startswith("available") else "#8a8a8a"
            ax.errorbar([e * 100], [y], xerr=[[(e - (lo if lo is not None else e)) * 100], [((hi if hi is not None else e) - e) * 100]],
                        fmt="o", color=col, capsize=3)
    ax.axvline(0, color="0.3", lw=.8)
    ax.set_yticks(range(len(rows), 0, -1))
    ax.set_yticklabels([r[0] for r in rows], fontsize=8)
    ax.set_xlabel("estimate, pp (95% CI; grey = not available / secondary)")
    ax.set_title("Phase O primaries (O3 interaction, O4 gap attenuation) and O0")
    fig.tight_layout()
    fig.savefig(f"{RES}/forest.png", dpi=130)
    plt.close(fig)


def budget_curves():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    series = {}
    for p in sorted(glob.glob(f"{RES}/budget_parts/*.csv")):
        for r in rcsv(p):
            series.setdefault((r["test"], r["model"], r["condition"]), []).append((fnum(r["budget"]), fnum(r["estimate"])))
    for r in rcsv(f"{RES}/o0/n2_cells.csv"):
        if r.get("set") == "cumulative" and r.get("writers") == "1v4":
            series.setdefault(("O0 N2 cumulative", "ouro", f"W{r['writer']} R{r['reader']}"), []).append(
                (fnum(r["budget"]), fnum(r["estimate"])))
    if not series:
        return False
    panels = sorted({(k[0], k[1]) for k in series})
    fig, axs = plt.subplots(1, len(panels), figsize=(4.5 * len(panels), 3.6), squeeze=False)
    for ax, pn in zip(axs[0], panels):
        for k, v in sorted(series.items()):
            if (k[0], k[1]) != pn:
                continue
            v = sorted(x for x in v if x[0] is not None and x[1] is not None)
            ax.plot([x[0] for x in v], [x[1] for x in v], marker="o", label=k[2])
        ax.set_xscale("log", base=2)
        ax.set_xlabel("total generated tokens")
        ax.set_ylabel("P(correct within budget)")
        ax.set_title(f"{pn[0]} ({pn[1]})", fontsize=9)
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(f"{RES}/budget_curves.png", dpi=130)
    plt.close(fig)
    return True


def concat(pattern, header):
    parts = sorted(glob.glob(pattern))
    txt = header + "\n\n" + "\n\n".join(f"<!-- {os.path.relpath(p, RES)} -->\n" + open(p).read().strip() for p in parts) + "\n"
    return txt, parts


def main():
    prim = primary_table()
    wcsv(f"{RES}/primary.csv", prim)
    val = []
    for p in sorted(glob.glob(f"{RES}/validation_parts/*.csv")):
        val += [dict(r, part=os.path.relpath(p, RES)) for r in rcsv(p)]
    wcsv(f"{RES}/validation.csv", val)
    ev = evidence_matrix(prim)
    wcsv(f"{RES}/evidence_matrix.csv", ev)
    dev, _ = concat(f"{RES}/deviations_parts/*.md", "# Phase O deviations (assembled from deviations_parts; do not edit here)")
    open(f"{RES}/deviations.md", "w").write(dev)
    try:
        forest(prim)
        has_budget = budget_curves()
    except Exception as e:  # figures never block the report
        print("[o report] figure failed:", e)
        has_budget = False
    L = [f"# Phase O report — {time.strftime('%Y-%m-%d %H:%M %Z')}", "",
         "Plan: docs/phase-o-intermediate-results.md. Assembled by src/o_report.py from results/phase_o/*_parts "
         "(lanes A-D). Status and costs: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv).", "",
         "## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)", "",
         "| test | contrast / measure | n | estimate (pp) [95% CI] | raw p | Holm p | status | verdict |",
         "|---|---|---|---|---|---|---|---|"]
    for r in prim:
        e, lo, hi = fnum(r.get("estimate")), fnum(r.get("lo")), fnum(r.get("hi"))
        est = f"{e * 100:+.1f} [{lo * 100:+.1f}, {hi * 100:+.1f}]" if None not in (e, lo, hi) else ""
        L.append(f"| {r['test']} | {r.get('contrast') or ''} / {r.get('measure') or ''} | {r.get('n') or 0} | {est} | "
                 f"{r.get('p') or ''} | {r['p_holm']} | {r['status']} | {r['verdict']} |")
    L += ["", "Unavailable, interim, diagnostic, ambiguous and contract-mismatched rows enter Holm as p = 1 (adjustment "
          "only). Non-significance is not equivalence. Untested is not negative.", "",
          "![forest](forest.png)", ""]
    if has_budget:
        L += ["![budget curves](budget_curves.png)", ""]
    L += ["## Evidence matrix (model x dataset; n per cell)", ""]
    if ev:
        ds = sorted({c["dataset"] for c in ev})
        tests = sorted({(c["test"], c["model"]) for c in ev})
        L.append("| test | model | " + " | ".join(ds) + " |")
        L.append("|---|---|" + "---|" * len(ds))
        for t, m in tests:
            cm = {c["dataset"]: c for c in ev if c["test"] == t and c["model"] == m}
            L.append(f"| {t} | {m} | " + " | ".join(
                (f"{cm[d]['n']}" + (f" ({fnum(cm[d]['estimate']) * 100:+.1f})" if fnum(cm[d].get("estimate")) is not None else "")
                 if d in cm else "") for d in ds) + " |")
    else:
        L.append("No per-dataset evidence yet.")
    L += ["", "## Lane verdicts", ""]
    for p in sorted(glob.glob(f"{RES}/verdict_parts/*.md")):
        L += [f"<!-- {os.path.relpath(p, RES)} -->", open(p).read().strip(), ""]
    L += ["## Validation", "", f"{len(val)} rows in [validation.csv](validation.csv); failing rows:", ""]
    fails = [v for v in val if str(v.get("passes")).lower() == "false"]
    L += [f"- {v.get('model')} {v.get('variant')} d{v.get('depth')} {v.get('metric')} = {v.get('value')} "
          f"(threshold {v.get('threshold')}; {v.get('part')})" for v in fails] or ["- none"]
    L += ["", "Deviations: [deviations.md](deviations.md).", ""]
    open(f"{RES}/REPORT.md.tmp", "w").write("\n".join(L) + "\n")
    os.replace(f"{RES}/REPORT.md.tmp", f"{RES}/REPORT.md")
    for r in prim:
        print(r["test"], r["status"][:50], r.get("p"), r["p_holm"])


if __name__ == "__main__":
    main()
