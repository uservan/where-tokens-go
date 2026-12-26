# D1 v2 validation — failed pre-registered criterion; D1 branch isolated (2026-12-25)

Protocol §3.4: repeat split-vs-unsplit controls on representative long prompts and compare logits against a same-depth
numerical reference before trusting mixed-depth results. Code: `src/d1v2.py --validate2 / --validate3`.

Prompts: 2 GPQA + 2 OlympiadBench D1 wave-1 items, question + 2,048 or 8,192 tokens of the shallow source
reasoning (2.1k–8.6k tokens), split at the last token, TML HF eager attention, bf16.

**validate2** (padded same-depth forward as reference; criterion KL(split) ≤ max(3·KL(ref), 1e-3) and argmax equal):
13/16 pass. The 3 failures are prompts whose padded reference difference was exactly 0. There split KL was
0.006 / 0.001 / 0.0015 with argmax equal. Greedy 32-token continuations identical in 12/16.

**validate3** (fp32 reference, same eager path; criterion committed in 81c3925 before running):
(a) argmax(split) = argmax(fp32) whenever argmax(full bf16) = argmax(fp32): **pass (16/16)**;
(b) mean KL(fp32‖split) ≤ 2·mean KL(fp32‖full) + 1e-4 per depth: **depth 1 fail** (0.00088 vs limit 0.00077),
depth 5 pass (0.00060 vs 0.00125);
(c) max KL(fp32‖split) ≤ 0.01: pass (max 0.0048). **Overall: fail.**

The depth-1 failure is driven by one OlympiadBench 2k prompt: KL(split) 4.8e-3 vs KL(full) 8.3e-4. All other
prompts are within ~2× of the full bf16 error, and some are below it. Persistent-state audit
(`state_audit_summary.json`): split and full caches have the same layout (24 / 72 layers; keys, values, four
short-conv states, cumulative linear length, sliding-window tensor). Element-wise differences are of bf16 magnitude.
SD synthesis copies pass-1 core layers 6–17 into layers 24–71.

**Decision (protocol §3.5).** The pre-registered criterion failed, so D1 generation at scale is not run and no
mixed-depth (DS/SD) estimate is reported from the v2 path. The likely cause is numerical: chunked (N−1)+1 prefill
in bf16 differs from a one-shot prefill by more than bf16-vs-fp32 noise on one prompt. This is not established,
and loosening the threshold after seeing the result would not be a valid test. Resources go to D2 and E2.
68 rows already written by an SS/DS lane (`outputs/phase_d_v2/d1/`, local only) before this decision are not analyzed.

To unblock D1 later: run the split path in fp32 (or with a one-shot prefill of the full prompt at P_prompt and a
recomputed cue step at P_decode), re-validate with the same criterion, then run the held lanes in
`script/lanes_d1v2_held.json`. The D1 pilot (`results/phase_d/d1`) remains as reported, with the reasoning
recount noted in `results/phase_d_v2/reanalysis_pilot/REPORT.md`.

## fp32 split path (criterion committed before running: argmax equal 16/16 and max KL ≤ 1e-5)

`validation_fp32.json`. **Depth 1: split = unsplit to fp32 precision** (KL < 2e-7, max |Δlogit| ≤ 0.04).
**Depth 5: fails** — max KL 5.0e-5, max |Δlogit| up to 2.43 (8k OlympiadBench prompt) even in fp32. Argmax and greedy
32-token continuations are identical in 16/16.

A depth-dependent discrepancy that survives fp32 is not rounding noise. In the HF Inkling2Loop implementation,
incremental decoding of the last token against a cache at 5 passes is not exactly equal to the one-shot forward at 5
passes. Plausible sources are the inter-pass message gate or per-pass state handling over cached positions; this has not
been isolated. The discrepancy is small for next-token choice, but it affects every cached D-pass decode, including
ordinary DD generation, so the D1 arms cannot be certified as differing only by the intended prompt/decode depths.
**D1 stays isolated.** The D2/E1/E2 results use the SGLang server (a separate implementation) and do not depend on
this path.

Next discriminating test (not run): locate the first layer and pass where split and unsplit hidden states diverge at
depth 5 in fp32, by comparing per-pass core outputs for the cue token.

## Where the depth-5 discrepancy arises (fp32, `divergence_fp32_d5_summary.json`)

Max relative difference of the cue-token hidden state, one-shot forward vs cached step, on 2 GPQA questions × 2 prompt
lengths:

| | prelude | pass 1 | pass 2 | pass 3 | pass 4 | pass 5 | coda |
|---|---|---|---|---|---|---|---|
| range | ~1e-6 | 1e-6 – 1e-4 | 1e-5 – 3e-3 | 2e-3 – 1e-2 | 2e-3 – 1e-2 | 8e-3 – 6e-2 | 3e-3 – 4e-2 |

The prelude and pass 1 agree to about fp32 precision. The gap then grows roughly ten-fold per additional pass. Two
explanations fit:

1. Iterating the shared core amplifies fp32-level differences between the chunked and one-shot computations. The
   looped map is sensitive to small perturbations.
2. There is a small implementation difference in how passes ≥ 2 use cached states, for example the message gate.

Separating these would need an fp64 run or a code-level check of the cached message path. Either way, cached D-pass
decoding is not reproducible to the tolerance the protocol requires, so D1 remains isolated. This affects only the HF
path.
