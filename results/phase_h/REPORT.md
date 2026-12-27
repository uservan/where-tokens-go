# Phase H report — what gets shorter when loop depth increases?

Plan: `docs/phase-h-overnight.md` (commit c9ffc75). The run started 2026-12-26 22:47 EST; the last generation finished 2026-12-27 03:32 EST.

Scope:
- Models: TML (depths 1/3/5) and Dory (depths 1/2/4). **S** is depth 1; **D** is depth 5 (TML) or depth 4 (Dory).
- Sampling: native templates, T .6, top-p .95, seeds 8101/8102/8103.
- No training, no external judges.

Where things are:
- Exact numbers for every table below: `results/phase_h/TABLES.md`. All CSVs live in `results/phase_h/{h0,h2,h3,h4,h5,h6,h1,h1_natural}/`.
- Private prompts, generations and per-trace accounting: `outputs/phase_h/` (not committed).
- Frozen manifests, rules and the one logged parser change: `results/phase_h/manifest/`.

Statistics:
- The unit is the base instance or question; seeds are averaged within an instance first.
- Strata cells (family × length, or dataset) get equal weight.
- Cluster bootstrap with 10,000 draws, seed 417, centered two-sided p with plus-one.
- Holm over the four primary tests. Everything else is exploratory, with BH within each lane.

## Morning summary

**Completion.** **117,920 / 117,920** planned generations, plus 36,000 H6 probability prefixes and 2 × 363 judge labels. 14.2 GPU-hours were logged by the runners (excluding server start-up), with at most 4 H200s at once. No task failed, and there are no pending keys.

Two things fell short:
- The **4096-token sampler reproduction failed** (0/160 exact). SGLang and vLLM seeded sampling is not batch-invariant, so H5 continues the exact stored G5 tokens with a fresh RNG.
- The **swap parser** reached recall .895 on a fresh audit, just under the .90 bar, so swap coverage is exploratory.

**Answer in one line.** Deeper loops shorten traces mainly by writing less connective text, fewer restatements and fewer wrong or abandoned attempts. They do not skip intermediate states: explicit state coverage is equal within ±3 pp. They also do not write each state update more briefly.

Strongest evidence against each explanation:

| Explanation of the depth saving | Strongest evidence against it |
|---|---|
| D skips intermediate states | H2 primary coverage D−S: TML +1.0 pp (98.75% [−0.3, +2.4]), Dory −1.0 pp (98.75% [−1.8, −0.2]). Both lie inside ±3 pp, and the ambiguity upper bounds agree. Dory's deep runs write *slightly fewer* states (Holm p .008), but the difference is tiny. |
| D writes each update more compactly | First-update tokens per aligned update S−D: TML +0.29 [−0.07, 0.63], Dory −0.36 [−0.73, 0.01] tokens (Holm .17 for both). The token buckets show a first-update difference ≈ 0 (TML +1.9, Dory −2.7 tokens per trace). |
| Fewer false starts or restatements explain all of it | They explain part: restatements TML 21, Dory 46 tokens; wrong attempts 12 / 37. The largest bucket is connective text (TML 80 of 149 generated tokens saved, Dory 231 of 376), which the parser does not try to interpret. |
| The saving is expression overhead (prose) | H3 compact formatting *increases* TML's depth saving (+84 tokens) and *reduces* Dory's (−93). Under the prose prompt the natural-vs-prose difference is ≈ 0 for both. So the effect has opposite signs for the two models, and for Dory the prompts also change strategy (prose: 50% capped at S). |
| Depth helps through hidden state carried across an explicit intermediate | H4: TML's shallow reader depends on an intact midpoint more than its deep reader does (intact − neutral at S minus D: +.065 [.036, .094]). Dory shows no difference (−.009). Wrong midpoints are adopted far more by TML (58–60%) than by Dory (5–9%). This is synthetic scaffolding, kept separate from natural omissions. |
| The G5 deep-window gain is a deadline artifact | It is partly. With a 16,384-token deadline the TML deep2048 − sham2048 gain shrinks from .058 to .040 (change −.019 [−.035, −.002]), and the Dory window gains fall to n.s. But the all-deep advantage does not shrink (TML +.059 → +.078; Dory +.036 → +.025, change n.s.). |
| The logic gain in G1 is a fluke or a position artifact | H6 replicates it on 300 unused LogiQA/ReClor questions: TML D−S +15.3 pp [12.7, 18.0], Dory +3.9 pp [2.2, 5.7], with the same effect for the original and balanced option orders. |

**Blockers.** None open. Exploratory-only measures (audit < .90): swap coverage (recall .895), ReClor option tracking (consensus precision .89, recall .875), pointer recall (unverified: the parser never marks a pointer step absent).

**Next pending command.** Nothing queued. To regenerate every aggregate from the private outputs: `bash script/phase_h.sh analyze`. To check status: `bash script/phase_h.sh status`. The H5 extension could be rerun as full matched blocks if exact seeded reproduction ever becomes available (it is not, on the current backends).

## Tracking and compute

| lane | target | done |
|---|---|---|
| H2 natural CoT (4 families × lengths 4/8/12/16 × 300, both models × 3 depths × 2 seeds) | 57,600 | 57,600 |
| H3 compact / prose (1,200 IDs × 2 prompts × S/D × 2 models) | 9,600 | 9,600 |
| H4 five-arm continuations (800 IDs × 5 × S/D × 2 models × 2 seeds, 4096) | 32,000 | 32,000 (+3,360 at 8192 on the frozen 10%) |
| H5 G5 paths extended to 16,384 | 11,520 | 11,520 (5,153 needed an extension; the rest had already ended in G5) |
| H6 logic generations (300 q × 2 orders × S/D × 2 models × 3 seeds) | 7,200 | 7,200 |
| H6 probability prefixes (5 cuts × sources × 2 readers, 10% scored twice) | – | 39,600 rows |

Per-lane job IDs, GPU-hours and throughput are in `STATUS.md` and `costs.csv`.

Forecast vs actual: the pilot (8 excluded items per family and model) measured median TML traces of about 550 tokens and Dory traces of about 2,200 tokens. The forecast was 10–25 GPU-hours; actual was 14.2 logged GPU-hours. No OOM occurred and no batch reduction was needed.

## H0 — reanalysis of the existing corpus (`h0/`)

**Validation.** Every published total is reproduced: G0 9,348 pairs, G1 39,600 trajectories, G2 natural CoT 6,400, and G5 11,520 paths across 6 arms. Unclosed reasoning is counted from raw ids as censored work; it is never counted as zero (`validation.csv`).

**12-set corpus, S vs deepest.**

| model | S accuracy | D accuracy | gain |
|---|---|---|---|
| TML | .760 | .856 | +9.6 pp |
| Dory | .813 | .840 | +2.7 pp |

Cap contributions, including negative terms, are in `corpus12/strata.csv`.

**Adjacent depths on the identical G1 cohort.** The gains sit almost entirely in the first step: TML 1→3 +6.0, 3→5 +0.2; Dory 1→2 +1.4, 2→4 −0.1 pp. Completion times are in `g1_time.csv`.

**G5 by post-treatment stratum (descriptive).** For TML, a deep window ends the answer *inside* the window more often than its sham does (deep2048 507 vs sham2048 436 of 960 paths). Paths that needed a shallow suffix were mostly capped (≈ 75% at W = 2048). This motivated H5.

## H1 — exact token accounting (`h1/`, `h2/exploratory.csv`)

**Parser** (`src/h1_parse.py`). It is deterministic:
- Gold states come from the frozen simulator.
- Updates need a step identity: an index or the step's object.
- Copied inputs and the final answer are excluded.
- Values with no step identity count only as an ambiguity upper bound.

Each trace is split into disjoint token spans: first update, restatement, wrong or abandoned attempt, connective, unknown, and final. The parts sum exactly to the re-tokenized reasoning length; this is asserted for every trace. Unit tests cover paraphrases, merged steps, repeats, negation and false matches (`tests/test_phase_h.py`, 14 pass).

**Audit** (`h1/audit.csv`). Two independent local judges (Qwen3.6-35B-A3B and GLM-5.3-Flash) labeled blinded items; agreement was .917 (κ .56).

| family | parser v1 | parser v2 on the first sample | v2 on a fresh, independent sample | status |
|---|---|---|---|---|
| modaff | P 1.00 / R .99 | 1.00 / .99 | – | passes |
| bool | P 1.00 / R .92 (consensus) | 1.00 / .92 | – | passes |
| pointer | P 1.00 / R unverified (no parser-absent steps) | 1.00 / 1.00 | – | passes on P; R unverified |
| swap | P .96 / **R .48** | .98 / .93 (in-sample) | **P 1.00 / R .895** | **exploratory** |
| LogiQA options | consensus P .96 / R .95 | | | passes |
| ReClor options | consensus P .89 / R .875 | | | exploratory |

**The parser v2 change** (logged in `manifest/frozen_rules.md`). Swap notations were added after the v1 audit. The change was made before any primary-sample contrast was computed. About 140 TML depth-1 primary traces (S side only) appeared in a printed aggregate while I was checking the fix.

**Natural-data proxies (G1, exploratory).** On SVAMP and Minerva, S and D write about the same number of verified equations; Dory's deep runs write slightly fewer, by 0.27. Yet S spends 450–780 more reasoning tokens. On LogiQA and ReClor, the S reader returns to options it had already rejected far more often (TML +7.6, Dory +2.6 per trace) and revises its answer more often (+0.7 / +0.5), while considering about the same number of options.

## H2 — natural CoT on known state chains (`h2/`)

**Descriptives** (all runs, with errors and capped runs included; `by_cell.csv`, `accuracy_tokens_vs_length.png`).

| model | S accuracy | D accuracy | reasoning tokens S → D |
|---|---|---|---|
| TML | .95–.97 | ≥ .996 | 411 → 349 (L = 4), 1,334 → 1,059 (L = 16) |
| Dory | .95–1.00 | .99–1.00 | 1,702 → 1,426 (L = 4), 3,828 → 3,383 (L = 16) |

Caps are ≤ 3%. Coverage of explicit states is .90–.98 at every depth.

**Primary result** (blind, h2_idx ≥ 50, seed 8101, paired correct uncapped runs; Holm over 4 tests):

| model | outcome | pairs all / used | estimate [95% CI] | 98.75% simultaneous | p (Holm) |
|---|---|---|---|---|---|
| TML | coverage D − S | 3,015 / 2,879 | +0.0104 [−0.0001, 0.0212] | [−0.003, 0.024] | .056 (.17) |
| TML | first-update tokens per aligned update, S − D | 3,015 / 2,717 | +0.29 [−0.07, 0.63] | [−0.16, 0.73] | .11 (.17) |
| Dory | coverage D − S | 3,015 / 2,936 | −0.0099 [−0.016, −0.004] | [−0.018, −0.002] | .002 (**.008**) |
| Dory | first-update tokens per aligned update, S − D | 3,015 / 2,908 | −0.36 [−0.73, 0.01] | [−0.84, 0.12] | .057 (.17) |

**Coverage equivalence.** Both simultaneous 98.75% intervals lie inside ±3 pp, and the ambiguity upper bounds give the same contrasts (`coverage_upper_D_minus_S`: TML +.010, Dory −.009). On the stated criterion, deep and shallow runs write the **same share of intermediate states within ±3 pp**.

Caveat: the swap component's recall is .895. Excluding swap (an audit-passing families sensitivity), the result holds: TML +1.4 pp [0.6, 2.2], Dory −0.6 pp [−1.1, −0.1].

**Per-update cost.** It is not different: about 13–16 tokens per first update at every depth (H3 table).

**What does get shorter** (blind, paired correct uncapped; tokens per trace, S − D):

| bucket | TML | Dory |
|---|---|---|
| connective | **+80** | **+231** |
| restatement / checks | +21 | +46 |
| wrong / abandoned | +12 | +37 |
| unknown | +4 | +16 |
| first updates | +2 (n.s.) | −3 (n.s.) |

First-update spans that exist only in S or only in D roughly cancel (TML +10.1 / −10.5; Dory +4.6 / −3.6). Connective text is unclassified. It is **not** labelled wasted computation, because it can hold reasoning the parser does not model.

**Middle depths** (blind, both seeds). Most of the saving comes in the first added loop: TML 1→3 saves 152 tokens and 3→5 saves 7; Dory 1→2 saves 318 and 2→4 saves 55. Coverage does not change (|Δ| ≤ 0.5 pp).

## H3 — hold step content fixed (`h3/`)

On 1,200 IDs, natural CoT is compared with a compact-equations prompt and a prose prompt, all with the same answer rule.

TML:
- Complies with the compact prompt (format complete 92–95%, exact sequence 89–91%; 26–28% write the format only in the final answer).
- Its depth saving **grows** under compact formatting: 150 → 235 tokens; natural − compact = −84 [−140, −28].
- Prose leaves the saving unchanged (difference 0.2).

Dory:
- Both instruction prompts change its strategy drastically. Compact reaches 6,000+ tokens and 12–18% caps; prose is 42–50% capped, with accuracy .50–.58.
- Its depth saving shrinks under compact (338 → 245; +93 [12, 176]).

Reading: the compact result for Dory nominally supports an expression-overhead share. But its strategy change and capping make it weak evidence, and TML shows the opposite sign. Overall, expression overhead is **not** a consistent explanation of the depth saving.

## H4 — randomized edits of a canonical worked prefix (`h4/`)

Design: 800 IDs, five arms, S/D, 2 seeds, cap 4096, plus 8192 on the frozen 10%. The prefix is re-encoded with fresh KV, and the downstream request is identical across arms. There is no answer leakage, and every incorrect midpoint changes the answer.

| | TML S | TML D | Dory S | Dory D |
|---|---|---|---|---|
| intact | .892 | .911 | .982 | .977 |
| neutral filler | .818 | .902 | .921 | .907 |
| deleted midpoint | .807 | .865 | .974 | .946 |
| incorrect midpoint | .306 | .320 | .818 | .797 |
| superseded state deleted | .855 | .916 | .968 | .983 |
| wrong-answer adoption (incorrect arm) | .576 | .599 | .091 | .050 |

Contrasts (all at S minus D; exploratory):

| contrast | TML | Dory |
|---|---|---|
| **Primary exploratory:** intact − neutral | **+.065 [.036, .094]** (8192: +.117) | −.009 [−.026, .009] (8192: +.027) |
| intact − deleted | +.039 | −.023 |
| superseded − intact | −.042 | −.020 |

The TML shallow reader relies on the written midpoint more. Its deep reader recovers from neutral filler (.902 vs .911 intact) but not from a wrong midpoint: both readers adopt the wrong state at about 58–60%.

Dory regenerates the midpoint in more than 90% of deleted-arm continuations and largely ignores a wrong midpoint (5–9% adoption). Its deep reader is more robust to it (S − D +.041 [.023, .058]).

These are synthetic scaffold results. They are not evidence about natural omissions, and G3's low-precision omission detector is not used.

## H5 — is the window helping because of the deadline? (`h5/`)

Setup: 480 G5 questions × 2 seeds × 6 arms per model. Unfinished paths are continued from their exact G5 tokens to 16,384 tokens (5,153 extensions); answers are rescored on identical paths at each deadline.

**Reproduction check.** A rerun of the final G5 segment never matched exactly. The first divergence came at 15–22 tokens (TML) and 124–144 tokens (Dory), because seeded sampling is not batch-invariant. The extensions therefore use a fresh RNG and are labelled "continued".

| paired gain (correct and complete by the deadline) | 2048 | 4096 | 8192 | 16384 | change 4096 → 16384 |
|---|---|---|---|---|---|
| TML all_D − all_S | .080 | .059 | .066 | .078 | +.019 [−.004, .041] |
| TML deep2048 − sham2048 | .075 | .058 | .046 | .040 | **−.019 [−.035, −.002]** |
| TML deep512 − sham512 | .036 | .033 | .030 | .022 | −.011 [−.028, .005] |
| Dory all_D − all_S | .032 | .036 | .033 | .025 | −.011 [−.040, .017] |
| Dory deep2048 − sham2048 | .013 | .031 | .029 | .015 (n.s.) | −.017 [−.043, .009] |
| Dory deep512 − sham512 | .019 | −.001 | .018 | .004 (n.s.) | +.005 |

Transitions (completed-correct / completed-wrong / unfinished, from 4096 to 16384) are in `transitions.csv`; the budget curves are in `budget_curves.png`.

Reading:
- Part of each *window's* advantage at 4096 is deadline-related: the window helps the path finish in time, and the gain shrinks when the deadline is relaxed.
- The *all-deep* advantage is not a deadline artifact (TML +.078 at 16,384).
- Similar marginal deltas are not read as mediation.

## H6 — logic replication and answer probabilities (`h6/`)

The questions are 200 unused LogiQA and 100 unused ReClor items, deduplicated against G1 (no shortfall; balanced gold position in the "balanced" order).

| | TML | Dory |
|---|---|---|
| accuracy D − S | **+15.3 pp [12.7, 18.0]** | **+3.9 pp [2.2, 5.7]** |
| generated tokens S − D | +3,271 | +1,242 |
| returns to rejected options S − D | +6.3 | +2.1 |
| answer revisions S − D | +0.58 | +0.47 |
| options considered S − D | +0.16 | +0.00 |

Results are the same for the original and balanced option orders. The argument metrics are LogiQA-validated; ReClor is exploratory.

**Answer probabilities at fixed reasoning cuts** (identical prefix ids, fresh KV, both readers). At every cut (0/256/512/1024/2048) and for prefixes from either source depth, the deep reader gives the gold option a larger margin:
- TML: +2.5 nats at cut 0, falling to +0.9–1.2 at 2048.
- Dory: +0.55 falling to +0.26–0.36.

Reader disagreement falls as the prefix grows (TML .28 → .08–.12; Dory .18 → .03–.04). Same-depth repeat noise is about 0.01 nats, far below these differences. Along the cuts, the shallow reader switches its preferred option more often (TML .23 vs .13 per step; Dory .12 vs .11).

Survival denominators: TML S-source prefixes reach 2048 reasoning tokens in 617 of 1,800 traces (D-source 300); Dory in 1,745 / 1,687 (`prob_survival.csv`).

No claim about hidden-state causality is made.

## Deviations and caveats

1. **Parser v2 for swap**, made after the v1 audit and logged. Its fresh-sample recall is .895, so swap coverage is exploratory. The H2 primary is still computed on all four families as preregistered, with an audit-passing sensitivity alongside.
2. **The primary blind sample excludes wave-1 items** (h2_idx < 50), because the parser was developed on wave-1 traces. All-blind results agree.
3. **H5 continuations use a fresh RNG**, because exact seeded reproduction failed on both backends.
4. **The audit's logic items came from G1 LogiQA/ReClor traces**, not H6 traces, which did not exist yet when the sample was frozen. The parser is identical for both.
5. **H3 instruction prompts change Dory's strategy** (long outputs, many caps). Noncompliant runs are included as the plan requires, so the H3 comparison is weak for Dory.
6. **Dependencies on three Dory lanes were removed mid-run** (02:00 EST). This did not change any data; it only filled idle GPUs.
7. **Connective and unknown text is not interpreted.** The accounting describes where tokens go, not what computation they carry.

## Reproduction

All runs go through `script/phase_h.sh dry-run|submit|status|resume|analyze`.

Lanes and their exact commands are in `script/lanes_v3.json` (`"pool": "h"`, cap 4 GPUs), run by `script/dispatch_v3.py`.

Code:
- `src/h_tasks.py`, `src/h6.py --task data` (frozen manifests)
- `src/h_gen.py` (H2–H4), `src/h5_run.py`, `src/h6.py --task gen|prob`
- `src/h0_reanalysis.py`, `src/h1_parse.py`, `src/h1_account.py`, `src/h1_audit.py`
- `src/h_stats.py`, `src/h_report.py`, `src/h_status.py`
