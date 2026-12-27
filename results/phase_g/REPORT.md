# Phase G report

Plan: `docs/phase-g-experiments.md` (commit 522b15f). Models: TML (`thinkingmachines/TML-d24-varloop-research`, depths 1–5) and Dory (`nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16`, depths 1/2/4). Throughout, **S** is the shallow reader (depth 1) and **D** is the deep reader (TML 5, Dory 4).

Statistics follow the plan:
- 10,000 stratified cluster-bootstrap draws (seed 417), clustered by question or base instance, with equal weight per stratum.
- p-values are centered and two-sided, with the plus-one correction.
- Exploratory families use Benjamini–Hochberg (`q_bh`).
- Holm correction covers the four preregistered primary tests.

Only aggregates are committed here. Raw traces, prompts and benchmark text stay in `outputs/phase_g/` (not tracked).

## 0. Bottom line

| Hypothesis | Result |
|---|---|
| **Primary G2** (deep reader benefits less from an explicit intermediate hint than the shallow reader; held-out) | TML +0.021 [0.003, 0.039], raw p = .022, Holm(m = 4) p = .088. Dory +0.004 [−0.011, 0.017], p = .62. **Neither survives Holm.** The TML direction matches the hypothesis, and it would pass Holm if only the two testable tests were counted (p = .044). |
| **Primary G4** (restoring an omitted step helps S more than D; held-out) | **Not testable.** The frozen pipeline produced only 1 (TML) and 2 (Dory) eligible held-out questions. These count as not rejected, with p = 1. |
| G3: deep traces omit steps where the shallow reader's next-token distribution is unusual | Omitted vs retained steps: **null** (TML all −0.0002, Dory −0.0007 JS). Omitted vs random positions: positive for both models (TML +0.012, Dory +0.008 JS, p ≤ .0001), concentrated at step start and following sites. The LLM audit shows the "omitted" label is only about 43–47% precise. |
| G4 exploratory (34 Phase F questions per model) | D-prefix interaction ≈ 0 at 2048 tokens. Deleting a retained step hurts D more than S (deletion interaction TML −0.094, Dory −0.080). At 8192 tokens (n = 8) the D-prefix interaction turns positive (TML +0.18, p = .052; Dory +0.125, p < .001). |
| G5: a deep window inside a shallow trajectory | Benefit scales with window length. TML: 128 → 0.0, 512 → +3.3 pp, 2048 → +5.8 pp vs a sham of equal length; all-deep vs all-shallow is +5.9 pp. Dory: only 2048 helps (+3.1 pp; all-deep +3.7 pp). |
| G6: where the deep computation carries the answer (activation patching) | **Validation gate failed** for both models (HF vs server mismatch), so the results are diagnostic only. Counterfactual patches at the last position move the answer mainly in the late core passes (TML pass 5 Δgold −0.44; Dory pass 4 −0.08). Identity patches are exact zeros. |
| G0/G1: is the depth gain replicated on new benchmarks? | Yes for TML: +6.6 pp held-out macro (+6.2 on all 2,200), almost entirely from 1 → 3 and from LogiQA/ReClor. Dory: +1.8 pp held-out (+1.3 all), mostly ReClor. |

## 1. G0 — baseline decomposition on the Phase D/F sets (CPU)

Source: 9,348 S/D pairs from D2 f = 0. Files: `g0/summary.csv`, `g0/strata.csv`, `g0/unclosed.csv`.

Macro accuracy:
- TML: S .746 → D .876 (+13.0 pp).
- Dory: S .824 → D .865 (+4.1 pp).

The gain concentrates on GPQA (+19), AIME (+16) and Olympiad (+9) for TML. For successful pairs, the length decomposition (both-success vs one-sided outcomes, by cap status) is in `strata.csv`. Deep traces are shorter: the D/S reasoning-token ratio is about .84–.89 for Dory.

## 2. G1 — six new benchmarks

Scale: 2,200 questions (ARC, OBQA, LogiQA, ReClor, SVAMP at 400 each; Minerva 200), frozen manifest sha `aa1a85092569de84`. Run as 2 models × 3 depths × 3 seeds = **39,600 trajectories, 0 failures**. Questions were deduplicated against the old sets (exact match plus 8-gram Jaccard ≥ .5), and 50% were held out by group hash.

Macro accuracy (`g1/{all,heldout,dev}/summary.csv`):

| | S | mid | D | D−S held-out (n = 1,107) |
|---|---|---|---|---|
| TML (1/3/5) | .774 | .835 | .837 | **+6.6 pp** (1→3 +6.2, 3→5 +0.4) |
| Dory (1/2/4) | .801 | .815 | .814 | **+1.8 pp** (1→2 +1.8, 2→4 0.0) |

Per-set held-out D−S intervals:
- TML: LogiQA [+9.8, +19.3], ReClor [+10.7, +18.6]; the other four intervals include 0.
- Dory: ReClor [+4.1, +9.3]; the rest include 0.

Parse failures are ≤ 0.2%. The deep reader is also cheaper in generated tokens on TML, so per-question wall time drops from depth 1 to 3 (`cost_parse.csv`).

## 3. G2 — synthetic multi-step tasks with hints

Design:
- Task families: modaff, swap, pointer and bool; lengths 2/4/6/8; 250 instances each; two counterfactual worlds per instance (sha `b9ce99682e984db0`).
- 2,014 base instances are held out.
- Hint conditions: none / correct / counterfactual / irrelevant.
- Label scoring at all depths: 256k scores per model.

Primary held-out result (`g2/contrasts.csv`):

| | hint benefit S | hint benefit D | **S − D (primary)** | no-hint depth gain | wrong-hint susceptibility S / D |
|---|---|---|---|---|---|
| TML | +.045 | +.024 | **+.021 [.003, .039]**, p .022 | +.093 | −.019 / **+.079** |
| Dory | +.018 | +.014 | +.004 [−.011, .017], p .62 | +.003 | +.002 / −.006 |

Interpretation and caveats:
- **Floor effect:** no-hint label accuracy is near chance (TML 28–37%, Dory ~31%; 4 options), while natural CoT on the same tasks reaches 96–100% (`g2/cot.csv`). These label-only scores therefore mostly measure what the model can do *without* writing its intermediate steps.
- Within that regime, TML's deep reader gains more from depth alone (+9 pp) and benefits less from the hint, as hypothesized.
- TML's deep reader is also more misled by a counterfactual hint (+.079).
- Dory shows no depth effect at all on this probe.

No labels are missing (`missing_labels.csv`). Depth curves: `g2/depth_curves.png`.

## 4. G3 — what do deep traces omit?

Pipeline:
1. Phase F pairs (G0 sets) plus G1 pairs are segmented into steps.
2. Steps are aligned S → D, and verified-equation numeric anchors are marked.
3. At each step, the shallow reader's full-vocabulary distribution is compared across depths (JS divergence, entropy, log-prob, flip, delimiter mass).

Sites: 325 TML and 423 Dory traces had at least one omitted step (`funnel_*.csv`, `quality.csv`).

| JS (D vs S reader) | TML | Dory |
|---|---|---|
| omitted − retained, all | −0.0002 [−0.007, 0.005] | −0.0007 [−0.004, 0.002] |
| omitted − retained, held-out | +0.0078 [−0.0002, 0.016], p .057 | −0.0018, p .50 |
| omitted − random, all | **+0.0115 [0.007, 0.016]** | **+0.0078 [0.005, 0.010]** |
| same, unchunked traces only | +0.0119 | +0.0062 |

Positional profile: TML held-out omitted − retained is positive at the step **start** (+0.025, p .004) and at the **last** token (+0.009, p .019).

Other G3 analyses:
- **C1 link:** answer margins at the F2 MC sites rise from S to D (TML +0.48, Dory +0.12 nats). This is unrelated to the change in repeat mass (Spearman ≈ 0).
- **Forced answers:** at the end of omitted steps the margin is higher than at retained-step ends (`forced_cuts.csv`, `g4/forced.csv`), but this is confounded with position in the trace.

LLM audit (`g3/audit.csv`; two annotators, no human labels):
- Data: 200 frozen pairs, 361 items. GLM labeled 361 and Qwen 304; some Qwen requests failed after two passes.
- Precision of the heuristic "omitted" label: GLM .465, Qwen .427, two-annotator consensus .42 (n = 139).
- Precision of "present": .78 / .81 / .85 (n = 113).
- Inter-annotator agreement .83, κ = .62 (304 overlapping items).
- Consequence: the omitted vs retained contrast is diluted by roughly half, so a small true effect may be masked.

## 5. G4 — restore or delete a step, then continue

The design has eight arms:
- **D-prefix arms:** intact, restored, neutral restatement, corrupted.
- **S-prefix arms:** intact, deleted, neutral, retained-step deletion.
- Readers S and D, 3 seeds.
- Continuation allowance 2048 tokens, plus 8192 on a 20% subset.

| Eligibility (`g4/eligibility.csv`) | TML | Dory |
|---|---|---|
| G1 held-out / dev | 1 / 2 | 2 / 1 |
| Phase F exploratory (G0 sets) | 34 | 34 |

Most traces lack an omitted step whose content is a verifiable numeric equation, so **the preregistered held-out test cannot be run**. Only the exploratory rows below are meaningful.

| Exploratory contrast | TML 2048 | Dory 2048 | TML 8192 (n = 8) | Dory 8192 (n = 8) |
|---|---|---|---|---|
| main D-prefix interaction | −.011 [−.063, .045] | +.022 [−.030, .074] | +.178 [.000, .367] | **+.125 [.083, .167]** |
| S-prefix interaction | −.047 | −.036 | −.100 | −.104 |
| deletion interaction | **−.094 [−.193, −.009]** | **−.080 [−.117, −.052]** | −.167 | +.021 |

Censoring is severe at 2048 tokens: 45–72% of continuations do not finish (TML), and the rate is higher for Dory. At 8192 it falls to 17–38%. The 8192 subset hints that the restoration effect is masked by truncation, but n = 8 is too small to conclude anything. Inserted text is about 147 (TML) and 159 (Dory) tokens and is matched across arms (`g4/tokens.csv`).

## 6. G5 — depth windows

Setup:
- Shallow generation for a 256-token prefix, then one deep window of 128/512/2048 tokens, then shallow again (cap 4096).
- A sham uses the shallow reader for the same window.
- 40 questions × 12 sets, 2 seeds.

| correct (`g5/contrasts.csv`) | TML | Dory |
|---|---|---|
| deep128 − sham128 | −.001 (p .94) | +.004 (p .68) |
| deep512 − sham512 | **+.033 [.016, .051]** | −.001 |
| deep2048 − sham2048 | **+.058 [.038, .080]** | **+.031 [.010, .053]** |
| all_D − all_S | +.059 | +.037 |

Cost, measured against all-shallow: for TML, deep2048 recovers 83% of the all-deep gain (+.049 of +.059) at 91% of its core passes, and deep512 recovers 70% (+.042) at 66%. The 128-token window replicates the Phase F null. The deep computation's effect is mediated through the text it writes, not hidden carry-over: every switch re-encodes the prefix. Plot: `g5/accuracy_cost.png`.

## 7. G6 — activation patching

Method:
- HF reimplementation with forward hooks on the looped core layers. TML attention is eager only.
- Inputs: 100 G2 dev prompts, compared with server greedy references.
- Gate: greedy agreement ≥ .99, median label-lp error ≤ .02, exact identity patch.

| validation | greedy agreement | median label-lp err | identity |
|---|---|---|---|
| TML bf16 / fp32 | .958 / .959 | .148 / .168 | exact |
| Dory bf16 / fp32 | .989 / .994 | .058 / .035 | exact |

**The gate fails for both models**, so these results are a diagnostic, not a test. The likely cause is kernel and numerics differences between the HF path and the SGLang/vLLM servers; Dory's fp32 nearly passes.

Patching was run on 1,600 recipients per model (fp32), with donors counterfactual / identity / unrelated / same-mid / diff-mid at the last and an irrelevant position (`g6/effects.csv`). Findings:
- Counterfactual-donor patches at the **last position** move the gold log-prob only in **late core passes**:
  - TML: pass 3 −.027, pass 4 −.100, pass 5 −.440 (flip rate 13%).
  - Dory: passes 1–3 ≈ 0, pass 4 −.076 (TV .23).
- Patches at an irrelevant middle position barely matter (TML |Δgold| < .004).
- same_mid donors (same answer, different surface) *raise* gold lp in late passes (TML +.08, Dory +.18). This means late passes carry answer-specific state, not just surface.

## 8. Deviations from the plan

1. **G4 candidate scarcity.** The primary held-out G4 test has n = 1–2. It is reported as untestable and counted in Holm with p = 1. Denominators are in `g4/eligibility.csv`.
2. **G6 validation failure** (both dtypes, both models). Run anyway as a labeled diagnostic, as the plan allows.
3. **Chunked prefill.** For long sources (> 6000 tokens) G3 uses 4096-token chunks within a single depth. This is not bit-exact in bf16 (max |Δlogp| ≈ 1.1–1.5 over the full vocabulary). An `all_unchunked` sensitivity split is reported and gives the same conclusions.
4. **G2 floor effect.** Label-only accuracy is near chance without CoT, so the G2 primary measures the no-CoT regime.
5. **Dory label tokenization.** `{A` etc. merge into single tokens, so labels are scored on canonical encodings (shared ids plus one final token), checked to be identical across instances.
6. **2048-token censoring in G4.** Addressed with the 8192 subset, which is small.
7. **Audit coverage.** Qwen labeled 304 of 361 items; agreement statistics use the overlap.
8. **G3 anchors.** Only numeric verified anchors are used (verbal anchors were too weak), and pairs were re-frozen before any G4 run after a notation-preserving fix to the corruption arm.

## 9. Tracking and compute

- `tracking.csv`: planned / eligible / attempted / valid / failed / pending per lane. All lanes are complete with 0 pending; G6 counts all shards.
- `gpu_hours.csv`: **21.1 GPU-hours** logged across the G1–G6 dispatcher lanes. The two LLM-annotator lanes (Qwen 1 GPU, GLM 4 GPU) are not included.

## 10. Reproduction

All code is in `src/g_*.py`, `src/g[1-6]*.py`, `script/dispatch_v3.py`, `script/lanes_v3.json` and `tests/test_phase_g.py`. Statistics, in order:

```
g_baseline.py g0|g1, g2_stats.py, g3_stats.py, g3_audit.py --summarize, g4_stats.py, g5_stats.py, g6_stats.py, g_holm.py, g_track.py
```
