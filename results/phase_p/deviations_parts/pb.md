# Lane PB deviations (P1, P2; timestamped)

- 2027-01-01 17:05 EST: P1/P2 outcomes use lane PA's p0_backend path. Lane PB's own engine (src/p1_engine.py) was
  built first, against tiny fixtures, while P0 was pending. It now serves as the independent cross-check in the gate
  and as the P2 attention recorder. It is never a second source of outcomes.
- 2027-01-01 17:05 EST: Query convention follows CONTRACT.md: the query is the last cue/probe token, and the cue
  (except its last token) is part of the edited history. The plan's "actual next-token JS" is recorded on a separate
  text prefix (ctx, without the cue/probe) under the same edits, because with the cue in the history the query
  predicts the candidate rather than real text.
- 2027-01-01 17:05 EST: N3 candidates carry the common delimiter "." (Phase N3 scored bare values), per the plan's
  "common delimiter". The no-delimiter margin is reported as a sensitivity.
- 2027-01-01 17:05 EST: Previous-pass-only is defined as the lag-1 map (pass p <- p-1 for every p >= 2), not as "only
  the last pass".
- 2027-01-01 17:05 EST: P2 on N3 uses only the counterfactual mid-step cut of each world, to keep 34 arms affordable.
  P1 on N3 uses every pre-mention cut.
- 2027-01-01 17:05 EST: Alternate-world donors (P2) need the two worlds' histories to have identical token and prompt
  lengths. Units that fail this have alt_ok = False and no alt arms. The swap covers core layers only, at every pass
  including pass 1.
- 2027-01-01 17:05 EST: An extra secondary P2 arm, QK1 (query and history keys from pass 1 at one call), was added
  beyond the plan's list.
- 2027-01-01 17:05 EST: P2 attention mass and output norm come from a pass-through wrapper around transformers' sdpa
  function. It is bitwise pass-through (gate) and matches eager attention weights on fixtures within 1e-4.
- 2027-01-01 17:05 EST: TML P1/P2 are unavailable because no TML intervention path passed N1/P0. The TML convolution
  controls were therefore not run.
- 2027-01-01 17:05 EST: Earlier (about 16:50), PA's read-override identity check failed (2e-5 Dory / 4e-6 Ouro), which
  kept intervention_validated False. Lane PB does not use read overrides. Lane PB still waited for PA's verdict, which
  passed at 16:53 for dory 1/4 and ouro 1/3/4.
- 2027-01-01 17:35 EST: Ouro thinking header (raised by lane PC). Lane PB never calls `p0_backend.Backend.prompt_ids`.
  p1_common.Builder builds O1 prompts as chat template + enc("<think>\n") for Ouro ("" for Dory). This is the O2
  convention (o3_backend.OuroEngine.prompt_ids), asserted token-for-token against o3_common.o2_branches by
  tests/test_p1.py::test_builder_o1_matches_o2 in envs/ouro. N3 prompts follow n3_run exactly: template string +
  "<think>\n", tokenized jointly (test_builder_n3_matches_n3_pieces). Prefill, edits and scoring still go through
  p0_backend (Backend.prefill/branch on these ids).
- 2027-01-01 17:45 EST: Pilot (excluded rows) found identity arms with js_q about 1e-8 while their margins were
  bitwise equal. The cause was float32 round-off in the JS formula (log(exp(lp)) != lp). js() now returns exactly 0
  for identical inputs and otherwise computes in float64 (test_js_identity_exact). The fix landed before any blind
  lane started. Pilot JS fields predate it. Pilot rows are excluded from all analyses.
- 2027-01-01 17:45 EST: Throughput telemetry (gate/pilot): about 0.22 s per arm and about 3.2 s per P1 cut (11 arms +
  native S + actual next-token prefix). Forecast: O1 blind P1 about 2.1 GPU-h per model; N3 P1 about 7.5 GPU-h per
  model (2 shards); P2 about 3x P1 per cut. Telemetry only, no budget hold.
