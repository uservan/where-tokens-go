# Where does extra recurrent depth change a reasoning trajectory?

Implementation plan for Opus · [A/B results](../results/prob_v1/report.md) at b82d5e8 · C/D pending repository results

## Start here

**Next run: [Phase C](#phase-c). Complete C1–C3 and report before launching D.** Check local jobs and partial outputs first. Reuse TML tf_v2 only. The older TML scores missed the first answer token.

A/B reference protocol (already run) using existing local outputs from [teacher_force.py](../src/teacher_force.py). Do not restart generation, overwrite running outputs, or upload raw traces. Inspect the local run manifests and server flags before submitting jobs. Finish the CPU report even if new GPU jobs must wait. Put new outputs in a separate versioned directory under outputs/. Publish only aggregate results, scripts, and run settings.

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

After validating the pilot, freeze targets and run the same C contrasts on remaining eligible confirmation questions, starting with up to 30 per cell. Report separately. Do not tune thresholds on confirmation results. If uncertainty is large, report it and estimate the extra sample needed. **Stop after the C report for review.** Do not launch a large D sweep.

## D. Does one changed decision alter the rest of the solution?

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
