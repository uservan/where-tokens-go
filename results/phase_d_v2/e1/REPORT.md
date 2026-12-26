# E1 — text-only timing intervention (TML), 2026-12-25

**Design.** An internal mid-decode depth switch would require synthesized KV for the passes not run on earlier tokens.
That synthesis is not validated (D1 SD is policy-dependent), so this is the text-mediated variant. At saved prefixes of
the shallow source trace (k = 0 / 256 / 512 reasoning tokens), a 128-token window is generated at depth 1 or 5 with the
same seed. The window ids are then replayed and the trace is finished by a reader:

- SS: shallow window, shallow reader (always shallow).
- DS: deep window, shallow reader (the intervention).
- DD: deep window, deep reader (always deep).

DS therefore includes re-encoding the prefix with the shallow reader's own cache. It is a text-mediated effect, not an
isolated internal depth switch. Window tokens count toward length, early endings stay in their arm, and the cap is
32768 − k.

**Questions and sampling.** 30 GPQA + 30 OlympiadBench questions from the v2 frame (`e1_w1`), held out from D2/D1 wave 1
and chosen before outcomes. The 30 GPQA items are previously studied (old C3 set; GPQA has only 198 items). 17 questions
whose shallow source trace has ≤ 640 reasoning tokens are ineligible, leaving 24 GPQA + 19 OlympiadBench. Two paired
seeds, averaged within question; 2000 question bootstraps.

**Code and data.** Code: `src/e1_text.py`, `src/e1_stats.py`. Tables: `e1_summary.csv`, `e1_paired.csv`. 774
trajectories; window ids are the server's exact output ids.

| dataset | k | DS − SS reasoning tok | DS − SS acc | DD − SS reasoning tok | DD − SS acc | DD − SS cap |
|---|---|---|---|---|---|---|
| GPQA | 0 | +1090 [−703, 3058] | −4 pp [−13, 4] | −3999 [−7566, −1391] | +13 pp [4, 25] | −10 pp |
| GPQA | 256 | +512 [−2002, 3275] | +4 pp [−6, 17] | −3265 [−6377, −444] | +15 pp [2, 29] | −8 pp |
| GPQA | 512 | −931 [−3765, 1695] | −2 pp [−13, 8] | −6149 [−10209, −2772] | +13 pp [2, 25] | −15 pp |
| Olympiad | 0 | +296 [−450, 1384] | +11 pp [0, 24] | −53 [−1527, 1782] | +11 pp [−3, 24] | +3 pp |
| Olympiad | 256 | +227 [−963, 1324] | −3 pp [−8, 0] | −2057 [−4909, −235] | +5 pp [0, 16] | −5 pp |
| Olympiad | 512 | +1689 [−97, 3947] | −3 pp [−8, 0] | −1076 [−3107, 284] | +5 pp [0, 16] | −5 pp |

**Findings.**

- A single deep 128-token window, handed to a shallow reader, does not change remaining length, accuracy or cap rate
  at any of the three positions. No early window position stands out (DS − SS is null at k = 0, 256 and 512).
- Always-deep continuation from the same prefixes reproduces the D2 effect on GPQA: about 3–6k fewer reasoning tokens,
  +13–15 pp accuracy and fewer cap hits. On OlympiadBench the effect is smaller.
- Realized compute is not equal across arms. DD executes 2–5× more core passes than SS; DS adds only about 512 passes
  (128 tokens × 4 extra passes). Unused budget is reported in `e1_summary.csv`.

**Interpretation.** The benefit of depth is not carried by the text of a short early deep segment. It needs depth to be
present while the rest of the trace is produced, or it is carried by internal state that the text does not transmit.
This experiment cannot separate those two possibilities. That would need an internal switch with validated state
synthesis, which is still pending. **Limitations:** small n (43 questions); GPQA items are previously studied; the
window is only 128 tokens (2–3% of a trace).
