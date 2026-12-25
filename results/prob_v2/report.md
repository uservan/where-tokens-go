# Phase C pilot: what extra recurrent depth changes at a fixed prefix

> **Confirmation half:** see `results/prob_v2_confirm/report.md`. It reports which pilot findings replicated on 30 fresh questions per cell.

Protocol: [docs/probability-analysis.md §C](../../docs/probability-analysis.md) at d7adff1. This is the **discovery-half pilot**. The confirmation run and Phase D have not started; both wait for review.

All C1–C3 pilot cells are complete. The TML MATH-500 closed-gold rescoring ran on an aiscii H200 on 2026-12-25. Double labeling is still pending (see Limitations).

## Design (C0)

- **Models and depths.** TML (1 vs 5 passes, SGLang) and Dory (1 vs 4 loops, vLLM 0.35).
- **Source traces.** The 1-loop source traces only: seed 42, cc_eos. Reasoning token ids are hash-checked against the frozen manifest at run time.
- **Questions.** 30 discovery-half questions per model × dataset (MATH-500, GPQA). They were shuffled with a fixed seed before any delta was seen. Exclusions are in `outputs/prob_v2/manifest_*_exclusions.json`: too long, no Explore onset, or no annotation.
- **Sites per trace.**
  - Relative positions 0/25/50/75/90% and the natural end, used for C1/C2.
  - For C3:
    - the onset of an Explore episode;
    - a *matched control*: same relative position and shallow-surprisal rank, at least 16 tokens away from any transition into Explore/Verify/Monitor/Answer, and not an episode start;
    - the nearest *non-Explore episode start*.
- **Statistics.** Replicates and sites are averaged within a question first. Questions are bootstrapped 2000 times, carrying both depths together. Intervals are paired 95% percentile intervals; n = 30 questions per cell.

## Coverage

All 4 lanes finished: 2340 requests per lane plus 180 closed-gold MATH rescoring requests. There were 0 failures after the fix below, and every score request passed the returned-token-id check (SGLang) or the length check (vLLM).

C3 has 2880 continuations, all labeled by the primary annotator, with 0 parse failures (`coverage.csv`).

## C2: does the model choose to finish? (`stopping.csv`, `c2_stopping.png`)

The actual end-of-thinking marker (`<|end_message|>` or `</think>`) is appended directly after the prefix, with no cue. The table shows deep minus 1-loop Δlog p.

| | 0% | 25% | 50% | 75% | 90% | natural end: p_stop 1 → D |
|---|---|---|---|---|---|---|
| TML MATH | −2.90 [−3.50, −2.28] | −1.22 | −0.48 | −1.18 | −1.11 | 0.73 → 0.77 (+4.5 pp [1.8, 7.3]) |
| TML GPQA | −5.16 [−5.82, −4.49] | −0.82 | −0.82 | −0.59 | −0.71 | 0.77 → 0.79 (+1.7 pp [0.0, 3.5]) |
| Dory MATH | −0.54 [−0.72, −0.38] | −0.21 | −0.09 | −0.08 | −0.04 | 0.89 → 0.88 (−1.5 pp [−3.1, −0.1]) |
| Dory GPQA | −0.07 | −0.10 | +0.09 | −0.17 | +0.38 | 0.89 → 0.89 |

- **Sanity check.** Stopping is near zero at every interior site: p_stop < 1e-3 at both depths. At the recorded end it is high, 0.73–0.90. So the marker measures a real decision.
- **TML.** At every interior site TML-5 assigns a lower stopping log-probability than TML-1. All TML interior intervals exclude 0. At the natural end it stops slightly *more* decisively.
- **Interior effects are invisible in absolute terms.** In absolute probability the interior differences are below 0.01 pp, because both depths are ≈ 0. They concern log-odds of a very unlikely event. They are not a behavioral premature-stopping rate.
- **Dory.** Dory shows the same direction only at 0% (−0.54) and is otherwise flat.

## C1: can the model answer from the same evidence? (`readiness.csv`, `c1_readiness.png`, `c1_forced_acc.png`)

- **Cue.** The answer cue closes the reasoning and opens `\boxed{`.
- **GPQA.** All four option labels are scored with identical formatting. We report the gold margin (gold minus logsumexp of the other three), the 4-way normalized gold probability, and argmax accuracy.
- **MATH.** We use the canonical gold string, scored with sequence log-probability, plus greedy forced answering graded by math_verify.

**TML GPQA.** The deep model's gold margin is larger at 25–90% (+1.1, +1.2, +1.5, +0.7 nats; all exclude 0). Its forced accuracy is higher by +10 to +13 pp at 25–75%:

| site | forced acc 1 → 5 |
|---|---|
| 50% | 0.63 → 0.77 |
| 75% | 0.83 → 0.97 |

However, the *change from f = 0* (gap minus the 0% gap) crosses 0 at every site: margin +0.56 to +0.96 with lower bounds −0.13 to −0.36. We cannot yet separate in-trace accumulation from a constant offset that was already present at the start.

**TML MATH.**
- Forced accuracy: +13 pp at 0% [3, 27], about 0 later. Both depths reach 100% by 75%.
- The closed-gold log-probability gap is positive early: +0.59 at 0% [−0.05, 1.22], +0.54 at 25% [0.21, 0.89], +0.35 at 50%. It fades to about 0 by 75%.
- Relative to f = 0 the gap only shrinks (−0.89 at 90% [−1.80, −0.10]). So the TML MATH advantage is a baseline offset present before any reasoning that the trace then erodes, not readiness accumulated during the trace. This matches Phase B.
- The open-gold variant gives the same picture: +0.60 at 0%, +0.51 at 25%.

**Dory.**
- MATH: closed-gold gap +0.36 at 0% [0.08, 0.61], about 0 afterwards. Forced accuracy gaps are 0–10 pp, with intervals touching 0.
- GPQA: the margin is *lower* at depth 4 late in the trace: −0.44 at 75%, −0.25 at 90%. This is consistent with the negative Phase-B answer gap. Argmax accuracy is identical (1.0 at both depths from 75% on), so the difference is confidence, not choice.

**Scoring fix (deviation from the protocol text, both versions reported).** The protocol says to exclude the closing brace. For MATH golds ending in `}` (e.g. `\frac{1}{2}`), the tokenizer merges that brace with the `\boxed` close into one `}}` token. Scoring without the box close therefore forces a lone `}` that the model essentially never emits (lp −19 to −27 on Dory). This made Dory's open-gold curve fall toward −10 at the end, even though forced accuracy there was 97–100%.

- **Primary MATH metric.** `gold_seq_lp` now scores gold + the box `}`. The protocol-literal score is kept as `gold_seq_lp_open`.
- **GPQA is unaffected.** The candidate is a single option label.
- **Equivalent-format misses remain and are not corrected.** For example, the gold `.0000672` vs the model's `0.0000672`, or `\$32,\!348` vs `32348`. Forced accuracy uses math_verify and handles them.

## C3: what action replaces the recorded continuation? (`next_action.csv`, `c3_actions.png`)

- **Sampling.** Both depths re-sample from the same prefix: 4 paired seeds, T = 0.6, top-p 0.95, 128 new tokens.
- **Blind labeling.** The annotator sees only the problem, the last 400 prefix tokens and the continuation. It is blind to model, depth, site and the original text.
- **Labels.** The first action uses the ThinkARM taxonomy, plus flags for entering the final answer, actual error correction, and unresolved.
- **Annotator.** Qwen3.6-35B-A3B in thinking mode, served with on-the-fly FP8 on one L40S (see Limitations).

**Primary outcome.** The table shows the paired change in P(first action = Explore), deep minus 1-loop, at Explore onsets minus the same change at controls. All values are pp.

| | onset change | − matched control | − other episode start |
|---|---|---|---|
| TML MATH (primary) | −2.5 [−10.8, 5.8] | −4.2 [−16.7, 6.7] | −2.5 [−13.3, 7.5] |
| TML GPQA | **−9.2 [−19.2, −0.8]** | −6.7 [−19.2, 5.0] | −10.0 [−22.5, 1.7] |
| Dory MATH | +0.8 [−5.0, 6.7] | +2.5 [−3.3, 8.3] | 0.0 [−5.8, 5.0] |
| Dory GPQA | −5.0 [−17.5, 6.7] | −5.0 [−17.5, 7.5] | −5.0 [−22.5, 12.5] |

Baseline rates (1-loop → deep) for Explore at onsets:

| | Explore rate |
|---|---|
| TML MATH | 15.0 → 12.5% |
| TML GPQA | 27.5 → 18.3% |
| Dory MATH | 6.7 → 7.5% |
| Dory GPQA | 29.2 → 24.2% |

**Readout.**
- No difference-in-change interval excludes 0, so **the primary contrast is not supported at n = 30**.
- The direction is negative in 3 of 4 cells, and in the primary TML MATH cell as well.
- The one onset-level effect is TML GPQA: Explore −9.2 pp, with the mass moving to Analyze (+9.2 pp [1.7, 16.7]) and Verify (+5.0, n.s.). This matches the A/B finding that TML-5 omits Explore and Verify steps, and replaces them with more direct analysis. It does not survive the control subtraction, and it is one of many cells tested.
- **Other nominal hits** (95% CIs excluding 0, uncorrected, 8 actions + 3 flags × sites × cells):
  - Dory GPQA onset: Implement +5.8 pp.
  - TML GPQA other-episode-start: corrects_error +6.7 pp.
  - Treat these as exploratory.

**Censoring.**
- Most continuations hit the 128-token cap: TML 75–91%, Dory 92–99%. The first action is usually complete within 128 tokens, but "enters final answer" is right-censored.
- The unresolved rate is 5–11% for TML and 18–27% for Dory MATH.

## Limitations

- **No double labeling yet.** The protocol requires a stratified 10% double-label with agreement statistics. The other annotators we have (GLM-5.3-Flash 328 GB, DeepSeek-V4.1-Flash 510 GB) need a multi-H200 node. The 4×H200 job 4467619 is still queued, so `c3_agreement.csv` is not produced. The labels are single-annotator.
- **Annotator precision differs from Phase B.** The annotator ran with FP8 weights. Phase B labels used BF16.
- **Small pilot.** n = 30 questions per cell, discovery half only. The confirmation half was not touched in C. The MDE for the primary diff-in-change at this n is roughly ±12 pp.
- **Restricted population.** Only successful, normally terminated 1-loop source traces are used. Deep-source sites were not run.

## Compute (observed)

| step | hardware | wall time |
|---|---|---|
| TML score + sample, 2 depths | 1×H100 | ≈ 15 min incl. 2 server loads (+≈ 10 min closed-gold fill on H200) |
| Dory score + sample, 2 depths | 1×H100 | ≈ 16 min (+7 min closed-gold fill on L40S) |
| C3 annotation, 2880 items | 1×L40S, Qwen FP8 | ≈ 3.3 h |

The generation side is cheap. Annotation dominates.

- **aisc is unusable for us.** Its A100 nodes (driver 565) cannot run the CUDA-13.2 vLLM image, so that partition is out until a CUDA-12 environment exists.

**Phase D estimate.** Assume:
- 60 new questions × 2 sites × 4 arms (SS/SD/DS/DD) × 4 seeds;
- full continuations of about 4k tokens, roughly 8M generated tokens per model.

On a single H100/H200 that is about 2–4 GPU-hours per model, since 5-pass TML is about 3× slower. Add about 2–4 GPU-hours of first-action labeling.

## Reproduce

```
python src/c_manifest.py                                  # C0 (already frozen: outputs/prob_v2/manifest_*.jsonl)
bash script/run_c.sh GPU PORT {tml|dory} DEPTH            # per lane; resumable
python src/c_annotate.py --samples outputs/prob_v2/raw/*_sample.jsonl --port P --name qwen --out outputs/prob_v2/c3_labels_qwen.jsonl
python src/c_stats.py --out results/prob_v2 && python src/c_figures.py --dir results/prob_v2
```

Tests: `tests/test_c.py`.

## What these numbers cannot show

- Teacher-forced and re-sampled measurements at a shared prefix show how depth changes the **local** policy. They do not show that the changed decision shortens the rest of the solution or changes its accuracy; that is Phase D.
- Lower stopping log-odds at interior sites are differences between tiny probabilities.
- The readiness gaps are partly a constant offset already present at the start of the reasoning.
