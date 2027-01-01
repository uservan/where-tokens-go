"""Phase P lane PB statistics for P1 (CPU). Frozen before any P1 intervention outcome (see results/phase_p/p1/FROZEN.md).

Input: outputs/phase_p/pb/p1/{m}_d{D}_{set}*.jsonl (p1_run). One row per (item, world, cut) with every arm.
Cut value per arm a: margin m_a = full-string log p(correct) - log p(foil) (ties dropped). Contrast c = m_native - m_a
(positive = the arm's history loses margin relative to native D). Unit = base: N3 = mean over pre cuts i (visible next
value excluded, N3 rule) then over worlds; O1 = mean over worlds (synthetic bases need both worlds, else excluded and
counted; natural items are single-world units). Cells: synthetic family x length (equal weight, i_boot dataset = cell);
natural: dataset (reported per dataset and equal-dataset). Cluster bootstrap over bases within cell (i_boot.Joint,
10,000 draws, seed 417), ONE draw matrix per (model, depth, set, population) shared by every arm and contrast.

PRIMARY (CONTRACT.md): P1-{m}: O1 blind synthetic, native D - k1, pre-mention margin; status available only when every
eligible blind base has both worlds scored, else interim. TML: unavailable (no validated intervention path).
Secondary (BH within lane): native - k (k = 2..D-1), native - prev, native - q_only, native - r_only, D - S (native),
edited D - S (k1 - S), native D - edited D (= primary contrast), each on margin, first-diverging-token margin,
per-token margin, no-delimiter margin, length-matched subset, win rate (ties 1/2); JS at the query and actual next-token
JS vs native; delta log p of the actual next token. Populations: o1 blind synthetic (primary), o1 dev synthetic, o1
natural (blind + dev, by dataset), n3 discovery (400 bases), Ouro D = 3 (secondary depth) where present.
  PYTHONPATH=src python src/p1_stats.py
"""
import collections
import csv
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh, row as brow  # noqa: E402
from p1_common import OUT, RES, SD, load_jsonl  # noqa: E402

RESP = f"{RES}/p1"
MODELS = ("tml", "dory", "ouro")
RUNTIME = {"dory": "dory_hf_fp32_B1", "ouro": "ouro_hf_fp32_B1", "tml": "none (no validated TML intervention path)"}


def win(x):
    return None if x is None else (1.0 if x > 0 else (0.5 if x == 0 else 0.0))


def cut_values(r, arms):
    """per-cut measures for each arm name (and 'S'). None where undefined."""
    out = {}
    A = dict(r["arms"])
    if r.get("native_S"):
        A["S"] = r["native_S"]
    for a in arms + ["S"]:
        x = A.get(a)
        if x is None:
            continue
        lm = r["cand_ntok"].get("value", r["cand_ntok"].get("next")) == r["cand_ntok"].get("foil", r["cand_ntok"].get("wrong"))
        out[a] = dict(margin=x.get("margin"), firstdiv=x.get("margin_firstdiv"), pertok=x.get("margin_pertok"),
                      nodelim=x.get("margin_nodelim"), win=win(x.get("margin")),
                      lenmatch=x.get("margin") if lm else None, js_q=x.get("js_q"), js_next=x.get("js_next"),
                      lp_next=x.get("lp_next_actual"))
    return out


def load_rows(m, D, st):
    rows = []
    for p in sorted(glob.glob(f"{OUT}/p1/{m}_d{D}_{st}*.jsonl")):
        rows += load_jsonl(p)
    seen, out = set(), []
    for r in rows:  # shards / reruns: keep the first row per key
        if r["key"] not in seen:
            seen.add(r["key"])
            out.append(r)
    return out


def base_values(rows, arms, need_both_worlds):
    """-> base -> {arm: {measure: value}}, cell_of, excluded counts. N3: visible pre cuts dropped."""
    acc = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list))))
    cell, ds, excl = {}, {}, collections.Counter()
    for r in rows:
        if r["set"] == "n3" and r.get("visible"):
            excl["visible_pre_cut"] += 1
            continue
        b = r["base"]
        cell[b] = r["cell"] if r["kind"] == "synthetic" else r["dataset"]
        ds[b] = r["dataset"]
        for a, mv in cut_values(r, arms).items():
            for k, v in mv.items():
                if v is not None:
                    acc[b][r["world"]][a][k].append(v)
    out = {}
    for b, W in acc.items():
        if need_both_worlds and set(W) != {"A", "B"}:
            excl["missing_world"] += 1
            continue
        d = collections.defaultdict(dict)
        arms_all = set().union(*[set(W[w]) for w in W])
        for a in arms_all:
            ks = set().union(*[set(W[w][a]) for w in W if a in W[w]])
            for k in ks:
                per_w = [np.mean(W[w][a][k]) for w in W if a in W[w] and W[w][a].get(k)]
                if len(per_w) == len(W):  # both worlds (or the single natural world) present for this measure
                    d[a][k] = float(np.mean(per_w))
        out[b] = d
    return out, cell, ds, excl


def contrasts(D):
    c = [("native_D_minus_k1", "native", "k1")]
    c += [(f"native_D_minus_k{k}", "native", f"k{k}") for k in range(2, D + 1)]
    c += [("native_D_minus_prev", "native", "prev"), ("native_D_minus_q_only", "native", "q_only"),
          ("native_D_minus_r_only", "native", "r_only"), ("D_minus_S", "native", "S"), ("editedD_k1_minus_S", "k1", "S")]
    return c


MEASURES = ("margin", "firstdiv", "pertok", "nodelim", "lenmatch", "win", "lp_next")


def analyze(m, D, st, pop, rows, need_both):
    arms = ["native"] + [f"k{k}" for k in range(1, D + 1)] + ["prev", "q_only", "r_only"]
    V, cell, ds, excl = base_values(rows, arms, need_both)
    if not V:
        return [], None
    J = Joint(sorted(V), lambda b: cell[b], lambda b: b)
    out = []
    lab = dict(model=m, depth=D, set=st, population=pop)
    for a in arms + ["S"]:  # levels
        for k in ("margin", "win", "js_q", "js_next"):
            pt, bs, n, nds = J.stat({b: V[b].get(a, {}).get(k) for b in V})
            if pt is not None:
                out.append(brow(dict(lab, kind="level", arm=a, contrast="", measure=k), pt, bs, n))
    for name, x, y in contrasts(D):
        for k in MEASURES:
            vals = {b: (V[b][x][k] - V[b][y][k]) if (k in V[b].get(x, {}) and k in V[b].get(y, {})) else None for b in V}
            pt, bs, n, nds = J.stat(vals)
            if pt is not None:
                out.append(brow(dict(lab, kind="contrast", arm=y, contrast=name, measure=k), pt, bs, n))
    prim = None
    if pop == "o1_blind_synthetic":
        vals = {b: (V[b]["native"]["margin"] - V[b]["k1"]["margin"])
                if ("margin" in V[b].get("native", {}) and "margin" in V[b].get("k1", {})) else None for b in V}
        pt, bs, n, nds = J.stat(vals)
        prim = (pt, bs, n, excl)
    if pop.startswith("o1_natural"):  # per dataset
        for d in sorted(set(ds.values())):
            for name, x, y in contrasts(D)[:1] + contrasts(D)[-3:]:
                vals = {b: (V[b][x]["margin"] - V[b][y]["margin"]) if ds[b] == d and "margin" in V[b].get(x, {})
                        and "margin" in V[b].get(y, {}) else None for b in V}
                pt, bs, n, nds = J.stat(vals)
                if pt is not None:
                    out.append(brow(dict(lab, population=f"{pop}:{d}", kind="contrast", arm=y, contrast=name,
                                         measure="margin"), pt, bs, n))
    for r in out:
        r["excluded"] = ";".join(f"{k}:{v}" for k, v in sorted(excl.items()))
    return out, prim


def expected_blind_bases():
    from p1_common import o1_items
    return {it["qid"] for it in o1_items(split="blind", kind="synthetic")}


def main():
    os.makedirs(RESP, exist_ok=True)
    allrows, prim_rows = [], []
    blind = expected_blind_bases()
    for m in MODELS:
        S, D = SD[m]
        if m == "tml":
            prim_rows.append(dict(test="P1-tml", model="tml", contrast="native_D_minus_k1", measure="pre_mention_margin",
                                  n=0, estimate="", lo="", hi="", p="", status="unavailable", runtime=RUNTIME["tml"]))
            continue
        depths = [D] + ([3] if m == "ouro" else [])
        prim = None
        for d in depths:
            for st in ("o1", "n3"):
                rows = load_rows(m, d, st)
                if not rows:
                    continue
                pops = {"n3_discovery": [r for r in rows if r["set"] == "n3"]} if st == "n3" else {
                    "o1_blind_synthetic": [r for r in rows if r["split"] == "blind" and r["kind"] == "synthetic"],
                    "o1_dev_synthetic": [r for r in rows if r["split"] == "dev" and r["kind"] == "synthetic"],
                    "o1_natural": [r for r in rows if r["split"] in ("blind", "dev") and r["kind"] == "natural"]}
                for pop, rr in pops.items():
                    if not rr:
                        continue
                    o, pr = analyze(m, d, st, pop, rr, need_both=(pop != "o1_natural"))
                    allrows += o
                    if pr is not None and d == D:
                        done_b = {r["base"] for r in rr}
                        prim = (pr, len(blind - done_b))
        if prim is None:
            prim_rows.append(dict(test=f"P1-{m}", model=m, contrast="native_D_minus_k1", measure="pre_mention_margin",
                                  n=0, estimate="", lo="", hi="", p="", status="interim",
                                  runtime=RUNTIME[m]))
            continue
        (pt, bs, n, excl), missing = prim
        r = brow({}, pt, bs, n)
        status = "available" if missing == 0 and not excl.get("missing_world") else "interim"
        prim_rows.append(dict(test=f"P1-{m}", model=m, contrast="native_D_minus_k1", measure="pre_mention_margin",
                              n=n, estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"], status=status,
                              runtime=RUNTIME[m]))
    add_bh(allrows)
    cols = ["model", "depth", "set", "population", "kind", "arm", "contrast", "measure", "n", "estimate", "lo", "hi",
            "p", "q_bh", "excluded"]
    with open(f"{RESP}/p1_stats.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(allrows)
    os.makedirs(f"{RES}/primary_parts", exist_ok=True)
    with open(f"{RES}/primary_parts/pb.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["test", "model", "contrast", "measure", "n", "estimate", "lo", "hi", "p",
                                          "status", "runtime"])
        w.writeheader()
        w.writerows(prim_rows)
    fig(allrows)
    validation()
    verdict(allrows, prim_rows)
    print(json.dumps(prim_rows, indent=1))
    return 0


def verdict(rows, prim):
    """results/phase_p/verdict_parts/p1.md (sections ### P1 and ### Verdicts), regenerated from the tables."""
    def fmt(r):
        return f"{r['estimate']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}], p={r['p']:.4f}, q={r.get('q_bh', float('nan')):.4f}, n={r['n']}"
    L = ["### P1", "",
         "Current computation vs historical KV (lane PB). Estimate = mean over bases of [margin(native D) - margin(arm)],",
         "margin = log p(correct) - log p(foil) at the pre-mention query (nats); positive = the arm's history loses margin.",
         "Mixed states (current passes reading shallower history) may be out of distribution; the residual is not",
         "'pure current-token compute'. Path: lane PA p0_backend, HF fp32, B = 1. TML unavailable (no validated path).", "",
         "| test | status | n | estimate [95% CI] | p |", "|---|---|---|---|---|"]
    for r in prim:
        est = "" if r["estimate"] in ("", None) else f"{r['estimate']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}]"
        L.append(f"| {r['test']} | {r['status']} | {r['n']} | {est} | {r['p']} |")
    key = ("native_D_minus_k1", "native_D_minus_k2", "native_D_minus_k3", "native_D_minus_prev", "native_D_minus_q_only",
           "native_D_minus_r_only", "D_minus_S", "editedD_k1_minus_S")
    for pop in sorted({(r["model"], r["depth"], r["population"]) for r in rows}):
        sel = [r for r in rows if (r["model"], r["depth"], r["population"]) == pop and r["kind"] == "contrast"
               and r["measure"] in ("margin", "firstdiv", "win") and r["contrast"] in key]
        if not sel:
            continue
        L += ["", f"**{pop[0]} D={pop[1]} {pop[2]}**", "", "| contrast | margin | first-div margin | win rate |",
              "|---|---|---|---|"]
        for c in key:
            cells = []
            for ms in ("margin", "firstdiv", "win"):
                x = [r for r in sel if r["contrast"] == c and r["measure"] == ms]
                cells.append(fmt(x[0]) if x else "")
            if any(cells):
                L.append(f"| {c} | " + " | ".join(cells) + " |")
    L += ["", "### Verdicts", ""]
    for r in prim:
        if r["status"] == "unavailable":
            L.append(f"- {r['test']}: unavailable (untested, not negative).")
        elif r["estimate"] in ("", None):
            L.append(f"- {r['test']}: pending (no blind rows yet).")
        else:
            sig = "positive" if r["lo"] > 0 else ("negative" if r["hi"] < 0 else "null (CI includes 0)")
            L.append(f"- {r['test']} ({r['status']}): {sig}; estimate {r['estimate']:+.3f} nats "
                     f"[{r['lo']:+.3f}, {r['hi']:+.3f}], raw p={r['p']} (Holm over six in p_report).")
    os.makedirs(f"{RES}/verdict_parts", exist_ok=True)
    open(f"{RES}/verdict_parts/p1.md", "w").write("\n".join(L) + "\n")


def validation():
    """outputs/phase_p/pb/gate/*.json -> results/phase_p/validation_parts/pb.csv"""
    from p1_run import TH
    spec = [("identity_max", 0.0, "=="), ("repeat_max", 0.0, "=="), ("alias_max", 0.0, "=="),
            ("passthrough_max", 0.0, "=="), ("pe_all_equal", True, "=="), ("cross_median", TH["cross_median"], "<="),
            ("cross_max", TH["cross_max"], "<="), ("ref_err_median", TH["ref_median"], "<="),
            ("ref_err_p99", TH["ref_p99"], "<="), ("ref_err_max", None, ""), ("cross_p99", None, ""),
            ("boundary_ok_frac", None, ""), ("n_cuts", None, ""), ("n_hist_max", None, ""), ("sec_per_arm", None, ""),
            ("pa_intervention_ok", True, "=="), ("gate_pass", True, "==")]
    rows = []
    for f in sorted(glob.glob(f"{OUT}/gate/*.json")):
        o = json.load(open(f))
        for k, th, op in spec:
            v = o.get(k)
            ok = "" if not op else (v == th if op == "==" else (v is not None and v <= th))
            rows.append(dict(model=o["model"], variant="hf_fp32_B1_p0backend", depth=o["depth"], metric=k, value=v,
                             threshold="" if th is None else f"{op} {th}", passes=ok,
                             source=f"p1_run --task gate ({o.get('n_cuts')} excluded cuts)"))
    os.makedirs(f"{RES}/validation_parts", exist_ok=True)
    with open(f"{RES}/validation_parts/pb.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["model", "variant", "depth", "metric", "value", "threshold", "passes", "source"])
        w.writeheader()
        w.writerows(rows)


def fig(rows):
    """k-sweep: mean margin by arm per model / population (levels), 95% CI."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return
    pops = sorted({(r["model"], r["depth"], r["population"]) for r in rows if r["kind"] == "level"})
    if not pops:
        return
    fig_, axes = plt.subplots(1, len(pops), figsize=(3.2 * len(pops), 3.2), squeeze=False)
    for ax, (m, d, pop) in zip(axes[0], pops):
        order = ["S"] + [f"k{k}" for k in range(1, d + 1)] + ["prev", "q_only", "r_only"]
        L = {r["arm"]: r for r in rows if r["kind"] == "level" and r["measure"] == "margin" and r["model"] == m
             and r["depth"] == d and r["population"] == pop}
        xs = [a for a in order if a in L]
        y = [L[a]["estimate"] for a in xs]
        lo = [L[a]["estimate"] - L[a]["lo"] for a in xs]
        hi = [L[a]["hi"] - L[a]["estimate"] for a in xs]
        ax.errorbar(range(len(xs)), y, yerr=[lo, hi], fmt="o", color="#3b6ea5", capsize=2)
        ax.set_xticks(range(len(xs)))
        ax.set_xticklabels(xs, rotation=60, fontsize=7)
        ax.axhline(0, color="#999", lw=.6)
        ax.set_title(f"{m} D={d}\n{pop}", fontsize=8)
        ax.set_ylabel("margin (nats)", fontsize=8)
    fig_.tight_layout()
    fig_.savefig(f"{RESP}/fig_p1_ksweep.png", dpi=140)


if __name__ == "__main__":
    raise SystemExit(main())
