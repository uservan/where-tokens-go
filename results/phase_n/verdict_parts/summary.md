### Bottom line

Phase N replicates a *behavioral* depth effect and does *not* establish a causal mechanism.

**Behavior (N2).** On fresh natural items in four domains, a D-depth writer prefix raises the probability of a correct answer by 1,024 total tokens. It does so in all three independent loop families, and all three survive Holm over the six primaries:

- TML +3.8 pp, Holm p .007;
- Dory +3.7 pp, Holm p .005;
- Ouro +25.7 pp, Holm p .0006. The selection-free block-1 estimate is +18.9 pp, because an incomplete block-2 crossing selected on D-writer closure.

What the benefit looks like:

- It is mostly earlier correct finishes. It fades with budget for TML and Dory and lowers cost to a correct finish by 95–851 tokens.
- It is cross-domain only for Ouro. Dory's benefit sits in science and arithmetic. TML's sits in logic and general and is not stable when logic is left out.

**Intervention (N5).** Rolling back the last-pass update at 32 consecutive early sites is not supported at the confirmatory level:

- Dory: it lengthens the path to a correct finish relative to a norm-matched random edit by +17 tokens [+2.6, +31.2], about 1% of cost. Raw p is .018 but Holm p is .054.
- Ouro: null (+12 [−17, +42]).
- TML: untested, because N1 found no validated TML edit path.

The Dory direction replicates in exploratory secondaries (natural items +26, 128 sites +51). It acts through length, never through wrong answers or collapse. Specificity is still confounded by perturbation strength: rollback moves next-token JS 1.7–2.2x more than random and shrinks the state norm. The norm-preserving and half-strength variants are null.

**Geometry and readout.** Top-K output concentration (N4) also appears in dense models, so it is an output-head property. D reads out upcoming intermediate states better than S on all three models (N3), which is readability, not latent calculation. N6 finds no pre-intervention predictor of where rollback matters.

Behavior and geometry therefore stand as separate observations. The plan's bar for a CoT-shortening mechanism — a direction-specific intervention that changes later cost without generic collapse and transfers to natural items — is not met.

### Untested (cross-lane)

These are untested, not negative:

- TML interventions in N3, N4 and N5 (no validated hookable TML runtime).
- The N5 cap-4096 extension, 512-site stress, Ouro dose and natural replication, the gradient-subspace experiment, and JS-matched random on blind items.
- Ouro N2 control arms, other cuts, mid-depth and synthetic writers.
- N3 on natural traces and at adjacent depths; the N4 matched estimator and LODO.
- Mediation, which is excluded by design.
