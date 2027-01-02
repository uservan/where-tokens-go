# Phase P report — 2027-01-02 09:20 EST

Plan: docs/phase-p-kv-information-flow.md. Assembled by src/p_report.py from results/phase_p/*_parts (lanes PA, PB, PC). Status / telemetry: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv). Earlier-phase inventory: [inventory.md](inventory.md). Backend: [p0/BACKEND_API.md](p0/BACKEND_API.md).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate [95% CI] | raw p | Holm p | runtime | status | verdict |
|---|---|---|---|---|---|---|---|---|
| P1-tml | native_D_minus_k1 / pre_mention_margin | 0 |  |  | 1.0 | none (no validated TML intervention path) | unavailable | untested: unavailable |
| P1-dory | native_D_minus_k1 / pre_mention_margin | 560 | +0.958 [+0.806, +1.113] | 0.0001 | 1.0 | dory_hf_fp32_B1 | interim | untested: interim |
| P1-ouro | native_D_minus_k1 / pre_mention_margin | 560 | +4.371 [+4.063, +4.673] | 0.0001 | 1.0 | ouro_hf_fp32_B1 | interim | untested: interim |
| P3-tml | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | none | unavailable | untested: unavailable |
| P3-dory | control_minus_relevant_KV / margin_nats | 355 | +0.465 [+0.254, +0.729] | 0.0009 | 1.0 | dory_hf_fp32_B1_p0backend | interim | untested: interim |
| P3-ouro | control_minus_relevant_KV / margin_nats | 100 | +1.245 [+0.925, +1.579] | 0.0001 | 1.0 | ouro_hf_fp32_B1_p0backend | interim | untested: interim |

Non-available rows enter Holm as p = 1 (adjustment only). Non-significance is not equivalence; untested is not negative. Mixed-history states may be out of distribution: P1 residuals are not 'pure current compute'.

![forest](forest.png)

## Lane verdicts

<!-- verdict_parts/p0.md -->
### P0

P0 validated one trusted intervention path: HF fp32 per-pass K/V STORAGE edits for Dory (depths 1 and 4) and Ouro (depths 1, 3 and 4), at B = 1. Each (model, depth) was tested on 100 excluded N1 prefixes, 20 per length bin up to 8k generated tokens, against the native reference (Dory vLLM, Ouro official uncached).

**What passed on every Dory and Ouro depth:**
- greedy >= .99 and median |lp error| <= .02;
- cached branch vs full forward;
- identity exactly 0 (k = D for kv / k / v, single-pass self copy, Q-swap self);
- empty-set mask exactly 0, and the slots changed were exactly the slots requested;
- restore and no alias exactly 0;
- future invariance;
- the prefix property (deep-run pass <= S history equals native depth-S history, non-coda);
- edited incremental vs one-forward within the floor allowance;
- the k = 1 positive control.

Numbers: validation_parts/pa.csv. Flags: p0/backend_verdict.json.

**Read-time override (single-call read swaps, P2).** This path is validated after a re-test at 17:00. The frozen test had a shape mismatch (see deviations_parts/pa.md). On the same 100 prefixes per (model, depth), the override identity against a same-length native branch is exactly 0, and the one-token read override with k = 1 equals the storage edit exactly (0.0). Use `read_override_ok`.

**TML.** It has no intervention path, so it is readout only. Native SGLang passes the reference gate (greedy .9955 / .9977, median lp error 3e-5 / 1e-5) but fails the frozen exact-repeat and branch-max gates because of server nondeterminism (max .035 nats repeat). `readout_validated` is False and `readout_reference_gate` is True.

### Verdicts

| model | depth | readout | intervention (storage, B = 1) | read override |
|---|---|---|---|---|
| dory | 1 | validated | validated | validated |
| dory | 4 | validated | validated | validated |
| ouro | 1 | validated | validated | validated |
| ouro | 3 | validated | validated | validated |
| ouro | 4 | validated | validated | validated |
| tml | 1 | reference gate only | none (unavailable) | none |
| tml | 5 | reference gate only | none (unavailable) | none |

<!-- verdict_parts/p1.md -->
### P1

Current computation vs historical KV (lane PB). Estimate = mean over bases of [margin(native D) - margin(arm)],
margin = log p(correct) - log p(foil) at the pre-mention query (nats); positive = the arm's history loses margin.
Mixed states (current passes reading shallower history) may be out of distribution; the residual is not
'pure current-token compute'. Path: lane PA p0_backend, HF fp32, B = 1. TML unavailable (no validated path).

| test | status | n | estimate [95% CI] | p |
|---|---|---|---|---|
| P1-tml | unavailable | 0 |  |  |
| P1-dory | interim | 560 | +0.958 [+0.806, +1.113] | 0.0001 |
| P1-ouro | interim | 560 | +4.371 [+4.063, +4.673] | 0.0001 |

**dory D=4 o1_blind_synthetic**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +0.958 [+0.806, +1.113], p=0.0001, q=0.0002, n=560 | +1.167 [+1.023, +1.317], p=0.0001, q=0.0002, n=560 | +0.023 [+0.008, +0.038], p=0.0049, q=0.0078, n=560 |
| native_D_minus_k2 | +0.213 [+0.146, +0.279], p=0.0001, q=0.0002, n=560 | +0.148 [+0.079, +0.214], p=0.0001, q=0.0002, n=560 | +0.000 [-0.011, +0.010], p=1.0000, q=1.0000, n=560 |
| native_D_minus_k3 | +0.093 [+0.067, +0.119], p=0.0001, q=0.0002, n=560 | +0.056 [+0.030, +0.082], p=0.0001, q=0.0002, n=560 | +0.001 [-0.004, +0.006], p=0.8411, q=0.9705, n=560 |
| native_D_minus_prev | +0.109 [+0.064, +0.155], p=0.0002, q=0.0004, n=560 | +0.082 [+0.038, +0.126], p=0.0005, q=0.0008, n=560 | -0.002 [-0.008, +0.004], p=0.6084, q=0.7364, n=560 |
| native_D_minus_q_only | +0.198 [+0.141, +0.256], p=0.0001, q=0.0002, n=560 | +0.208 [+0.153, +0.265], p=0.0001, q=0.0002, n=560 | +0.006 [-0.001, +0.013], p=0.1241, q=0.1749, n=560 |
| native_D_minus_r_only | +0.828 [+0.694, +0.965], p=0.0001, q=0.0002, n=560 | +1.052 [+0.925, +1.178], p=0.0001, q=0.0002, n=560 | +0.027 [+0.013, +0.041], p=0.0003, q=0.0005, n=560 |
| D_minus_S | +1.132 [+0.952, +1.311], p=0.0001, q=0.0002, n=560 | +1.585 [+1.428, +1.742], p=0.0001, q=0.0002, n=560 | +0.020 [+0.004, +0.035], p=0.0149, q=0.0231, n=560 |
| editedD_k1_minus_S | +0.174 [+0.058, +0.294], p=0.0048, q=0.0077, n=560 | +0.418 [+0.320, +0.517], p=0.0001, q=0.0002, n=560 | -0.004 [-0.018, +0.010], p=0.6210, q=0.7452, n=560 |

**dory D=4 o1_natural**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.444 [-1.157, +0.321], p=0.2546, q=0.3405, n=49 | -0.186 [-0.872, +0.577], p=0.6250, q=0.7458, n=49 | -0.083 [-0.250, +0.000], p=0.5535, q=0.6818, n=49 |
| native_D_minus_k2 | +0.332 [+0.146, +0.509], p=0.0005, q=0.0008, n=49 | +0.183 [+0.049, +0.315], p=0.0036, q=0.0059, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_k3 | +0.013 [-0.022, +0.046], p=0.4440, q=0.5599, n=49 | +0.007 [-0.019, +0.032], p=0.6246, q=0.7458, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_prev | +0.020 [-0.064, +0.099], p=0.6461, q=0.7666, n=49 | -0.029 [-0.121, +0.043], p=0.5189, q=0.6466, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_q_only | +0.341 [+0.143, +0.538], p=0.0003, q=0.0005, n=49 | +0.335 [+0.120, +0.555], p=0.0017, q=0.0028, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_r_only | -0.725 [-1.363, +0.001], p=0.0351, q=0.0532, n=49 | -0.554 [-1.158, +0.138], p=0.0999, q=0.1422, n=49 | -0.083 [-0.250, +0.000], p=0.5535, q=0.6818, n=49 |
| D_minus_S | -0.433 [-1.067, +0.219], p=0.1925, q=0.2616, n=49 | -0.286 [-0.816, +0.295], p=0.3182, q=0.4202, n=49 | -0.083 [-0.250, +0.000], p=0.5535, q=0.6818, n=49 |
| editedD_k1_minus_S | +0.011 [-0.691, +0.646], p=0.9766, q=1.0000, n=49 | -0.100 [-0.756, +0.479], p=0.7626, q=0.8922, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |

**dory D=4 o1_natural:asdiv**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.700 [-1.274, -0.195], p=0.0130, q=0.0202, n=35 |  |  |
| native_D_minus_r_only | -0.577 [-1.018, -0.173], p=0.0083, q=0.0131, n=35 |  |  |
| D_minus_S | +0.231 [-0.437, +0.898], p=0.4944, q=0.6198, n=35 |  |  |
| editedD_k1_minus_S | +0.931 [+0.130, +1.798], p=0.0289, q=0.0441, n=35 |  |  |

**dory D=4 o1_natural:bbh_ld**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.937 [-3.327, +1.790], p=0.5220, q=0.6486, n=3 |  |  |
| native_D_minus_r_only | -1.844 [-4.194, +1.089], p=0.0748, q=0.1079, n=3 |  |  |
| D_minus_S | -2.462 [-4.033, -1.019], p=0.0001, q=0.0002, n=3 |  |  |
| editedD_k1_minus_S | -1.525 [-2.809, -0.706], p=0.0001, q=0.0002, n=3 |  |  |

**dory D=4 o1_natural:mawps**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +0.034 [-0.828, +0.972], p=0.9412, q=1.0000, n=6 |  |  |
| native_D_minus_r_only | +0.047 [-0.841, +1.124], p=0.9245, q=1.0000, n=6 |  |  |
| D_minus_S | +0.800 [-1.075, +2.728], p=0.4108, q=0.5276, n=6 |  |  |
| editedD_k1_minus_S | +0.765 [-0.433, +2.157], p=0.2385, q=0.3210, n=6 |  |  |

**dory D=4 o1_natural:svamp**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.174 [-1.428, +1.544], p=0.7509, q=0.8810, n=5 |  |  |
| native_D_minus_r_only | -0.528 [-1.103, +0.089], p=0.1010, q=0.1433, n=5 |  |  |
| D_minus_S | -0.301 [-1.130, +0.531], p=0.5707, q=0.6968, n=5 |  |  |
| editedD_k1_minus_S | -0.126 [-2.354, +1.371], p=0.9098, q=1.0000, n=5 |  |  |

**ouro D=4 o1_blind_synthetic**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +4.371 [+4.063, +4.673], p=0.0001, q=0.0002, n=560 | +5.141 [+4.982, +5.295], p=0.0001, q=0.0002, n=560 | +0.212 [+0.188, +0.237], p=0.0001, q=0.0002, n=560 |
| native_D_minus_k2 | +0.805 [+0.683, +0.930], p=0.0001, q=0.0002, n=560 | +0.905 [+0.796, +1.020], p=0.0001, q=0.0002, n=560 | +0.009 [-0.003, +0.021], p=0.1370, q=0.1918, n=560 |
| native_D_minus_k3 | -0.197 [-0.262, -0.130], p=0.0001, q=0.0002, n=560 | -0.174 [-0.237, -0.111], p=0.0001, q=0.0002, n=560 | +0.004 [-0.004, +0.012], p=0.3911, q=0.5038, n=560 |
| native_D_minus_prev | +0.345 [+0.261, +0.428], p=0.0001, q=0.0002, n=560 | +0.390 [+0.314, +0.464], p=0.0001, q=0.0002, n=560 | +0.004 [-0.005, +0.014], p=0.4186, q=0.5360, n=560 |
| native_D_minus_q_only | +2.994 [+2.651, +3.334], p=0.0001, q=0.0002, n=560 | +3.573 [+3.424, +3.718], p=0.0001, q=0.0002, n=560 | +0.110 [+0.087, +0.133], p=0.0001, q=0.0002, n=560 |
| native_D_minus_r_only | +4.293 [+4.113, +4.475], p=0.0001, q=0.0002, n=560 | +4.116 [+3.966, +4.270], p=0.0001, q=0.0002, n=560 | +0.151 [+0.126, +0.176], p=0.0001, q=0.0002, n=560 |
| D_minus_S | +4.438 [+4.212, +4.662], p=0.0001, q=0.0002, n=560 | +4.546 [+4.399, +4.695], p=0.0001, q=0.0002, n=560 | +0.147 [+0.124, +0.171], p=0.0001, q=0.0002, n=560 |
| editedD_k1_minus_S | +0.067 [-0.159, +0.296], p=0.5650, q=0.6919, n=560 | -0.594 [-0.713, -0.472], p=0.0001, q=0.0002, n=560 | -0.064 [-0.092, -0.037], p=0.0001, q=0.0002, n=560 |

**ouro D=4 o1_natural**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +3.433 [+2.157, +4.661], p=0.0001, q=0.0002, n=49 | +4.592 [+3.566, +5.457], p=0.0001, q=0.0002, n=49 | +0.167 [+0.000, +0.250], p=0.0378, q=0.0567, n=49 |
| native_D_minus_k2 | +0.158 [-0.070, +0.392], p=0.1905, q=0.2606, n=49 | +0.324 [+0.109, +0.554], p=0.0032, q=0.0053, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_k3 | -0.103 [-0.294, +0.079], p=0.2831, q=0.3750, n=49 | -0.067 [-0.236, +0.096], p=0.4421, q=0.5599, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_prev | -0.049 [-0.492, +0.364], p=0.8192, q=0.9505, n=49 | +0.199 [-0.235, +0.608], p=0.3533, q=0.4608, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_q_only | +2.513 [+1.352, +3.657], p=0.0001, q=0.0002, n=49 | +3.871 [+2.769, +4.826], p=0.0001, q=0.0002, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| native_D_minus_r_only | +0.261 [-0.142, +0.626], p=0.1827, q=0.2532, n=49 | +0.397 [+0.070, +0.722], p=0.0180, q=0.0278, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |
| D_minus_S | -0.051 [-0.936, +0.809], p=0.9134, q=1.0000, n=49 | +1.492 [+0.680, +2.212], p=0.0003, q=0.0005, n=49 | +0.167 [+0.000, +0.250], p=0.0378, q=0.0567, n=49 |
| editedD_k1_minus_S | -3.484 [-4.346, -2.680], p=0.0001, q=0.0002, n=49 | -3.100 [-3.733, -2.498], p=0.0001, q=0.0002, n=49 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=49 |

**ouro D=4 o1_natural:asdiv**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +2.563 [+1.143, +4.034], p=0.0006, q=0.0010, n=35 |  |  |
| native_D_minus_r_only | +0.119 [-0.310, +0.527], p=0.5822, q=0.7068, n=35 |  |  |
| D_minus_S | -0.857 [-1.583, -0.094], p=0.0244, q=0.0374, n=35 |  |  |
| editedD_k1_minus_S | -3.419 [-5.200, -1.648], p=0.0001, q=0.0002, n=35 |  |  |

**ouro D=4 o1_natural:bbh_ld**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +3.351 [+0.268, +4.895], p=0.0001, q=0.0002, n=3 |  |  |
| native_D_minus_r_only | +1.295 [+0.590, +2.014], p=0.0001, q=0.0002, n=3 |  |  |
| D_minus_S | +3.285 [+0.520, +4.814], p=0.0001, q=0.0002, n=3 |  |  |
| editedD_k1_minus_S | -0.066 [-0.374, +0.252], p=0.7414, q=0.8723, n=3 |  |  |

**ouro D=4 o1_natural:mawps**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +5.506 [+2.876, +7.876], p=0.0001, q=0.0002, n=6 |  |  |
| native_D_minus_r_only | +0.100 [-0.961, +0.888], p=0.8313, q=0.9619, n=6 |  |  |
| D_minus_S | -0.628 [-2.135, +0.877], p=0.4236, q=0.5407, n=6 |  |  |
| editedD_k1_minus_S | -6.134 [-7.364, -4.933], p=0.0001, q=0.0002, n=6 |  |  |

**ouro D=4 o1_natural:svamp**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +2.314 [-0.909, +5.450], p=0.1755, q=0.2449, n=5 |  |  |
| native_D_minus_r_only | -0.468 [-1.393, +0.386], p=0.3216, q=0.4221, n=5 |  |  |
| D_minus_S | -2.003 [-3.722, +0.195], p=0.0453, q=0.0670, n=5 |  |  |
| editedD_k1_minus_S | -4.317 [-7.090, -1.867], p=0.0003, q=0.0005, n=5 |  |  |

### Verdicts

- P1-tml: unavailable (untested, not negative).
- P1-dory (interim): positive; estimate +0.958 nats [+0.806, +1.113], raw p=0.0001 (Holm over six in p_report).
- P1-ouro (interim): positive; estimate +4.371 nats [+4.063, +4.673], raw p=0.0001 (Holm over six in p_report).

<!-- verdict_parts/p2.md -->
### P2

K vs V vs Q crossing (lane PB; secondary, BH within lane). effect = native - arm on margin;
interaction = KV - K - V + native. Attention mass = query-row mass on verified dependencies (mean over core layers).

**dory o1_blind_synthetic**

| contrast | measure | estimate [95% CI] |
|---|---|---|
| native_minus_g_K1 | margin | +0.246 [+0.074, +0.421] q=0.007 |
| native_minus_g_V1 | margin | +0.996 [+0.683, +1.317] q=0.000 |
| native_minus_g_KV1 | margin | +0.986 [+0.710, +1.264] q=0.000 |
| global_KV_minus_K_minus_V_plus_native | margin | +0.255 [-0.016, +0.530] q=0.097 |
| native_minus_g_KValt | margin | +11.386 [+10.824, +12.990] q=0.000 |
| g_K1_minus_native | dep_pD | -0.016 [-0.018, -0.015] q=0.000 |
| g_V1_minus_native | dep_pD | -0.025 [-0.028, -0.023] q=0.000 |
| native_minus_lfirst_K1 | margin | +0.033 [+0.015, +0.052] q=0.000 |
| native_minus_lfirst_V1 | margin | -0.005 [-0.046, +0.036] q=1.000 |
| native_minus_lfirst_KV1 | margin | +0.035 [+0.003, +0.068] q=0.054 |
| native_minus_lfirst_Q1 | margin | -0.013 [-0.043, +0.018] q=0.566 |
| native_minus_lfirst_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lfirst_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_K1 | margin | +0.069 [+0.032, +0.109] q=0.002 |
| native_minus_lmid_V1 | margin | +0.168 [+0.110, +0.225] q=0.000 |
| native_minus_lmid_KV1 | margin | +0.170 [+0.107, +0.232] q=0.000 |
| native_minus_lmid_Q1 | margin | +0.087 [+0.021, +0.153] q=0.014 |
| native_minus_lmid_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_K1 | margin | +0.113 [+0.079, +0.149] q=0.000 |
| native_minus_llast_V1 | margin | -0.015 [-0.032, +0.002] q=0.119 |
| native_minus_llast_KV1 | margin | +0.120 [+0.079, +0.164] q=0.000 |
| native_minus_llast_Q1 | margin | +0.306 [+0.209, +0.406] q=0.000 |
| native_minus_llast_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |

**dory o1_natural**

| contrast | measure | estimate [95% CI] |
|---|---|---|
| native_minus_g_K1 | margin | +0.008 [-0.199, +0.216] q=1.000 |
| native_minus_g_V1 | margin | -0.310 [-1.004, +0.388] q=0.557 |
| native_minus_g_KV1 | margin | -0.393 [-1.128, +0.387] q=0.449 |
| global_KV_minus_K_minus_V_plus_native | margin | +0.091 [-0.251, +0.422] q=0.809 |
| native_minus_lfirst_K1 | margin | -0.057 [-0.095, -0.020] q=0.004 |
| native_minus_lfirst_V1 | margin | -0.030 [-0.142, +0.086] q=0.821 |
| native_minus_lfirst_KV1 | margin | -0.088 [-0.202, +0.031] q=0.192 |
| native_minus_lfirst_Q1 | margin | +0.013 [-0.031, +0.055] q=0.753 |
| native_minus_lfirst_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lfirst_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_K1 | margin | -0.041 [-0.092, +0.014] q=0.196 |
| native_minus_lmid_V1 | margin | -0.245 [-0.436, -0.077] q=0.009 |
| native_minus_lmid_KV1 | margin | -0.259 [-0.416, -0.102] q=0.000 |
| native_minus_lmid_Q1 | margin | -0.229 [-0.300, -0.156] q=0.000 |
| native_minus_lmid_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_K1 | margin | -0.024 [-0.069, +0.011] q=0.335 |
| native_minus_llast_V1 | margin | +0.018 [-0.003, +0.040] q=0.139 |
| native_minus_llast_KV1 | margin | -0.012 [-0.066, +0.038] q=0.895 |
| native_minus_llast_Q1 | margin | +0.016 [-0.116, +0.160] q=1.000 |
| native_minus_llast_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |

**ouro o1_blind_synthetic**

| contrast | measure | estimate [95% CI] |
|---|---|---|
| native_minus_g_K1 | margin | +6.241 [+5.805, +6.656] q=0.000 |
| native_minus_g_V1 | margin | +4.282 [+3.720, +4.854] q=0.000 |
| native_minus_g_KV1 | margin | +4.450 [+3.804, +5.084] q=0.000 |
| global_KV_minus_K_minus_V_plus_native | margin | +6.072 [+5.539, +6.608] q=0.000 |
| native_minus_g_KValt | margin | +13.259 [+12.268, +14.600] q=0.000 |
| g_K1_minus_native | dep_pD | -0.064 [-0.065, -0.062] q=0.000 |
| g_V1_minus_native | dep_pD | -0.044 [-0.046, -0.043] q=0.000 |
| native_minus_lfirst_K1 | margin | -0.130 [-0.173, -0.085] q=0.000 |
| native_minus_lfirst_V1 | margin | +0.790 [+0.563, +1.035] q=0.000 |
| native_minus_lfirst_KV1 | margin | +0.830 [+0.600, +1.078] q=0.000 |
| native_minus_lfirst_Q1 | margin | +0.347 [+0.194, +0.499] q=0.000 |
| native_minus_lfirst_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lfirst_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_K1 | margin | -0.057 [-0.091, -0.025] q=0.001 |
| native_minus_lmid_V1 | margin | -0.070 [-0.087, -0.053] q=0.000 |
| native_minus_lmid_KV1 | margin | -0.043 [-0.054, -0.033] q=0.000 |
| native_minus_lmid_Q1 | margin | +0.000 [-0.018, +0.019] q=1.000 |
| native_minus_lmid_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_K1 | margin | -0.240 [-0.331, -0.150] q=0.000 |
| native_minus_llast_V1 | margin | -0.045 [-0.084, -0.004] q=0.036 |
| native_minus_llast_KV1 | margin | +0.248 [+0.174, +0.326] q=0.000 |
| native_minus_llast_Q1 | margin | +0.704 [+0.576, +0.834] q=0.000 |
| native_minus_llast_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |

**ouro o1_natural**

| contrast | measure | estimate [95% CI] |
|---|---|---|
| native_minus_g_K1 | margin | +7.388 [+6.474, +8.280] q=0.000 |
| native_minus_g_V1 | margin | +3.600 [+2.436, +4.798] q=0.000 |
| native_minus_g_KV1 | margin | +3.382 [+1.954, +4.728] q=0.000 |
| global_KV_minus_K_minus_V_plus_native | margin | +7.605 [+6.118, +8.990] q=0.000 |
| native_minus_lfirst_K1 | margin | -0.074 [-0.143, -0.011] q=0.044 |
| native_minus_lfirst_V1 | margin | +0.739 [+0.488, +0.992] q=0.000 |
| native_minus_lfirst_KV1 | margin | +0.751 [+0.499, +1.003] q=0.000 |
| native_minus_lfirst_Q1 | margin | +0.246 [-0.060, +0.521] q=0.144 |
| native_minus_lfirst_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lfirst_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_K1 | margin | +0.015 [-0.118, +0.173] q=1.000 |
| native_minus_lmid_V1 | margin | -0.029 [-0.057, -0.001] q=0.062 |
| native_minus_lmid_KV1 | margin | -0.009 [-0.032, +0.012] q=0.615 |
| native_minus_lmid_Q1 | margin | -0.018 [-0.058, +0.023] q=0.526 |
| native_minus_lmid_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_K1 | margin | -0.407 [-0.726, -0.076] q=0.019 |
| native_minus_llast_V1 | margin | +0.133 [+0.012, +0.275] q=0.070 |
| native_minus_llast_KV1 | margin | +0.265 [+0.144, +0.389] q=0.000 |
| native_minus_llast_Q1 | margin | +0.652 [-0.130, +1.254] q=0.073 |
| native_minus_llast_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |

### Verdicts

- P2 is secondary; see the table (interim until every lane finishes). TML untested.

<!-- verdict_parts/p3.md -->
### P3

Status (2027-01-01 17:20): runners validated / lanes released (script/lanes_opc.json, tags phasep_p3_*); blind
outcomes pending. TML: unavailable (no validated intervention path). Aggregates will appear in results/phase_p/p3/.

### Verdicts

- P3-dory: pending (lanes running).
- P3-ouro: pending (lanes running).
- P3-tml: unavailable (untested, not negative).

<!-- verdict_parts/p4.md -->
### P4

Status (2027-01-01 17:20): runners validated / lanes released (script/lanes_opc.json, tags phasep_p4_*); blind
outcomes pending. TML: unavailable (no validated intervention path). Aggregates will appear in results/phase_p/p4/.

### Verdicts

- P4-dory: pending (lanes running).
- P4-ouro: pending (lanes running).
- P4-tml: unavailable (untested, not negative).

<!-- verdict_parts/p5.md -->
### P5

Status (2027-01-01 17:20): runners validated / lanes released (script/lanes_opc.json, tags phasep_p5_*); blind
outcomes pending. TML: unavailable (no validated intervention path). Aggregates will appear in results/phase_p/p5/.

### Verdicts

- P5-dory: pending (lanes running).
- P5-ouro: pending (lanes running).
- P5-tml: unavailable (untested, not negative).

## Validation

214 rows in [validation.csv](validation.csv); failing rows:

- dory hf_fp32 d1 read_identity_max = 1.0609626770019531e-05 (threshold <= 0.0; validation_parts/pa.csv)
- dory hf_fp32 d4 read_identity_max = 2.002716064453125e-05 (threshold <= 0.0; validation_parts/pa.csv)
- ouro hf_fp32 d1 read_identity_max = 5.0067901611328125e-06 (threshold <= 0.0; validation_parts/pa.csv)
- ouro hf_fp32 d3 read_identity_max = 5.662441253662109e-06 (threshold <= 0.0; validation_parts/pa.csv)
- ouro hf_fp32 d4 read_identity_max = 3.933906555175781e-06 (threshold <= 0.0; validation_parts/pa.csv)
- tml sglang_native d1 branch_vs_full_max = 0.6716791391372681 (threshold <= 0.1; validation_parts/pa.csv)
- tml sglang_native d1 repeat_max = 0.03513193130493164 (threshold == 0; validation_parts/pa.csv)
- tml sglang_native d5 branch_vs_full_max = 0.3132665753364563 (threshold <= 0.1; validation_parts/pa.csv)
- tml sglang_native d5 repeat_max = 0.037274718284606934 (threshold == 0; validation_parts/pa.csv)

Deviations: [deviations.md](deviations.md).

