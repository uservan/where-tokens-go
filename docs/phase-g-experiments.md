# Phase G — Which reasoning steps can extra loops replace?

Opus execution brief following [Phase F](../results/phase_f/REPORT.md) at a345ee0. Implement, test and run all feasible lanes in one queue. No training. Keep existing runs intact. Phase F weakens the local anti-repetition hypothesis. The open question is whether deeper readers depend less on specific intermediate results missing from successful shorter solutions.

## Freeze before generation

- Inspect local outputs, jobs and git changes. Reuse Phase F scoring, corrected cap handling, src/d2_run.py and validated teacher forcing where applicable. Freeze dataset revisions, IDs, splits, prompts, parser tests, model revisions, seeds, sampling rules and target counts in a versioned manifest. Deduplicate normalized prompts and near duplicates against earlier splits and across new sets. Flag overlap, exclude it from fresh replication. Never select by observed effect.
- TML 1/3/5 and Dory 1/2/4 for free generation. Extremes S/D for interventions. For probability sweeps use TML 1–5 and Dory 1/2/4. Preserve native templates, effort, option order, temperature .6, top-p .95 and Phase F 32k cap for natural runs. Use seeds 1701/1702/1703 keyed by question, paired across conditions. Re-encode identical prefix IDs with fresh KV at each depth. No unvalidated cross-depth cache transfer.
- Run CPU inventory and G0 while starting G2 generators and G1 adapters. Use 1–4 available H200s, shard by model/depth and batch by length. Pilot 10 items per new adapter/model outside evaluation, validate grading, prefix round trips, stopping and cost. Estimate GPU-hours and disk from measured throughput before scale-up. With tight allocations prioritize G0, G2, G1 first seed across all sets, G3/G4, remaining G1 seeds, G5/G6. Start G6 validation early. Resume automatically within allocations. Isolate blocked cells and finish independent work. Record pending commands. No stopping by significance.

## G0 — Recompute the six-set baseline on CPU

Use original f=0 paired D2 rollouts for GSM8K, MATH500, MMLU-Pro, Olympiad, AIME and GPQA. Verify unique keys and collapse duplicated source rows at zero. Report all-pair accuracy, completion, capped length, reasoning and final tokens separately. Split into both correct and normally finished, only S correct, only D correct, neither, crossed with cap status. For each stratum show prevalence, paired mean S−D tokens and contribution (prevalence × mean difference) summing to the unconditional gap. Keep negative terms. For successful pairs show median, ratio of means and question-cluster intervals. Include all-seed-success sensitivity. Recount unclosed thinking from raw IDs. This selected subset describes successful behavior only.

## G1 — Six new natural benchmarks

| Evaluation pool | Target unique questions | Grading |
|---|---:|---|
| ARC-Challenge test | 400 | option ID |
| OpenBookQA main test | 400 | option ID |
| LogiQA English test | 400 | option ID |
| ReClor validation | 400 | option ID |
| SVAMP labeled pool | 400 | numeric with exact fractions |
| Minerva Math labeled evaluation | 200 | symbolic equivalence |

Use public labeled releases with permitted access. Sample by stable hash after exclusions. For short pools take all eligible and log deficits. No silent substitutions. Lock single-answer extraction and numeric normalization with positive/negative fixtures, report parse failures as incorrect plus sensitivity. For MC use a seeded balanced permutation fixed across depths and check label remapping. Hold out 50% by question hash for replication before inspecting outputs. Keep related variants together.

Target 2,200 × 2 models × 3 depths × 3 seeds = 39,600 new trajectories. Repeat G0 and report adjacent depth differences, difficulty by dataset, and realized passes, prefill, decode time and GPU cost. Separate original six from new six. Report per-set results and equal-set macro means. Never equate fewer tokens with faster inference.

## G2 — Known intermediate results, controlled omission

Generate 4 families × 4 chain lengths (2,4,6,8 updates) × 250 independent base instances = 4,000. Use modular affine arithmetic mod 97, ordered object swaps, unique-key pointer lookup with distractors, and signed Boolean implication chains with explicit deterministic rules. Verify by independent solver and reject ambiguous, shortcut or degenerate instances. Balance answer position among four single-token labels. Split by generator template and instance, 50% development and 50% held out. Save generator seeds and hashes.

For each instance choose the midpoint state and construct a minimal upstream input change that changes this state and the answer while preserving downstream rules and answer options. Include both answers among options. Score both worlds at all probability depths with four prefix conditions:

1. No intermediate hint.
2. Correct midpoint value.
3. Counterfactual midpoint value from the paired world.
4. Length-matched irrelevant true fact independent of answer.

Force the same answer boundary. Gather exact full-softmax label scores, log p(gold) minus log p(counterfactual answer), and four-way accuracy. Validate token boundaries for each tokenizer. Use full sequence log likelihood if labels split. Total target 256,000 scored conditions across both models. Separately run natural CoT on 50 base items per family × length at S/D, both models, two seeds (6,400 generations). Parse explicit midpoint mentions and verify final answers. Keep unclear mentions unknown.

Primary contrast per model is (correct hint − irrelevant hint accuracy at S) − (same at D), averaged over worlds, lengths and families. Also report no-hint depth gain, wrong-hint susceptibility, margins and ceiling rates. A smaller hint benefit alone can reflect ceiling or ignoring hints. Check input-change tracking without hints and repeat on difficulty strata frozen from development.

## G3 — Connect probability changes to actual omissions

Use G0/G1. Target 100 distinct questions per set per model, up to 2,400 pairs. Select the first eligible seed in frozen order with both answers correct, uncapped and D shorter. Report the eligibility funnel. Separately sample up to 30 equal/longer D controls per set/model. Segment equations, state updates, checks, abandoned branches and finalization. Align by normalized expressions, entities and semantic equivalence. Distinguish omitted, paraphrased, merged, reordered and uncertain. Verify equations programmatically. Blind depth and order in a stratified audit of 200 pairs with two independent annotators if available. Report agreement and precision. Without audit keep heuristic labels exploratory. Do not send raw data externally.

Sample at most one omitted and one retained matched step per question by fixed hash, matching role and relative position. On identical source token IDs score start, middle, last token and first following token, plus matched random interior sites. Compare both source directions wherever aligned. Compute exact full-vocabulary JS in nats, entropy, observed-token log probability, top-1 flip, closing token mass and forced answer margin at the same cuts. For free answers report gold sequence log likelihood separately. Include previously skipped F2/C1 margin analysis on available C1 IDs separately. Stream logits in chunks, reduce in FP32, verify normalization and same-depth repeat noise. Top-k archives cannot yield exact JS. If full logits unavailable mark missing and run exact target scoring independently. Aggregate sites within question. Test whether omitted steps have larger depth effects than retained steps and whether the change predicts G4 on held-out questions.

## G4 — Restore and delete steps in natural solutions (highest priority mechanism test)

Target up to 60 questions/set/model from G3, 720 total. Use the first objectively verifiable omitted intermediate result with a common downstream anchor. Require compatible notation and premises, exclude final answer leakage and steps with no valid intervention. Freeze selection before continuation. Record separate counts for arithmetic, logic and other types. Do not force coverage with guessed labels.

- At the D anchor replay the prefix unchanged, with the missing correct step restored, with a length-matched neutral restatement, and with a minimally corrupted plausible value. At the S anchor immediately after that step compare intact, deleted and neutral replacement. Preserve boundary formatting. Add a retained-step deletion control when feasible.
- Read every variant at both S and D, three fresh seeds 2701–2703, same remaining allowance of 2,048 new tokens across arms, ensuring context fits. Up to 30,240 core continuations. Count noncompletion as failure and report it separately. Also score immediate forced answers. On a frozen 20% subset rerun all core arms at 8,192 to assess censoring.
- Main outcome is the G2 accuracy interaction on the D prefix (restored vs neutral). Secondary is the analogous intact vs neutral interaction on S. Report within-reader effects, wrong-value propagation, regenerated step rate, suffix tokens and net tokens including insertion. Compare development and held-out separately. A positive interaction supports reduced dependence on explicit text in these selected contexts. It cannot identify a hidden algorithm. If few eligible examples exist, publish denominators and uncertainty.

## G5 — How much depth is needed?

On 40 randomly preselected questions per natural set/model independent of correctness, generate a shared 256-token shallow prefix. Keep early finishes in the policy denominator with identical outcomes. From that point compare all shallow, all deep, and deep windows of 128, 512, 2048 tokens followed by shallow. Pair each window with a shallow sham using the identical replay boundary. Two seeds, up to 15,360 arms. Fix continuation cap at 4,096 tokens. Report paired accuracy, cap rate, repetition, length and realized compute including replay. Compare window vs sham and sustained vs shallow. Interpret as effects mediated through generated text after re-encoding. Report accuracy–cost curves, avoid equal-compute claims.

## G6 — Counterfactual activation intervention

Use 50 held-out pairs per G2 family × length (800 per model). Start with local reference forward passes. Require correct depth indexing, no cache reuse, greedy agreement ≥99% on 100 fixed prefixes against serving backend and median absolute label log-prob error ≤0.02. Identity patch must reproduce logits within measured numerical noise. If validation fails report diagnostics and skip causal claims for that model.

At maximum depth patch the donor world's residual into the recipient at the aligned last query token after each shared-core iteration before the readout. Run both directions. Include identity, unrelated donor matched by family/length, and irrelevant-position controls. Measure change in donor-vs-recipient answer log odds and flips. Compare to explicit midpoint insertion. Add a same-midpoint donor with changed surface details and a different-midpoint donor with the same final label where constructible. These controls distinguish answer steering from intermediate-state evidence. Report unavailable controls. Never infer internalization from decodability or flips alone.

## Statistics and delivery

- Freeze before looking at new outcomes. Four primary held-out tests (G2 and G4 × two models), two-sided Holm at .05. Use 10,000 stratified paired cluster bootstrap draws, fixed seed 417, 95% percentile intervals and centered bootstrap p-values with plus-one correction. Resample original question or synthetic base instance with all seeds, worlds, sites and arms together. Equal weight per question then per represented set/family. Report missing strata and limited precision. Keep original Phase F questions exploratory. Treat secondary grids as exploratory with BH within lane. Compare models directly on shared IDs when claiming differences.
- Test deduplication, scorer fixtures, intervention boundary equality, negative controls, cap accounting, bootstrap clustering and resume idempotence. Write code and tests, a single resumable launcher with dry-run and per-lane modes, actual Slurm commands, immutable manifests, aggregate CSVs, plots and REPORT.md under results/phase_g/ for reports and outputs/phase_g/ for private raw data. Commit code and aggregates only. Never commit benchmark text, raw traces, weights or secrets.
- Track planned, eligible, attempted, valid, failed and pending by model/set/arm with GPU-hours. Publish a short conclusion for each hypothesis including null results. Flag any deviation before interpreting it. No manual pause between lanes. Do not repeat completed Phase F jobs.
