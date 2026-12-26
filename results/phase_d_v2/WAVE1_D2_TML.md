# D2 wave 1 — TML (1 vs 5 passes), 2026-12-25

**Questions.** 100 per dataset (GPQA, OlympiadBench, MATH-500) from the frozen v2 frame (`frame_summary.json`, hash
294a9b82d267): the 50 pilot questions plus 50 new, independent ones. MATH skips the D1-pilot items.

**Generation.** f = 0 once, plus .25 and .75 from each source, one seed. Pilot items keep their dense sites and
seeds. Pilot trajectories (3,538 per depth) were reused only on an exact key match: model, revision, dataset, qid,
prefix hash, source, continuation depth, seed, budget, decoding and backend. New generations: 1,390 per depth,
0 failures, about 1 GPU-hour per depth-shard (2 shards per depth).

**Analysis.** `src/d2_reanalysis.py`, same rules as the pilot reanalysis. Tables:

- `reanalysis_w1new_tml/` — the 50 new questions only (confirmatory)
- `reanalysis_w1cum_tml/` — pilot + new (cumulative). 12 attempts are excluded as unmatched depth.

Primary contrast R(.25) − R(.75), with R(f) = 1 − mean(deep remaining) / mean(shallow remaining):

| dataset | source | new only (n = 50) | cumulative (n = 100) |
|---|---|---|---|
| GPQA | 1 | **+0.47 [0.16, 0.88]** | **+0.33 [0.13, 0.55]** |
| GPQA | 5 | −0.24 [−0.49, 0.14] | −0.09 [−0.26, 0.13] |
| Olympiad | 1 | +0.07 [−0.06, 0.22] | +0.07 [−0.04, 0.20] |
| Olympiad | 5 | −0.06 [−0.21, 0.15] | +0.01 [−0.13, 0.18] |
| MATH | 1 | +0.15 [−0.15, 0.42] | +0.11 [−0.11, 0.34] |
| MATH | 5 | −0.06 [−0.26, 0.60] | −0.09 [−0.24, 0.24] |

R at f = 0 on new questions: GPQA 0.45, Olympiad 0.05, MATH 0.23.

**Findings.**

- A shrinking fractional saving appears only for GPQA with prefixes written at depth 1. It does not appear for depth-5
  prefixes, OlympiadBench or MATH.
- In the GPQA depth-1 cell the effect is fragile:
  - new questions with complete source traces: +0.54 [−0.04, 1.39] (n = 34);
  - identical-horizon version: +0.35 [−0.01, 0.80];
  - incomplete sources (16/50 truncated at 32k): +0.40 [0.23, 0.57].
  - 75% of a truncated depth-1 trace is a long, often looping prefix with little budget left. This is a different
    condition from 75% of a finished trace, and it plausibly drives the contrast.
- Shallow-only truncation still accounts for most of the advantage on new questions. GPQA source 1 (23% of pairs):
  96% of the length saving and 78% of the accuracy gain. OlympiadBench source 5: 66% and 75%. MATH: little
  truncation.
- Not supported as a general claim: "depth helps more early in the reasoning". Supported: "deeper continuation removes
  a sizeable fraction of the remaining reasoning at every supplied fraction, mostly by avoiding runaway traces, and on
  hard items by about the same fraction early and late".

Dory wave 1 is still running and is reported separately as a replication test.
