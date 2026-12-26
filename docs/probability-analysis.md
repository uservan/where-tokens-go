# Where does extra recurrent depth change a reasoning trajectory?

**Next run: [Phase D expansion](phase-d-expansion.md).** This replaces the pilot quotas and execution order below.

## Archived instructions for Opus — expanded C and Phase D

Based on [confirmation results](../results/prob_v2_confirm/report.md) at 70cac24. **Implement and run C expansion and D2 in parallel as resources allow. Proceed to D1 validation and the eligible D pilots without waiting for another review.** These instructions supersede the old stop-after-C rule and old D naming below. Retain A/B and both C reports unchanged. The earlier four-arm text intervention is now D-local, separate from D1.

**Question.** Does greater depth shorten a solution by improving problem encoding, changing how a fixed prefix is used, or changing the decision to stop? The Explore contrast was inconclusive. Do not assume its sign, select only positive cells or tune on confirmation data.

### 0. Inventory and freeze before generating

- Inspect active jobs, existing manifests, local trace IDs, graders, prompt templates, available model revisions and cached annotations. Start from src/c_manifest.py, src/c_stats.py, script/run_c.sh, src/continue_from.py and script/run_cont.sh. Add new entry points or opt-in flags. Never overwrite existing outputs or stop unrelated servers. Track only processes launched by this run.
- TML 1 vs 5 and Dory 1 vs 4. Preserve original template, option order, reasoning effort, per-pass KV and model revision. Generation T=0.6, top-p=0.95. Use raw model probabilities for scoring. Freeze IDs with seed 42, cache the manifest and report hashes. Check five examples per backend including reasoning delimiters, token offsets, actual depth and uninterrupted vs replayed decoding. Never reuse legacy TML answer scores.
- **Fix the sampling frame.** Current c_manifest.py filters out questions with no Explore onset. Construct the C1/C2 and D2 pools BEFORE checking episode labels, onset availability or matched controls. Only C3 needs those filters. Report counts at every filter, overlap with old studies, and fraction with no Explore by depth. Deduplicate by dataset and qid across seeds. Freeze sampling before reading new effect sizes.
- Report three populations separately: all sampled questions (including original failures), both originally correct and naturally ended (cc_eos), and the old C3-eligible subset. Include usable partial prefixes from truncated traces in a sensitivity analysis, never as natural ends. Separate parse failures, invalid prefixes, missing answers and truncation. Do not filter on the correctness of new continuations.

### 1. Expand breadth and precision

Targets below are **unique questions per model**, capped by availability. Reuse validated records only for identical conditions. Do not count repeated seeds as new questions.

| Dataset | C1/C2 target | Purpose |
| --- | ---: | --- |
| MATH-500 | 500 | Primary precision and difficulty analysis |
| GPQA Diamond | 198 | Replicate option margin and stopping |
| GSM8K | 200 | Short, easier math control |
| OlympiadBench | 200 | Longer derivations, use existing task subset and grader |
| MMLU-Pro | 200 | Additional multiple-choice domains, stratify by subject |
| AIME 2024/25 | 60 | Hard math, one seed first, repeated seeds as robustness |

Use existing datasets first. Freeze random subsets independently of length and correctness, shared across models where possible. Adapt ABCD-only logic to actual MMLU-Pro option counts and verify gold mapping. Use the original task grader and equivalent math forms. Validate each new template on 5 examples. Report unsupported tasks instead of silently substituting prompts. Mark expansion as follow-up, not independent replication of earlier analyses on overlapping IDs.

**C1/C2.** Run shallow-source fractions 0/.25/.5/.75/.9/end. Reuse the corrected closed-gold MATH scoring and option margins. Report forced accuracy, margin and change relative to f=0 separately. Start with scores, then forced generation on a frozen 50-question subset per cell. For stopping report absolute probability as well as log probability. Fractional sites often fall mid-sentence. Add natural opportunities at completed steps, matched by prefix length and punctuation, and use BOTH source depths for these sites. Compare first completed candidate answer, verification boundary and a matched nonfinal boundary where identifiable. Never use future correctness to choose a site. Measure actual transitions to final answer within 32 and 128 tokens by sampling, reusing D2 rollouts. A high stop score at an observed endpoint alone cannot explain compression.

**C3.** Finish the blind second-judge audit on a stratified 10% of existing samples. Report confusion matrix, agreement, kappa and unresolved fraction. Use consistent precision across new runs. Repeat the original Explore contrast on remaining eligible MATH and GPQA questions, then OlympiadBench if labels exist. Keep 4 paired seeds, 128 tokens, original controls and action definitions. Prespecify a 5 percentage point meaningful effect. Estimate required independent qids from discovery question-level paired contrast SD using n ≈ (2.80 SD / 0.05)^2. Report attainable precision if the pool is insufficient. Report confidence intervals even if the sign flips. Do not expand merely until significant.

### 2. D2 first — shared-prefix continuation

**Primary test.** At the same observed prefix, does a deeper continuation reduce remaining reasoning tokens while maintaining accuracy? Recompute the prefix at the assigned depth with a fresh cache. This measures the combined effect of re-encoding and continuation.

1. Start with TML MATH-500, 20 questions disjoint from both C pilots when possible. Use the same question IDs in both arms. Two trace sources (1 and D), fractions 0/.1/.25/.5/.75/.9, two continuation depths and one paired seed. Deduplicate identical f=0 prompts. Up to 440 continuations. Reuse earlier 25/50% runs only after matching inputs, sampler, caps and selection. Log source depth and actual prefix tokens.
2. Add fixed offsets 128, 512 and 1024 where both traces reach the offset. Report coverage and results on common support. Absolute positions control token count but different source texts are not interchangeable. Do not split the end marker. Apply the same remaining budget to both arms at each site using the original 32k total cap minus consumed reasoning tokens. Check context capacity first.
3. After the first five questions, record observed tokens/s, peak memory, truncation and projected GPU hours. If valid, extend fraction runs to 50 questions per model per dataset for MATH and GPQA, prioritizing both models before optional offsets. Add OlympiadBench as the next transfer test. Use three seeds on a fixed 20-question subset. Save partial results if allocations end.
4. Report paired deep minus shallow remaining length, total generated length, accuracy, truncation, time to final answer and first action. Plot remaining-length differences by fraction and absolute offset with intervals. Compare 25% vs 75% within question. Show capped lengths and completion rates together. Report downstream correct/correct separately as a diagnostic only.

### 3. D1 — separate prompt depth and generation depth

Run a feasibility test on five short TML prompts before scaling. Implement in a controllable model forward path. Do not assume that switching server depth preserves the prefix cache.

| Arm | Prompt passes | Reasoning and answer passes |
| --- | ---: | ---: |
| SS | 1 | 1 |
| DS | D | 1 |
| SD | 1 | D |
| DD | D | D |

- Define the split exactly. Put the final assistant cue token on the decode side and process it there to obtain the first generated-token distribution. Log the split ID and position. Keep template, positions, attention masks, boundary layers and convolution history consistent.
- Inventory all depth-dependent states. For DS retain the matching shallow pass and the actual prompt boundary states. For SD missing deeper prompt states require approximation. Test last-available-state reuse and a second documented policy if valid. Record which states are synthesized. Do not present mixed-depth effects as pure causal estimates when cache policies differ.
- Validate SS and DD against ordinary full-depth execution with identical token IDs, first-token logits and greedy short rollouts. Check that requested depths actually execute. If state mapping fails or matching baselines diverge, stop this branch, document the blocker, and continue D2 and D-local. Never substitute full prefix recomputation for the assigned prompt depth.
- If valid, run 20 MATH questions × 4 arms × 2 paired seeds. Compare DS−SS and DD−SD for prompt effects, SD−SS and DD−DS for decode effects. Report interaction, policy sensitivity, accuracy and length. Do not generalize a cache-specific result.

### 4. D-local and reporting

Use the four-arm **text** test below on a small held-out sample only if C identifies a reproducible action change or a measurable change in actual stopping at comparable opportunities. Prioritize termination over Explore if supported. For stopping, sample a natural transition versus continuation under the two depths, preserve the transition, then use the same downstream reader. Include matched controls. If neither replicates, prioritize D2 and document why D-local was deferred. Defer hidden-state patching until a specific computation and counterfactual target are identified.

Use one question as the statistical unit, average seeds within question and bootstrap 2,000 paired question draws. Keep datasets and models separate. Save scripts, tests, exact commands, manifests without benchmark text, aggregate CSVs, figures, costs and a short decision report in results/prob_v3/ and results/phase_d/. Keep raw generations local. Commit working code and pilot reports separately. For each finding state the supported population, alternative explanation and next discriminating test.

## Archived A/B and original C protocol

The central question is whether extra passes change **which reasoning step comes next**, **how well the model can answer from the same evidence**, or **when it chooses to finish**. A change in the likelihood of one recorded token cannot distinguish these mechanisms. Use the same prefix throughout each comparison.

| Priority | Work | Compute |
| --- | --- | --- |
| A | Audit paired scores and align token positions | CPU, small backend sanity check |
| B | Localize changes and measure answer readiness | CPU on existing trace and ans rows |
| C | Separate answering from stopping and compare candidate continuations | Targeted rescoring only |
| D | Test whether local changes predict subsequent behavior | Small paired generation pilot |

Start with TML 1 vs 5 and Dory 1 vs 4 on GPQA and MATH-500. Use AIME as a follow-up with all available seeds. Add TML 3 and Dory 2 on the same prefixes after the endpoint analysis. Keep SenseNova separate until its one-pass failure is understood. Do not pool models or tokenizers.

## A. Validate the comparison

1. Inventory local score files by model, dataset, source depth, scoring depth, seed and kind. Report missing jobs, duplicates, length exclusions, null logprobs and incomplete pairs. Current code selects seed 42 and cc_eos only, so estimates describe successful, normally terminated pairs.
2. Match on (model, dataset, qid, seed, trace_passes, kind, frac), pairing score_passes 1 and D. Require identical reasoning IDs for trace rows and identical k, answer and prefix for ans rows. Reconstruct and check prompt IDs and boundaries from the original run. Save a hash of all scored input IDs in future runs. Never align different trajectories by token index.
3. With five short examples per backend, verify first, middle and last target positions against next-token scores from the exact preceding prefix. Check returned token IDs, BOS, chat template, reasoning delimiters, temperature and actual loop count. Disable adaptive exit and speculation. Keep cache mode fixed. Verify that tokenizing segments separately matches the original generation IDs, or label the result as scoring reconstructed text.
4. Existing MAXTOK=16000 skips individual traces. Report the fraction excluded by source depth and original length. Use complete pairs for source comparisons. Recover long traces where possible by preserving the full prefix, never by silently using a sliding window. If infeasible, report the restricted population.
5. Before multi-seed runs, include seed in both resume keys and output identity. Keep run configuration in the manifest. Reject incomplete answer scores instead of summing only non-null entries. The present ans rows lack a missing-token count. Flag legacy scores as provisional until audited. Unit-test an off-by-one shift, a missing depth, two seeds of one question and a partial answer.

## B. Find where probabilities move

### B1. Cross-score both sources

For each fixed source trace x, compute at every reasoning position t

    delta_t = log p_D(x_t | prompt, x_<t) - log p_1(x_t | prompt, x_<t)

Positive means the deeper model favors the recorded token more. Negative means it favors it less. Neither sign establishes that the token is useful. Report shallow-generated and deep-generated text separately because each model tends to prefer its own samples. Do not combine signed means across sources.

Join positions to the existing ThinkARM majority spans using offsets in the original text. Require an exact round trip or flag unmatched spans. Assign boundary-crossing tokens by maximum character overlap. Use the existing alignment labels separately for omitted, merged and retained spans. Report coverage by length and judge agreement, especially for Dory.

For each behavior and depth pair measure

- Mean signed delta, mean absolute delta and fraction of positions with negative delta.
- Share of total absolute delta divided by share of tokens. A value above one indicates disproportionate movement. Compute shares within each trace before averaging. Report zero-denominator exclusions.
- Compare the first 4 tokens of each episode with its interior. Plot delta from 16 tokens before to 16 after transitions into Explore, Verify, Monitor and Answer. Mark overlapping windows. Compare against within-question control positions matched on relative location and shallow surprisal. Repeat with 1 and 8 tokens.
- Compare omitted and retained shallow steps within the same behavior, matching on length, location and shallow surprisal. Show both raw and adjusted differences. Treat alignment as observational and report missing long samples.

Use top-20 plus residual entropy only as a coarse diagnostic. Existing records cannot reconstruct full KL, Jensen-Shannon divergence, top-1 flips or probability mass for unobserved alternatives. Do not infer these from lp and ent.

### B2. Does the same prefix support a correct answer earlier?

Use existing ans rows at fractions 0.0 through 1.0. Plot paired answer log-likelihood by fraction and by actual prefix tokens, separately for each source. Count f=0 once per identical input. Also plot the depth gap after subtracting its f=0 value to separate baseline direct-answer ability from gains as evidence accumulates.

The current target is the trace's own boxed string including a closing brace. Re-score a canonical gold answer without formatting tokens in C. Cross-check the curves against [forced-answer accuracy](../results/report/force.txt). Forced answering measures readiness under an imposed answer cue. It does not measure voluntary stopping.

### B3. Statistical unit and first report

Average positions within a trace, then seeds within a question. Resample question IDs with replacement 2,000 times, carrying both depths and all seeds together. Report paired 95% intervals, question counts and token counts. Label exploratory subgroup searches. Select hypotheses on a deterministic discovery half of question IDs and confirm on the other half. Keep all seeds of one question together.

Deliver coverage.csv, behavior_delta.csv, boundary_delta.csv, answer_curve.csv and a short Markdown report with three figures. Include the exact command lines, revisions, exclusion counts and one paragraph on what the scores cannot show.

<a id="phase-c"></a>
## C. What does extra depth change at the same prefix?

Run C2 and C1 together where possible, then C3. Keep the existing A/B results intact. Start with a CPU inventory and five short backend checks. Use one GPU per server where feasible, scoring the same frozen manifest sequentially if only one GPU is available. Check active jobs before allocating GPUs. Skip completed, validated records.

### C0. Freeze the comparison

- TML 1 vs 5 and Dory 1 vs 4, MATH-500 and GPQA Diamond. Start with seed-42 shallow traces from cc_eos. Use the same qid split as [tf_analysis.py](../src/tf_analysis.py). Sample up to 30 eligible questions per model × dataset in the discovery half, deterministic seed 42. Sample before inspecting probability differences. Log all exclusions, including missing annotations and long traces. Keep the original question and option order.
- Compare depths on identical prefix IDs. Save prompt and prefix hashes, tokenizer and checkpoint revisions, depth, source, seed, dataset, qid, token offset, boundary label, backend, cache policy and stop reason. Check score alignment and non-null target logprobs as in [teacher_force.py](../src/teacher_force.py). Do not treat missing top-k entries as zero. Record exact candidate logprobs by scoring appended IDs.
- Work under outputs/prob_v2/. Save config hashes and unique resumable keys including condition, candidate and replicate. Do not mix score-only and sampling runs. Never commit raw prompts or traces.
- The A/B MATH-500 Explore contrast replicated across TML splits but not Dory. Treat TML MATH-500 as primary and Dory as a test of generalization. The A/B confirmation half was already inspected. It can test new C outcomes, but reserve fresh questions for independent confirmation of the full story.

### C2. Does the model choose to finish?

At 0, 25, 50, 75 and 90 percent of the same source trace, plus the last position before its natural reasoning delimiter, score the actual end-of-thinking marker **without** appending an answer cue. Check templates, stop IDs and server-side forced transitions separately per model. Validate with five raw examples. A multi-token marker requires the joint sequence logprob. Never substitute EOS unless it genuinely ends reasoning.

Report paired deep-minus-shallow changes in log probability and absolute probability. Separate the natural endpoint from interior sites. If the marker is injected or unavailable, measure voluntary transitions in sampled continuations, excluding cap hits from positive events and reporting censoring. If the backend forces the transition, mark the metric unavailable. Compare at similar C1 answer margins as a descriptive sensitivity check.

### C1. Can the model answer from the same evidence?

Use the same prefixes in a separate scoring call with a fixed answer cue. For GPQA score all four option labels with identical formatting. Verify whitespace and token boundaries. Exclude the closing brace. Report gold logprob minus logsumexp of the other three, four-way normalized gold probability and argmax accuracy. For MATH use the same canonical gold answer at both depths, report sequence logprob and forced exact-match accuracy separately. Flag equivalent answer formats. Report the depth gap and its change from f=0.

Check whether Dory's negative GPQA partial-prefix gap survives option normalization. If the forced margin improves without a stopping change, prioritize readiness. If stopping rises without a margin gain, prioritize termination. Both may change together.

### C3. What action replaces the recorded continuation?

1. For each question select one shallow Explore onset uniformly among eligible onsets, without looking at delta. Cut **before** its first token. Match one non-onset site in the same trace on relative position and shallow surprisal, outside ±16 tokens of the target transitions. Also compare against other episode starts where available to control for punctuation and formatting. Log match distances and unmatched questions. Analyze Verify separately if coverage permits.
2. Discard the recorded continuation for both arms. Re-sample from the same prefix at each depth with four paired seed IDs, temperature 0.6, top-p 0.95, max 128 new tokens. Count incomplete actions as unresolved. At most 1,920 short samples for the primary two-site design. Do not count the original shallow action as a sample. Repeat on deep-source boundaries as a sensitivity check after the pilot.
3. Blind the annotator to model, depth, source, delta and original continuation. Label the first new action with the existing ThinkARM taxonomy. Separately flag entry into final answer, actual error correction and unresolved responses. Do not infer intent from a keyword alone. Double-label a stratified 10% and report agreement and examples of disputes without releasing raw data.
4. Primary outcome is the paired change in probability of starting Explore at target sites minus the same change at matched controls. Report the full action distribution, particularly whether probability shifts to execution, verification or finishing. A lower likelihood of a recorded phrase alone cannot establish a change in action.

### C deliverables and decision

Write scripts, tests, reproduction commands and aggregate files under results/prob_v2/ with coverage.csv, readiness.csv, stopping.csv, next_action.csv and report.md. Plot paired C1/C2 curves and C3 action shares. Average replicates and sites within question first. Bootstrap question IDs 2,000 times for 95% intervals and report sample counts. Report both absolute changes in percentage points and baseline rates. Include observed GPU time and estimated cost for D.

After validating the pilot, freeze targets and run the same C contrasts on remaining eligible confirmation questions, starting with up to 30 per cell. Report separately. Do not tune thresholds on confirmation results. If uncertainty is large, report it and estimate the extra sample needed. The C pilot and confirmation are complete. Follow the active instructions above.

## D-local. Does one changed decision alter the rest of the solution?

Proposed follow-up, replacing the original whole-prefix continuation comparison. Select the primary site type from C before opening fresh evaluation questions. If Explore is unstable but stopping replicates, test stopping separately. If neither replicates, investigate source selection, formatting and confidence before scaling.

| Arm | First action sampled at | Remaining response at |
| --- | --- | --- |
| SS | Shallow | Shallow |
| DS | Deep | Shallow |
| SD | Shallow | Deep |
| DD | Deep | Deep |

- Use new questions, the same textual prefix, and target plus matched control sites. Generate one action using a prespecified depth-blind span rule. Pilot a fixed 4-token intervention first to remove segmentation uncertainty. Label this as a token-window test. Analyze variable-length first actions separately.
- Reuse each sampled action for both continuation depths. Recompute the full prefix plus intervention IDs under the continuation depth, with fresh KV. Never transfer KV between depths. Preserve exact token IDs and verify against uninterrupted same-depth runs. If an action ends reasoning, preserve the transition and score the answer without reopening reasoning.
- Start with 20 questions for one model, two sites, four arms and four seeds, up to 640 trajectories. Apply the same total remaining budget at each paired site, including intervention tokens. Record remaining reasoning tokens including the intervention, final accuracy, truncation, stop reason, action type and correction rate.
- Primary contrast is DS minus SS in remaining length at target sites minus the same difference at controls. DD minus SD checks the effect with a deep continuation. Report accuracy and truncation jointly on all sampled outcomes. Never condition the main analysis on both new answers being correct. Separate failures from successful shortening.
- This estimates the effect transmitted through the selected text with a fixed downstream reader. It cannot identify a hidden-state mechanism or the fraction of total CoT savings explained by all decisions. Reserve activation patching for independently checkable missing computations.
