# Phase D expansion §1 — CPU reanalysis of the existing D2 pilot (interim, 2026-12-25)

Data: `outputs/phase_d/d2` (TML 1 vs 5 passes, Dory 1 vs 4 loops; 50 questions each of GPQA, OlympiadBench,
MATH-500; 3 seeds on the first 20 of MATH/GPQA). Code: `src/d2_reanalysis.py`, tests `tests/test_dv2.py`.
The pilot outputs in `results/phase_d/d2` are untouched. New-question (wave-1) estimates follow separately.

Pairing: both continuation depths matched by exact prefix hash, question, site and replicate (same seed).
7,400 complete pairs; 0 unmatched depth, 0 unmatched seed, 0 duplicate rows. Seeds averaged within question,
2,000 question bootstraps, ratio recomputed inside each draw. Source depths are reported separately.
Tables: `ratio.csv`, `offsets.csv`, `horizon.csv`, `truncation.csv`, `outcomes.csv`, `pairing.csv`.

## 1. Fractional saving R(f) = 1 − mean(deep remaining) / mean(shallow remaining)

TML, all valid pairs, common question set across f=.25 and .75 (n = 50 per cell):

| dataset | source | R(.25) | R(.75) | R(.25) − R(.75) |
|---|---|---|---|---|
| GPQA | 1 | 0.35 [0.21, 0.49] | 0.17 [−0.04, 0.34] | +0.18 [−0.02, 0.40] |
| GPQA | 5 | 0.45 [0.31, 0.58] | 0.40 [0.20, 0.57] | +0.05 [−0.12, 0.26] |
| Olympiad | 1 | 0.31 [0.08, 0.50] | 0.22 [0.04, 0.41] | +0.09 [−0.08, 0.28] |
| Olympiad | 5 | 0.44 [0.27, 0.60] | 0.35 [0.05, 0.58] | +0.09 [−0.10, 0.36] |
| MATH | 1 | 0.19 [0.04, 0.33] | 0.21 [−0.08, 0.41] | −0.02 [−0.22, 0.30] |
| MATH | 5 | 0.23 [0.09, 0.41] | 0.34 [0.09, 0.59] | −0.11 [−0.31, 0.13] |

f = 0 (shared prefix): R = 0.51 GPQA, 0.32 Olympiad, 0.54 MATH.

**The proportional saving does not shrink significantly between 25% and 75% in any TML cell.** The large decline of
the absolute gap reported in the D2 interim (GPQA −4690 → −928 tokens) is mostly the shrinking remaining length:
deeper continuation removes a roughly constant fraction (≈20–50%) of whatever reasoning is left. The primary
hypothesis ("the fractional saving shrinks as more explicit reasoning is supplied") is not supported on the pilot
questions; the wave-1 new questions are the confirmatory test. Dory: R is small (−0.2 to 0.3) and its sign varies by
cell; Dory GPQA source 1 has R(.25) − R(.75) = +0.19 [0.06, 0.32], driven by a negative R(.75), and the other Dory
cells are non-significant or negative. This does not replicate a TML-like pattern.

Fixed offsets (TML GPQA, common support 40/50 questions): R ≈ 0.47–0.60 at 128/512/1024 tokens. The included
questions have longer source traces (19.6k vs 16.3k mean source tokens for source 1), so offsets select for harder
items and are not directly comparable to fractions.

Identical horizon (each question's smaller budget, restricted length min(rem, H), no answer invented at the cutoff):
TML GPQA src 1 R(.25) = 0.29, R(.75) = 0.17, difference +0.12 [−0.09, 0.36]; the conclusion is unchanged. Within H,
deep continuations end naturally more often (0.73 vs 0.55 at .25; 0.69 vs 0.59 at .75).

## 2. Truncation decomposition (TML, source 1)

| dataset | site | shallow-only truncated (share of pairs) | share of the length saving | share of the accuracy gain |
|---|---|---|---|---|
| GPQA | f=0 | 36% | 73% (7341 of 10033 tok) | 74% (31.1 of 42.2 pp) |
| GPQA | pooled sites | 25% | 78% | 72% |
| Olympiad | f=0 | 14% | 77% | 80% |
| Olympiad | pooled | 11% | 73% | 84% |
| MATH | pooled | 1% | 33% | 33% |

Deep-only truncations are rare (≤1.2%). Most of TML's length and accuracy advantage on hard datasets comes from
pairs where the shallow continuation runs into the 32k cap and the deep one finishes. Pairs where neither truncates
still show a saving (GPQA f=0: 2692 tokens and +11 pp contribution), so avoiding runaway traces is the largest
but not the only component. E2 tests this directly.

Outcome categories (TML GPQA src 1, 789 pairs): shallow 338 correct / 137 wrong / 313 cap / 1 parse error /
0 no answer; deep 556 / 112 / 121 / 0 / 0. Wrong answers fall only slightly (137 → 112); the gain is mainly cap → answer.

## 3. Audits

- **Original generator, zero reasoning for unclosed traces:** in `outputs/summary_32k/graded.jsonl` all 111 TML
  traces that hit the cap without closing the reasoning block have `n_reason = 0` (Dory and SenseNova record positive
  counts). Any earlier analysis that averaged `n_reason` from graded files undercounts TML reasoning at the depth with
  more truncation. The v3 frame and D2 analyses recount from token ids and are not affected.
- **D1 pilot DS:** the 5% cap-hit rate (2/40) is two seeds of one question (`math500 intermediate_algebra/1407`), both
  at 16,384 generated tokens with recorded `n_reason = 0` (same closed-block regex). Recounted from `n_gen`, DS mean
  reasoning becomes ≈1,473 tokens (not 654), i.e. above SS (797). `src/d1v2.py` counts reasoning from token ids and
  re-counts reused pilot rows. The D1 pilot table in `results/phase_d/d1/PILOT.md` must be read with this correction.
- Source completeness: 17/50 TML GPQA source-1 traces are truncated; restricting to complete sources gives the same
  qualitative pattern (`population = src_complete`). New-continuation flags (`both_new_natural`, `both_new_correct`)
  are descriptive only.
