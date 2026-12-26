# F3 — prospective prevention / recovery interventions (text-mediated, 2026-12-26)

**Design.** Thresholds, the discovery onset-time distribution and the held-out test questions were frozen before testing
(`calibration_*.json`).
- **Test questions.**
  - TML: 96 = 46 GPQA + 50 OlympiadBench. GPQA was short after excluding E2 and F2 qids; no other strata were added.
  - Dory: 100.
- **Seeds.** 2 fresh paired seeds per question; every prefix is the question only (f = 0).
- **Interventions.** All are text replay with fresh caches. Every arm has a total budget of 32,768 tokens. Non-triggered
  questions keep the shallow-only trajectory, so policy estimates cover all questions.
- **Failures.** 0 generation failures.
- **Onset definition.** Two consecutive 128-token windows with repeated token-8-gram fraction ≥ 0.25.
  - Onset rate in the shallow-only arm: TML 35% of trajectories, Dory 40%.
  - Most onsets resolve on their own (TML SS: 64 recovered, 4 not; Dory: 78 vs 1). So the onset detector mostly fires on
    normal local repetition (equations, restatements), not runaway loops.

**Policy estimates** (seeds averaged within question, 2,000-draw question bootstrap).
Realized compute is in loop passes, including replay prefill.

| arm vs SS | TML Δcorrect | TML Δpasses | Dory Δcorrect | Dory Δpasses |
|---|---|---|---|---|
| DD (deep throughout) | **+10.4 pp [4.7, 17.2]** | +21.2k | +2.5 [−0.5, 6.0] | +24.0k |
| EARLY (deep 128 at t = 0) | 0.0 [−4.2, 4.2] | +1.7k | −2.5 [−7.0, 2.0] | +1.1k |
| RANDOM (deep 128 at a random time) | −2.6 [−5.2, 0.0] | +9.5k | 0.0 | +9.5k |
| TRIGGER (deep 128 at onset) | +0.5 [−3.1, 4.2] | +8.9k | +0.5 [−1.0, 2.0] | +8.4k |
| SHAM (shallow 128 at onset) | +1.0 [−1.0, 3.1] | +1.9k | −0.5 | +2.2k |
| SUSTAIN (deep from onset to end) | **+6.3 [2.1, 10.9]** | +22.3k | +1.0 [−1.0, 3.0] | +12.8k |
| TRIGGER − SHAM | −0.5 [−4.2, 2.6] | +7.0k | +1.0 [−1.5, 3.5] | +6.2k |

On triggered TML questions only (n = 44, conditional): TRIGGER − SHAM is 0.0 [−8, 9] pp, while SUSTAIN − SS is
+14.8 [4.5, 26.1] pp and lowers the cap rate by 17 pp.

## Reading
- A single 128-token deep window does nothing measurable, whether early, random or triggered by repetition. It is
  indistinguishable from a sham shallow window at the same point.
- Prospectively, TML benefits from depth only when depth is sustained: from the start (+10 pp) or from the repetition
  onset onward (+6 pp overall, +15 pp among triggered questions). Both cost about 2.5–3.5× the passes of shallow
  decoding. For Dory no policy differs from shallow decoding.
- This matches F2 (no local anti-repetition shift) and E1 (no deep-window effect). The benefit of depth accrues over a
  long stretch of decoding; a brief intervention does not trigger recovery.
- Caveats: the interventions are text-mediated (fresh caches, not internal state switches), and the onset detector has
  low specificity for degenerate loops.

Tables: `arms.csv`, `contrasts.csv`, `onset.csv`; code `src/f3_run.py`, `src/f3_stats.py`.
