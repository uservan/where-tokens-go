# Phase M deviations from docs/phase-m-representation-dynamics.md

Merged from results/phase_m/deviations_parts/<lane>.md (one section per lane).

## A_m0

- **Tie-aware Spearman without scipy.** The project venv has no scipy, so `src/m0_lib.rankdata_avg` implements average ranks (scipy `rankdata(method="average")` semantics). It is unit-tested against a brute-force average rank (tests/test_m0.py).
- **No FP64 recomputation.** J1 saved only fp32 scalar summaries per position (JS, entropies, log-probs of the emitted token), not full logits, so the 1 % FP64 check is not possible from stored arrays. It is listed for M1 in outputs/phase_m/manifest/m0_needs_m1.json. Distributions are never reconstructed from top-k records.
- **No adjacent-depth JS.** J1 scored only the S and D readers, so JS(a, b) for adjacent native depths does not exist. Adjacent passes enter M0 only as a cross-interval matrix (JS spans S → D, motion one pass), reported separately in cross_interval.csv. Adjacent JS is listed for M1.
- **Loop-end endpoint cosine is recovered, not stored.** Pass 1 → pass D loop-end cosine distance is recovered exactly (law of cosines) from the stored RMS norms (norm = RMS·√d with the config hidden size), the net displacement and the path. On adjacent pairs, where the cosine was stored, recovery matches within float32 precision (recovery.csv). Cosines are never summed to estimate endpoint distance.
- **The matched interval assumes S = 1 is pass 1 of the D run.** For Dory and Ouro this was verified on GPU in J-L (pass-1 K/V and readout identical). For TML it was not separately verified. TML rows also use the HF runtime that failed J0 (diagnostic).
- **Strata definitions.**
  - Entropy tertiles use dev-split cutpoints of the shallow reader's entropy (first 400 dev traces per model).
  - Position = relative third of the trace.
  - Token classes use the J2 site tagger (step onset, number, operator, logical switch, recheck, interior) on the next token y_(j+1) and on the current token y_j separately.
  - Step boundary = the next token starts a line.
  - "Ending" is not a separate class here. Parser classes are weak and exploratory.
- **Low-entropy and numerical-zero sensitivity.** "Low entropy" means both readers are below 0.01 nats. The JS ≥ 1e-7 sensitivity removes positions whose JS is at float noise.
- **The overlap permutation control is coarse.** It uses 20 within-stratum (entropy tertile × position third) permutations per trace, seeded by trace key.
- **J4/J5 re-aggregation coverage.** It was run into results/phase_m/m0/j45_v2 (results/phase_jkl was not modified). The J-L sites cover TML and Dory only, 240 items each, D-written texts only (32 sites per item, 8 kinds). There is no Ouro arm and no S-written arm, so both are listed for M1. Lens depths: Dory 1/2/4, TML 1–5. results/phase_jkl/j4 and j5 had never been written in J-L; this is their first aggregation.

## m1_m6

# Phase M lane C (hooks, M1–M6): deviations and limits

- **Backends.** Dory and Ouro are hooked in fp32, the runtimes that passed J0. TML has no hook map. Its M1–M6 runs are refused until lane B writes a passing `outputs/phase_m/manifest/tml_backend.json`. Until then TML M1–M6 is missing, not diagnostic.
- **Gate reference per depth.**
  - Dory: the serving-runtime reference exists only for depths S = 1 and D = 4 (j1s lanes). Depth 2 gets every internal check (hooked vs unhooked, causality, identity, chunk/incremental, restore, reconstruction) but no external agreement test.
  - Ouro: the reference is the official uncached bf16 forward at every depth, as in the JKL J0.
- **Ouro copy-based checks.** Incremental decode and cache restore run only for gate traces of at most 4096 tokens, because of per-pass KV memory.
- **Gate prefixes.** The gate uses the 100 J0 excluded traces: the Dory hash subset, and for Ouro the held-out natural-set pool. They are whole traces scored at every position, not new prefixes cut at random.
- **Residual algebra differs by model, so branch "updates" are defined per architecture.**
  - Dory uses nGPT interpolation on the unit sphere, not addition. The actual residual updates are attn_update = h_mid − resid_in and mlp_update = out − h_mid; these include the L2 normalization.
  - The raw branch outputs (post-attention-norm and post-feedforward-norm) are reported separately.
  - Reconstruction is checked against the interpolation formula with the layer's learned rates.
  - Ouro is additive (sandwich norms), so out = resid_in + attn_branch + mlp_branch.
- **Matched coordinates for M2.** The coordinates are the residual leaving the same physical core layer at successive passes inside one D run.
  - Dory: "pass k inside depth 4" is used only as a pass inside the deep forward. It is never called a native depth k; Dory pass 3 has no native depth.
  - Native depths enter only through the readouts at the final normalized state.
- **Sites.**
  - Up to 32 positions per trace: 16 uniform and 16 stratified by the class of the next token, from a token-class parser over ordinary / step_start / digit_op / logical / check_revision / ending. That parser is weak and exploratory.
  - "Verified update" and "revision" tags from the H2 solver parser are not used for site selection.
  - Statistics are Horvitz–Thompson weighted by inclusion probability.
- **Full vectors.** Kept only for the frozen 120 problems × 2 writers × 16 sites. The layers kept are the first core layer, the core quartiles and the last core layer (whose output is the loop exit), at every pass, plus the final normalized state per native depth. Everything else is fp32 scalar reductions computed on the GPU.
- **Trace length.** Traces longer than 12,288 tokens are omitted, not truncated, and logged in the index.
- **M3.**
  - The fixed contrast is the shallow (S) top-1 vs runner-up. A retrospective gold-vs-foil analysis is not computed in M1.
  - The frequency-matched subspace uses token frequency ranks from the panel's emitted tokens as a proxy, shifting each top-K token by K+1 ranks.
  - Logit replay is run for K = 20 only.
  - TML softcap does not apply, because TML is not hooked.
- **M4.**
  - The raw logit lens is final norm + head on the residual after quartile core layers. It skips the Dory output layers (no coda).
  - The "true readout" is the native depth run with every layer recomputed over the whole prefix.
  - Solver-state readability and natural-MC answer readouts at 0/128/512/1024 tokens are not implemented in this lane. They are not available (see the lane C report).
- **M5.**
  - CKA, effective rank and PCA are computed on full-vector-subset sites. PCA is fit on dev only and projected onto replication sites.
  - SVCCA, t-SNE and UMAP were skipped, so they would not displace intervention work.
- **M6.**
  - The event is the first step-start next token after 64 reasoning tokens. The ordinary match is the nearest ordinary-next-token position at least 16 tokens away.
  - The layer is the middle core layer (round down) at the last pass, fixed and never selected.
  - The random control replaces each branch output by late + a random direction scaled to |first − late|, so it has the same displacement norm.
  - Teacher forcing uses the stored trace continuation (next 32 tokens).
  - Routing is not applicable: Dory and Ouro are dense, so there is no MoE routing to map.
- **M4 update (2026-12-31).** The natural-MC answer readout at 0/128/512/1024 reasoning tokens was added later as `m1_capture.py --task m4mc` (lanes m4mc_dory / m4mc_ouro, both complete). It feeds `m4/mc_readout_{dory,ouro}.csv`. Each cut appends the native close and an answer cue and reads the label distribution at every validated native depth. Stability is judged only over the cuts probed (≤ 1024 tokens). Solver-state readability on synthetic tasks is still not implemented.

## m7

## M7 deviations (lane D)

- Natural fresh panel: BBH logical deduction has no unused item left (all 750 were used in Phases G-I or the JKL fresh cohort), AR-LSAT yields 99 of 100. The natural panel has 299 items (LogiQA 2.0 100, ReClor 100, AR-LSAT 99) and is not topped up from other sets.
- "Before half the required steps" is implemented with the frozen L2 rule j <= L//2 (with L - j >= 2 remaining steps).
- Natural D-writer traces are capped at 1024 tokens: the natural site is fixed at 256 reasoning tokens, so later writer text is never used.
- The donor arm scales the donor's displacement to the item's own ||u|| (direction-only comparison); the raw donor norm is not used.
- Random directions: one fixed Gaussian unit direction per (item, row seed), seeds 417001 / 417002, scaled to ||u||.
- Native and identity rows are computed in the same batch through the same repeated cache; identity passes the patch path with alpha 0. The baseline for "beyond baseline" is the native chunked-prefill + repeated-cache path vs a one-shot B = 1 forward (reported in validation).
- The cap-4096 block reuses the cap-2048 random numbers (one generator per item and row seed), so its first 2048 tokens reproduce block B.
- TML M7 lanes are held: the TML HF backend failed J0 (bf16 and fake-quant). Unless lane B validates a backend, the two TML primaries are unavailable (p = 1 in Holm) and no TML causal claim is made.
- Ouro is not run in M7 this wave (no validated serving writer for fresh traces; exploratory only).
- "No explicit final answer" is operationalized as an option letter in \boxed{} or after "answer is" / "final answer", ignoring the opening paragraph and hedged format-planning sentences: Dory restates the output format with a placeholder letter ("final likely just \boxed{B}?") in most traces before solving, so a literal \boxed check would have excluded about half of the Dory items. The rule was fixed on writer text only, before any suffix; the raw flag is kept for a sensitivity analysis. Residual exclusions under the rule are about 3% (Dory) and under 1% (TML) of synthetic items in the first 400 traces.
- The Dory sites file was first frozen (13:38, by the det lane) with an intermediate version of the explicit-answer rule; it was set aside as outputs/phase_m/manifest/m7_sites_dory.v0_intermediate_rule.jsonl and rebuilt once with the committed rule before any suffix was generated (746 synthetic / 297 natural eligible instead of 718 / 296). The determinism gate (dev items only, no outcomes) ran against the v0 file; it tests mechanics, not eligibility.
- Throughput: decoding is launch-bound (about 270 ms per step at 12 rows on the first pilot item), so finished rows now leave the batch (cache.batch_select_indices) and each GPU lane runs 3 (H200) or 2 (H100) worker processes over a deterministic partition of its shard. The determinism gate was re-run after this change (m7_det2_dory; the first gate file is kept as det_dory.v1.json). The two pilot items written before the change are kept (same semantics, no pruning).
- Budget (fixed before any blind outcome, not effect-dependent): measured 170-250 s per item and GPU (fp32 Dory, 8-12 rows, 2-3 workers per GPU; GEMM, math attention and cache concatenation bound). Forecast for Dory: B blind ~28 GPU-hours, B dev ~10, C ~26, N ~25, L ~10. Block B dev is capped at the first 64 cell-interleaved items (4 per family x length cell); blind B runs in full; C, N and L follow in that order as capacity allows; unrun keys stay listed in STATUS with resume commands.

- 2026-12-30 10:00 EST: after the Dory blind block finished (n=596), the six TML M7 lanes (det, B s0/s1, C, N, L) were released from hold onto idle H200s **as diagnostics**. TML HF failed the M0 gate (outputs/phase_m/manifest/tml_backend.json pass=false), so the runs use HF bf16 at fixed shape, and both TML primaries stay unavailable (p=1 in Holm). The Dory primaries were computed before any TML M7 row existed.
- 2026-12-30 10:05 EST, **bug found and fixed before any TML M7 row existed**: the HF linear-attention cache layers TML uses inherit `DynamicLayer.batch_select_indices`, which prunes keys/values but not `conv_states`. The fused conv kernel refused the shape mismatch (`m7_det_tml` exited 1), so no wrong numbers were produced. `src/m7_run.py` now prunes conv and recurrent states too (`select_cache`), and `repeat_cache` repeats recurrent states. The regression test is `tests/test_m7.py::test_select_cache_prunes_linear_attention_states`, and all 7 M7 tests pass. Dory's cache has no linear-attention layers; its det gate (prune = no-prune) had passed, so the Dory rows are unaffected.
- TML M7 det gate (bf16, diagnostic): identity Δlogit 0, gate pass. But max one-shot vs chunked |Δlogit| = 2.15 and max batch vs single = 1.64, against a median rollback effect of 1.27 at the site (Dory fp32: 5.6e-5 / 4.7e-5 vs 1.40). Within-HF TML arm contrasts are therefore confounded by bf16 batch-shape noise of the same size as the intervention, and are reported only as diagnostics.
- 2026-12-30 14:35 EST (amended 16:50: B shards keep `--procs 2`; C/N/L use the automatic count, which for TML is 2 on an H200 and 1 on an H100, and may now also run on H100s): TML M7 runs use `--procs 2` workers per H200 instead of the automatic 3. Three TML bf16 replicas of about 50 GB each, plus KV, do not fit, so one worker per launch OOMed at load and had to be relaunched. Sampling generators are seeded per qid, and rows resume by key, so the worker count does not change any row.
- 2026-12-31 00:25 EST, **report bug fixed**: `src/m_report.py` filled the primary table from the first blind "cost" row in effects.csv. That row was `fp_cost@512`, and blocks C, N and L were not excluded. So the periodic REPORT.md / primary.csv pushed between 2026-12-30 10:44 and 23:08 showed the wrong Dory primary (rollback−random −0.13, p .10, Holm .40). The table now keeps only block B at cap 2048 and matches `m7/primary_rows.csv` (Dory −2.68 / −2.32, p .707 / .751; all Holm p = 1). The underlying rows and effects.csv were never wrong.

## tml

# Phase M lane B: TML backend validation (M0 gate)

**Verdict: TML fails the M0 gate in every HF variant tried, so TML stays diagnostic only.** Following the plan, there are no causal claims or pooled estimates from the TML HF port. `outputs/phase_m/manifest/tml_backend.json` records `pass: false`. Numbers are in `results/phase_m/validation_parts/tml.csv`; the per-diagnosis aggregates are in `results/phase_m/tml_diag/`.

## Each candidate cause, tested separately

| Hypothesis | Test | Result | Verdict |
|---|---|---|---|
| Serving reference is noisy | Re-scored 100 J0 traces at concurrency 1 and 32, and against the stored j1s scores | Greedy .999 (P1 and P5); lp p95 .008; agreement 1.0 where margin ≥ .1 | Reference is self-consistent |
| Precision (bf16) | J0 in fp32, 100 traces per depth | Greedy .9795 / .9839 vs bf16 .9792 / .9836; lp median .0010 / .0005 | No gain |
| Hub kernels (dynamic-conv1d, activation) | `USE_HUB_KERNELS=NO`, fp32 J0 | Greedy .9795 / .9838 | No gain |
| Expert activation quantization (NVFP4/MXFP8) | Fake-quant emulation (Phases J–L pilot) | Greedy .980 / .985 | No gain |
| Run-to-run nondeterminism | Same input twice, bf16 and fp32, with and without deterministic algorithms | Exactly 0 in every case | Not the cause |
| Cache | Restore and identity patch (J0); incremental vs chunked | JS ≤ 6e-8; incremental top-1 1.0 | Cache is exact |
| Chunking | One-shot vs chunk 2048 (bf16, 12 traces up to 8k tokens) | Identical up to 2048 tokens. Beyond that, top-1 agreement .983–.991, including inside the first chunk, not concentrated at boundaries. Neither path is closer to serving (.973–.988 for both). | Shape-dependent numerics, not a cache or boundary bug |
| Future sensitivity | Change the last 8 tokens (same length) and compare earlier states | bf16: exactly 0 in all 24 rows. fp32: up to 35 (state norm about 210), with router flips at earlier positions. | bf16 is exactly causal. The fp32 effect is numerical, not information leakage (see below). |
| Router weight precision | Checkpoint dtype | Router weight is stored in bf16, so the HF fp32 upcast is exact | Not the cause |

## Decisive check: the port disagrees with itself across precision

I ran HF bf16 and HF fp32 on the same 36–40 J0 traces with identical code and compared them:

| | P1 | P5 |
|---|---|---|
| Greedy agreement | .9878 | .9865 |
| lp error p95 | .083 | .105 |

- Both are below the .99 gate, so precision alone moves about 1.3% of greedy tokens.
- Where both runtimes' margin is ≥ .1, agreement is .9987 / .9981.
- On the J1 panel (13.3 million positions), 71% (P1) and 76% (P5) of HF-vs-serving flips occur where the smaller of the two top-1 − top-2 margins is below .1. Those positions are only 3.5% of all positions.
- Elsewhere, HF-vs-serving agreement is .9935 / .9956.

Mechanism: the routing is discrete. When the top-8 experts are near a tie, an ulp-level change flips the routing. The flip then propagates through up to 5 passes and every later layer. The same mechanism explains the fp32 future-sensitivity result: changing the last 8 tokens changes how many tokens each expert receives, so its GEMM runs on a different number of rows. That moves fp32 rounding, and near-tie routing at earlier positions amplifies it. In bf16 these GEMM results happened to be bit-identical, so the future test gives exactly 0.

Consequence: an HF port that is not bit-exact with the SGLang NVFP4/Marlin kernels cannot meet the ≥ .99 greedy gate for this model, whatever its precision. The lp-median criterion passes in every variant (≤ .001). The failure is a tail and near-tie phenomenon, not a systematic offset.

## Rules for any TML diagnostic use

- Use bf16 (bit-exact causal and deterministic) and **keep one forward shape and chunking across all compared arms.** Chunking changes about 1.5% of top-1 tokens for traces over 2048 tokens.
- Do not use fp32 for TML future-invariance arguments.
- Do not use any TML result in the Holm primaries; the TML primaries count as p = 1, as in Phases J–L.

## Other deviations

- The fp32 TML model needs about 90 GB. fp32 lanes are H200-only; the first fp32 determinism launch ran out of memory on an H100.
- The fp32 dump failed for the longest J0 traces (out of memory at an 8k one-shot forward), so the precision cross-check covers 36 of 40 traces.
- Routing could only be compared HF-vs-HF (repeat, future, chunk), because SGLang does not expose its expert choices.

