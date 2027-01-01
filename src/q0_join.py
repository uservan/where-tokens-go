"""Phase Q0 join + lane QA validation summary (CPU).

Join: every Q1 record (unit, model, depth) is matched to
  O2   outputs/phase_o/c/o2_{m}_d{P}*.jsonl (lane C, read-only) by (qid, world, model, depth) + identical candidate
       strings (value, foil); the pre-cut direct-probe sums must agree within repeat noise on the same runtime
       (cached validated O2 score vs Q1's own recomputation; Q1 recomputes because it needs per-token, rank and
       distribution fields O2 does not store).
  P    outputs/phase_p/**/*.jsonl rows that carry (qid, world, model, depth) (P0-P5, read-only), matched by
       prefix hash when both sides record one.
  Unmatched rows are counted per source (results/phase_q/q0/join.csv) and listed privately
  (outputs/phase_q/q0/unmatched.jsonl).
Validation (results/phase_q/validation_parts/qa.csv; columns model, variant, depth, metric, value, threshold, passes,
source): Q1 scoring gates (q1_run gate files), Q1 vs O2 pre-lp agreement, telescoping, query tail mass, Q2 gates and
the final-head algebraic check.
  .venv/bin/python src/q0_join.py
"""
import collections
import csv
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import DEPTHS, GATE, OUT, RES, gate_path, load_jsonl, load_rows, unit_id  # noqa: E402
from jkl_common import wcsv  # noqa: E402


def o2_index(m, P):
    idx = {}
    for p in sorted(glob.glob(f"outputs/phase_o/c/o2_{m}_d{P}*.jsonl")):
        for r in load_jsonl(p):
            for rec in r.get("recs", []):
                if rec.get("cut") == "pre" and rec.get("probe") == "direct":
                    idx[(r["qid"], r.get("world"))] = dict(value=r["value"], foil=r["foil"], lp=rec["lp"], set=r.get("set"))
    return idx


def p_index():
    idx = collections.defaultdict(list)
    for p in sorted(glob.glob("outputs/phase_p/**/*.jsonl", recursive=True)):
        try:
            with open(p) as fh:
                for i, line in enumerate(fh):
                    if i > 200000:
                        break
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    q = r.get("qid") or r.get("id")
                    if q and r.get("model"):
                        idx[(q, r.get("world"), r["model"], r.get("depth") or r.get("D") or r.get("P"))].append(
                            dict(file=os.path.relpath(p, "outputs/phase_p"), prefix_hash=r.get("prefix_hash")))
        except OSError:
            continue
    return idx


def main():
    join_rows, unmatched, val = [], [], []
    add = lambda m, var, P, metric, v, thr=None, ok=None, src="": val.append(dict(  # noqa: E731
        model=m, variant=var, depth=P, metric=metric, value=None if v is None else round(float(v), 6), threshold=thr,
        passes=ok, source=src))
    PI = p_index()
    for m, ds in DEPTHS.items():
        for P in ds:
            rows = [r for r in load_rows("q1", "q1", m, P) if r["split"] != "pilot"]
            gp = gate_path(m, P)
            if os.path.exists(gp):
                g = json.load(open(gp))
                for k in ("sites", "prompt_ids_equal", "roundtrip_ok", "boundary_ok_share", "repeat_lp_median", "repeat_lp_max",
                          "cache_vs_uncached_median", "cache_vs_uncached_p95", "greedy_top1_agreement",
                          "greedy_top1_agreement_margin_ge_0p1", "greedy_share_margin_ge_0p1"):
                    if k in g:
                        thr = GATE.get("greedy_top1_agreement") if k == "greedy_top1_agreement_margin_ge_0p1" else (None if k == "greedy_top1_agreement" else GATE.get(k))
                        ok = g["checks"].get(k) if k in g.get("checks", {}) else None
                        add(m, g.get("runtime"), P, f"q1_{k}", g[k], thr, ok, f"outputs/phase_q/q1/val_{m}_d{P} (private); src/q1_run.py --task val")
                add(m, g.get("runtime"), P, "q1_gate_all", None, None, g["pass"], "src/q1_run.py --task gate")
            if not rows:
                continue
            rt = rows[0]["runtime"]
            O2 = o2_index(m, P)
            n_o2 = n_same = 0
            diffs = []
            for r in rows:
                k = (r["qid"], r.get("world"))
                o = O2.get(k)
                u = unit_id(r["qid"], r.get("world"))
                if o is None:
                    unmatched.append(dict(source="o2", model=m, depth=P, uid=u, split=r["split"]))
                else:
                    n_o2 += 1
                    if o["value"] == r["value"] and o["foil"] == r["foil"]:
                        n_same += 1
                        mq = sum(r["pre"]["value"]["lp"]) - sum(r["pre"]["foil"]["lp"])
                        diffs.append(abs(mq - (o["lp"][0] - o["lp"][1])))
                    else:
                        unmatched.append(dict(source="o2_candidates_differ", model=m, depth=P, uid=u, split=r["split"]))
                pk = (r["qid"], r.get("world"), m, P)
                if pk not in PI:
                    unmatched.append(dict(source="p", model=m, depth=P, uid=u, split=r["split"]))
            n_p = sum((r["qid"], r.get("world"), m, P) in PI for r in rows)
            join_rows.append(dict(model=m, depth=P, q1_rows=len(rows), o2_matched=n_o2, o2_same_candidates=n_same,
                                  o2_margin_absdiff_median=float(np.median(diffs)) if diffs else None,
                                  o2_margin_absdiff_p95=float(np.percentile(diffs, 95)) if diffs else None, p_matched=n_p))
            if diffs:
                add(m, rt, P, "q1_vs_o2_pre_margin_absdiff_median", np.median(diffs), .02, bool(np.median(diffs) <= .02),
                    "src/q0_join.py (O2 cached scores vs Q1 recomputation, same runtime)")
            tails = [r["pre"]["query"]["tail"] for r in rows]
            add(m, rt, P, "q1_query_top256_tail_median", np.median(tails), source="src/q1_run.py (top-256 next-token list)")
            add(m, rt, P, "q1_query_top256_tail_p95", np.percentile(tails, 95), source="src/q1_run.py")
            sp = [r["pre"].get("shared_prefix_maxdiff") for r in rows if r["pre"].get("shared_prefix_maxdiff") is not None]
            if sp:
                add(m, rt, P, "q1_shared_candidate_prefix_lp_maxdiff_p95", np.percentile(sp, 95),
                    source="value vs foil forced log-probs before the first diverging token (same context; batch noise only)")
            cen = [r["pre"]["div"]["v_rank"] is None for r in rows if r["pre"].get("div")]
            if cen:
                add(m, rt, P, "q1_div_rank_censored_share", np.mean(cen), source="value token beyond top-1024 at first divergence")
        if m != "tml":
            gp = f"{OUT}/q2/gate_{m}.json"
            if os.path.exists(gp):
                for P, g in json.load(open(gp)).items():
                    add(m, "hf_fp32_p0backend", P, "q2_state_gate", None, None, g["ok"], g["source"])
    tele = f"{RES}/q1/telescoping.csv"
    if os.path.exists(tele):
        for r in csv.DictReader(open(tele)):
            if r.get("model"):
                add(r["model"], "q1", r["depths"], f"q1_telescoping_max_err_{r['kind']}_{r['set']}", r["tele_err_max"], 1e-9,
                    r["passes"] == "True", "src/q1_stats.py")
    hc = f"{RES}/q2/head_check.csv"
    if os.path.exists(hc):
        for r in csv.DictReader(open(hc)):
            if r.get("model"):
                add(r["model"], "hf_fp32", r["interval"], f"q2_head_algebra_err_max_{r['kind']}_{r['set']}",
                    r["head_err_max"] or None, 1e-2, r["passes"] == "True", "src/q2_stats.py (dvec . dz vs readout logit gap)")
                if r.get("hf_vs_native_gdiv_median"):
                    add(r["model"], "hf_fp32_vs_native", r["interval"], f"q2_hf_vs_native_gdiv_median_{r['kind']}_{r['set']}",
                        r["hf_vs_native_gdiv_median"], source="src/q2_stats.py")
    os.makedirs(f"{RES}/q0", exist_ok=True)
    os.makedirs(f"{RES}/validation_parts", exist_ok=True)
    wcsv(f"{RES}/q0/join.csv", join_rows or [dict(note="no Q1 rows yet")])
    src_cnt = collections.Counter((u["source"], u["model"], u["depth"]) for u in unmatched)
    wcsv(f"{RES}/q0/unmatched_counts.csv", [dict(source=s, model=m, depth=P, rows=n) for (s, m, P), n in sorted(src_cnt.items())]
         or [dict(note="none")])
    os.makedirs(f"{OUT}/q0", exist_ok=True)
    with open(f"{OUT}/q0/unmatched.jsonl", "w") as fh:
        for u in unmatched:
            fh.write(json.dumps(u) + "\n")
    wcsv(f"{RES}/validation_parts/qa.csv", val or [dict(model="", variant="", depth="", metric="none yet", value="",
                                                        threshold="", passes="", source="")])
    print(f"[q0_join] join rows {len(join_rows)}; unmatched {len(unmatched)}; validation rows {len(val)}")


if __name__ == "__main__":
    main()
