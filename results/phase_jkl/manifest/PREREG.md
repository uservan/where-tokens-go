# Phases J–L preregistration manifest — 2026-12-28

Frozen before any blind J–L generation or outcome inspection. The code revision is the commit that adds this file.
Plan: [docs/phase-jkl-experiments.md](../../../docs/phase-jkl-experiments.md). K0 architecture map: [docs/k0_cache_map.md](../../../docs/k0_cache_map.md).

## Hypotheses

1. **Early readout.** A deeper reader scores the answer better with no text (cut 0), and the advantage may shrink as
   readers see more evidence. Covered by J1, I-repair and the L1 reader contrast.
2. **Useful text (L1, primary).** At equal total generated budget, a common reader succeeds more often after a
   D-written prefix than after an S-written prefix.
3. **Historical information (L2, primary).** Restoring first-pass K/V at a verified update anchor changes later
   behaviour more than the same edit at a matched non-update control.
4. **Generic compression (alternative).** Measured with every length metric: wrong early exits, failures,
   completion and compute.

## Primary tests

Four two-sided tests, Holm over all four. A test that cannot be run counts as p = 1 for the adjustment only.

| id | model | contrast | endpoint | data |
|---|---|---|---|---|
| L1-TML | TML (S/D = 1/5) | D writer − S writer | success at total budget 1024 after a switch at 512, averaged equally over readers S/D and suffix seeds 12102/12103 | fresh natural **blind** |
| L1-Dory | Dory (1/4) | same | same | same |
| L2-TML | TML | anchor swap − control swap | failure-penalized suffix tokens (correct = actual tokens through completion; anything else = 2048) | fresh synthetic **blind**, up to 800 base items, 16 cells, 2 seeds |
| L2-Dory | Dory | same | same | same |

- Ouro is an independent exploratory replication. Models are never pooled.
- The original Phase I hypotheses stay separate.

## Gates

- **J0, per model and depth.** Compared with the serving runtime that wrote the traces:
  - greedy agreement ≥ .99;
  - median absolute emitted-token log-prob error ≤ .02 nats, with p95 and max also reported;
  - identity patch and snapshot/restore within same-path noise;
  - one-shot vs chunked vs incremental decoding, causality under changed future text, and deep-run pass-k vs native k.

  A model or depth that fails J0 is diagnostic only, with no causal pooling. This applies to TML HF expected under the NVFP4/MXFP8 serving issue in k0_cache_map §8.
- **K0.** Valid same-layer maps, untouched current entry, no-op/identity/zero-index/restore/isolation/positive-control
  tests. Architectures that fail are reported as unsupported.
- **L2.** Needs a valid mapping and adequate precision; otherwise the test is reported as untestable (p = 1 for Holm).

## Cohorts

All frozen. Hashes are in fresh_summary.json and discovery_summary.json.

**Fresh natural** (`outputs/phase_jkl/manifest/fresh_natural.jsonl`): 919 items, 713 blind, 20% dev split by passage.

| set | items | note |
|---|---|---|
| LogiQA 2.0 | 250 | |
| AR-LSAT | 247 | 3 short |
| BBH logical deduction | 172 | 78 short after exclusions |
| ReClor train | 250 | |

- Deduplicated against every earlier split and manifest (exact, plus word-8-gram Jaccard ≥ .5), whole passage groups excluded.
- Replication is not limited: 4 sets and 713 blind items.

**Fresh synthetic** (`fresh_synth.jsonl`): 4 families × lengths 4/8/12/16 × 100 = 1,600 instances, 1,304 blind.

- Generated from new seeds of the unchanged Phase H generator.
- Disjoint from G2 and Phase H by problem text and by both worlds' trajectories.
- Each instance keeps world B (a minimal upstream change that changes the answer) and an alternate wording (other template, same answer). Both are solver-verified.

**Discovery panel** (`discovery_{m}.jsonl`): 1,860 items per model, built from existing traces with no outcome filtering.

- 15 natural sets × up to 100 items (AIME has 60), plus H2 4 families × 4 lengths × 25.
- Second seed on a fixed 20% subset (378 items); native middle writer on a 25% subset (221 items).
- 20% dev split by group.
- J0 validation uses a ~5% hash subset that is excluded from J1–J5 statistics.

## Sampling

- New traces: T = .6, top-p = .95.
- Writer seed 12101 (sampler seed keyed by question, shared across depths).
- Suffix seeds 12102/12103 (keyed by question, writer, cut and arm; shared across readers).
- Native templates and effort. Writer cap 16,384 tokens (natural) / 8,192 (synthetic). L1 suffix cap 4,096. L2 suffix cap 2,048.

## Missing data and failure rules

- Correct, wrong, unfinished, invalid, true truncation and missing jobs are reported separately.
- A writer that closed reasoning before the cut carries its natural answer at actual cost (full-policy view). Its prefix never includes a partial final answer.
- No imputation. Questions missing any primary cell are dropped from that statistic, and their counts are reported.
- For resource-limited runs, the primary test uses the last balanced blind block locked before outcome inspection. There is no optional stopping by significance.

## Inference

- Equal weight per dataset, or per family × length cell.
- Repeated observations are averaged within the base question.
- Joint cluster bootstrap: passages or synthetic base instances resampled within strata with all conditions intact. 10,000 draws, seed 417.
- Percentile intervals; centered two-sided plus-one p-values.
- Secondary grids use BH within each lane.
- Reported for every test: paired n, exclusions, raw and adjusted p, CIs and denominators. Projected precision comes from dev variance.

## Planned secondary analyses

All exploratory:

- **I-repair 1–4.**
- **J1 token scoring.** Signed and absolute Δlog p, JS, flips, entropy, top-2 gap and EOS mass, per writer and averaged at equal writer weight.
- **J2 state motion.**
- **J3 localization.** Development-frozen quartile thresholds and the four motion × JS quadrants.
- **J4 logit lens and gap decomposition** (exact only where verified).
- **J5 shared PCA.**
- **K1–K3 cache interventions.** For TML: KV-only and KV+conv-state arms.
- **L1 additional endpoints and decomposition.**
- **L2 secondary outcomes.**
- **L3,** only if budget remains after the primaries.
