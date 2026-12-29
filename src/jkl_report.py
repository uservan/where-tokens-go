"""Phases J-L report -> results/phase_jkl/REPORT.md and deviations.md (CPU; assembles the committed CSVs).

Every section states its denominators and status; queued or missing work is listed as such, never as a result.
  python src/jkl_report.py
"""
import csv
import json
import os
import time

from jkl_common import RES

DEVIATIONS = [
    "Ouro J/K is an exploratory replication only (never pooled with TML/Dory, never in the Holm family). No serving-runtime "
    "discovery traces exist for Ouro, so the cohort reuses the Phase I Ouro generations (seed 9101 instead of 12101; "
    "S = depth 1, D = depth 4): the 300-item logic subset and the 400 fresh synthetic items, 700 items / 1,400 traces, "
    "no outcome filtering (depth-1 writers are capped on 417 of 700). Split by the panel's hash rule, not the H2 split.",
    "Ouro J0 reference = the official forward itself (bf16, uncached, shipped early-exit threshold readout), because Ouro "
    "has no serving runtime; Phase I showed the Ouro writer runtime (static cache) equals the official cache exactly. "
    "The J0 pool is 100 natural-set traces (Phase I nat lanes), disjoint from the cohort items. Copy-based checks "
    "(incremental decode, snapshot restore, identity patch) run only on traces <= 4,096 tokens: Ouro per-pass KV is "
    "~1.6 MB/token at depth 4 in bf16 (3.1 MB in fp32), and the deep copies of 16k-token caches do not fit; this covers "
    "every K1 prefix (<= 4,096). Longer traces keep the reference, one-shot (<= 8,192) and causality checks. Ouro "
    "lanes run in fp32: bf16 also passed the gate in the pilot, but its incremental-vs-chunked JS (up to 4.5e-4) is of "
    "the order of the K1 effects.",
    "Ouro readout follows the official early-exit rule per position (threshold 1.0, every position exited at the last "
    "step in the pilot). Ouro applies the final norm after every step and feeds the normalized state to the next step, "
    "so its J2 loop-end state is that normalized state (TML/Dory: raw loop-end residual).",
    "Ouro: no L1/L2 (they need the writer-budget and l2w trace lanes, which were generated for TML/Dory only), and no "
    "K2/K3, J2 sites, J4 or J5 (not scheduled within the budget); J0, J1 and K1 only.",
    "Bootstrap p for an effect with |estimate| < 1e-8 is set to 1: identity arms gave JS ~1e-11 (float round-off), and the centered bootstrap then reported p = .0001 for a null effect. Affects only identity / native controls.",
    "Fresh natural cohort short of the 250 targets: AR-LSAT 247 (passage groups), BBH logical deduction 172 (Phase I used "
    "300 of 750 and exact/near-duplicate exclusions removed more). ReClor items come from the train split (validation was "
    "used in Phase G); licence: research use. Replication is not limited (4 sets, 713 blind).",
    "J0 reference = the serving runtime that wrote every trace (SGLang for TML, vLLM for Dory): teacher-forced log-probs of "
    "the emitted tokens and the server top-1 (top-20 lists). The gate uses emitted-token log-prob error instead of a "
    "separate gold-label likelihood readout; the J1 signed dlp is computed on the serving runtime itself, so it needs no "
    "port. Full-vocabulary JS, hidden-state motion and all K/L2 interventions run in HF and inherit the HF J0 status.",
    "TML: the serving MoE uses NVFP4 (layers 0-19) / MXFP8 (20-23) activation quantization that HF does not apply "
    "(docs/k0_cache_map.md section 8). Until an emulation passes J0, TML HF results (JS, motion, K1, L2) are diagnostic "
    "and L2-TML counts as untestable (p = 1) in the Holm adjustment.",
    "Leakage rule v2 (I-repair 2): v1 counted the empty \\boxed{} that Dory restates from the instruction (~92% of dev "
    "prefixes flagged); v2 requires an option label inside the box. Revised on dev prefix text; the I-repair tables "
    "were recomputed. Rule-based detection cannot exclude implicit leakage; a 200-prefix stratified audit sample is "
    "written privately.",
    "TML K-interventions: KV-only edits leave the 4 per-pass conv states (tokens j+1..j+3) intact; KV+conv arms are "
    "reported alongside.",
    "L2 control calipers (frozen before outcomes): non-update ('connective') H1 segment, token length 0.5-2x the anchor, "
    "same digit/no-digit type, within 512 tokens, entirely before the first mention of step j+1.",
    "Compute: H200s on the aiscii partition were queued behind other users until about Jan 2; an H100 standing queue "
    "(account xxh584, gpu partition, gpu2h100 nodes) was added and Dory / Ouro / Phase I lanes run on either type. The "
    "GPU type of every run is recorded in the dispatcher state and the J0 json.",
    "The cluster maintenance window (2027-01-07 09:00 to 01-09) bounds the first wave; allocations must end before it.",
    "HF runtime bug found by J0 (2026-12-28): the local runner passed the cache as `past_key_values=` and read "
    "`out.past_key_values`; this transformers version names it `cache`, so the cache was silently dropped and every "
    "2048-token chunk / decoded token restarted at position 0 (one-shot vs chunked up to 20 nats). J0 failed as it "
    "should. All HF-runtime outputs produced before the fix (J0 v1, J1-HF, K1-Dory, L2-Dory dev + 83 blind items in "
    "which every arm, identity included, hit the 2048 cap) are moved to outputs/phase_jkl/invalid_runtime_v1 and are "
    "not analysed. The L2 blind cohort is re-run once on the fixed runtime after J0 v2 passes; no L2 outcome "
    "information was gained from the invalid rows (all arms capped, none correct). Serving-runtime results (writers, "
    "J1 server scoring, L1) never used this code path and are unaffected.",
    "TML fake-quant: the weight sanity check compares HF's loaded weights with the raw-code dequant within 1 bf16 ulp "
    "(the GPU load path rounds in a different order from the CPU test path, 23% of layer-0 elements differ by 1 ulp); "
    "the patched weights are always the raw codes decoded from the checkpoint.",
    "L2 decoding v2 bug (2026-12-28): suffix decoding stopped at the end-of-reasoning token (</think> / "
    "<|end_message|>) instead of EOS, so no arm reached its boxed answer and every row was graded wrong. The rows "
    "(Dory: 18 dev + 12 blind items, fp32 runtime) are moved to invalid_runtime_v1 and not analysed; the lanes re-run "
    "with EOS-only stopping (regression test test_l2_stop_excludes_end_of_reasoning). Those blind items are re-run "
    "once; their invalid rows carried no correctness information.",
    "Ouro read lanes failed on a missing math-verify package in the Ouro environment (installed, same version as "
    "the main environment: math-verify 0.9.0) and were re-queued as ouro_read_r1b / r4b.",
    "K1 'adjacent' arm v1 bug: passes were edited in place from shallow to deep, so pass p read an already-replaced "
    "pass p-1 and the arm equalled all_past. Fixed (deep-to-shallow order, test_adjacent_edit_uses_original_previous_pass); "
    "K1-Dory re-run in full.",
    "TML: HF fake-quant emulation did not raise greedy agreement on the 8-trace J0 pilot (0.980 / 0.985 vs bf16 "
    "0.979 / 0.984 on 100 traces) and made incremental decoding less consistent; the full fq J0 was stopped after 4.5 h "
    "on one GPU. TML J1-HF / J2 / J4 / K1 / L2 run on the bf16 HF runtime and are diagnostic; L2-TML enters Holm as p = 1.",
    "K2 cross-depth donor: both models have S = 1, so the shallow donor for every late pass is the native S run's pass-1 "
    "entry of the same physical layer and position (bit-identical computation to the deep run's pass 1, max difference "
    "logged per prefix). The swap is therefore the K1 pass-1 substitution split into K-only / V-only / both, all core "
    "layers and each single core layer; the reverse direction (a shallow run reading deep K/V) is artificial (K0) and "
    "not run. Answer-cue label read-out is taken after 32 teacher-forced future tokens (same cut for every arm) so the "
    "next-token, future-loss and label outcomes share one forward per arm.",
    "K2 matched-world donors exist only for the fresh synthetic cohort (world B: changed start value, so different "
    "midpoint and answer; alternate wording of world A), so the world block uses up to 150 dev fresh-synthetic D-writer "
    "(l2w) prefixes, not the discovery prefixes of the depth block; prompts whose world-B / alternate-wording tokens differ "
    "in length are dropped (counts in the ledger, k2_world_selection; Dory: 11 world-B and all 150 alternate wordings "
    "differ in length, so the alternate-wording control is unavailable for Dory). Positive control: replacing every "
    "layer's K/V with world B's reproduces the native world-B read-out exactly. An irrelevant-fact-change world was never "
    "generated and that control is not available. Per-site attention weights are not logged (Dory runs SDPA, which "
    "does not return them); the attention-output norm change and cosine distance at the patched layer / passes, at the "
    "current position, are reported as the redistribution proxy.",
    "K3 sites: dev discovery main traces scored in J1 (both writers), quadrants by dev quartiles of JS and the D run's "
    "last-pass motion (same rule as J3), plus a matched random pool; matched on shallow-reader entropy tertile x relative "
    "position tertile x natural/synthetic x digit token, equal counts per bin across quadrants, 150 distinct questions "
    "per quadrant; step type is not available for natural traces and was not matched; continuous entropy still differs "
    "between quadrants inside bins (balance.csv). Sites limited to j <= 6144 with >= 8 future tokens; horizons beyond the "
    "trace are censored (censoring.csv). Interventions edit only stored K/V of site j after its own forward (core layers): "
    "late passes <- pass 1, and mean ablation (mean of the visible earlier slots of the same layer/pass) over late or all "
    "passes, each K-only / V-only / both. TML conv states (tokens j..j-3 enter j+1..j+3 through the short convolutions) "
    "are not edited, so TML effects at offsets 1-3 are KV-only lower bounds. Mean-ablated Dory keys average post-RoPE "
    "keys across positions (off-distribution; sensitivity arm).",
]


def table(path, cols, filt=None, limit=60):
    if not os.path.exists(path):
        return "_not yet available_\n"
    rows = [r for r in csv.DictReader(open(path)) if not filt or filt(r)]
    if not rows:
        return "_no rows yet_\n"
    s = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    for r in rows[:limit]:
        s += "| " + " | ".join(str(r.get(c, "")) for c in cols) + " |\n"
    if len(rows) > limit:
        s += f"\n({len(rows) - limit} more rows in `{os.path.relpath(path, RES)}`)\n"
    return s


def main():
    os.makedirs(RES, exist_ok=True)
    with open(f"{RES}/deviations.md", "w") as fh:
        fh.write("# Phases J-L deviations from the plan\n\n" + "\n".join(f"{i + 1}. {d}" for i, d in enumerate(DEVIATIONS)) + "\n")
    st = open(f"{RES}/STATUS.md").read().split("\n")[2] if os.path.exists(f"{RES}/STATUS.md") else ""
    fresh = json.load(open(f"{RES}/manifest/fresh_summary.json")) if os.path.exists(f"{RES}/manifest/fresh_summary.json") else {}
    r = [f"# Phases J-L report — {time.strftime('%Y-%m-%d %H:%M %Z')}\n",
         "Question: do extra loops reduce the explicit cost of reaching a correct answer? Plan: "
         "[docs/phase-jkl-experiments.md](../../docs/phase-jkl-experiments.md); preregistration: [manifest/PREREG.md](manifest/PREREG.md); "
         "status: [STATUS.md](STATUS.md); deviations: [deviations.md](deviations.md).\n",
         f"**Run state.** {st}\n",
         "## Primary tests (Holm over four; unavailable or untestable = p 1 for the adjustment only)\n",
         table(f"{RES}/primary.csv", ["test", "status", "n", "estimate", "lo", "hi", "p", "p_holm", "runtime"]),
         "## J0 validation (per model x depth; reference = serving runtime)\n",
         table(f"{RES}/validation.csv", ["model", "depth", "gpu", "n_traces", "greedy_agreement", "lp_err_median", "lp_err_p95",
                                         "lp_err_max", "oneshot_vs_chunk_max", "incremental_vs_chunk_max", "future_change_max",
                                         "identity_patch_max", "restore_max", "gate_pass"]),
         "## L1 common-reader continuation (blind, switch at 512)\n",
         table(f"{RES}/l1/contrasts.csv", ["model", "budget", "contrast", "n", "estimate", "lo", "hi", "p", "q_bh"],
               lambda x: x["split"] == "blind" and x["arm"] == "clean" and str(x["cut"]) == "512" and not x["contrast"].startswith(("success_w", "tokens_to_correct_w"))),
         "\nDecomposition of the writer contrast at budget 1024 (components sum to the total):\n\n",
         table(f"{RES}/l1/decomposition.csv", ["model", "split", "component", "n_in_component", "estimate", "lo", "hi"]),
         "\nFigure: [l1/success_vs_budget.png](l1/success_vs_budget.png)\n",
         "## L2 historical-state intervention (fresh synthetic)\n",
         table(f"{RES}/l2/effects.csv", ["model", "split", "measure", "contrast", "n", "estimate", "lo", "hi", "p", "q_bh"],
               lambda x: x.get("contrast", "").endswith(("minus_control", "minus_identity"))),
         "\nEligibility:\n\n", table(f"{RES}/l2/eligibility.csv", ["model", "split", "eligible", "reason", "n"]),
         "## K1 historical KV replacement (discovery, exploratory)\n",
         table(f"{RES}/k1/effects.csv", ["model", "kind", "arm", "measure", "n", "estimate", "lo", "hi", "q_bh"],
               lambda x: x["kind"] == "all" and x["measure"] in ("js_next", "delta_gold_margin_vs_D")),
         "## J1 token scoring (serving runtime; discovery panel)\n",
         table(f"{RES}/j1/server.csv", ["model", "measure", "writer", "n", "estimate", "lo", "hi"], lambda x: x["writer"] == "equal_writer"),
         "\nHF full-vocabulary metrics and J2 motion (diagnostic where the J0 gate failed):\n\n",
         table(f"{RES}/j1/hf.csv", ["model", "measure", "writer", "n", "estimate", "lo", "hi", "j0_gate"], lambda x: x["writer"] == "equal_writer"),
         "\nJ3 motion x JS quadrants (dev-frozen quartiles, blind positions):\n\n",
         table(f"{RES}/j3/quadrants.csv", ["model", "quadrant", "n_positions", "frac_positions", "mean_abs_dlp", "n_questions"]),
         "## I-repair (exploratory; Phase I readouts in three views)\n",
         table(f"{RES}/irepair/views.csv", ["source", "split", "task", "model", "view", "contrast", "n", "estimate", "lo", "hi"],
               lambda x: str(x["cut"]) == "512" and x["contrast"] in ("reader_effect", "writer_effect") and x["split"] in ("all", "eval")),
         "\nThe full-policy writer effect includes early completion and is never read as pure text quality. both_live "
         "conditions on survival (selection). both_live_noans additionally removes prefixes with an explicit proposed "
         "answer (rule v2); with Dory, almost every both-live prefix states an answer, so that cell is tiny.\n\n"
         "Leak flag rates and transitions: `irepair/leak_rates.csv`, `irepair/transitions.csv`, `irepair/gap_curves.csv`.\n",
         "## Cohorts\n",
         "Fresh natural: " + ", ".join(f"{k} {v['selected']} (blind {v['blind']}, deficit {v['deficit']})" for k, v in fresh.get("natural", {}).items() if not k.startswith("_"))
         + f". Fresh synthetic: {fresh.get('synthetic', {}).get('n')} ({fresh.get('synthetic', {}).get('blind')} blind). "
         "Discovery: `manifest/discovery_summary.json`.\n",
         "## Evidence table\n",
         "| claim | observation | intervention | alternative explanation | scope |\n|---|---|---|---|---|\n"
         "| deep readers score answers earlier | I-repair reader effect, J1 dlp at early positions | – | early completion, format | discovery / Phase I panels |\n"
         "| deep-written text is more useful | L1 writer contrast at equal budget | reader swap at 512 | leakage of proposed answers, early finish | fresh natural blind |\n"
         "| historical state carries information | K1 JS / margin changes | pass-1 KV restore at anchors (L2) | off-distribution edits, conv channel (TML) | fresh synthetic blind |\n"
         "| generic compression | outcome mix, caps, wrong early exits | – | – | all |\n",
         "\nNull and opposite effects are reported as estimated; see the CSVs for every grid.\n"]
    open(f"{RES}/REPORT.md", "w").write("\n".join(r))
    print("wrote REPORT.md")


if __name__ == "__main__":
    main()
