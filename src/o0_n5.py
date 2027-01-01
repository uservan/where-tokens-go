"""Phase O0(a): reconcile the N5 Ouro 'interim' flag without touching results/phase_n (CPU, read-only inputs).

Phase N's report (src/n_report.py) marked N5-ouro interim because lane n5_bench_ouro (a throughput benchmark, held as
superseded by n5_det_ouro after it ran out of memory at B=32 with the official concatenating cache) never logged
'all done'. That rule infers status from lane exit codes. Here every predeclared check is verified directly:
  1 expected keys: the frozen order (n5_run.run_block: eligible blind synthetic items of the frozen prefix manifest, per
    family x length cell ranked by h256('n5_rank', qid), cell-interleaved, first 400) -> key(lane n5, block core,
    model ouro, qid, cap 2048, panel n); present / missing / extra / duplicate keys in outputs/phase_n/n5/core_ouro.jsonl
  2 outcomes: every item has arms native / identity / rollback32 / random32 x seeds 14102 / 14103, outcome fields
    present and consistent (correct implies finished; capped iff unfinished; suffix <= 2048)
  3 integrity: edits at intended sites (actual == intended == 32; native 0), identity rows reproduce the native suffix
    exactly (suffix hash, same seed), records carry the frozen config
  4 runtime: fp32, packed static cache, mid layer 23; det gate (identity 0, static fp32 vs official concatenating
    cache <= 1e-3) and the packed-vs-B1 gate det_ouro_bgate.json (lane B rule) pass
  5 ordering: manifest committed; blind lanes started after the freeze
  6 n5_bench_ouro feeds no estimator (n5_stats reads only det / bgate / block files)
Statistics are rerun with src/n5_stats.analyze (same estimator, seed 417) into results/phase_o/o0/.
  python src/o0_n5.py -> results/phase_o/o0/{n5_checks.csv, n5_primary_side_by_side.csv, n5_effects_ouro.csv}
"""
import collections
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import holm  # noqa: E402
from jkl_common import h256, wcsv  # noqa: E402
from n5_common import CAP, MAN, OUT, RES5, ROW_SEEDS, cell_of, key, load_jsonl  # noqa: E402

RES0 = "results/phase_o/o0"
ARMS = ("native", "identity", "rollback32", "random32")
LOG = "outputs/phase_i/logs/i.log"


def frozen_order(m="ouro", limit=400):
    X = {r["qid"]: r for r in load_jsonl(f"{MAN}/n5_prefix_{m}_n.jsonl")}
    el = [x for x in X.values() if x["eligible"] and x["kind"] == "synth" and x["split"] == "blind"]
    cells = {}
    for x in el:
        cells.setdefault(cell_of(x), []).append(x)
    per = {c: sorted(v, key=lambda x: h256("n5_rank", x["qid"])) for c, v in cells.items()}
    order, k_ = [], 0
    while any(k_ < len(v) for v in per.values()):
        for c in sorted(per):
            if k_ < len(per[c]):
                order.append(per[c][k_])
        k_ += 1
    return order[:limit], len(el)


def grid_checks(recs):
    bad = collections.Counter()
    meta = {k: collections.Counter() for k in ("dtype", "packed", "mid_layer", "cfg")}
    for r in recs:
        for k in meta:
            meta[k][r.get(k)] += 1
        grid = {(x["arm"], x["seed"]): x for x in r["rows"]}
        if set(grid) != {(a, s) for a in ARMS for s in ROW_SEEDS} or len(r["rows"]) != 8:
            bad["arms"] += 1
            continue
        for (a, s), x in grid.items():
            if any(x.get(f) is None for f in ("correct", "finished", "n_suffix", "wrong", "capped", "parse_fail")):
                bad["fields"] += 1
                continue
            if (x["correct"] and not x["finished"]) or (bool(x["capped"]) != (not x["finished"])) or x["n_suffix"] > CAP:
                bad["consistency"] += 1
            bad["edit"] += (x["actual"] != 0) if a == "native" else not (x["intended"] == x["actual"] == 32)
        for s in ROW_SEEDS:
            bad["identity"] += grid[("identity", s)]["suffix_sha"] != grid[("native", s)]["suffix_sha"]
    return bad, meta


def checks(m="ouro", limit=400):
    C = []

    def add(check, value, expected, ok, note=""):
        C.append(dict(model=m, check=check, value=value, expected=expected, passes=bool(ok), note=note))
    order, n_el = frozen_order(m, limit)
    exp = {key(lane="n5", block="core", model=m, qid=x["qid"], cap=CAP, panel="n"): x["qid"] for x in order}
    recs = [r for r in load_jsonl(f"{OUT}/core_{m}.jsonl") if r["split"] == "blind"]
    cnt = collections.Counter(r["key"] for r in recs)
    have = set(cnt)
    add("expected_keys_frozen_order", len(exp), f"{limit} (first {limit} of {n_el} eligible, cell-interleaved)", len(exp) == limit)
    add("present_expected_keys", len(have & set(exp)), len(exp), have >= set(exp))
    add("missing_expected_keys", len(set(exp) - have), 0, not set(exp) - have)
    add("extra_keys_outside_frozen_order", len(have - set(exp)), 0, not have - set(exp))
    add("duplicate_keys", sum(v - 1 for v in cnt.values()), 0, all(v == 1 for v in cnt.values()))
    pc = collections.Counter(cell_of(x) for x in order)
    add("cells_balanced", f"{len(pc)} cells, {min(pc.values())}-{max(pc.values())} per cell", "16 cells x 25",
        len(pc) == 16 and set(pc.values()) == {25})
    bad, meta = grid_checks(recs)
    add("items_with_full_arm_seed_grid", len(recs) - bad["arms"], len(recs), bad["arms"] == 0, "4 arms x 2 seeds")
    add("rows_missing_outcome_fields", bad["fields"], 0, bad["fields"] == 0)
    add("rows_inconsistent_outcomes", bad["consistency"], 0, bad["consistency"] == 0,
        "correct=>finished; capped<=>unfinished; n_suffix<=2048")
    add("edit_rows_not_at_intended_sites", bad["edit"], 0, bad["edit"] == 0, "edit arms actual==intended==32; native 0")
    add("identity_suffix_differs_from_native", bad["identity"], 0, bad["identity"] == 0, "same seed; identity edit is exactly 0")
    add("record_cfg", dict(meta["cfg"]), "phase-n5-v1 only", set(meta["cfg"]) == {"phase-n5-v1"})
    add("record_dtype", dict(meta["dtype"]), "torch.float32 only", set(meta["dtype"]) == {"torch.float32"})
    add("record_packed_static_cache", dict(meta["packed"]), "True only", set(meta["packed"]) == {True})
    add("record_mid_layer", dict(meta["mid_layer"]), "23 only", set(meta["mid_layer"]) == {23})
    d = json.load(open(f"{RES5}/det_{m}.json"))
    add("det_gate_pass", d["gate_pass"], True, d["gate_pass"] is True)
    add("det_identity_max_abs_logit", d["max_identity"], 0.0, d["max_identity"] == 0.0)
    add("det_fp32", d["dtype"], "torch.float32", d["dtype"] == "torch.float32")
    add("det_static_fp32_vs_official_cache_max_abs_logit", d["max_packed_vs_unpacked"], "<= 1e-3 and argmax >= .99",
        d["packed_pass"], "packed = static fp32 cache; unpacked = official concatenating cache (n5_run det)")
    add("det_repeat_native_equal_rate", d["repeat_native_equal_rate"], 1.0, d["repeat_native_equal_rate"] == 1.0)
    add("det_oneshot_vs_chunked_max_abs_logit", d["max_oneshot_vs_chunked"], "info", True)
    b = json.load(open(f"{RES5}/det_{m}_bgate.json"))
    add("bgate_laneB_rule_packed_vs_B1", f"{b['n_rows_fail_laneB']}/{b['n_rows']} fail; worst {b['worst_max_abs_dlogp']:.3g}",
        "0 rows fail (top-1 1.0, max|dlogp|<=1e-2)", b["laneB_batch_rule_pass"] is True)
    add("bgate_decision_rule", f"top1 {b['mean_top1']}, sampled {b['mean_sample_agree']}, JS {b['worst_max_js']:.2e}",
        b["n5_rule"], b["n5_decision_rule_pass"] is True)
    log = open(LOG, errors="replace").read()
    man = json.load(open(f"results/phase_n/manifest/n5_manifest_{m}.json"))
    fz = dt.datetime.strptime(man["frozen"][:19], "%Y-%m-%dT%H:%M:%S")
    commit = subprocess.run(["git", "log", "--format=%cI", "--reverse", "--", f"results/phase_n/manifest/n5_manifest_{m}.json"],
                            capture_output=True, text=True).stdout.split()
    add("manifest_committed", commit[0] if commit else None, "a commit exists", bool(commit))
    from n_status import parse_date
    starts = [parse_date(x) for x in re.findall(rf"\[i\] n5_core_{m}_s\d server up (.*)", log)]
    starts = [s for s in starts if s]
    add("blind_core_lanes_started_after_freeze", "; ".join(s.isoformat() for s in starts), f"> {fz.isoformat()}",
        bool(starts) and all(s > fz for s in starts))
    for t in (f"n5_prefix_{m}", f"n5_det_{m}", f"n5_bgate_{m}", f"n5_core_{m}_s0", f"n5_core_{m}_s1"):
        ok = f"[i] {t} all done" in log
        add(f"lane_logged_all_done:{t}", ok, True, ok, "information; status is not inferred from exit codes alone")
    src = open("src/n5_stats.py").read()
    ok = "n5_bench" not in src and "bench_ouro" not in src
    add("n5_bench_ouro_feeds_no_estimator", ok, True, ok, "n5_bench_ouro = throughput benchmark, held as superseded")
    return C


def main():
    import n5_stats as S5
    os.makedirs(RES0, exist_ok=True)
    C = checks("ouro")
    all_ok = all(c["passes"] for c in C)
    wcsv(f"{RES0}/n5_checks.csv", C)
    rows, _ = S5.analyze("ouro", "core", "blind", sens=True)
    wcsv(f"{RES0}/n5_effects_ouro.csv", rows)
    hit = [r for r in rows if r["sample"] == "all" and r["measure"] == f"fp_suffix_tokens@{CAP}"
           and r["contrast"] == "rollback32_minus_random32"][0]
    corr = []
    for r in csv.DictReader(open("results/phase_n/primary.csv")):
        c = dict(test=r["test"], model=r["model"], contrast=r["contrast"], measure=r["measure"], n=r["n"],
                 estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"], N_status=r["status"],
                 N_p_for_holm=r["p_for_holm"], N_p_holm=r["p_holm"])
        st = r["status"]
        if r["test"] == "N5-ouro":
            same = abs(float(r["estimate"]) - hit["estimate"]) < 1e-4 and abs(float(r["p"]) - hit["p"]) < 1e-4
            c.update(O0_recomputed_estimate=hit["estimate"], O0_recomputed_lo=hit["lo"], O0_recomputed_hi=hit["hi"],
                     O0_recomputed_p=hit["p"], O0_recomputed_n=hit["n"], O0_matches_N=same)
            st = ("available (O0: every predeclared check and the frozen 400-item target verified by key; "
                  "n5_bench_ouro superseded and feeds no estimator)") if all_ok and same else r["status"]
        c["O0_status"] = st
        c["O0_p_for_holm"] = float(r["p"]) if st.startswith("available") and r["p"] else 1.0
        corr.append(c)
    for c, a, b in zip(corr, holm([float(c["N_p_for_holm"]) for c in corr]), holm([c["O0_p_for_holm"] for c in corr])):
        c["N_p_holm_recomputed"] = round(a, 5)
        c["O0_p_holm"] = round(b, 5)
    wcsv(f"{RES0}/n5_primary_side_by_side.csv", corr)
    print(f"[o0 n5] checks {sum(c['passes'] for c in C)}/{len(C)} pass; recomputed N5-ouro {hit['estimate']} "
          f"[{hit['lo']}, {hit['hi']}] p={hit['p']} n={hit['n']}")
    for c in corr:
        print(f"{c['test']:8s} | N {c['N_status'][:45]:45s} holm {c['N_p_holm']} | O0 {c['O0_status'][:10]} holm {c['O0_p_holm']}")
    for c in C:
        if not c["passes"]:
            print("FAIL", c)


if __name__ == "__main__":
    main()
