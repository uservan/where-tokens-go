# Phase P report — 2027-01-01 19:05 EST

Plan: docs/phase-p-kv-information-flow.md. Assembled by src/p_report.py from results/phase_p/*_parts (lanes PA, PB, PC). Status / telemetry: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv). Earlier-phase inventory: [inventory.md](inventory.md). Backend: [p0/BACKEND_API.md](p0/BACKEND_API.md).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate [95% CI] | raw p | Holm p | runtime | status | verdict |
|---|---|---|---|---|---|---|---|---|
| P1-tml | native_D_minus_k1 / pre_mention_margin | 0 |  |  | 1.0 | none (no validated TML intervention path) | unavailable | untested: unavailable |
| P1-dory | native_D_minus_k1 / pre_mention_margin | 0 |  |  | 1.0 | dory_hf_fp32_B1 | interim | untested: interim |
| P1-ouro | native_D_minus_k1 / pre_mention_margin | 0 |  |  | 1.0 | ouro_hf_fp32_B1 | interim | untested: interim |
| P3-tml | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | none | unavailable | untested: unavailable |
| P3-dory | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | dory_hf_fp32_B1_p0backend | unavailable | untested: unavailable |
| P3-ouro | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | ouro_hf_fp32_B1_p0backend | unavailable | untested: unavailable |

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
| P1-dory | interim | 0 |  |  |
| P1-ouro | interim | 0 |  |  |

### Verdicts

- P1-tml: unavailable (untested, not negative).
- P1-dory: pending (no blind rows yet).
- P1-ouro: pending (no blind rows yet).

<!-- verdict_parts/p2.md -->
### P2

K vs V vs Q crossing (lane PB; secondary, BH within lane). effect = native - arm on margin;
interaction = KV - K - V + native. Attention mass = query-row mass on verified dependencies (mean over core layers).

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

