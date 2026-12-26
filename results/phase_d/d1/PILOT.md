# D1 pilot (TML, split prompt/decode depth), 2026-12-25

20 MATH-500 questions (frame ranks 50–69, excluding old C3 set; disjoint from D2), 2 seeds per arm,
max 16384 new tokens, HF eager attention. Arms = (prompt passes, decode passes): SS (1,1), DS (5,1), SD (1,5), DD (5,5).
SD synthesizes the missing pass states by copying pass-1 core states ("last"); "novalue" zeroes them (negative control,
1 seed so far). Unit = question (seeds averaged), 2000 bootstrap draws. Table: `d1_paired.csv`.

| arm | accuracy | mean reasoning tokens | truncated |
|---|---|---|---|
| SS | 0.975 | 797 | 0 |
| DS | 0.950 | 654 | 0.05 |
| SD (last) | 0.975 | 683 | 0 |
| DD | 1.000 | 873 | 0 |
| SD (novalue) | 0.150 | 2470 | 0.15 |

| contrast | Δ reasoning tokens [95% CI] | Δ accuracy [95% CI] |
|---|---|---|
| DS − SS | −143 [−561, 123] | −0.025 [−0.15, 0.075] |
| SD − SS | −114 [−359, 58] | 0 |
| DD − SS | +76 [−432, 862] | +0.025 [0, 0.075] |
| SD(novalue) − SS | +1673 [575, 2815] | −0.825 [−0.975, −0.65] |

- No arm differs from SS: the questions are at ceiling (SS 97.5%), so the pilot cannot separate prompt-side from
  decode-side depth. This is a null from an uninformative set, not evidence of no effect.
- Zeroing the synthesized states breaks the model, so SD results depend on the synthesis policy; "last" is the
  only usable policy.
- Next discriminating test: the same four arms on hard items where D2 shows a large TML depth effect
  (GPQA, OlympiadBench, MATH level 4–5), ≥50 questions each. Not yet run.
