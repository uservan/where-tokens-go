"""Phase M7 statistics (CPU). Seeds are averaged within item, items equal-weighted within family x length cell
(natural: within dataset), cells equal-weighted; cluster bootstrap over base instances / passage groups jointly across
arms (i_boot.Joint: 10,000 draws, seed 417, centered two-sided plus-one p, 95% CI). Secondary tests BH within block.
Primaries (fresh synthetic, blind): rollback - native and rollback - random failure-penalized suffix cost per model;
positive = more tokens to a correct solution under rollback. A model whose backend failed validation, or whose blind
lanes are not finished, contributes p = 1 to Holm (status says why). Ouro is exploratory (never a primary).
  python src/m7_stats.py -> results/phase_m/m7/*.csv, results/phase_m/validation_parts/m7.csv
"""
import collections
import json
import os

import numpy as np

from i_boot import Joint, add_bh, row
from m7_common import CAP, CAP_LONG, M7, MAN, OUT, RES, RES7, lane_done, load_jsonl, wcsv

MODELS = ("tml", "dory")
CAPS = (512, 1024, 2048)


def fp_cost(r, cap):
    """failure-penalized cost at a cap: correct and finished within the cap -> actual suffix length, else cap."""
    return r["n_suffix"] if r["correct"] and r["finished"] and r["n_suffix"] <= cap else cap


def success(r, cap):
    return float(r["correct"] and r["finished"] and r["n_suffix"] <= cap)


def backend_ok(m):
    """validated backend for M7 causal use: Dory fp32 (JKL J0 pass + M7 det gate); TML only with lane B's gate."""
    det = f"{M7}/det_{m}.json"
    detok = os.path.exists(det) and json.load(open(det)).get("gate_pass")
    if m == "dory":
        return bool(detok), "Dory fp32 HF (J0 pass; M7 determinism gate " + ("pass" if detok else "missing/fail") + ")"
    p = f"{OUT}/manifest/tml_backend.json"
    ok = os.path.exists(p) and json.load(open(p)).get("pass")
    return bool(ok and detok), "TML HF " + ("validated (lane B)" if ok else "not validated (lane B gate missing/failed)")


def item_arm_values(recs, metric):
    """{arm: {qid: seed-mean of metric(row)}}"""
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    for rec in recs:
        for r in rec["rows"]:
            v = metric(r)
            if v is not None:
                acc[r["arm"]][rec["qid"]].append(float(v))
    return {a: {q: float(np.mean(v)) for q, v in d.items()} for a, d in acc.items()}


METRICS = {
    "fp_cost": lambda cap: (lambda r: fp_cost(r, cap)),
    "success": lambda cap: (lambda r: success(r, cap)),
}
PLAIN = {
    "capped": lambda r: float(not r["finished"]),
    "parse_fail": lambda r: float(r["parse_fail"]),
    "uncapped_wrong": lambda r: float(r["finished"] and not r["correct"]),
    "length": lambda r: r["n_suffix"],
    "restatements": lambda r: r.get("restatements"),
    "n_wrong": lambda r: r.get("n_wrong"),
    "next_update_present": lambda r: None if r.get("next_update_status") is None else float(r["next_update_status"] == "present"),
    "first_js_vs_native": lambda r: r.get("first_js_vs_native"),
    "norm_ratio": lambda r: None if not r.get("norm_h") else r["norm_new"] / r["norm_h"],
    "norm_delta": lambda r: r.get("norm_delta"),
    "norm_u": lambda r: r.get("norm_u"),
}

CONTRASTS = {
    "B": [("rollback", "native"), ("rollback", "random"), ("identity", "native"), ("random", "native"),
          ("rollback_np", "native"), ("random_np", "native"), ("rollback_np", "random_np")],
    "N": [("rollback", "native"), ("rollback", "random"), ("identity", "native"), ("random", "native")],
    "L": [("rollback", "native"), ("rollback", "random"), ("identity", "native"), ("random", "native")],
    "C": [("rollback_a0.25", "native"), ("rollback_a0.5", "native"), ("rollback_a0.75", "native"), ("rollback", "native"),
          ("donor", "native"), ("rollback", "donor"), ("fixed_next", "native"), ("rollback", "fixed_next"),
          ("ord_rollback", "ord_native"), ("S_inject_a0.5", "S_native"), ("S_inject_a1.0", "S_native"),
          ("S_random", "S_native"), ("S_inject_a1.0", "S_random"), ("native", "S_native")],
}


def brow(pt, bs, n, nds):
    """i_boot.row plus degenerate-bootstrap guard: with no resampling variation (e.g. one cluster per cell) the
    interval and p are not defined -> p None and a flag; cells with < 2 items are counted."""
    r = row({}, pt, bs, n, nds)
    r["cells_lt2"] = sum(v < 2 for v in (nds or {}).values())
    if bs is not None and np.nanstd(bs) == 0:
        r.update(lo=None, hi=None, p=None, note="degenerate bootstrap (no resampling variation)")
    return r


def analyze(m, blk, split):
    recs = [r for r in load_jsonl(f"{M7}/{blk}_{m}.jsonl") if r["split"] == split]
    if not recs:
        return [], None
    cell = {r["qid"]: (f"{r['family']}_{r['length']}" if r["kind"] == "synth" else r["dataset"]) for r in recs}
    grp = {r["qid"]: r["group"] for r in recs}
    J = Joint(sorted(cell), cell.get, grp.get)
    out = []
    caps = CAPS + ((CAP_LONG,) if blk == "L" else ())
    vals = {}
    for name, mk in METRICS.items():
        for c in caps:
            vals[f"{name}@{c}"] = item_arm_values(recs, mk(c))
    for name, f in PLAIN.items():
        vals[name] = item_arm_values(recs, f)
    for meas, V in vals.items():
        for a in sorted(V):
            pt, bs, n, nds = J.stat(V[a])
            if pt is not None:
                out.append(dict(model=m, block=blk, split=split, measure=meas, contrast=f"level_{a}",
                                **brow(pt, bs, n, nds)))
        for a, b in CONTRASTS[blk]:
            if a in V and b in V:
                d = {q: V[a][q] - V[b][q] for q in V[a] if q in V[b]}
                pt, bs, n, nds = J.stat(d)
                if pt is not None:
                    out.append(dict(model=m, block=blk, split=split, measure=meas, contrast=f"{a}_minus_{b}",
                                    **brow(pt, bs, n, nds)))
    # correct-pair lengths: seeds where both arms are correct within the cap
    for a, b in CONTRASTS[blk][:2]:
        d = {}
        for rec in recs:
            by = {(r["arm"], r["seed"]): r for r in rec["rows"]}
            xs = [by[(a, s)]["n_suffix"] - by[(b, s)]["n_suffix"] for (arm, s) in by if arm == a and (b, s) in by
                  and success(by[(a, s)], CAP) and success(by[(b, s)], CAP)]
            if xs:
                d[rec["qid"]] = float(np.mean(xs))
        pt, bs, n, nds = J.stat(d)
        if pt is not None:
            out.append(dict(model=m, block=blk, split=split, measure="correct_pair_length", contrast=f"{a}_minus_{b}",
                            **brow(pt, bs, n, nds)))
    for r in out:
        r["n_by_cell"] = r.pop("n_by_dataset", "")
    add_bh(out)
    return out, recs


def selection(m):
    S = load_jsonl(f"{MAN}/m7_sites_{m}.jsonl")
    rows = []
    for (kind, cell, split), xs in sorted(_group(S).items(), key=lambda kv: tuple(map(str, kv[0]))):
        n = len(xs)
        e = sum(x["eligible"] for x in xs)
        why = collections.Counter(x.get("reason") for x in xs if not x["eligible"])
        rows.append(dict(model=m, kind=kind, cell=cell, split=split, n=n, eligible=e, rate=round(e / n, 3) if n else None,
                         ordinary_site=sum(bool(x.get("ordinary_end")) for x in xs if x["eligible"]),
                         reasons=";".join(f"{k}:{v}" for k, v in sorted(why.items()))))
    return rows


def _group(S):
    g = collections.defaultdict(list)
    for x in S:
        cell = f"{x.get('family')}_{x.get('length')}" if x["kind"] == "synth" else x.get("dataset")
        g[(x["kind"], cell, x["split"])].append(x)
    return g


def validation(m):
    p = f"{M7}/det_{m}.json"
    if not os.path.exists(p):
        return []
    d = json.load(open(p))
    return [dict(phase="M7", model=m, check="determinism_integrity_gate", dtype=d["dtype"], n=d["n"], mid_layer=d["mid_layer"],
                 max_identity_abs_logit=d["max_identity"], max_oneshot_vs_chunked=d["max_oneshot_vs_chunked"],
                 max_batch_vs_single=d["max_batch_vs_single"], median_rollback_abs_logit=d["median_rollback"],
                 prior_positions_identical=all(x["prior_positions_identical"] for x in d["items"]),
                 upstream_unchanged=all(x["upstream_unchanged"] for x in d["items"]),
                 downstream_changed=all(x["downstream_changed"] for x in d["items"]),
                 decode_native_eq_identity=all(x["decode_native_eq_identity"] for x in d["items"]),
                 gate_pass=d["gate_pass"])]


def main():
    os.makedirs(RES7, exist_ok=True)
    allrows, sel, val, prim = [], [], [], []
    for m in MODELS:
        if os.path.exists(f"{MAN}/m7_sites_{m}.jsonl"):
            sel += selection(m)
        val += validation(m)
        for blk in ("B", "C", "N", "L"):
            for split in ("blind", "dev"):
                rows, _ = analyze(m, blk, split)
                allrows += rows
        ok, why = backend_ok(m)
        lanes = all(lane_done(f"m7_B_{m}_s{k}") for k in (0, 1))
        for b in ("native", "random"):
            hit = [r for r in allrows if r["model"] == m and r["block"] == "B" and r["split"] == "blind"
                   and r["measure"] == f"fp_cost@{CAP}" and r["contrast"] == f"rollback_minus_{b}"]
            r = hit[0] if hit else None
            st = ("available" if ok and lanes else "interim (blind lanes still running)" if ok and r else
                  "unavailable (backend not validated)" if not ok else "unavailable (not yet run)")
            if r and not ok:
                st = "diagnostic (backend not validated)"
            prim.append(dict(test=f"M7-{m.upper() if m == 'tml' else 'Dory'}-rollback-minus-{b}", model=m,
                             contrast=f"rollback - {b}, failure-penalized suffix tokens (cap {CAP}), fresh synthetic blind",
                             n=r["n"] if r else 0, estimate=r["estimate"] if r else None, lo=r["lo"] if r else None,
                             hi=r["hi"] if r else None, p=r["p"] if r else None, status=st, runtime=why,
                             p_for_holm=r["p"] if r and st == "available" else 1.0))
    wcsv(f"{RES7}/effects.csv", allrows)
    wcsv(f"{RES7}/selection.csv", sel)
    wcsv(f"{RES7}/primary_rows.csv", prim)
    os.makedirs(f"{RES}/validation_parts", exist_ok=True)
    wcsv(f"{RES}/validation_parts/m7.csv", val)
    for p in prim:
        print(p["test"], p["status"], p["estimate"], p["p"])


if __name__ == "__main__":
    main()
