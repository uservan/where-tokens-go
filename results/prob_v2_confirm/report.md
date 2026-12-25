# Phase C confirmation half: replication of the C1–C3 pilot

This is the pre-specified confirmation run (protocol §"Scale-up"). It uses the pilot code, cues, sites, metrics and statistics unchanged. Nothing was tuned on these results. The discovery-half report is `results/prob_v2/report.md`. The two halves are reported separately and are not pooled.

## Design

- **Questions.** 30 fresh questions per model × dataset cell from the confirmation half of the question-ID split (`c_manifest.py --split confirm`). There is no overlap with the pilot questions.
- **Cells.** TML (1 vs 5 passes) and Dory (1 vs 4 loops) on MATH-500 and GPQA. Sites: 0/25/50/75/90% of the trace and the natural end. 540 sites per model.
- **C3.** 4 paired seeds per site, T = 0.6, top-p 0.95, 128 tokens. Labeled blind by Qwen3.6-35B-A3B in thinking mode. This time it was served in **bf16 on an H200** (the pilot used on-the-fly FP8 on an L40S). The prompt and parser are the same.
- **Statistics.** Question-clustered paired bootstrap with 2000 resamples. Intervals are 95%.

## Coverage

| | per model |
|---|---|
| score/sample requests | 2520 per lane, 4 lanes, 0 failures (token-id / length checks passed) |
| C3 continuations | 2880, all labeled, 0 parse failures |

## Replication summary

| Pilot claim | Discovery | Confirmation | Verdict |
|---|---|---|---|
| C2: TML-deep has lower interior stop log-prob, strongest at 0% | MATH −2.90, GPQA −5.16 at 0%; all interior sites < 0 | MATH −2.84, GPQA −4.75 at 0%; 25% and 50% < 0 in both datasets; late sites weaker (GPQA 75/90% n.s.) | **Replicates** (early sites); late sites partly |
| C2: TML-deep stops more at the natural end | MATH +4.5 pp, GPQA +1.7 pp | MATH +3.8 pp [1.0, 6.7], GPQA +3.9 pp [0.9, 7.4] | **Replicates** |
| C2: Dory MATH stops slightly less at the end | −1.5 pp | −1.9 pp [−3.7, −0.3] | Replicates (small) |
| C1: TML MATH advantage is a baseline offset that the trace erodes | +0.59 at 0%, +0.54 at 25%; minus-f0 −0.89 at 90% | +0.59 [0.19, 0.97] at 0%, +0.89 at 25%, +0.68 at 50%, ≈0 by 75%; minus-f0 −0.74 [−1.19, −0.30] at 90%, −0.65 at end | **Replicates** |
| C1: TML GPQA margin is larger, but not accumulated | +1.1 to +1.5 at 25–75%; minus-f0 CIs cross 0 | +0.85 to +0.87 at 25–75% (lower bounds ≈ 0); +0.80 already at 0%; minus-f0 +0.05 to +0.07 | **Offset replicates; no accumulation** |
| C1: TML GPQA forced accuracy +10 to +13 pp | +10 to +13 pp at 25–75% | 0 to +3 pp | **Does not replicate** |
| C1: Dory GPQA is *less* confident late | margin −0.44 / −0.25 at 75/90% | −0.25 [−0.48, −0.02] / −0.21 [−0.40, −0.00]; minus-f0 < 0 at 50–90%; forced acc −13 pp at 50% and 90% | **Replicates** |
| C1: Dory MATH offset at 0% | +0.36 [0.08, 0.61] | +0.11 [−0.15, 0.35] | Does not replicate |
| C3 primary: TML MATH Explore suppressed at onsets beyond controls | diff-in-change −4.2 [−16.7, 6.7] | −2.5 [−10.8, 6.7] (matched), −0.8 [−8.3, 6.7] (episode start); onset change −5.0 [−13.3, 3.3] | Same sign, **not supported** |
| C3: TML GPQA onset Explore −9.2 pp, moves to Analyze | −9.2 [−19.2, −0.8] | +2.5 [−5.8, 10.0] | **Does not replicate** |

## C2 details (`stopping.csv`, `c2_stopping.png`)

Deep minus 1-loop Δlog p of the end-of-thinking marker, appended right after the prefix:

| | 0% | 25% | 50% | 75% | 90% | natural end: p_stop 1 → D |
|---|---|---|---|---|---|---|
| TML MATH | −2.84 [−3.48, −2.17] | −0.55 [−0.97, −0.16] | −0.94 [−1.32, −0.52] | −0.47 [−0.98, 0.11] | −0.36 [−0.70, −0.01] | 0.64 → 0.68 (+3.8 pp [1.0, 6.7]) |
| TML GPQA | −4.75 [−5.45, −4.10] | −0.64 [−1.07, −0.23] | −0.75 [−1.32, −0.14] | −0.22 [−0.89, 0.51] | −0.14 [−0.71, 0.42] | 0.61 → 0.65 (+3.9 pp [0.9, 7.4]) |
| Dory MATH | −0.22 [−0.43, −0.01] | +0.10 | −0.03 | +0.38 | +0.10 | 0.81 → 0.79 (−1.9 pp [−3.7, −0.3]) |
| Dory GPQA | −0.13 | −0.26 [−0.47, −0.04] | −0.33 [−0.64, −0.02] | −0.20 | −0.83 [−2.16, −0.02] | 0.82 → 0.81 (−0.7 pp, n.s.) |

As in the pilot, interior p_stop ≈ 0 at both depths. The interior effects are log-odds shifts of a very unlikely event, not a behavioral early-stopping rate. Dory GPQA's interior signs are not consistent across halves: in the pilot it was +0.38 at 90%, here −0.83.

## C1 details (`readiness.csv`, `c1_readiness.png`, `c1_forced_acc.png`)

MATH uses the closed-gold `gold_seq_lp` as the primary metric (see the pilot report's scoring fix). GPQA uses the gold margin.

| gap (deep − 1) | 0% | 25% | 50% | 75% | 90% | end |
|---|---|---|---|---|---|---|
| TML MATH lp | +0.59 [0.19, 0.97] | +0.89 [0.26, 1.62] | +0.68 [0.14, 1.24] | +0.07 | −0.14 | −0.05 |
| TML MATH lp − f0 | — | +0.30 | +0.09 | −0.52 [−1.08, 0.13] | −0.74 [−1.19, −0.30] | −0.65 [−1.05, −0.24] |
| TML GPQA margin | +0.80 [0.00, 1.60] | +0.87 [0.02, 1.80] | +0.85 [−0.03, 1.82] | +0.87 [−0.01, 1.84] | +0.52 [0.13, 0.88] | +0.64 [0.25, 1.01] |
| TML GPQA margin − f0 | — | +0.07 | +0.05 | +0.07 | −0.28 | −0.16 |
| Dory MATH lp | +0.11 | +0.07 | +0.31 | −0.07 | −0.06 | +0.01 |
| Dory GPQA margin | +0.27 | +0.03 | −0.13 | −0.25 [−0.48, −0.02] | −0.21 [−0.40, −0.00] | +0.03 |
| Dory GPQA margin − f0 | — | −0.24 | −0.40 [−0.79, −0.04] | −0.52 [−0.95, −0.12] | −0.48 [−0.88, −0.10] | −0.24 |

**Readout.** Across both halves, extra depth in TML gives the gold answer a head start that already exists at f = 0 and does not grow along the trace. On MATH the trace erodes it. On GPQA it stays flat. This is the "baseline offset, not accumulated readiness" reading from the pilot, now on fresh questions. The pilot's TML GPQA forced-accuracy gain (+10 to +13 pp) did not replicate (0 to +3 pp), so the GPQA offset shows up in confidence, not in which option is chosen. Dory-4 is again *less* confident than Dory-1 on GPQA late in the trace, and this time it also picks the gold option less often under forced answering (−13 pp at 50% and 90%).

## C3 details (`next_action.csv`, `c3_actions.png`)

Primary outcome: the paired change in P(first action = Explore), deep − 1-loop, at Explore onsets minus the same change at controls. Values are pp.

| | onset change | − matched control | − other episode start |
|---|---|---|---|
| TML MATH (primary) | −5.0 [−13.3, 3.3] | −2.5 [−10.8, 6.7] | −0.8 [−8.3, 6.7] |
| TML GPQA | +2.5 [−5.8, 10.0] | −0.8 [−9.2, 9.2] | −3.3 [−14.2, 7.5] |
| Dory MATH | +2.5 [−4.2, 10.0] | 0.0 [−9.2, 8.3] | +6.7 [−1.7, 14.2] |
| Dory GPQA | −1.7 [−13.3, 10.0] | +3.3 [−11.7, 18.3] | +5.0 [−10.8, 21.7] |

Explore rate at onsets (1-loop → deep): TML MATH 13.3 → 8.3%, TML GPQA 30.8 → 33.3%, Dory MATH 8.3 → 10.8%, Dory GPQA 35.0 → 33.3%.

**Readout.**
- **The primary contrast is not supported in either half.** For TML MATH the direction is negative in both: diff-in-change −4.2 in discovery and −2.5 in confirmation; onset change −2.5 and −5.0. But every interval contains 0.
- **Nominal hits do not repeat across halves.** Examples: in confirmation, TML GPQA Verify diff −14.2 pp [−22.5, −6.7] and Dory MATH Plan at episode starts +11.7 pp. None of the pilot's nominal hits recur (TML GPQA Explore/Analyze at onsets, Dory GPQA Implement +5.8; here Implement is −8.3). With 8 actions + 3 flags × 5 sites/contrasts × 4 cells tested, uncorrected, this pattern is what noise looks like. We treat all C3 secondary cells as unsupported.
- **Censoring** is as in the pilot. Cap hits are TML 88–96% and Dory 93–100%. The unresolved rate is TML 0–11% and Dory 9–25%.

**Sample size for the primary C3 contrast.** The confirmation onset-change interval has half-width ≈ 8.3 pp at n = 30 (SE ≈ 4.3). The diff-in-change half-width is ≈ 8.7–11.7 pp. A true effect of −4 pp (the average of the two halves) at 80% power and α = 0.05 needs SE ≈ 1.4 pp. That is roughly **≈ 270 questions for the onset change, and ≈ 300–500 for the diff-in-change**. That is about the whole eligible MATH-500 pool, so C3 as designed cannot settle the Explore hypothesis at this effect size. The effect, if real, is small.

## Overall verdict (both halves)

1. **Robust:** TML-deep makes the end-of-thinking marker much less likely at the start of the trace (≈ −3 to −5 nats at 0%, smaller later), and slightly more likely at the true end (+4 pp in 3 of 4 cell-halves).
2. **Robust:** TML-deep's advantage on the gold answer is an offset present before reasoning, not something the trace accumulates. On MATH the trace erases it by 75%. On GPQA it stays flat in log-margin.
3. **Robust:** Dory-4 is less confident than Dory-1 on GPQA late in the trace.
4. **Not supported:** extra depth changing the *next reasoning action* (Explore suppression) at a fixed prefix. The direction for TML MATH is consistent but small, and the halves disagree on every secondary cell.

## Limitations

- **Annotator precision changed between halves.** The pilot used Qwen FP8 on L40S; this run used bf16 on H200, with the same weights, prompt and parser. That could shift C3 label rates slightly between halves. It cannot create within-half depth differences, because labeling is blind to depth.
- **Single annotator.** The 10% second-annotator (GLM / DeepSeek) agreement check is still pending. It needs a 4×H200 allocation, which is queued.
- **C1/C2 interior sites** are 30 questions per cell. Late-site intervals are wide.

## Compute

4 lanes of about 15 min each, on 1 H200. Qwen bf16 annotation took 35 min for 2880 items on 1 H200 (vs 3.3 h FP8 on L40S in the pilot).

## Reproduce

```bash
CDIR=outputs/prob_v2c bash script/c_confirm.sh <lane_job> <annot_job>
PYTHONPATH=src .venv/bin/python src/c_stats.py --raw outputs/prob_v2c/raw \
  --labels outputs/prob_v2c/c3_labels_qwen.jsonl --out results/prob_v2_confirm
PYTHONPATH=src .venv/bin/python src/c_figures.py --dir results/prob_v2_confirm
```
