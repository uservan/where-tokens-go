"""Phase O lane D, O4 statistics (CPU; runs on whatever is complete; frozen before blind outcomes are inspected).

Unit = natural ledger ID. Cells: writer w in {S, D} (seed 15100, cut 128) x reader R in {S, D} x suffix seed
{15101, 15102} x arm {correct, neutral} (+ sham and cuts 256 / 512 on sub20). Closure: a writer that closed its
reasoning at or before the cut carries its own outcome unchanged into every arm / reader / seed.
PRIMARY per model (blind): at total generated budget 1024 (injected note excluded)
    G(arm) = P(success | D writer, arm) - P(success | S writer, arm), readers weighted equally (seeds within reader),
    test  G(neutral) - G(correct)   (positive = the correct note narrows the writer gap).
Aggregation: mean within item -> equal dataset weight within domain -> equal domain weight; base-problem clusters
resampled within dataset, jointly for every arm / reader / seed / writer (one draw matrix per analysis; 10,000 draws,
seed 417, centered plus-one two-sided p; src/i_boot.py). Secondary (BH within lane): the four raw probabilities,
G(correct), G(neutral), S-writer and D-writer note gains, G(sham) and the native writer gap (no cut) as baselines,
budgets 256..2048, note-charged equal total allowance, both-live / no-candidate-answer / no-prior-anchor subsets with
denominators, prior anchor coverage per writer, note repetition, wrong early stops and cap, cuts 256 / 512 (sub20),
leave-one-dataset / domain-out, direct model differences on shared IDs, dev split.
  .venv/bin/python src/o4_stats.py  -> results/phase_o/o4/*.csv, *.png, primary_parts/d.csv (O4 rows),
                                       verdict_parts/o4.md
"""
import collections
import json
import os
import re
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o4_common import (BUDGETS, DEPTHS, MAIN_CUT, PRIMARY_BUDGET, RES, RUNTIME, SD, SUB_CUTS, SUFFIX_SEEDS,  # noqa: E402
                       WRITER_SEED, cell_from_writer, cont_path, has_answer_proposal, item_cells, items, lane_done, load_jsonl,
                       p_cell, p_writer, success, writer_gap, writer_path)

PRIMARY_PARTS = "results/phase_o/primary_parts/d.csv"
VERDICT = "results/phase_o/verdict_parts/o4.md"
MODELS = ("tml", "dory", "ouro")


# ------------------------------------------------------------------ text helpers
def _num(s):
    s = str(s).replace(",", "").replace("$", "").strip()
    try:
        x = float(s)
    except ValueError:
        return None
    return x


_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\d])")


def anchor_in(text, value):
    """Heuristic visibility of the anchor value in text: numeric equality of any number token for numeric anchors,
    case-insensitive whole-phrase match otherwise."""
    if value is None or not text:
        return False
    v = _num(value)
    if v is not None:
        return any(_num(t) is not None and abs(_num(t) - v) < 1e-9 for t in _NUM.findall(text))
    return re.search(r"(?<!\w)" + re.escape(str(value).strip().lower()) + r"(?!\w)", text.lower()) is not None


def grade_text(m, kind, out, gold, n_options):
    from g_grade import extract, grade
    pred = extract(m, out)
    if pred is None:
        return None, "invalid"
    return pred, ("correct" if grade(kind, pred, gold, n_options or 10) else "wrong")


# ------------------------------------------------------------------ loading
def load(m, which, tok=None):
    S, D = SD[m]
    Q = {q["qid"]: q for q in items(which)}
    W, C = {}, {}
    for P in (S, D):
        for r in load_jsonl(writer_path(m, P, which)):
            if r.get("seed") != WRITER_SEED or r["qid"] not in Q:
                continue
            _, v = grade_text(m, r["kind"], r["out"], r["gold"], r["n_options"])
            r["verdict"] = v if r["finish"] == "stop" else "unfinished"
            W[(r["qid"], P)] = r
        for r in load_jsonl(cont_path(m, P, which)):
            if r["qid"] not in Q:
                continue
            _, v = grade_text(m, r["kind"], r["out"], r["gold"], r["n_options"])
            r["verdict"] = v if r["finish"] == "stop" else "unfinished"
            C[(r["qid"], r["writer"], P, r["cut"], r["arm"], r["seed"])] = r
    return Q, W, C


def prefix_text(w, cut, tok):
    nh = w["n_header"]
    return tok.decode(w["ids"][nh:nh + cut], skip_special_tokens=False)


def reason_text(w, tok):
    nh = w["n_header"]
    return tok.decode(w["ids"][nh:w["n_reason"]], skip_special_tokens=False)


def tokenizer(m):
    from transformers import AutoTokenizer
    from loops import MODELS as LM
    repo = LM[m]["repo"] if m in LM else "ByteDance/Ouro-2.6B-Thinking"
    return AutoTokenizer.from_pretrained(repo, trust_remote_code=m != "ouro")


# ------------------------------------------------------------------ bootstrap with domain weights
class DomJoint:
    """Cluster bootstrap (i_boot draws) with equal dataset weight within domain, then equal domain weight."""

    def __init__(self, units, Q):
        from i_boot import Joint
        self.J = Joint(units, lambda u: Q[u]["dataset"], lambda u: (Q[u]["dataset"], Q[u]["group"]))
        self.dom = {Q[u]["dataset"]: Q[u]["domain"] for u in units}

    def stat(self, vals):
        J = self.J
        v = np.full(len(J.units), np.nan)
        for u, x in vals.items():
            if u in J.ix and x is not None:
                v[J.ix[u]] = float(x)
        ok = np.isfinite(v)
        per, nds = collections.defaultdict(list), {}
        for d in J.dsets:
            msk = J.dsmask[d] & ok
            if not msk.sum():
                continue
            nds[d] = int(msk.sum())
            w = J.W[:, msk]
            s = w.sum(1)
            per[self.dom[d]].append((v[msk].mean(), np.where(s > 0, (w * v[msk]).sum(1) / np.maximum(s, 1e-9), np.nan)))
        if not per:
            return None, None, 0, {}
        pts = [np.mean([p for p, _ in x]) for x in per.values()]
        bss = [np.nanmean(np.vstack([b for _, b in x]), 0) for x in per.values()]
        return float(np.mean(pts)), np.nanmean(np.vstack(bss), 0), int(sum(nds.values())), nds


# ------------------------------------------------------------------ per-item values
def item_values(m, q, cells, st, S, D, arms, B, charge, wS, wD, cut, tok):
    """-> dict name -> value for one item at one budget (None = not defined for this item)."""
    v = {}
    for arm in arms:
        v[f"G_{arm}"] = writer_gap(cells, S, D, arm, B, charge_note=charge)
        for w in (S, D):
            v[f"p_w{w}_{arm}"] = p_writer(cells, w, S, D, arm, B, charge_note=charge)
            for R in (S, D):
                v[f"p_w{w}_r{R}_{arm}"] = p_cell(cells, w, R, arm, B, charge_note=charge)
    if "correct" in arms and "neutral" in arms:
        v["delta_Gneutral_minus_Gcorrect"] = v["G_neutral"] - v["G_correct"]
        v["S_writer_gain_correct_minus_neutral"] = v[f"p_w{S}_correct"] - v[f"p_w{S}_neutral"]
        v["D_writer_gain_correct_minus_neutral"] = v[f"p_w{D}_correct"] - v[f"p_w{D}_neutral"]
        for R in (S, D):   # reader-specific primary (equal-reader average = mean of the two)
            gr = lambda arm: p_cell(cells, D, R, arm, B, charge_note=charge) - p_cell(cells, S, R, arm, B, charge_note=charge)
            v[f"delta_reader{R}"] = gr("neutral") - gr("correct")
    if "sham" in arms:
        v["delta_Gsham_minus_Gcorrect"] = v["G_sham"] - v["G_correct"]
        v["delta_Gsham_minus_Gneutral"] = v["G_sham"] - v["G_neutral"]
    for arm in arms:   # wrong early stops and cap
        for w in (S, D):
            c = [cells[(w, R, s, arm)] for R in (S, D) for s in SUFFIX_SEEDS]
            v[f"wrong_w{w}_{arm}"] = np.mean([c_["finished"] and c_["verdict"] == "wrong" and c_["n_total"] <= B for c_ in c])
            v[f"unfinished_at_cap_w{w}_{arm}"] = np.mean([not c_["finished"] for c_ in c])
    # native writer gap (writers' own uninterrupted traces, no cut)
    v["G_native_writer"] = success(cell_from_writer(wD), B) - success(cell_from_writer(wS), B)
    return v


def main():
    from i_boot import add_bh, row
    from jkl_common import wcsv
    os.makedirs(RES, exist_ok=True)
    t_run = time.strftime("%Y-%m-%dT%H:%M")
    contrasts, coverage, primary, verdict, lodo, repeat, direct, evidence = [], [], [], [], [], [], [], []
    prim_vals = {}
    for m in MODELS:
        S, D = SD[m]
        lanes = []
        if os.path.exists("script/lanes_od.json"):
            lanes = [t for t in json.load(open("script/lanes_od.json"))["lanes"] if t["group"] == "o4" and m in t["tag"]]
        running = not lanes or not all(lane_done(t["tag"]) for t in lanes)   # held lanes = incomplete
        for which in ("blind", "dev"):
            try:
                Q, W, C = load(m, which)
            except Exception as e:   # ledger not frozen yet
                print(f"[o4_stats] {m} {which}: {e}")
                Q, W, C = {}, {}, {}
            tok = tokenizer(m) if W else None
            cov = dict(model=m, split=which, items=len(Q), **{f"writers_p{P}": sum(1 for k in W if k[1] == P) for P in (S, D)},
                       continuations=len(C))
            # prior anchor coverage per writer (heuristic string match of the frozen anchor value)
            for P in (S, D):
                ws = [W[(qid, P)] for qid in Q if (qid, P) in W]
                for cut in (MAIN_CUT,) + SUB_CUTS:
                    cov[f"w{P}_closed_by_{cut}"] = round(float(np.mean([not (w["n_reason"] - w["n_header"] > cut) for w in ws])), 4) if ws else None
                    cov[f"w{P}_anchor_in_prefix_{cut}"] = round(float(np.mean([anchor_in(prefix_text(w, cut, tok), Q[w["qid"]]["anchor_value"]) for w in ws])), 4) if ws else None
                cov[f"w{P}_anchor_in_full_reasoning"] = round(float(np.mean([anchor_in(reason_text(w, tok), Q[w["qid"]]["anchor_value"]) for w in ws])), 4) if ws else None
                cov[f"w{P}_native_acc@1024"] = round(float(np.mean([success(cell_from_writer(w), 1024) for w in ws])), 4) if ws else None
            coverage.append(cov)
            if not C:
                continue
            for cut, arms in [(MAIN_CUT, ("correct", "neutral"))] + [(MAIN_CUT, ("correct", "neutral", "sham"))] + \
                             [(c_, ("correct", "neutral", "sham")) for c_ in SUB_CUTS]:
                sub = "all" if arms == ("correct", "neutral") else "sub20"
                cl, st, miss = {}, {}, collections.Counter()
                for qid, q in Q.items():
                    if sub == "sub20" and not q["sub20"]:
                        continue
                    c, s_ = item_cells(q, W, C, S, D, cut, arms)
                    if c is None:
                        miss[s_] += 1
                        continue
                    cl[qid], st[qid] = c, s_
                units = sorted(cl)
                if not units:
                    continue
                pre = {qid: {P: prefix_text(W[(qid, P)], cut, tok) for P in (S, D)} for qid in units}
                subsets = {"all": units,
                           "both_live": [u for u in units if all(x == "live" for x in st[u].values())]}
                subsets["no_candidate_answer"] = [u for u in subsets["both_live"] if not any(has_answer_proposal(t) for t in pre[u].values())]
                subsets["no_prior_anchor"] = [u for u in subsets["both_live"]
                                              if not any(anchor_in(t, Q[u]["anchor_value"]) for t in pre[u].values())]
                coverage.append(dict(model=m, split=which, cut=cut, design=sub, complete_items=len(units),
                                     **{f"missing_{k}": v for k, v in miss.items()},
                                     **{f"n_{k}": len(v) for k, v in subsets.items()}))
                for sname, us in subsets.items():
                    if not us:
                        continue
                    J = DomJoint(us, Q)
                    for charge in (False, True):
                        for B in BUDGETS:
                            if charge and B not in (PRIMARY_BUDGET, 2048):
                                continue
                            if sname != "all" and B != PRIMARY_BUDGET:
                                continue
                            vals = collections.defaultdict(dict)
                            for u in us:
                                for k, x in item_values(m, Q[u], cl[u], st[u], S, D, arms, B, charge,
                                                        W[(u, S)], W[(u, D)], cut, tok).items():
                                    vals[k][u] = x
                            lab = dict(model=m, split=which, cut=cut, design=sub, subset=sname, budget=B,
                                       note_charged=charge)
                            for name, vv in vals.items():
                                pt, bs, n, nds = J.stat(vv)
                                r = row(dict(lab, contrast=name), pt, bs, n, nds)
                                contrasts.append(r)
                                if (which, cut, sub, sname, B, charge, name) == ("blind", MAIN_CUT, "all", "all", PRIMARY_BUDGET,
                                                                                 False, "delta_Gneutral_minus_Gcorrect"):
                                    status = "interim" if running else "available"
                                    primary.append(dict(test=f"O4-{m}", model=m, contrast="G_neutral_minus_G_correct",
                                                        measure="p_success@1024",
                                                        n=n, estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"],
                                                        status=status, runtime=RUNTIME[m]))
                                    prim_vals[m] = (vv, Q)
                                    verdict.append(f"- {m}: G(neutral)-G(correct) @1024 = {r['estimate']} [{r['lo']}, {r['hi']}], "
                                                   f"p={r['p']}, n={n} blind IDs ({status}); {r.get('n_by_dataset')}")
                                    for ds in sorted(set(Q[u]["dataset"] for u in us)):
                                        du = [u for u in us if Q[u]["dataset"] == ds]
                                        pt3, bs3, n3, _ = DomJoint(du, Q).stat({u: vv[u] for u in du})
                                        e = row({}, pt3, bs3, n3)
                                        evidence.append(dict(test=f"O4-{m}", model=m, dataset=ds, n=n3, estimate=e["estimate"],
                                                             lo=e["lo"], hi=e["hi"], p=e["p"], status=status))
                                    for kind, key_of in (("dataset", lambda u: Q[u]["dataset"]), ("domain", lambda u: Q[u]["domain"])):
                                        for g in sorted(set(key_of(u) for u in us)):
                                            rest = [u for u in us if key_of(u) != g]
                                            if not rest:
                                                continue
                                            pt2, bs2, n2, nds2 = DomJoint(rest, Q).stat({u: vv[u] for u in rest})
                                            lodo.append(row(dict(model=m, left_out=kind, group=g), pt2, bs2, n2, nds2))
                # repetition of the correct note's value in continuations (main cut, descriptive)
                if cut == MAIN_CUT and sub == "all":
                    for w in (S, D):
                        rs = [C[(u, w, R, cut, "correct", s)] for u in units for R in (S, D) for s in SUFFIX_SEEDS
                              if (u, w, R, cut, "correct", s) in C]
                        rep = [anchor_in(r["out"], Q[r["qid"]]["anchor_value"]) for r in rs]
                        ok = [r["finish"] == "stop" and r["verdict"] == "correct" and r["n_header"] + r["n_body"] + r["n_gen"] <= 1024 for r in rs]
                        for flag in (True, False):
                            sel = [o for o, x in zip(ok, rep) if x == flag]
                            repeat.append(dict(model=m, split=which, writer=w, arm="correct", repeats_note_value=flag,
                                               n=len(sel), share=round(len(sel) / max(1, len(rs)), 4),
                                               p_success_1024=round(float(np.mean(sel)), 4) if sel else None))
        # direct model differences on shared IDs come after the loop
    ms = [m for m in MODELS if m in prim_vals]
    for i, a in enumerate(ms):
        for b in ms[i + 1:]:
            va, Q = prim_vals[a]
            vb, _ = prim_vals[b]
            shared = sorted(set(va) & set(vb))
            if shared:
                pt, bs, n, nds = DomJoint(shared, Q).stat({u: va[u] - vb[u] for u in shared})
                direct.append(row(dict(contrast=f"O4 delta {a} minus {b} (shared IDs)"), pt, bs, n, nds))
    add_bh([r for r in contrasts if r["split"] == "blind"])
    wcsv(f"{RES}/contrasts.csv", contrasts)
    wcsv(f"{RES}/coverage.csv", coverage)
    wcsv(f"{RES}/lodo.csv", lodo)
    wcsv(f"{RES}/note_repetition.csv", repeat)
    wcsv(f"{RES}/direct_model_diff.csv", direct)
    budget = [dict(test=f"O4-{r['model']}", model=r["model"], condition=r["contrast"], budget=r["budget"], estimate=r["estimate"],
                   lo=r["lo"], hi=r["hi"]) for r in contrasts
              if (r["split"], r["cut"], r["design"], r["subset"], r["note_charged"]) == ("blind", MAIN_CUT, "all", "all", False)
              and r["contrast"] in ("G_neutral", "G_correct", "delta_Gneutral_minus_Gcorrect", "G_native_writer")]
    if PRIMARY_PARTS.startswith("results/phase_o/"):
        wcsv("results/phase_o/evidence_parts/d.csv", evidence)
        wcsv("results/phase_o/budget_parts/d.csv", budget)
    for m in MODELS:
        if not any(p["model"] == m for p in primary):
            primary.append(dict(test=f"O4-{m}", model=m, contrast="G_neutral_minus_G_correct",
                                measure="p_success@1024", n=0, estimate=None, lo=None,
                                hi=None, p=None, status="unavailable (no complete blind items)", runtime=RUNTIME[m]))
    write_primary(primary)
    figures(contrasts)
    write_verdict(t_run, primary, contrasts, coverage, verdict)
    print(f"[o4_stats] {len(contrasts)} contrasts; primary: {primary}")


def write_primary(rows):
    """Lane D owns primary_parts/d.csv; O4 rows are replaced, other lane-D rows (none yet) kept."""
    import csv
    cols = ["test", "model", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "status", "runtime"]
    keep = []
    if os.path.exists(PRIMARY_PARTS):
        keep = [r for r in csv.DictReader(open(PRIMARY_PARTS)) if not r["test"].startswith("O4-")]
    os.makedirs(os.path.dirname(PRIMARY_PARTS), exist_ok=True)
    with open(PRIMARY_PARTS + ".tmp", "w", newline="") as fh:
        wr = csv.DictWriter(fh, cols)
        wr.writeheader()
        for r in keep + sorted(rows, key=lambda r: MODELS.index(r["model"])):
            wr.writerow({k: r.get(k) for k in cols})
    os.replace(PRIMARY_PARTS + ".tmp", PRIMARY_PARTS)


def figures(contrasts):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sel = lambda **kw: [r for r in contrasts if all(r.get(k) == v for k, v in kw.items())]
    base = dict(split="blind", cut=MAIN_CUT, design="all", subset="all", note_charged=False)
    names = [("G_neutral", "G(neutral)"), ("G_correct", "G(correct)"), ("delta_Gneutral_minus_Gcorrect", "G(n) - G(c)"),
             ("G_native_writer", "native writer gap")]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    y = 0
    for m in MODELS:
        for nm, pretty in names:
            r = sel(model=m, budget=PRIMARY_BUDGET, contrast=nm, **base)
            if r and r[0]["estimate"] is not None:
                e, lo, hi = (100 * r[0][k] for k in ("estimate", "lo", "hi"))
                ax.errorbar(e, y, xerr=[[e - lo], [hi - e]], fmt="o", color="#1f5f8b" if "delta" in nm else "#888888", capsize=2)
            y += 1
        y += .5
    if not any(sel(**base)):
        plt.close(fig)
        return
    ax.axvline(0, color="k", lw=.6)
    ax.set_xlabel("percentage points (budget 1024, blind, cut 128)")
    ax.set_title("O4: D-minus-S writer gap by note arm")
    ys, k = [], 0
    for m in MODELS:
        for _ in names:
            ys.append(k)
            k += 1
        k += .5
    ax.set_yticks(ys)
    ax.set_yticklabels([f"{m}: {p}" for m in MODELS for _, p in names], fontsize=7)
    ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(f"{RES}/o4_forest.png", dpi=150)
    plt.close(fig)
    fig, axs = plt.subplots(1, 3, figsize=(10, 3), sharey=True)
    for ax, m in zip(axs, MODELS):
        for nm, c in (("G_neutral", "#888888"), ("G_correct", "#1f5f8b")):
            rs = sorted(sel(model=m, contrast=nm, **base), key=lambda r: r["budget"])
            rs = [r for r in rs if r["estimate"] is not None]
            if rs:
                ax.plot([r["budget"] for r in rs], [100 * r["estimate"] for r in rs], marker="o", color=c, label=nm)
                ax.fill_between([r["budget"] for r in rs], [100 * r["lo"] for r in rs], [100 * r["hi"] for r in rs], color=c, alpha=.15)
        ax.axhline(0, color="k", lw=.6)
        ax.set_title(m)
        ax.set_xlabel("total generated budget")
    axs[0].set_ylabel("D - S writer gap (pp)")
    axs[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(f"{RES}/o4_budget_curves.png", dpi=150)
    plt.close(fig)


def write_verdict(t_run, primary, contrasts, coverage, verdict):
    sel = lambda **kw: [r for r in contrasts if all(r.get(k) == v for k, v in kw.items())]
    L = ["### O4", "", f"Updated {t_run} by src/o4_stats.py (results/phase_o/o4/). Primary per model (blind, cut 128, budget 1024, "
         "note excluded from the budget): G(neutral) - G(correct), G = P(success | D writer) - P(success | S writer) with readers "
         "weighted equally. Positive = the correct note narrows the writer gap.", ""]
    L += verdict or ["- no complete blind items yet"]
    L += ["", "Secondary (blind, cut 128, budget 1024, point [95% CI]):", ""]
    for m in MODELS:
        S, D = SD[m]
        parts = []
        for nm in ("G_neutral", "G_correct", "G_native_writer", f"p_w{S}_neutral", f"p_w{S}_correct", f"p_w{D}_neutral",
                   f"p_w{D}_correct", "S_writer_gain_correct_minus_neutral", "D_writer_gain_correct_minus_neutral"):
            r = sel(model=m, split="blind", cut=MAIN_CUT, design="all", subset="all", budget=PRIMARY_BUDGET, note_charged=False, contrast=nm)
            if r and r[0]["estimate"] is not None:
                parts.append(f"{nm} {r[0]['estimate']:+.3f} [{r[0]['lo']:+.3f}, {r[0]['hi']:+.3f}]")
        for sub in ("both_live", "no_candidate_answer", "no_prior_anchor"):
            r = sel(model=m, split="blind", cut=MAIN_CUT, design="all", subset=sub, budget=PRIMARY_BUDGET, note_charged=False,
                    contrast="delta_Gneutral_minus_Gcorrect")
            if r and r[0]["estimate"] is not None:
                parts.append(f"delta[{sub}, n={r[0]['n']}] {r[0]['estimate']:+.3f} [{r[0]['lo']:+.3f}, {r[0]['hi']:+.3f}]")
        r = sel(model=m, split="blind", cut=MAIN_CUT, design="all", subset="all", budget=PRIMARY_BUDGET, note_charged=True,
                contrast="delta_Gneutral_minus_Gcorrect")
        if r and r[0]["estimate"] is not None:
            parts.append(f"delta[note charged] {r[0]['estimate']:+.3f} [{r[0]['lo']:+.3f}, {r[0]['hi']:+.3f}]")
        for nm in ("S_writer_gain_correct_minus_neutral", "D_writer_gain_correct_minus_neutral", "delta_Gneutral_minus_Gcorrect"):
            r = sel(model=m, split="blind", cut=MAIN_CUT, design="all", subset="all", budget=2048, note_charged=False, contrast=nm)
            if r and r[0]["estimate"] is not None:
                parts.append(f"{nm}@2048 {r[0]['estimate']:+.3f} [{r[0]['lo']:+.3f}, {r[0]['hi']:+.3f}]")
        r = sel(model=m, split="blind", cut=MAIN_CUT, design="sub20", subset="all", budget=PRIMARY_BUDGET, note_charged=False, contrast="G_sham")
        if r and r[0]["estimate"] is not None:
            parts.append(f"G_sham[sub20, n={r[0]['n']}] {r[0]['estimate']:+.3f} [{r[0]['lo']:+.3f}, {r[0]['hi']:+.3f}]")
        if parts:
            L.append(f"- {m}: " + "; ".join(parts))
    L += ["", "Coverage and prior-anchor rates: results/phase_o/o4/coverage.csv. Leave-one-out: lodo.csv. Note repetition: "
          "note_repetition.csv. Direct model differences on shared IDs: direct_model_diff.csv.", "",
          "Interpretation rule (plan O4): an attenuation with a positive baseline writer gain and improved S-writer outcomes "
          "supports an information intervention, not a full mediation claim.", "", "### Verdicts", ""]
    for p in primary:
        if p["estimate"] is None:
            L.append(f"- O4-{p['model']}: untested ({p['status']}).")
        else:
            sig = "positive (gap narrows)" if p["p"] < .05 and p["estimate"] > 0 else (
                "negative (gap widens)" if p["p"] < .05 else "no reliable change")
            L.append(f"- O4-{p['model']}: {sig}; raw p={p['p']} ({p['status']}; Holm over the six O3/O4 primaries is applied by "
                     "lane A's report).")
    os.makedirs(os.path.dirname(VERDICT), exist_ok=True)
    with open(VERDICT, "w") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
