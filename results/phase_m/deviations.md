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

