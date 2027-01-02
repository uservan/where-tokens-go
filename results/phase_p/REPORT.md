# Phase P report — 2027-01-02 01:10 EST

Plan: docs/phase-p-kv-information-flow.md. Assembled by src/p_report.py from results/phase_p/*_parts (lanes PA, PB, PC). Status / telemetry: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv). Earlier-phase inventory: [inventory.md](inventory.md). Backend: [p0/BACKEND_API.md](p0/BACKEND_API.md).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate [95% CI] | raw p | Holm p | runtime | status | verdict |
|---|---|---|---|---|---|---|---|---|
| P1-tml | native_D_minus_k1 / pre_mention_margin | 0 |  |  | 1.0 | none (no validated TML intervention path) | unavailable | untested: unavailable |
| P1-dory | native_D_minus_k1 / pre_mention_margin | 160 | +0.986 [+0.710, +1.264] | 0.0001 | 1.0 | dory_hf_fp32_B1 | interim | untested: interim |
| P1-ouro | native_D_minus_k1 / pre_mention_margin | 160 | +4.323 [+3.802, +4.834] | 0.0001 | 1.0 | ouro_hf_fp32_B1 | interim | untested: interim |
| P3-tml | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | none | unavailable | untested: unavailable |
| P3-dory | control_minus_relevant_KV / margin_nats | 100 | +0.766 [+0.184, +1.674] | 0.06249 | 1.0 | dory_hf_fp32_B1_p0backend | interim | untested: interim |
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
| P1-dory | interim | 160 | +0.986 [+0.710, +1.264] | 0.0001 |
| P1-ouro | interim | 160 | +4.323 [+3.802, +4.834] | 0.0001 |

**dory D=4 o1_blind_synthetic**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +0.986 [+0.710, +1.264], p=0.0001, q=0.0002, n=160 | +1.296 [+1.038, +1.557], p=0.0001, q=0.0002, n=160 | +0.003 [-0.022, +0.028], p=0.7476, q=0.8921, n=160 |
| native_D_minus_k2 | +0.252 [+0.121, +0.387], p=0.0003, q=0.0006, n=160 | +0.234 [+0.108, +0.365], p=0.0003, q=0.0006, n=160 | -0.016 [-0.034, +0.003], p=0.1333, q=0.1898, n=160 |
| native_D_minus_k3 | +0.129 [+0.080, +0.182], p=0.0001, q=0.0002, n=160 | +0.096 [+0.048, +0.147], p=0.0002, q=0.0004, n=160 | +0.000 [-0.009, +0.009], p=1.0000, q=1.0000, n=160 |
| native_D_minus_prev | +0.143 [+0.047, +0.243], p=0.0039, q=0.0069, n=160 | +0.119 [+0.024, +0.215], p=0.0155, q=0.0252, n=160 | -0.013 [-0.025, -0.003], p=0.0414, q=0.0635, n=160 |
| native_D_minus_q_only | +0.209 [+0.118, +0.301], p=0.0001, q=0.0002, n=160 | +0.231 [+0.149, +0.315], p=0.0001, q=0.0002, n=160 | +0.000 [-0.013, +0.013], p=1.0000, q=1.0000, n=160 |
| native_D_minus_r_only | +0.796 [+0.544, +1.051], p=0.0001, q=0.0002, n=160 | +1.065 [+0.843, +1.300], p=0.0001, q=0.0002, n=160 | +0.016 [-0.006, +0.037], p=0.1747, q=0.2413, n=160 |
| D_minus_S | +1.187 [+0.862, +1.529], p=0.0001, q=0.0002, n=160 | +1.661 [+1.380, +1.948], p=0.0001, q=0.0002, n=160 | -0.013 [-0.041, +0.016], p=0.3876, q=0.5024, n=160 |
| editedD_k1_minus_S | +0.201 [+0.012, +0.398], p=0.0413, q=0.0635, n=160 | +0.365 [+0.216, +0.526], p=0.0001, q=0.0002, n=160 | -0.016 [-0.034, +0.003], p=0.1565, q=0.2176, n=160 |

**dory D=4 o1_natural**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.393 [-1.128, +0.387], p=0.3243, q=0.4324, n=24 | -0.122 [-0.828, +0.632], p=0.7560, q=0.8944, n=24 | -0.083 [-0.250, +0.000], p=0.5568, q=0.6899, n=24 |
| native_D_minus_k2 | +0.378 [+0.191, +0.564], p=0.0002, q=0.0004, n=24 | +0.203 [+0.064, +0.340], p=0.0015, q=0.0027, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_k3 | +0.015 [-0.019, +0.049], p=0.3806, q=0.4949, n=24 | +0.018 [-0.006, +0.042], p=0.1497, q=0.2110, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_prev | +0.027 [-0.055, +0.109], p=0.5202, q=0.6540, n=24 | -0.028 [-0.123, +0.043], p=0.5291, q=0.6613, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_q_only | +0.360 [+0.155, +0.555], p=0.0002, q=0.0004, n=24 | +0.362 [+0.133, +0.587], p=0.0007, q=0.0013, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_r_only | -0.660 [-1.332, +0.076], p=0.0669, q=0.1014, n=24 | -0.500 [-1.122, +0.199], p=0.1544, q=0.2157, n=24 | -0.083 [-0.250, +0.000], p=0.5568, q=0.6899, n=24 |
| D_minus_S | -0.272 [-0.933, +0.378], p=0.4133, q=0.5276, n=24 | -0.258 [-0.793, +0.323], p=0.3656, q=0.4798, n=24 | -0.083 [-0.250, +0.000], p=0.5568, q=0.6899, n=24 |
| editedD_k1_minus_S | +0.121 [-0.583, +0.770], p=0.7362, q=0.8891, n=24 | -0.136 [-0.787, +0.444], p=0.6807, q=0.8311, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |

**dory D=4 o1_natural:asdiv**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.496 [-1.157, +0.136], p=0.1368, q=0.1941, n=10 |  |  |
| native_D_minus_r_only | -0.314 [-0.922, +0.322], p=0.3277, q=0.4341, n=10 |  |  |
| D_minus_S | +0.874 [+0.175, +1.599], p=0.0152, q=0.0249, n=10 |  |  |
| editedD_k1_minus_S | +1.370 [+0.644, +2.379], p=0.0065, q=0.0111, n=10 |  |  |

**dory D=4 o1_natural:bbh_ld**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.937 [-3.327, +1.790], p=0.5216, q=0.6540, n=3 |  |  |
| native_D_minus_r_only | -1.844 [-4.194, +1.089], p=0.0754, q=0.1123, n=3 |  |  |
| D_minus_S | -2.462 [-4.033, -1.019], p=0.0001, q=0.0002, n=3 |  |  |
| editedD_k1_minus_S | -1.525 [-2.809, -0.706], p=0.0001, q=0.0002, n=3 |  |  |

**dory D=4 o1_natural:mawps**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +0.034 [-0.828, +0.993], p=0.9411, q=1.0000, n=6 |  |  |
| native_D_minus_r_only | +0.047 [-0.844, +1.124], p=0.9241, q=1.0000, n=6 |  |  |
| D_minus_S | +0.800 [-1.083, +2.674], p=0.4064, q=0.5235, n=6 |  |  |
| editedD_k1_minus_S | +0.765 [-0.448, +2.075], p=0.2306, q=0.3165, n=6 |  |  |

**dory D=4 o1_natural:svamp**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | -0.174 [-1.428, +1.544], p=0.7607, q=0.8975, n=5 |  |  |
| native_D_minus_r_only | -0.528 [-1.103, +0.089], p=0.0959, q=0.1398, n=5 |  |  |
| D_minus_S | -0.301 [-1.130, +0.531], p=0.5719, q=0.7044, n=5 |  |  |
| editedD_k1_minus_S | -0.126 [-2.354, +1.371], p=0.9114, q=1.0000, n=5 |  |  |

**ouro D=4 o1_blind_synthetic**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +4.323 [+3.802, +4.834], p=0.0001, q=0.0002, n=160 | +5.199 [+4.920, +5.471], p=0.0001, q=0.0002, n=160 | +0.178 [+0.138, +0.222], p=0.0001, q=0.0002, n=160 |
| native_D_minus_k2 | +0.872 [+0.662, +1.081], p=0.0001, q=0.0002, n=160 | +0.973 [+0.783, +1.160], p=0.0001, q=0.0002, n=160 | +0.019 [-0.006, +0.044], p=0.1546, q=0.2157, n=160 |
| native_D_minus_k3 | -0.149 [-0.268, -0.033], p=0.0126, q=0.0208, n=160 | -0.138 [-0.253, -0.025], p=0.0175, q=0.0279, n=160 | -0.003 [-0.016, +0.009], p=0.8032, q=0.9319, n=160 |
| native_D_minus_prev | +0.413 [+0.249, +0.582], p=0.0001, q=0.0002, n=160 | +0.491 [+0.343, +0.641], p=0.0001, q=0.0002, n=160 | +0.006 [-0.013, +0.025], p=0.5634, q=0.6960, n=160 |
| native_D_minus_q_only | +3.063 [+2.496, +3.635], p=0.0001, q=0.0002, n=160 | +3.669 [+3.386, +3.961], p=0.0001, q=0.0002, n=160 | +0.103 [+0.062, +0.144], p=0.0001, q=0.0002, n=160 |
| native_D_minus_r_only | +4.260 [+3.926, +4.579], p=0.0001, q=0.0002, n=160 | +4.151 [+3.851, +4.440], p=0.0001, q=0.0002, n=160 | +0.131 [+0.091, +0.175], p=0.0001, q=0.0002, n=160 |
| D_minus_S | +4.485 [+4.070, +4.913], p=0.0001, q=0.0002, n=160 | +4.566 [+4.294, +4.834], p=0.0001, q=0.0002, n=160 | +0.181 [+0.138, +0.225], p=0.0001, q=0.0002, n=160 |
| editedD_k1_minus_S | +0.162 [-0.227, +0.560], p=0.4123, q=0.5276, n=160 | -0.633 [-0.855, -0.424], p=0.0001, q=0.0002, n=160 | +0.003 [-0.041, +0.050], p=0.9240, q=1.0000, n=160 |

**ouro D=4 o1_natural**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +3.089 [+1.710, +4.369], p=0.0001, q=0.0002, n=24 | +4.408 [+3.381, +5.303], p=0.0001, q=0.0002, n=24 | +0.167 [+0.000, +0.250], p=0.0368, q=0.0572, n=24 |
| native_D_minus_k2 | +0.230 [-0.012, +0.477], p=0.0674, q=0.1014, n=24 | +0.323 [+0.070, +0.603], p=0.0175, q=0.0279, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_k3 | -0.031 [-0.213, +0.150], p=0.7409, q=0.8891, n=24 | -0.025 [-0.189, +0.136], p=0.7640, q=0.8989, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_prev | -0.070 [-0.506, +0.328], p=0.7523, q=0.8926, n=24 | +0.201 [-0.227, +0.606], p=0.3510, q=0.4635, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_q_only | +2.283 [+1.014, +3.494], p=0.0002, q=0.0004, n=24 | +3.643 [+2.537, +4.618], p=0.0001, q=0.0002, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| native_D_minus_r_only | +0.326 [-0.088, +0.714], p=0.1059, q=0.1525, n=24 | +0.464 [+0.092, +0.850], p=0.0160, q=0.0260, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |
| D_minus_S | +0.004 [-0.895, +0.888], p=0.9943, q=1.0000, n=24 | +1.517 [+0.711, +2.266], p=0.0002, q=0.0004, n=24 | +0.167 [+0.000, +0.250], p=0.0368, q=0.0572, n=24 |
| editedD_k1_minus_S | -3.085 [-4.129, -2.097], p=0.0001, q=0.0002, n=24 | -2.891 [-3.545, -2.287], p=0.0001, q=0.0002, n=24 | +0.000 [+0.000, +0.000], p=1.0000, q=1.0000, n=24 |

**ouro D=4 o1_natural:asdiv**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +1.185 [-0.910, +3.577], p=0.3104, q=0.4178, n=10 |  |  |
| native_D_minus_r_only | +0.377 [-0.301, +0.994], p=0.2477, q=0.3367, n=10 |  |  |
| D_minus_S | -0.639 [-1.771, +0.435], p=0.2560, q=0.3468, n=10 |  |  |
| editedD_k1_minus_S | -1.824 [-4.842, +0.946], p=0.2246, q=0.3093, n=10 |  |  |

**ouro D=4 o1_natural:bbh_ld**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +3.351 [+0.268, +4.895], p=0.0001, q=0.0002, n=3 |  |  |
| native_D_minus_r_only | +1.295 [+0.590, +2.014], p=0.0001, q=0.0002, n=3 |  |  |
| D_minus_S | +3.285 [+0.520, +4.814], p=0.0001, q=0.0002, n=3 |  |  |
| editedD_k1_minus_S | -0.066 [-0.374, +0.252], p=0.7402, q=0.8891, n=3 |  |  |

**ouro D=4 o1_natural:mawps**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +5.506 [+2.876, +7.876], p=0.0001, q=0.0002, n=6 |  |  |
| native_D_minus_r_only | +0.100 [-0.961, +0.878], p=0.8273, q=0.9572, n=6 |  |  |
| D_minus_S | -0.628 [-2.135, +0.886], p=0.4347, q=0.5532, n=6 |  |  |
| editedD_k1_minus_S | -6.134 [-7.355, -4.933], p=0.0001, q=0.0002, n=6 |  |  |

**ouro D=4 o1_natural:svamp**

| contrast | margin | first-div margin | win rate |
|---|---|---|---|
| native_D_minus_k1 | +2.314 [-1.020, +5.450], p=0.1737, q=0.2407, n=5 |  |  |
| native_D_minus_r_only | -0.468 [-1.393, +0.386], p=0.3269, q=0.4341, n=5 |  |  |
| D_minus_S | -2.003 [-3.722, +0.282], p=0.0469, q=0.0716, n=5 |  |  |
| editedD_k1_minus_S | -4.317 [-7.090, -1.867], p=0.0004, q=0.0007, n=5 |  |  |

### Verdicts

- P1-tml: unavailable (untested, not negative).
- P1-dory (interim): positive; estimate +0.986 nats [+0.710, +1.264], raw p=0.0001 (Holm over six in p_report).
- P1-ouro (interim): positive; estimate +4.323 nats [+3.802, +4.834], raw p=0.0001 (Holm over six in p_report).

<!-- verdict_parts/p2.md -->
### P2

K vs V vs Q crossing (lane PB; secondary, BH within lane). effect = native - arm on margin;
interaction = KV - K - V + native. Attention mass = query-row mass on verified dependencies (mean over core layers).

**dory o1_blind_synthetic**

| contrast | measure | estimate [95% CI] |
|---|---|---|
| native_minus_g_K1 | margin | +0.527 [+0.436, +0.617] q=0.000 |
| native_minus_g_V1 | margin | +1.516 [+1.395, +1.636] q=0.000 |
| native_minus_g_KV1 | margin | +1.851 [+1.692, +2.015] q=0.000 |
| global_KV_minus_K_minus_V_plus_native | margin | +0.192 [+0.021, +0.360] q=0.023 |
| native_minus_g_KValt | margin | +14.106 [+13.794, +14.417] q=0.000 |
| g_K1_minus_native | dep_pD | -0.016 [-0.018, -0.015] q=0.000 |
| g_V1_minus_native | dep_pD | -0.023 [-0.028, -0.018] q=0.000 |
| native_minus_lfirst_K1 | margin | +0.050 [+0.045, +0.055] q=0.000 |
| native_minus_lfirst_V1 | margin | -0.013 [-0.024, -0.003] q=0.002 |
| native_minus_lfirst_KV1 | margin | +0.020 [-0.005, +0.045] q=0.274 |
| native_minus_lfirst_Q1 | margin | -0.017 [-0.031, -0.003] q=0.000 |
| native_minus_lfirst_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lfirst_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_K1 | margin | +0.106 [+0.090, +0.123] q=0.000 |
| native_minus_lmid_V1 | margin | +0.432 [+0.375, +0.490] q=0.000 |
| native_minus_lmid_KV1 | margin | +0.420 [+0.356, +0.484] q=0.000 |
| native_minus_lmid_Q1 | margin | +0.030 [+0.007, +0.054] q=0.010 |
| native_minus_lmid_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_K1 | margin | +0.032 [+0.015, +0.049] q=0.000 |
| native_minus_llast_V1 | margin | -0.001 [-0.023, +0.021] q=1.000 |
| native_minus_llast_KV1 | margin | +0.051 [+0.032, +0.070] q=0.000 |
| native_minus_llast_Q1 | margin | +0.445 [+0.422, +0.468] q=0.000 |
| native_minus_llast_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |

**dory o1_natural**

| contrast | measure | estimate [95% CI] |
|---|---|---|
| native_minus_g_K1 | margin | -0.220 [-0.488, +0.048] q=0.493 |
| native_minus_g_V1 | margin | -0.749 [-1.195, -0.302] q=0.000 |
| native_minus_g_KV1 | margin | -0.928 [-1.458, -0.398] q=0.000 |
| global_KV_minus_K_minus_V_plus_native | margin | -0.041 [-0.529, +0.447] q=1.000 |
| native_minus_lfirst_K1 | margin | -0.064 [-0.106, -0.022] q=0.000 |
| native_minus_lfirst_V1 | margin | -0.122 [-0.151, -0.093] q=0.000 |
| native_minus_lfirst_KV1 | margin | -0.149 [-0.227, -0.071] q=0.000 |
| native_minus_lfirst_Q1 | margin | +0.067 [+0.045, +0.089] q=0.000 |
| native_minus_lfirst_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lfirst_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_K1 | margin | -0.065 [-0.095, -0.035] q=0.000 |
| native_minus_lmid_V1 | margin | -0.194 [-0.386, -0.002] q=0.000 |
| native_minus_lmid_KV1 | margin | -0.236 [-0.392, -0.079] q=0.000 |
| native_minus_lmid_Q1 | margin | -0.126 [-0.175, -0.077] q=0.000 |
| native_minus_lmid_Qid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_lmid_KVid | margin | +0.000 [+0.000, +0.000] q=1.000 |
| native_minus_llast_K1 | margin | -0.054 [-0.117, +0.009] q=0.265 |
| native_minus_llast_V1 | margin | +0.014 [+0.004, +0.025] q=0.000 |
| native_minus_llast_KV1 | margin | -0.039 [-0.094, +0.016] q=0.533 |
| native_minus_llast_Q1 | margin | -0.205 [-0.305, -0.105] q=0.000 |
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

