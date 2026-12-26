> **Next run: [Phase F experiments](phase-f-experiments.md).** The Phase D instructions below are archived for reproducibility.

# Phase D expansion — instructions for Opus

**Run this plan next.** It supersedes earlier pilot quotas and ordering. Baseline commit dc6580c. See [D1](../results/phase_d/d1/PILOT.md), [D2](../results/phase_d/d2/INTERIM.md) and [C3 audit](../results/prob_v3/c3/AUDIT.md). This document specifies work to run, not completed results.

## 1. Reanalyze existing D2 before adding GPU work

Primary question: Does the fractional saving from deeper continuation shrink as more explicit reasoning is supplied, even on the same problems and after accounting for output caps? TML GPQA is the motivating observation. Confirm on unused questions. Report Dory independently as a replication test.

- In src/d2_stats.py, preserve the existing outputs and add a separate expansion report. Within each model, dataset and source depth, pair both continuation depths by exact prefix, question and replicate. Average seeds within question. Keep a common set of questions across 25% and 75%. Report matched counts and exclusions.
- Compute R(f) = 1 − mean(deep remaining reasoning tokens) / mean(shallow remaining reasoning tokens). Primary contrast R(.25) − R(.75). Recompute the ratio inside each of 2,000 paired question bootstrap draws. Also report absolute savings, medians and accuracy differences in percentage points. Do not treat source depths as independent observations.
- Repeat at fixed 128, 512 and 1024 tokens on common support, flagging selection for longer traces. Compare fractional sites with an identical additional-token horizon per pair of sites, capped at the smallest available budget. Use saved completion times to derive restricted lengths. Distinguish reaching a cap from a natural end. Do not invent an answer at an artificial cutoff.
- Report a table of neither, shallow-only, deep-only and both truncated, with each group's contribution to the overall length and accuracy differences. Split no-answer, parse errors and normal wrong answers. Check whether the original generator recorded zero reasoning for unclosed traces. Recover counts from IDs or mark missing. Audit D1 DS in particular: a 5% cap-hit rate at 16,384 with only 654 mean reasoning tokens warrants checking what was counted.
- Keep all valid paired attempts primary. The existing cc_eos flag describes original source outcomes. Add distinct flags for both **new** continuations ending naturally and for both new answers correct and complete. Show these as descriptive sensitivities only. Analyze incomplete source traces separately since 75% of a truncated trace has a different meaning.
- Save a CPU-only interim report first. Add tests for zero denominators, unmatched seeds, censored traces, missing delimiters, site deduplication and dataset-specific grading.

## 2. Freeze a shared six-dataset frame

Counts are cumulative targets per model and experiment, including compatible pilots. D1 uses TML only. D2 uses TML and Dory. Wave 1 counts below are totals, not extra questions. Do not duplicate IDs to hit quotas.

| Dataset | Wave 1 D1 | Wave 1 D2 per model | Full target each | Sampling |
| --- | ---: | ---: | ---: | --- |
| GPQA Diamond | 50 | 100 | 198 | preserve option permutation |
| OlympiadBench | 50 | 100 | 300 | stratify by problem domain |
| MATH-500 | 70 | 100 | 500 | retain pilots and prioritize 50 new level 4–5 items for D1 |
| AIME 2024/25 | 0 | 0 | 60 | both years, cluster seeds by question |
| GSM8K | 0 | 0 | 200 | easier control |
| MMLU-Pro | 0 | 0 | 300 | stratify by subject and validate option mapping |
| **Total** | **170** | **300** | **1,558** | |

Use existing graded files, v3_frame.py and raw manifests. Freeze the draw with seed 42 before outcome inspection. Keep both models on the same IDs where possible. Do not filter by correct answers, length savings or Explore labels. Track pilot membership separately for each experiment, including prior C exposure. Report new-only and cumulative estimates separately. Full coverage requires restoring c3_old IDs and removing the hard-coded D1 rank offset. Mark restored IDs as previously studied. Do not claim independent replication on them. Exhaust available unique items and report any shortfall.

## 3. Execute in waves

1. Inventory active jobs and available local data. Leave unrelated processes alone. Write versioned outputs under outputs/phase_d_v2/. Resume by model, revision, dataset, qid, exact prefix hash, source, arm, actual seed, cap, cache policy and decoding config. Reuse old trajectories only on exact matches. Never infer equivalence from qid alone.
2. Run five smoke questions per new dataset. Validate grader, prompt hash, TML/Dory delimiters, option mapping and missing answers before scaling. Record wall time, generated tokens, peak memory and projected GPU-hours per cell. Use available 1–4 H200s. Make shards resumable across allocations.
3. **D2 first.** Extend src/d2_run.py with explicit manifest and site selection. For expansion use f=0 once plus .25 and .75 from each source, two decoding depths, one seed. Up to 10 generations per question per model, 31,160 total before reuse. Preserve pilot sampling and 32,768 minus prefix budget. On the first 50 per dataset add .10/.50/.90 and fixed offsets. Add two seeds for the first 20 per dataset. Keep scores separate from natural sampling. Reuse f=0 only when prompt, seed, cap, backend and sampling match.
4. **D1 in parallel if available.** Parameterize src/d1_hf.py beyond hard-coded MATH data, grading and rank slice. Run SS, DS, SD(last), DD with two paired seeds, up to 12,464 full-target generations. Keep the 16,384 pilot cap for direct replication. Run all four arms at 32,768 on a preselected hard subset to quantify cap sensitivity. Use the same split point in every arm. Repeat split-vs-unsplit controls on representative long prompts and compare logits against a same-depth numerical reference before trusting mixed-depth results. Audit all persistent states. SD copies missing states and is policy-dependent. Zero filling is a destructive control, not a second valid estimator. Report DS−SS and DD−SS separately from SD-dependent contrasts. Report original accuracy and length even if the total effect is null.
5. Publish Wave 1 tables and costs, then continue valid cells toward full targets within the allocation. Prioritize independent qids over extra seeds. If D1 validation fails, isolate that branch and continue D2. If allocation expires, provide exact resume commands, pending counts and measured cost. Never drop a dataset because the effect is small or reversed.

## 4. Additional mechanism test — when is depth useful?

**E1: equal-budget timing intervention.** A declining D2 gap alone cannot establish that early depth matters more. Test this only after D1 cache checks. Start with 30 held-out hard questions per dataset on TML GPQA and OlympiadBench, selected before observing savings. Use a common prompt depth and shallow background. Assign the same 128-token deep window at decode positions [0,128), [256,384) or [512,640). Include always shallow and always deep references with the same prompt depth. Use two paired seeds. Track actual executed passes, latency, accuracy, length and truncation. Preserve early endings in the assigned group. Report unused budget because nominal windows do not guarantee equal realized compute.

If switches require unvalidated KV synthesis, use a separate **text-only** intervention at fixed saved prefixes of lengths 0, 256 and 512. Generate 128 tokens at shallow or deep depth, replay the resulting IDs under a common shallow reader and finish. Compare paired effects within each site on common eligible questions. Include intervention tokens in length. Preserve natural stops. Label this a text-mediated effect that includes prefix re-encoding, not an isolated internal depth switch.

**E2: failure recovery.** On randomly sampled shallow-only truncations plus matched complete controls, compare continuation from identical pre-cap prefixes under both depths. Record time to valid answer, repeated n-grams and final correctness. Use new seeds. This is exploratory and conditional on the original failure. If savings are concentrated in avoiding runaway traces, quantify that contribution rather than claiming internalization.

Defer further eight-way labeling and large-scale patching. Report results by model, dataset and difficulty with 95% intervals. Commit code, commands, coverage and aggregate reports under results/phase_d_v2/. Keep raw traces local. Include a short conclusion distinguishing earlier useful computation, reduced failure rates and what remains unidentified.
