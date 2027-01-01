"""Phase P report (CPU): assemble results/phase_p/*_parts into REPORT.md, primary.csv (two-sided Holm over the six
primaries P1-<model>, P3-<model> for tml / dory / ouro), validation.csv, deviations.md and a forest plot.
Contract: results/phase_p/primary_parts/CONTRACT.md. Missing / interim / diagnostic / unavailable / ambiguous /
contract-mismatched rows enter Holm with p = 1 (adjustment only; raw p still shown). Never edits lane parts.
  python src/p_report.py
"""
import csv
import glob
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import holm  # noqa: E402
from jkl_common import wcsv  # noqa: E402

RES = "results/phase_p"
MODELS = ("tml", "dory", "ouro")
CONTRACT = {
    "P1": dict(contrast={"native_D_minus_k1", "native D minus k=1"}, measure={"pre_mention_margin", "margin", "margin_nats"},
               desc="native D minus k=1 pre-mention margin (log p correct - log p foil); O1 blind synthetic"),
    "P3": dict(contrast={"control_edited_minus_relevant_edited", "control-edited minus relevant-edited", "control_minus_relevant_KV"},
               measure={"pre_mention_margin", "margin", "margin_nats"},
               desc="control-edited margin minus relevant-edited margin (rollback to pass 1); O1 blind synthetic"),
}
PRIMARY = [f"{f}-{m}" for f in ("P1", "P3") for m in MODELS]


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
        rows += [dict(r, source=os.path.relpath(p, RES)) for r in rcsv(p)]
    out = []
    for t in PRIMARY:
        fam, m = t.split("-")
        c = CONTRACT[fam]
        base = dict(test=t, model=m, family=fam, description=c["desc"])
        hit = [r for r in rows if r.get("test") == t]
        if not hit:
            out.append(dict(base, n=0, status="unavailable (no primary row yet)", p_for_holm=1.0, source=""))
            continue
        if len(hit) > 1:
            out.append(dict(base, status=f"ambiguous ({len(hit)} rows)", p_for_holm=1.0, source=";".join(h["source"] for h in hit)))
            continue
        r = hit[0]
        st = r.get("status", "")
        ok = r.get("contrast") in c["contrast"] and r.get("measure") in c["measure"]
        if not ok:
            st = f"contract mismatch ({r.get('contrast')} / {r.get('measure')}); lane status: {st}"
        p = fnum(r.get("p"))
        out.append(dict(base, **{k: r.get(k) for k in ("contrast", "measure", "n", "estimate", "lo", "hi", "p", "runtime")},
                        status=st, p_for_holm=p if (ok and st.startswith("available") and p is not None) else 1.0,
                        source=r["source"]))
    for r, h in zip(out, holm([r["p_for_holm"] for r in out])):
        r["p_holm"] = round(h, 5)
        e = fnum(r.get("estimate"))
        if not str(r["status"]).startswith("available"):
            r["verdict"] = f"untested: {r['status']}"
        elif h < .05:
            r["verdict"] = "supported (Holm p < .05), positive" if e and e > 0 else "significant, negative direction"
        else:
            r["verdict"] = "not supported (Holm p >= .05; not equivalence)"
    return out


def forest(prim):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.5, 0.5 * len(prim) + 1.2))
    for i, r in enumerate(prim):
        y = len(prim) - i
        e, lo, hi = fnum(r.get("estimate")), fnum(r.get("lo")), fnum(r.get("hi"))
        if e is None:
            ax.text(0, y, "  untested", va="center", fontsize=8, color="0.45")
            continue
        col = "#1f5fa8" if str(r["status"]).startswith("available") else "#8a8a8a"
        ax.errorbar([e], [y], xerr=[[e - (lo if lo is not None else e)], [(hi if hi is not None else e) - e]], fmt="o",
                    color=col, capsize=3)
    ax.axvline(0, color="0.3", lw=.8)
    ax.set_yticks(range(len(prim), 0, -1))
    ax.set_yticklabels([r["test"] for r in prim], fontsize=8)
    ax.set_xlabel("margin difference, nats (95% CI; grey = not available)")
    ax.set_title("Phase P primaries (P1 history rollback, P3 dependency specificity)")
    fig.tight_layout()
    fig.savefig(f"{RES}/forest.png", dpi=130)
    plt.close(fig)


def main():
    prim = primary_table()
    wcsv(f"{RES}/primary.csv", prim)
    val = []
    for p in sorted(glob.glob(f"{RES}/validation_parts/*.csv")):
        val += [dict(r, part=os.path.relpath(p, RES)) for r in rcsv(p)]
    wcsv(f"{RES}/validation.csv", val)
    parts = sorted(glob.glob(f"{RES}/deviations_parts/*.md"))
    open(f"{RES}/deviations.md", "w").write("# Phase P deviations (assembled from deviations_parts; do not edit here)\n\n" +
                                            "\n\n".join(f"<!-- {os.path.relpath(p, RES)} -->\n" + open(p).read().strip()
                                                        for p in parts) + "\n")
    try:
        forest(prim)
    except Exception as e:  # noqa: BLE001  figures never block the report
        print("[p report] figure failed:", e)
    L = [f"# Phase P report — {time.strftime('%Y-%m-%d %H:%M %Z')}", "",
         "Plan: docs/phase-p-kv-information-flow.md. Assembled by src/p_report.py from results/phase_p/*_parts (lanes "
         "PA, PB, PC). Status / telemetry: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv). "
         "Earlier-phase inventory: [inventory.md](inventory.md). Backend: [p0/BACKEND_API.md](p0/BACKEND_API.md).", "",
         "## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)", "",
         "| test | contrast / measure | n | estimate [95% CI] | raw p | Holm p | runtime | status | verdict |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in prim:
        e, lo, hi = fnum(r.get("estimate")), fnum(r.get("lo")), fnum(r.get("hi"))
        est = f"{e:+.3f} [{lo:+.3f}, {hi:+.3f}]" if None not in (e, lo, hi) else ""
        L.append(f"| {r['test']} | {r.get('contrast') or ''} / {r.get('measure') or ''} | {r.get('n') or 0} | {est} | "
                 f"{r.get('p') or ''} | {r['p_holm']} | {r.get('runtime') or ''} | {r['status']} | {r['verdict']} |")
    L += ["", "Non-available rows enter Holm as p = 1 (adjustment only). Non-significance is not equivalence; untested is "
          "not negative. Mixed-history states may be out of distribution: P1 residuals are not 'pure current compute'.", "",
          "![forest](forest.png)", "", "## Lane verdicts", ""]
    for p in sorted(glob.glob(f"{RES}/verdict_parts/*.md")):
        L += [f"<!-- {os.path.relpath(p, RES)} -->", open(p).read().strip(), ""]
    fails = [v for v in val if str(v.get("passes")).lower() == "false"]
    L += ["## Validation", "", f"{len(val)} rows in [validation.csv](validation.csv); failing rows:", ""]
    L += [f"- {v.get('model')} {v.get('variant')} d{v.get('depth')} {v.get('metric')} = {v.get('value')} "
          f"(threshold {v.get('threshold')}; {v.get('part')})" for v in fails] or ["- none"]
    L += ["", "Deviations: [deviations.md](deviations.md).", ""]
    open(f"{RES}/REPORT.md.tmp", "w").write("\n".join(L) + "\n")
    os.replace(f"{RES}/REPORT.md.tmp", f"{RES}/REPORT.md")
    for r in prim:
        print(r["test"], str(r["status"])[:50], r.get("p"), r["p_holm"])


if __name__ == "__main__":
    main()
