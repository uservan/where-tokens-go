# Where does extra recurrent depth change a reasoning trajectory?

Implementation plan for Opus · based on master b4e6d17 · proposed experiments, no new results yet

## Start here

Implement **A and B first** using existing local outputs from [teacher_force.py](../src/teacher_force.py). Do not restart generation, overwrite running outputs, or upload raw traces. Inspect the local run manifests and server flags before submitting jobs. Finish the CPU report even if new GPU jobs must wait. Put new outputs in a separate versioned directory under outputs/. Publish only aggregate results, scripts, and run settings.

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

## C. Separate decision changes from confidence changes

Pilot on 30 eligible questions per model and dataset, sampled with seed 42 before inspecting delta. Reuse the exact same prefixes at both scoring depths. Keep natural prompt formatting.

1. **Answer readiness.** On GPQA, score every option in the same answer template. Use the gold logprob minus logsumexp of the three alternatives. Verify option tokenization. On math, score the same canonical gold string at each depth and report exact-match forced accuracy separately.
2. **Voluntary stopping.** Without the forced answer cue, score the model's actual end-of-reasoning delimiter at each prefix, including the final boundary. Use conditional sequence probability for multi-token delimiters. Confirm the runtime does not forcibly insert it. If no valid delimiter exists, estimate stopping within 64 generated tokens from sampled continuations. Report unavailable measurements explicitly.
3. **Alternative next steps.** At selected pre-verification or pre-exploration boundaries, sample candidate continuations from both depths at the identical prefix. Blind-label the first action and record whether it corrects an actual error. Include execution and immediate answer as alternatives. Compare action frequencies. Keyword counts alone cannot identify backtracking.

If answer margin rises while stopping stays flat, investigate earlier answer availability. If stopping rises at matched answer margin, investigate a change in termination policy. If verification falls, check separately whether useful corrections also fall. These are diagnostic patterns, not proof of internalization.

## D. Test downstream consequences

Reuse [shared-prefix results](../results/report/cont.jsonl) as a baseline. On held-out questions compare high-change boundaries identified by B with matched low-change controls. Never choose evaluation sites using the outcome of the new rollout.

- First run 20 questions per model, two prefix sites per question, two depths and four paired sampling seeds, up to 640 continuations total. Record first action, remaining reasoning length, correctness, natural termination and truncation. Extend only if uncertainty warrants it.
- A whole-prefix replay at different depths changes both the prefix representation and decoding. It estimates a combined effect. To isolate a local intervention later, fix the prefix cache and subsequent depth, vary only the next decision, and recompute the chosen continuation under the common depth. Verify cache compatibility before any cross-depth state reuse.
- Repeat the strongest finding outside cc_eos. Separate normally completed wrong answers from truncation, parse failures and missing answers. Show all-question performance alongside conditional results. A change in length on wrong-to-correct pairs alone does not establish adaptive budget allocation.

**Decision criterion.** Prioritize a mechanism only if a held-out contrast survives the controls and predicts an observable change in continuation behavior. If differences mainly track token surprisal or source preference, report that finding. Reserve hidden-state patching for omitted, independently checkable computations with a counterfactual answer prediction.
