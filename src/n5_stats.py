"""Phase N5 statistics (CPU): seeds averaged within item, items equal-weighted within family x length cell (natural:
within dataset), cells equal-weighted; cluster bootstrap over base problems / passage groups jointly across arms
(i_boot.Joint: 10,000 draws, seed 417, centered two-sided plus-one p, 95% CI). Secondary tests BH within lane.
Primary per model (synthetic blind, block core): rollback32 - random32 failure-penalized suffix tokens (correct finish
-> its suffix length, wrong / unfinished / parser failure -> 2048); also rollback32 - native and random32 - native.
Early finishes inside the edit window are kept and counted in a separate denominator (sensitivity excludes them).
  python src/n5_stats.py -> results/phase_n/n5/*.csv, results/phase_n/{primary,validation}_parts/n5.csv
"""
import collections
import json
import os

import numpy as np

from i_boot import Joint, add_bh, row
from n5_common import CAP, CAP_LONG, CAPS, MODELS, OUT, RES, RES5, VALIDATED, lane_done, load_jsonl, wcsv

BLOCKS = ("core", "dose", "nat", "long", "stress")


def fp_cost(r, cap):
    """failure-penalized cost at a cap: correct and finished within the cap -> its suffix length, else cap."""
    return r["n_suffix"] if r["correct"] and r["finished"] and r["n_suffix"] <= cap else cap


def success(r, cap):
    return float(bool(r["correct"] and r["finished"] and r["n_suffix"] <= cap))


METRICS = {f"fp_suffix_tokens@{c}": (lambda c: lambda r: fp_cost(r, c))(c) for c in CAPS + (CAP_LONG,)}
METRICS.update({f"success@{c}": (lambda c: lambda r: success(r, c))(c) for c in CAPS + (CAP_LONG,)})
METRICS.update({
    "accuracy_finished": lambda r: float(r["correct"]),
    "wrong": lambda r: float(r["wrong"]),
    "capped": lambda r: float(r["capped"]),
    "parse_fail": lambda r: float(r["parse_fail"]),
    "collapse": lambda r: float(r["collapse"]),
    "rep4_tail": lambda r: r.get("rep4_tail"),
    "length": lambda r: r["n_suffix"],
    "actual_edits": lambda r: r["actual"],
    "edit_shortfall": lambda r: r["intended"] - r["actual"],
    "early_finish_in_window": lambda r: float(r["early_finish_in_window"]),
    "js_first_vs_native": lambda r: r.get("js_first"),
    "js_mean_same_text": lambda r: r.get("js_mean_same_text"),
    "norm_u": lambda r: r.get("norm_u_mean"),
    "norm_delta": lambda r: r.get("norm_delta_mean"),
    "norm_ratio_post_edit": lambda r: r.get("norm_ratio_mean"),
    "diverged_at": lambda r: r.get("diverged_at"),
})


def contrasts(block, arms):
    c = [("rollback32", "random32"), ("rollback32", "native"), ("random32", "native"), ("identity", "native")]
    if block == "core":
        c += [(a, "native") for a in sorted(arms) if a.startswith("random32_x")]
        c += [("rollback32", a) for a in sorted(arms) if a.startswith("random32_x")]
    if block == "dose":
        c = [(a, "native") for a in sorted(arms) if a != "native"]
        c += [(f"rollback{k}", f"random{k}") for k in ("1", "8", "128", "32disp")]
        c += [("rollback32_half", "native"), ("donor32", "native")]
    if block == "stress":
        c = [("rollback512", "native"), ("random512", "native"), ("rollback512", "random512")]
    return [x for x in dict.fromkeys(c) if x[0] in arms and x[1] in arms]


def item_arm_values(recs, f):
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    for rec in recs:
        for r in rec["rows"]:
            v = f(r)
            if v is not None:
                acc[r["arm"]][rec["qid"]].append(float(v))
    return {a: {q: float(np.mean(v)) for q, v in d.items()} for a, d in acc.items()}


def brow(pt, bs, n, nds):
    r = row({}, pt, bs, n, nds)
    if bs is not None and np.nanstd(bs) == 0:
        r.update(lo=None, hi=None, p=None, note="degenerate bootstrap (no resampling variation)")
    return r


def early_qids(recs, arms=("native", "rollback32", "random32")):
    return {rec["qid"] for rec in recs if any(r["early_finish_in_window"] for r in rec["rows"] if r["arm"] in arms)}


def analyze(m, blk, split, sens=False):
    recs = [r for r in load_jsonl(f"{OUT}/{blk}_{m}.jsonl") if r["split"] == split]
    if not recs:
        return [], recs
    early = early_qids(recs)
    variants = [("all", recs)] + ([("excl_early_finish", [r for r in recs if r["qid"] not in early])] if sens else [])
    out = []
    for vname, rs in variants:
        if not rs:
            continue
        cell = {r["qid"]: r["cell"] for r in rs}
        grp = {r["qid"]: r["group"] or r["qid"] for r in rs}
        J = Joint(sorted(cell), cell.get, grp.get)
        arms = {x["arm"] for r in rs for x in r["rows"]}
        for meas, f in METRICS.items():
            if meas.endswith(f"@{CAP_LONG}") and blk != "long":
                continue
            V = item_arm_values(rs, f)
            for a in sorted(V):
                pt, bs, n, nds = J.stat(V[a])
                if pt is not None:
                    out.append(dict(model=m, block=blk, split=split, sample=vname, measure=meas, contrast=f"level_{a}",
                                    **brow(pt, bs, n, nds)))
            for a, b in contrasts(blk, arms):
                if a in V and b in V:
                    d = {q: V[a][q] - V[b][q] for q in V[a] if q in V[b]}
                    pt, bs, n, nds = J.stat(d)
                    if pt is not None:
                        out.append(dict(model=m, block=blk, split=split, sample=vname, measure=meas,
                                        contrast=f"{a}_minus_{b}", **brow(pt, bs, n, nds)))
        for r in out:
            if "n_by_dataset" in r:
                r["n_by_cell"] = r.pop("n_by_dataset")
    out.append(dict(model=m, block=blk, split=split, sample="all", measure="n_items_early_finish_in_window",
                    contrast="count", n=len(recs), estimate=len(early)))
    return out, recs


def det_rows(m):
    p = f"{RES5}/det_{m}.json"
    if not os.path.exists(p):
        return []
    d = json.load(open(p))
    rt = VALIDATED.get(m, f"{m}_hf")
    src = f"results/phase_n/n5/det_{m}.json"
    it = d["items"]
    R = lambda metric, value, thr, ok: dict(model=m, variant=rt, depth=d["D"], metric=metric, value=value, threshold=thr,
                                            passes=bool(ok), source=src)
    rows = [R("n5_identity_max_abs_logit", d["max_identity"], "== 0", d["max_identity"] == 0.0),
            R("n5_gate_all_integrity_checks", d["gate_pass"], "all true", d["gate_pass"]),
            R("n5_timing_edits_at_intended_steps", all(x["timing_ok"] for x in it), "all", all(x["timing_ok"] for x in it)),
            R("n5_prior_positions_identical", all(x["prior_positions_identical"] for x in it), "all",
              all(x["prior_positions_identical"] for x in it)),
            R("n5_upstream_unchanged", all(x["upstream_unchanged"] for x in it), "all", all(x["upstream_unchanged"] for x in it)),
            R("n5_downstream_changed_and_kept", all(x["downstream_changed"] for x in it), "all",
              all(x["downstream_changed"] for x in it)),
            R("n5_prune_eq_noprune", all(x["prune_eq_noprune"] for x in it), "all", all(x["prune_eq_noprune"] for x in it)),
            R("n5_packed_vs_unpacked_max_abs_logit", d["max_packed_vs_unpacked"], "<= 1e-3", d["packed_pass"])]
    info = [("n5_oneshot_vs_chunked_max_abs_logit", d["max_oneshot_vs_chunked"]),
            ("n5_median_rollback_abs_logit_window", d["median_rollback_abs_window"]),
            ("n5_repeat_native_equal_rate_128", d["repeat_native_equal_rate"])]
    rows += [dict(model=m, variant=rt, depth=d["D"], metric=k, value=v, threshold="info", passes="", source=src)
             for k, v in info]
    bp = f"{RES5}/det_{m}_bgate.json"
    if os.path.exists(bp):
        b = json.load(open(bp))
        bs = f"results/phase_n/n5/det_{m}_bgate.json"
        rows += [dict(model=m, variant=rt, depth=d["D"], metric="n5_batched_vs_b1_laneB_rule (top1 1.0, max|dlogp|<=1e-2)",
                      value=f"{b['n_rows_fail_laneB']}/{b['n_rows']} rows fail; worst {b['worst_max_abs_dlogp']:.3g}",
                      threshold="0 rows fail", passes=b["laneB_batch_rule_pass"], source=bs),
                 dict(model=m, variant=rt, depth=d["D"], metric="n5_batched_vs_b1_decision_rule (info)",
                      value=f"top1 {b['mean_top1']:.5f}, sampled {b['mean_sample_agree']:.5f}, max JS {b['worst_max_js']:.2e}",
                      threshold=b["n5_rule"], passes="", source=bs)]
    else:
        rows.append(dict(model=m, variant=rt, depth=d["D"], metric="n5_batched_vs_b1", value="pending", threshold="",
                         passes="", source="lane n5_bgate_" + m))
    return rows


def backend_ok(m):
    p = f"{RES5}/det_{m}.json"
    det = os.path.exists(p) and json.load(open(p)).get("gate_pass")
    if m == "tml":
        bp = "outputs/phase_n/manifest/n1_backends.json"
        ok = os.path.exists(bp) and json.load(open(bp)).get("tml", {}).get("pass") is True
        return bool(ok and det), "TML HF (" + ("validated by lane B" if ok else "not validated") + ")"
    return bool(det), f"{VALIDATED.get(m, m)} (Phase M hook gate; N5 det gate " + ("pass" if det else "missing/fail") + ")"


def main():
    os.makedirs(RES5, exist_ok=True)
    allrows, prim, val, cov = [], [], [], []
    for m in MODELS:
        val += det_rows(m)
        for blk in BLOCKS:
            for split in ("blind", "dev"):
                rows, recs = analyze(m, blk, split, sens=(blk == "core"))
                allrows += rows
                if recs:
                    cov.append(dict(model=m, block=blk, split=split, n_items=len(recs),
                                    n_rows=sum(len(r["rows"]) for r in recs),
                                    cells=len({r["cell"] for r in recs}),
                                    gpu_sec_packs=round(sum(r["t_sec_pack"] / max(1, r["n_pack"]) for r in recs), 1)))
        ok, why = backend_ok(m)
        lanes_done = all(lane_done(t) for t in (f"n5_core_{m}_s0", f"n5_core_{m}_s1"))
        for b in ("random32", "native"):
            hit = [r for r in allrows if r["model"] == m and r["block"] == "core" and r["split"] == "blind"
                   and r["sample"] == "all" and r["measure"] == f"fp_suffix_tokens@{CAP}" and r["contrast"] == f"rollback32_minus_{b}"]
            r = hit[0] if hit else None
            if r is None:
                st = ("unavailable (not run: no validated edit path; N1 fails HF bf16 and SGLang native hooks)"
                      if not ok else "unavailable (not yet run)")
            elif not ok:
                st = "diagnostic (backend not validated)"
            elif not lanes_done:
                st = "interim (blind core lanes running)"
            else:
                st = "available"
            test = f"N5-{m}" if b == "random32" else f"N5-{m}-rollback32-minus-native"
            prim.append(dict(test=test, model=m, contrast=f"rollback32_minus_{b}", measure=f"fp_suffix_tokens@{CAP}",
                             n=r["n"] if r else 0, estimate=r["estimate"] if r else None, lo=r["lo"] if r else None,
                             hi=r["hi"] if r else None, p=r["p"] if r else None, status=st, runtime=VALIDATED.get(m, m)
                             if ok else why))
    add_bh(allrows)
    wcsv(f"{RES5}/effects.csv", allrows)
    wcsv(f"{RES5}/coverage.csv", cov)
    os.makedirs(f"{RES}/primary_parts", exist_ok=True)
    os.makedirs(f"{RES}/validation_parts", exist_ok=True)
    wcsv(f"{RES}/primary_parts/n5.csv", [p for p in prim if p["test"].count("-") == 1])
    wcsv(f"{RES5}/primary_rows.csv", prim)
    wcsv(f"{RES}/validation_parts/n5.csv", val)
    for p in prim:
        print(p["test"], p["status"], p["n"], p["estimate"], p["p"])


if __name__ == "__main__":
    main()
