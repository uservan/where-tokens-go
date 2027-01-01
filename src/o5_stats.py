"""Phase O lane D, O5 statistics (CPU; frozen before blind outcomes are inspected). Design in o5_common.

Unit = ledger base item (trace set: item, writers averaged within item; per-writer rows separately). Per model, set
(nat | syn | trace), split and reader (S, D, and readers weighted equally), seeds averaged within item:
  p_correct@B per arm (B = 256 / 512 / 1024 / 2048 new tokens), arm - intact, deleted - superseded (necessity net of an
  equally long deletion), reader interaction (arm - intact at S) - (arm - intact at D), state regeneration (the
  correct anchor value appears in the continuation), false-value propagation (the substituted value appears; final
  answer wrong), synthetic swap consequence (final answer = world B's gold, i.e. the donated midpoint propagated) vs
  world A gold, remaining tokens (finished continuations), cap rate (unfinished at 2048).
Bootstrap: base-problem clusters within dataset (10,000 draws, seed 417, centered plus-one p), equal dataset weight
within domain, equal domain weight (o4_stats.DomJoint). BH within lane over blind rows. Cells with n < 10 flagged.
Eligibility funnel: results/phase_o/o5/funnel.csv (canonical arms from the ledger; trace localization from O4 writers).
  .venv/bin/python src/o5_stats.py -> results/phase_o/o5/*.csv, o5_forest.png, verdict_parts/o5.md
"""
import collections
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o5_common import (BUDGETS, CAP, NAT_ARMS, PRIMARY_BUDGET, RES, SD, SYN_ARMS, TRACE_ARMS, canon_text, load_jsonl,  # noqa: E402
                       localize, out_path)
from o4_stats import DomJoint, anchor_in  # noqa: E402

MODELS = ("tml", "dory", "ouro")
ARMS = {"nat": NAT_ARMS, "syn": SYN_ARMS, "trace": TRACE_ARMS}
SMALL = 10
VERDICT = "results/phase_o/verdict_parts/o5.md"


def graded(m, r):
    from g_grade import extract, grade, mc_pick
    pred = extract(m, r["out"])
    fin = r["finish"] == "stop"
    ok = fin and pred is not None and grade(r["kind"], pred, r["gold"], r["n_options"] or 10)
    cons = r.get("consequence_gold")
    return dict(finished=fin, n_gen=r["n_gen"], correct=bool(ok), wrong=fin and not ok,
                swap_follow=bool(fin and cons and pred is not None and mc_pick(pred, r["n_options"] or 10) == cons),
                regen=anchor_in(r["out"], r["_value"]), slot_echo=bool(r.get("slot_value")) and anchor_in(r["out"], r["slot_value"]))


def load(m, set_, which):
    import od_ledger as L
    Q = {q["qid"]: q for q in (L.synthetic(which) if set_ == "syn" else L.natural(which))}
    S, D = SD[m]
    R = collections.defaultdict(list)   # (qid, reader, arm, writer) -> graded list over seeds
    for Rd in (S, D):
        for r in load_jsonl(out_path(m, Rd, set_, which)):
            if r["qid"] not in Q:
                continue
            r["_value"] = Q[r["qid"]]["anchor_value"]
            R[(r["qid"], Rd, r["arm"], r.get("writer"))].append(graded(m, r))
    return Q, R


def item_vals(R, qid, S, D, arms, B, writers):
    """-> {name: value} for one item (None if the cell is missing)."""
    def cell(Rd, arm, f):
        xs = [f(g) for w in writers for g in R.get((qid, Rd, arm, w), [])]
        return float(np.mean(xs)) if xs else None
    succ = lambda g: g["correct"] and g["n_gen"] <= B   # noqa: E731
    v = {}
    for arm in arms:
        for Rd in (S, D):
            v[f"p_correct_r{Rd}_{arm}"] = cell(Rd, arm, succ)
            v[f"regen_r{Rd}_{arm}"] = cell(Rd, arm, lambda g: g["regen"])
            v[f"slot_echo_r{Rd}_{arm}"] = cell(Rd, arm, lambda g: g["slot_echo"])
            v[f"wrong_r{Rd}_{arm}"] = cell(Rd, arm, lambda g: g["wrong"])
            v[f"cap_r{Rd}_{arm}"] = cell(Rd, arm, lambda g: not g["finished"])
            fin = [g["n_gen"] for w in writers for g in R.get((qid, Rd, arm, w), []) if g["finished"]]
            v[f"remaining_tokens_r{Rd}_{arm}"] = float(np.mean(fin)) if fin else None
            if arm == "swap":
                v[f"swap_follow_r{Rd}"] = cell(Rd, arm, lambda g: g["swap_follow"])
        a, b = v[f"p_correct_r{S}_{arm}"], v[f"p_correct_r{D}_{arm}"]
        v[f"p_correct_readers_{arm}"] = None if a is None or b is None else (a + b) / 2
    for arm in arms:
        if arm == "intact":
            continue
        for sfx in (f"r{S}", f"r{D}", "readers"):
            x, y = v.get(f"p_correct_{sfx}_{arm}"), v.get(f"p_correct_{sfx}_intact")
            v[f"{arm}_minus_intact_{sfx}"] = None if x is None or y is None else x - y
        x, y = v[f"{arm}_minus_intact_r{S}"], v[f"{arm}_minus_intact_r{D}"]
        v[f"{arm}_minus_intact_S_minus_D"] = None if x is None or y is None else x - y
    if "superseded" in arms:
        x, y = v.get("p_correct_readers_deleted"), v.get("p_correct_readers_superseded")
        v["deleted_minus_superseded_readers"] = None if x is None or y is None else x - y
    return v


def funnel_rows(m, which):
    import od_ledger as L
    rows = []
    for set_, Q in (("nat", L.natural(which)), ("syn", L.synthetic(which))):
        Q = [q for q in Q if q["sub25"] or which == "pilot"]
        for arm in ARMS[set_]:
            c = collections.Counter(canon_text(q, arm)[1] if canon_text(q, arm)[0] is None else "eligible" for q in Q)
            rows += [dict(model="all", split=which, set=set_, arm=arm, reason=k, n=v, of=len(Q)) for k, v in sorted(c.items())]
    try:
        from o4_common import writers
        from o4_stats import tokenizer
        tok = tokenizer(m)
        Q = [q for q in L.natural(which) if q["sub25"] or which == "pilot"]
        for P in SD[m]:
            W = writers(m, P, which)
            c = collections.Counter()
            for q in Q:
                w = W.get(q["qid"])
                if w is None:
                    c["missing_writer"] += 1
                    continue
                txt = tok.decode(w["ids"][w["n_header"]:w["n_reason"]], skip_special_tokens=False)
                loc, why = localize(q, txt)
                c["eligible" if loc else why] += 1
            rows += [dict(model=m, split=which, set="trace", arm=f"writer{P}", reason=k, n=v, of=len(Q)) for k, v in sorted(c.items())]
    except Exception as e:
        print(f"[o5_stats] trace funnel {m}: {e}")
    return rows


def main():
    from i_boot import add_bh, row
    from jkl_common import wcsv
    os.makedirs(RES, exist_ok=True)
    t_run = time.strftime("%Y-%m-%dT%H:%M")
    res, fun, cov = [], [], []
    for m in MODELS:
        S, D = SD[m]
        for which in ("blind", "dev"):
            try:
                fun += funnel_rows(m, which)
            except Exception as e:
                print(f"[o5_stats] funnel {m} {which}: {e}")
            for set_ in ("nat", "syn", "trace"):
                try:
                    Q, R = load(m, set_, which)
                except Exception as e:
                    print(f"[o5_stats] {m} {set_} {which}: {e}")
                    continue
                if not R:
                    continue
                arms = ARMS[set_]
                wsets = [("pooled", [S, D]), (f"writer{S}", [S]), (f"writer{D}", [D])] if set_ == "trace" else [("none", [None])]
                units = sorted({k[0] for k in R})
                cov.append(dict(model=m, split=which, set=set_, items=len(units), records=sum(len(x) for x in R.values())))
                J = DomJoint(units, Q)
                for wname, ws in wsets:
                    for B in BUDGETS:
                        vals = collections.defaultdict(dict)
                        for u in units:
                            for k, x in item_vals(R, u, S, D, arms, B, ws).items():
                                vals[k][u] = x
                        for name, vv in vals.items():
                            if B != PRIMARY_BUDGET and not name.startswith("p_correct") and "minus" not in name:
                                continue
                            pt, bs, n, nds = J.stat(vv)
                            r = row(dict(model=m, split=which, set=set_, writers=wname, budget=B, contrast=name), pt, bs, n, nds)
                            r["small_cell"] = n < SMALL
                            res.append(r)
    add_bh([r for r in res if r["split"] == "blind" and "minus" in r["contrast"]])
    wcsv(f"{RES}/contrasts.csv", res)
    wcsv(f"{RES}/funnel.csv", fun)
    wcsv(f"{RES}/coverage.csv", cov)
    figure(res)
    verdict(t_run, res, cov)
    print(f"[o5_stats] {len(res)} rows")


def figure(res):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [r for r in res if r["split"] == "blind" and r["budget"] == PRIMARY_BUDGET and r["writers"] in ("none", "pooled")
            and r["contrast"].endswith("_minus_intact_readers") and r["estimate"] is not None]
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(7, .28 * len(rows) + 1))
    for i, r in enumerate(rows):
        e, lo, hi = (100 * r[k] for k in ("estimate", "lo", "hi"))
        ax.errorbar(e, i, xerr=[[e - lo], [hi - e]], fmt="o", color="#1f5f8b", capsize=2)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{r['model']} {r['set']}: {r['contrast'].replace('_minus_intact_readers', '')} - intact" for r in rows], fontsize=7)
    ax.axvline(0, color="k", lw=.6)
    ax.invert_yaxis()
    ax.set_xlabel("p_correct@1024 difference vs intact (pp, readers equal)")
    ax.set_title("O5: deletion / substitution vs intact anchor")
    fig.tight_layout()
    fig.savefig(f"{RES}/o5_forest.png", dpi=150)
    plt.close(fig)


def verdict(t_run, res, cov):
    sel = lambda **kw: [r for r in res if all(r.get(k) == v for k, v in kw.items())]  # noqa: E731
    L = ["### O5", "", f"Updated {t_run} by src/o5_stats.py (results/phase_o/o5/). Frozen 25% (lane B sub25), readers S/D, "
         "seeds 15101/15102, 2048 new tokens; p_correct at 1024 new tokens, readers weighted equally. Canonical prefixes are "
         "ledger text (prompted content); the trace set edits naturally generated O4 writer traces and is reported "
         "separately. Eligibility funnel: funnel.csv.", ""]
    for c in cov:
        L.append(f"- coverage {c['model']} {c['set']} {c['split']}: {c['items']} items, {c['records']} continuations")
    L.append("")
    for m in MODELS:
        for set_ in ("nat", "syn", "trace"):
            parts = []
            for arm in ARMS[set_][1:]:
                r = sel(model=m, split="blind", set=set_, budget=PRIMARY_BUDGET, writers="pooled" if set_ == "trace" else "none",
                        contrast=f"{arm}_minus_intact_readers")
                if r and r[0]["estimate"] is not None:
                    parts.append(f"{arm} {r[0]['estimate']:+.3f} [{r[0]['lo']:+.3f}, {r[0]['hi']:+.3f}] n={r[0]['n']}"
                                 + (" (small)" if r[0]["small_cell"] else ""))
            for nm in ("deleted_minus_superseded_readers", f"swap_follow_r{SD[m][0]}", f"swap_follow_r{SD[m][1]}"):
                r = sel(model=m, split="blind", set=set_, budget=PRIMARY_BUDGET, contrast=nm)
                if r and r[0]["estimate"] is not None:
                    parts.append(f"{nm} {r[0]['estimate']:+.3f} [{r[0]['lo']:+.3f}, {r[0]['hi']:+.3f}]")
            if parts:
                L.append(f"- {m} {set_} (blind): " + "; ".join(parts))
    L += ["", "### Verdicts", ""]
    any_ = False
    for m in MODELS:
        for set_ in ("nat", "syn", "trace"):
            r = sel(model=m, split="blind", set=set_, budget=PRIMARY_BUDGET, writers="pooled" if set_ == "trace" else "none",
                    contrast="deleted_minus_intact_readers")
            if r and r[0]["estimate"] is not None:
                any_ = True
                q = r[0].get("q_bh")
                L.append(f"- O5 {m} {set_}: deleting the anchor changes p_correct@1024 by {r[0]['estimate']:+.3f} "
                         f"(BH q={q}); {'necessity supported' if q is not None and q < .05 and r[0]['estimate'] < 0 else 'no reliable necessity effect'} (secondary).")
    if not any_:
        L.append("- O5: untested so far (no blind continuations).")
    os.makedirs(os.path.dirname(VERDICT), exist_ok=True)
    with open(VERDICT, "w") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
