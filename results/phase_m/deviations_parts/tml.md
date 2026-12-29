# Phase M lane B: TML backend validation (M0 gate)

**Verdict: TML fails the M0 gate in every HF variant tried, so TML stays diagnostic only.** Following the plan, there are no causal claims or pooled estimates from the TML HF port. `outputs/phase_m/manifest/tml_backend.json` records `pass: false`. Numbers are in `results/phase_m/validation_parts/tml.csv`; the per-diagnosis aggregates are in `results/phase_m/tml_diag/`.

## Each candidate cause, tested separately

| Hypothesis | Test | Result | Verdict |
|---|---|---|---|
| Serving reference is noisy | Re-scored 100 J0 traces at concurrency 1 and 32, and against the stored j1s scores | Greedy .999 (P1 and P5); lp p95 .008; agreement 1.0 where margin ≥ .1 | Reference is self-consistent |
| Precision (bf16) | J0 in fp32, 100 traces per depth | Greedy .9795 / .9839 vs bf16 .9792 / .9836; lp median .0010 / .0005 | No gain |
| Hub kernels (dynamic-conv1d, activation) | `USE_HUB_KERNELS=NO`, fp32 J0 | Greedy .9795 / .9838 | No gain |
| Expert activation quantization (NVFP4/MXFP8) | Fake-quant emulation (Phases J–L pilot) | Greedy .980 / .985 | No gain |
| Run-to-run nondeterminism | Same input twice, bf16 and fp32, with and without deterministic algorithms | Exactly 0 in every case | Not the cause |
| Cache | Restore and identity patch (J0); incremental vs chunked | JS ≤ 6e-8; incremental top-1 1.0 | Cache is exact |
| Chunking | One-shot vs chunk 2048 (bf16, 12 traces up to 8k tokens) | Identical up to 2048 tokens. Beyond that, top-1 agreement .983–.991, including inside the first chunk, not concentrated at boundaries. Neither path is closer to serving (.973–.988 for both). | Shape-dependent numerics, not a cache or boundary bug |
| Future sensitivity | Change the last 8 tokens (same length) and compare earlier states | bf16: exactly 0 in all 24 rows. fp32: up to 35 (state norm about 210), with router flips at earlier positions. | bf16 is exactly causal. The fp32 effect is numerical, not information leakage (see below). |
| Router weight precision | Checkpoint dtype | Router weight is stored in bf16, so the HF fp32 upcast is exact | Not the cause |

## Decisive check: the port disagrees with itself across precision

I ran HF bf16 and HF fp32 on the same 36–40 J0 traces with identical code and compared them:

| | P1 | P5 |
|---|---|---|
| Greedy agreement | .9878 | .9865 |
| lp error p95 | .083 | .105 |

- Both are below the .99 gate, so precision alone moves about 1.3% of greedy tokens.
- Where both runtimes' margin is ≥ .1, agreement is .9987 / .9981.
- On the J1 panel (13.3 million positions), 71% (P1) and 76% (P5) of HF-vs-serving flips occur where the smaller of the two top-1 − top-2 margins is below .1. Those positions are only 3.5% of all positions.
- Elsewhere, HF-vs-serving agreement is .9935 / .9956.

Mechanism: the routing is discrete. When the top-8 experts are near a tie, an ulp-level change flips the routing. The flip then propagates through up to 5 passes and every later layer. The same mechanism explains the fp32 future-sensitivity result: changing the last 8 tokens changes how many tokens each expert receives, so its GEMM runs on a different number of rows. That moves fp32 rounding, and near-tie routing at earlier positions amplifies it. In bf16 these GEMM results happened to be bit-identical, so the future test gives exactly 0.

Consequence: an HF port that is not bit-exact with the SGLang NVFP4/Marlin kernels cannot meet the ≥ .99 greedy gate for this model, whatever its precision. The lp-median criterion passes in every variant (≤ .001). The failure is a tail and near-tie phenomenon, not a systematic offset.

## Rules for any TML diagnostic use

- Use bf16 (bit-exact causal and deterministic) and **keep one forward shape and chunking across all compared arms.** Chunking changes about 1.5% of top-1 tokens for traces over 2048 tokens.
- Do not use fp32 for TML future-invariance arguments.
- Do not use any TML result in the Holm primaries; the TML primaries count as p = 1, as in Phases J–L.

## Other deviations

- The fp32 TML model needs about 90 GB. fp32 lanes are H200-only; the first fp32 determinism launch ran out of memory on an H100.
- The fp32 dump failed for the longest J0 traces (out of memory at an 8k one-shot forward), so the precision cross-check covers 36 of 40 traces.
- Routing could only be compared HF-vs-HF (repeat, future, chunk), because SGLang does not expose its expert choices.
