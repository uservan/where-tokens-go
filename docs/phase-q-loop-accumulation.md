# Phase Q | Where does the gain in correct-step preference accumulate?

Opus: implement, test, enqueue and analyze this extension to [Phase P](phase-p-kv-information-flow.md) concurrently with O and P. Continue all unfinished authorized earlier work. No aggregate GPU-hour limits. Preserve shared 8-GPU concurrency, account/QoS, per-job walltime and resumable allocation policy. Do not cancel jobs, restart live workers, release invalid holds or create a second dispatcher. Inspect current git changes, squeue, holder state and script/dispatch_i.py. Use compatible script/lanes_oq*.json with unique phaseq_ tags and no global overrides. Verify live discovery before release. Implement script/phase_q.sh inventory|pilot|submit|status|resume|analyze|report. Submit validated shards as ready, independent of other models, without manual pauses.

## Q0 | Freeze shared units before outcome inspection

- Use O1 ledger f9093b4250e423cf (commit a0cc498), original splits, exclusions and solver targets. Verify full manifest locally. Excluding pilots there are 1,200 synthetic and 214 natural rows before eligibility filtering. Natural counts are ASDiv 200, SVAMP 5, MAWPS 6, BBH logical deduction 3. Treat natural evidence as arithmetic-heavy exploratory transfer. Never claim broad domain coverage from it. Keep historical N3 separate. If blind results have already been inspected, label analysis exploratory.
- Join O2 and P0–P5 by canonical problem, world, anchor, exact prefix ID hash, candidate strings, model/revision, depth, writer, intervention and seed. Cache validated scores, compute only missing cells. No future answer in input. Use all eligible synthetic worlds and natural anchors for scoring. Freeze a stratified 25% by base ID before outcomes for expensive hooks and continuations, aligned to P5. Use whole base problems for bootstrapping. Record unmatched rows and exclusions.
- Adopt P0 gates. TML native 1/2/3/4/5 where supported, Dory 1/2/4, Ouro 1/2/3/4. Loop 1 means one shared-core pass. Label raw pass taps separately from true native depth outputs. Recompute coda and whole-prefix state per depth. No interpolated Dory pass 3. Failed hook gates permit native scoring only. Start CPU joins and native scoring first.

## Q1 | Probability accumulation

At the same pre-mention cut score full correct and plausible foil strings with fixed terminator. Set m_r = log p_r(correct) − log p_r(foil). Also store both absolute scores, normalized candidate share, first-diverging-token rank and exact next-token JS. Align first divergence using the shared candidate prefix. Repeat length-matched foil and paired counterfactual world controls. After mention separate copying from prediction of the next unseen update.

For each adjacent native pair a,b record g_ab = m_b − m_a. Verify sum g = m_D − m_S per case. Dory 2→4 is a two-pass interval. Report mean signed and absolute gains, win/loss crossings, largest absolute increment share, reversals and first stable correct depth including never-correct. Show trajectories for all items, not only positive endpoints. Never divide by near-zero net gains. Report whether the correct candidate rose, the foil fell or both.

## Q2 | Direction versus size

For the identical query sites record residual and normalized output states, query, historical K/V and branch deltas at aligned layers and passes. Compute cosine distance, relative L2, update angle, entropy, JS and signed correct-margin increment over the SAME depth interval. At first divergence with a linear head verify g_token = (W_correct − W_foil) dot (z_b − z_a) for normalized final z. Handle biases and softcaps explicitly. For multi-token candidates sum token-specific changes in log probability on their respective forced prefixes. Do not attribute sequence gains to one vector. For internal layers estimate local sensitivity by validated gradient or finite differences on a fixed dev subset; test approximation error and omit invalid projections.

Freeze high/low motion and JS quartiles on dev by model and interval. Cross four quadrants with gain/loss/within-repeat-noise categories. Include continuous tie-aware Spearman and controls matched for position, token type, shallow entropy and initial margin. Account for middle/unclassified sites. Show whether tiny updates align with the correct direction. Final-head projection is an algebraic check, not independent causal evidence.

## Q3 | Separate historical refinement from remaining computation

At each depth r use P1's immutable cache mapping. Let M(r,k) be margin with current depth r and past core passes capped at k via donor min(p,k). Compute triangular grid k ≤ r; M(r,r) must reproduce native. Score the same query without changing the past text. For a→b decompose exactly:

- Historical release H = M(b,b) − M(b,a).
- Remaining change R = M(b,a) − M(a,a).
- Verify H + R = g_ab. Repeat with history held at pass 1 throughout as a path sensitivity. Report interactions, absolute margins and signs. R includes coda, architecture and mixed-cache effects. Do not call it pure local computation.

Reuse P2/P3 swaps to compare K vs V and dependency vs matched control. Include identity, adjacent donors, unchanged-world controls and equal-size irrelevant spans. Where validated, independently bypass one current-position recurrent update with fixed past as a complementary control. Never overwrite the donor in place.

## Q4 | Link to later behavior

Reuse P5 identical arms and suffixes. For missing cases use P5 seeds, cap, persistent cache and native cue-free generation. Compute the pre-mention margin on a separate copy, never send candidate text into generation. Measure immediate correct-step production with solver, repeated work, success by 512/1024/2048, failure-penalized cost and uncensored length on matched successes. Compare native, full rollback of historical KV, relevant and matched irrelevant edits. On independent seeds test whether a larger induced margin drop predicts extra cost. This association alone cannot establish mediation. Report direct intervention effects separately.

## Analysis and handoff

Predeclare six synthetic contrasts, two per model: mean H on the final native interval and mean R on that interval. Use paired two-sided passage/base-cluster bootstrap (10,000 draws, seed 417), averaging worlds and seeds within problem and equal weighting family × length. Holm over six including unavailable as p=1 for correction only. Secondary BH per lane. Keep P tests separate; reused results are not independent replications. Report per-model, per-family, per-length and common-ID estimates, failure exclusions and CIs. No outcome-dependent stopping.

Unit-test telescoping, token alignment, tie handling, cache identity, candidate leakage, paired resampling and resume. Commit scripts, tests, manifests, results/phase_q/{STATUS.md,REPORT.md,coverage.csv,validation.csv,primary.csv,intervals.csv,deviations.md}, depth curves, gain decomposition and cost plots. Keep raw vectors, benchmark content and traces private. Push actual job IDs, pending keys and resume commands after submission and aggregate checkpoints thereafter.