# D2 interim (2026-12-25) — TML and Dory complete

TML (1 vs 5 passes), 50 questions each of MATH-500 / GPQA / OlympiadBench (disjoint from old C3 set),
prefix from source trace at depth 1 or 5, continuation at depth 1 vs 5, budget 32768 − prefix.
Unit = question (MATH/GPQA: 3 seeds on first 20 q, averaged); 2000 bootstrap draws over questions.
Full table: `d2_paired.csv` (deep_minus_shallow, diff_of_diff); coverage: `d2_coverage.csv`.

Deep − shallow continuation (source 1 prefix):

| dataset | site | Δ remaining reasoning tok | Δ accuracy | Δ truncation |
|---|---|---|---|---|
| GPQA | f0 | −8998 [−11714, −6409] | +0.36 [0.23, 0.49] | −0.35 |
| GPQA | f25 | −4690 | +0.23 | −0.17 |
| GPQA | f75 | −928 [−2141, 151] | +0.08 | −0.10 |
| GPQA | f90 | −310 (n.s.) | +0.05 (n.s.) | −0.03 (n.s.) |
| Olympiad | f0 | −3796 | +0.10 | −0.14 |
| Olympiad | f75 | −927 | +0.06 (n.s.) | −0.04 |
| MATH | f0 | −1521 | +0.03 (n.s.) | −0.02 |
| MATH | f75 | −149 (n.s.) | +0.02 (n.s.) | 0 |

- The deep-continuation advantage shrinks as more of the (fixed) prefix is supplied: GPQA f75−f25 diff-of-diff
  +3762 [1628, 5864] (src 1), +3458 (src 5); Olympiad +2345 / +3534; MATH n.s.
- Same pattern for source-5 prefixes, so it is not driven by which depth wrote the prefix.
- Much of the GPQA accuracy gain coincides with fewer 32k truncations; must be separated (accuracy among
  non-truncated continuations) before interpreting as better reasoning. Alternative explanation:
  depth changes the length policy / exit timing rather than per-step quality.
- Stop-within-128 transitions: mostly n.s.; small positive at f90 (MATH src 5 +0.09, Olympiad +0.10).

## Dory (1 vs 4 loops), same design

| dataset | site | Δ remaining reasoning tok | Δ accuracy | Δ truncation |
|---|---|---|---|---|
| GPQA | f0 | −2882 [−4399, −1431] | +0.05 (n.s.) | −0.08 |
| GPQA | f25 | −150 (n.s.) | +0.02 (n.s.) | 0 |
| GPQA | f75 | +809 [324, 1325] (src 1); −70 n.s. (src 4) | −0.01 | +0.02 |
| Olympiad | f0 | −1583 [−3097, −331] | +0.06 | −0.06 |
| Olympiad | f75 | −398 (src 1) | +0.04 | −0.04 |
| MATH | f0 | −854 [−1354, −386] | −0.01 | 0 |
| MATH | f75 | −557 n.s. (src 1); +208 n.s. (src 4) | +0.02 | −0.02 |

- Dory shows the same direction from scratch (deeper continuation ends sooner) but a much smaller effect, and it
  mostly vanishes once ≥25% of the source trace is given; f75−f25 diff-of-diff n.s. in every cell.
- The large TML effect (GPQA −9k tokens, +36 pp) is therefore model-specific, not a generic property of looping.
