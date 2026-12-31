# Phase N deviations from docs/phase-n-cross-model-evidence.md

Merged from results/phase_n/deviations_parts/<lane>.md (one section per lane).

## n0

- 2026-12-31 04:40 EST (lane A, N0): L1 leave-one-domain-out is not estimable. All four fresh natural L1 sets (ARLSAT, BBH logical deduction, LogiQA 2.0, ReClor) are logic. Only leave-one-dataset-out is reported for L1. Leave-one-domain-out is reported for M0, which covers 15 natural sets in four domains.
- 2026-12-31 04:40 EST (lane A, N0): Weighting. N0 uses equal dataset weight within domain, then equal domain weight, for natural M0 rows (plan lock). Synthetic rows are separate. Phase M pooled everything with equal set weight, so pooled M0 numbers differ from the Phase M table. Per-set rows are comparable.
- 2026-12-31 04:40 EST (lane A, N0): Baseline-difficulty matching on L1 uses a cross-fitted stratifier: the S-writer/S-reader outcome at 4,608 on the other reader seed. No pre-intervention difficulty exists for fresh questions. For M0 the stratifier is the other writer's correctness. Matching by relative position, token class and shallow entropy uses the within-stratum Spearman stored per trace by M0 (dev-frozen entropy cutpoints).
- 2026-12-31 04:40 EST (lane A, N0): Declaration audit. The 200-prefix sample (outputs/phase_jkl/irepair/leak_audit_sample.jsonl) stores only the last 1,500 characters of each prefix. Re-applying the frozen J-L v2 rule reproduces the stored flag in 94% of prefixes; the rest are early declarations cut from the stored text. The audit is automatic: three frozen rule sets are compared (J-L v2, M4 visible_answer, M7 _answer_visible raw / hedged). No human or external judge was used, and implicit leakage is unresolved.
- 2026-12-31 04:40 EST (lane A, N0): M7 leave-one-family-out weights families equally. The Phase M primary weights family x length cells equally. The full-sample row reproduces the Phase M primary exactly (-2.32 [-17.3, 12.6], p .751).
- 2026-12-31 04:40 EST (lane A): Budget accounting. Allocated GPU-hours are sacct hours of every wtg_i_* holder, clipped to [phase_n_start, now]. They include idle holders, which are kept on purpose, and non-N lanes sharing the holders. Active hours come from the per-GPU nvidia-smi samples in gpu_TAG.csv, with i.log spans as a fallback.

## n2

# Lane C deviations (panels + N2)

- 2026-12-31T04:05 Public, ungated datasets downloaded into the shared HF cache: allenai/sciq, EleutherAI/asdiv, MU-NLPC/Calc-mawps (hf download, no token). The download ran from the cpu-workspace Slurm job (compute node compt369, which has outbound access), as in earlier phases (script/download_annotators.sh), not from a login node. CommonsenseQA / PIQA / ARC-Easy were not downloaded (their fallback slot was never reached).
- 2026-12-31T04:10 Natural primary pools exhausted by earlier phases: ReClor validation (all 500 used in G1/H6), GPQA diamond (all 198 used; main/extended are gated and not local, no new access requests), GSM8K test (all 1,319 qids appear in earlier outputs: Phases D/F/I and episodes). Each is reported with deficit 100 and replaced, per the plan's preordered within-domain fallbacks, by LogiQA English (logiqa1), SciQ and ASDiv. None is filled from another set.
- 2026-12-31T04:10 ChilleD/SVAMP `train` is treated as a training split (stress only) although SVAMP has no official training data; the primary svamp set uses its `test` split only. ASDiv: the EleutherAI release has one `validation` split (= the full ASDiv corpus); only items with numeric answers (2,167 of 2,305) are gradable by the existing numeric grader. SciQ and GPQA options have no canonical order: a seeded permutation cycles the gold position over A-D in hash order (other sets keep canonical order).
- 2026-12-31T04:10 Prior-item exclusion uses items that appear in an earlier phase (all natural manifests plus every gsm8k/mmlupro/gpqa qid found in outputs/**/*.json[l]); unused LogiQA 1 items are eligible (I8 had excluded all of LogiQA 1 as a contamination precaution for LogiQA 2.0; here every LogiQA 2.0 item is checked against LogiQA 1 picks and vice versa by exact / passage / 8-gram rules).

## n4

## Lane D / N4 deviations (timestamps EST)

- 2026-12-31 04:20. **Dense checkpoints.** Llama-3.1-8B-Instruct is gated, so it was not requested. Downloaded public, ungated, permitted checkpoints into the shared HF cache from the workspace node; GPU jobs stay offline:
  - Qwen/Qwen3-4B @1cfa9a72, Apache-2.0. Preferred in the plan; dense, 36 blocks, tied head.
  - allenai/OLMo-2-1124-7B-Instruct @470b1fba, Apache-2.0. Second, independent family: fully open data and code, untied head, 32 blocks. Chosen over Granite because it is the closest in size and openness to Llama-3.1-8B.
  - microsoft/Phi-4-mini-instruct @cfbefacb, MIT. Third family, sensitivity only, tied head, 32 blocks.
- 2026-12-31 04:20. **Interpretation of "within-loop layer pairs".** For recurrent models these are the residual after 50/75/90 % of the *unrolled* layer calls of the depth-D run, read through the final norm and head (raw lens). That is the same construction as the dense 50/75/90 % block probes. Dory's coda is skipped by such a lens (M4: unreadable). These probes are descriptive and not compute-equivalent.
- 2026-12-31 04:20. **Within-depth perturbation control.** Isotropic noise of relative norm 0.05 and 0.2 is added at every reasoning position at the 50 % layer call. Then clean final vs perturbed final is decomposed with the same measures. Same construction for dense and recurrent (depth D).
- 2026-12-31 04:20. **Control definitions.**
  - Frequency-matched: tokens at frequency rank r+101 for each shallow top-K token. Frequencies come from the panel texts tokenized per model, i.e. text only.
  - Label-shuffled: K uniformly random vocabulary tokens.
  - Entropy-matched unrelated site: the shallow top-K of the site with the nearest shallow entropy among up to 64 earlier items of the same model and pair, other qid.
  - Fixed dev subset: the K most frequent next tokens at the dev sites.
  - Previous position: shallow top-K at j−1.
  - `deep` (Y's own top-K) is an outcome-selected diagnostic only.
- 2026-12-31 04:20. **Text length.** Reasoning texts are cut to the first 6,000 characters at whitespace, about 1.5k tokens. The full prefix is recomputed for every depth. 32 sites per text are taken from the common word/line boundaries of all five tokenizers. Exclusions: 88 of 45,753 candidate boundaries in the dev panel, all at the first reasoning token.
- 2026-12-31 04:20. **Development panel.** Until lane C's frozen panels exist, code is validated on Phase M dev texts (`--source phase_m_dev`: 10 natural per set from 4 sets, using Dory depth-4 writer text, plus 3 per synthetic cell with neutral solver traces). These are never used for N4 statistics.

