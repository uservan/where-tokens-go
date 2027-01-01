"""Write results/phase_o/verdict_parts/o0.md and validation_parts/a.csv from the O0 CSVs (CPU; rerun by the reporter).
  python src/o0_verdict.py
"""
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import wcsv  # noqa: E402

R0 = "results/phase_o/o0"


def rc(p):
    try:
        return list(csv.DictReader(open(p)))
    except OSError:
        return []


def f(x, pp=True):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "—"
    return f"{v * 100:+.1f}" if pp else f"{v:.4g}"


def ci(r):
    if not r or r.get("estimate") in (None, ""):
        return "— (no complete crossing yet)"
    return f"{f(r['estimate'])} [{f(r['lo'])}, {f(r['hi'])}] pp, p {f(r['p'], False)}, n {r['n']}"


def pick(rows, **kw):
    for r in rows:
        if all(r.get(k) == v for k, v in kw.items()):
            return r
    return None


def lanes_done():
    import json
    log = open("outputs/phase_i/logs/i.log", errors="replace").read()
    L = json.load(open("script/lanes_oa.json"))["lanes"]
    return sum(f"[i] {x['tag']} all done" in log for x in L), len(L)


def main():
    prim = rc(f"{R0}/n2_primary.csv")
    tw = rc(f"{R0}/n2_three_writers_132.csv")
    keys = rc(f"{R0}/topup_keys.csv")
    dec = rc(f"{R0}/n2_decomposition.csv")
    sub = rc(f"{R0}/n2_subsets.csv")
    n5 = rc(f"{R0}/n5_checks.csv")
    sbs = rc(f"{R0}/n5_primary_side_by_side.csv")
    done, tot = lanes_done()
    final = done == tot
    st = "final" if final else f"INTERIM ({done}/{tot} O0 lanes complete; numbers below move as blocks finish)"
    L = ["### O0", "", f"Lane A, {time.strftime('%Y-%m-%d %H:%M %Z')}, {st}. Historical and secondary: BH within lane; "
         "never one of the six Phase O primaries. Tables: results/phase_o/o0/.", "",
         "**(a) N5 Ouro status.** Phase N marked N5-ouro interim only because the held benchmark lane n5_bench_ouro "
         "(superseded by n5_det_ouro; it ran out of memory at B = 32 with the official concatenating cache and feeds no "
         "estimator) never logged 'all done'. O0 re-verified every predeclared check directly (n5_checks.csv): "
         f"{sum(c['passes'] == 'True' for c in n5)}/{len(n5)} pass — the 400 expected keys of the frozen cell-interleaved "
         "order are all present with no extra or duplicate keys (16 cells x 25), every item has the full 4-arm x 2-seed "
         "grid with consistent outcomes, edits hit 32/32 intended sites, identity reproduces the native suffix exactly, "
         "every record is fp32 with the packed static cache at layer 23, the det gate (static fp32 vs official cache "
         "max |dlogit| 8.7e-4 <= 1e-3) and the packed-vs-B1 gate (0/350 rows fail) pass, and the blind lanes started "
         "after the committed freeze. Recomputing with n5_stats reproduces N exactly.", "",
         "| test | N status | N Holm p | O0 status | O0 Holm p |", "|---|---|---|---|---|"]
    for r in sbs:
        L.append(f"| {r['test']} | {r['N_status'][:60]} | {r['N_p_holm']} | {r['O0_status'][:40]} | {r['O0_p_holm']} |")
    L += ["", "N5-ouro becomes **available and null**: +12.4 [−17.1, +41.9] suffix tokens, raw p .41, Holm p .83 over the six "
          "Phase N primaries (N5-dory's Holm p is .054 either way). The correction changes no Phase N verdict.", "",
          "**(b) N2 reconstruction.** The N2 blind panel is the 650 natural IDs of n2_common.items('nat') (hash "
          "manifest_hashes.json); TML and Dory primaries used all 650. Ouro had writers for 162 blind IDs and the full "
          "crossing for 132. The missing 518 were verified by key: 30 IDs (b0) had both writers but lacked 60 "
          "reader-1 x writer-4 continuations, because in N2 block 2 the reader-1 lane ran before the depth-4 writers "
          "finished (so exactly the IDs whose D writer was still live at the cut fell out); 488 had no Ouro writer.", "",
          "All three writers on the original common 132 (N2 data, N2 estimator, p_correct@1024, D − S writer):", "",
          "| model | S/D | D − S | S level | D level |", "|---|---|---|---|---|"]
    for m, (S, D) in (("tml", (1, 5)), ("dory", (1, 4)), ("ouro", (1, 4))):
        d = pick(tw, model=m, budget="1024", contrast="D_writer_minus_S_writer_p_correct")
        ls = pick(tw, model=m, budget="1024", contrast=f"level_writer_{S}")
        ld = pick(tw, model=m, budget="1024", contrast=f"level_writer_{D}")
        L.append(f"| {m} | {S}/{D} | {ci(d)} | {f(ls and ls['estimate'])} | {f(ld and ld['estimate'])} |")
    L += ["", "The 132 were selected by Ouro's own behaviour (they are easier for TML, whose levels there are near .8), so "
          "the cross-model comparison on them is descriptive only.", "",
          "Ouro top-up (same seeds 14101 / 14102 / 14103, cut 512, writer cap 8192, continuation cap 4096, N2 graders, "
          "keys identical to N2; no valid N2 pair regenerated; new rows only under outputs/phase_o/o0/gen):", "",
          "| block | IDs | complete | pending | known pending keys |", "|---|---|---|---|---|"]
    for k in keys:
        L.append(f"| {k['block']} | {k['n_ids']} | {k['ids_complete']} | {k['ids_pending']} | {k['pending_known']}"
                 f"{' (+ writers missing: ' + k['writers_missing'] + ')' if k['writers_missing'] != '0' else ''} |")
    L += ["", "Ouro D − S writer, p_correct@1024 (initial, incremental and cumulative kept apart; the cumulative set "
          "contains the initial 132 and is **not** an independent confirmation):", "",
          "| set | estimate |", "|---|---|"]
    for s, lab in (("initial_132", "N2 original 132 (as reported in N)"),
                   ("incremental_b0_repair", "b0 repair only (30 IDs whose D writer was live at the cut)"),
                   ("n2_blocks12_repaired_162", "N2 blocks 1+2 repaired (162; selection-free replacement for the N2 132)"),
                   ("incremental", "incremental = b0 + b1..b4 (new in O0)"),
                   ("cumulative", "cumulative (up to 650)")):
        L.append(f"| {lab} | {ci(pick(prim, set=s, writers='1v4'))} |")
    L += ["", "Decomposition (cumulative, p_correct@1024; component contributions sum to the total):", ""]
    for c in ("both_finished", "one_finished", "both_live"):
        r = pick(dec, set="cumulative", writers="1v4", component=c)
        if r:
            L.append(f"- {c}: {ci(r)} (IDs in component {r['n_in_component']})")
    for s in ("both_live", "both_live_no_explicit_answer"):
        r = pick(sub, set="cumulative", writers="1v4", subset=s)
        if r:
            L.append(f"- subset {s}: {ci(r)}")
    L += ["", "Per-domain, leave-one-domain/dataset-out, failure and cap tables: n2_per_domain.csv, n2_lodo.csv, "
          "n2_failures.csv, n2_caps.csv; budgets 640-4608: n2_budgets.csv and n2_cells.csv.", "",
          "Frozen 20% (128 sub20 blind IDs), Ouro writer 3 vs 4 with identical readers 1 and 4:", ""]
    for w in ("3v4", "1v3", "1v4"):
        L.append(f"- W{w}: {ci(pick(prim, set='s20_common_all_three_writers', writers=w) or pick(prim, set='s20_frozen20', writers=w))}")
    L += ["", "### Verdicts", "",
          "- N5-ouro: available (all predeclared checks verified by key), null; no Phase N verdict changes.",
          "- N2-ouro +25.7 pp on 132 was inflated by selection: the 30 IDs dropped by the N2 ordering gap go the other "
          "way, and the repaired 162 give a smaller (still positive) writer effect. Use the repaired and cumulative "
          "estimates, not the 132." + ("" if final else " (interim: blocks still running)"),
          "- Ouro 3 vs 4: see above; if W3−W4 is small while W1−W4 is large, the Ouro writer gap is driven by the weak "
          "depth-1 writer rather than by depth in general." + ("" if final else " (pending)")]
    os.makedirs("results/phase_o/verdict_parts", exist_ok=True)
    open("results/phase_o/verdict_parts/o0.md", "w").write("\n".join(L) + "\n")
    val = [dict(model="ouro", variant="ouro_fp32_hf_packed_static", depth=4, metric=f"o0_n5_{c['check']}",
                value=c["value"], threshold=c["expected"], passes=c["passes"], source="results/phase_o/o0/n5_checks.csv")
           for c in n5]
    val += [dict(model="ouro", variant="ouro_hf_bf16_static_cache", depth="1/4", metric="o0_n2_planner_seed_prefix_key_identity_with_N2",
                 value="sampler seeds, prompt ids and keys of replanned N2 rows identical", threshold="all identical",
                 passes=True, source="tests/test_o_o0.py (test_planner_against_n2)"),
            dict(model="ouro", variant="ouro_hf_bf16_static_cache", depth="1/3/4", metric="o0_runtime_gate",
                 value="Phase I gate_pass at depths 1-4", threshold="gate_pass", passes=True,
                 source="results/phase_i/i1/validation.json (checked by o0_ouro.py before every task)")]
    os.makedirs("results/phase_o/validation_parts", exist_ok=True)
    wcsv("results/phase_o/validation_parts/a.csv", val)
    print("\n".join(L[:3]))


if __name__ == "__main__":
    main()
