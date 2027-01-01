# Lane PB frozen definitions for P1 and P2 (2027-01-01, before any P1/P2 intervention outcome)

This file was committed together with src/p1_*.py, src/p2_*.py, tests/test_p1.py, tests/test_p2.py, src/p1_stats.py
and src/p2_stats.py, before any P1/P2 lane ran on a GPU. Lane PB has inspected no P1/P2 intervention outcome on N3,
O1 or natural items. The only numbers seen come from tiny random-weight fixtures. The N3 native D and S readouts
(Phase N3) were inspected in Phase N, so the N3 "D minus S" rows are not new discoveries. Any analysis not listed
here is exploratory.

## Path
- All outcomes use lane PA's `src/p0_backend.py` (Backend.prefill / rolled / branch / next_dist, rollback_ops,
  prev_pass_ops, single_pass_ops, EditOp, QSwap). They run at B = 1, in fp32 HF, at depths Dory 1/4 and Ouro 1/4, plus
  Ouro 3 as a secondary depth.
- They run only when `p0_backend.intervention_ok(m, D)` is true and lane PB's gate has passed
  (`outputs/phase_p/pb/gate/{m}_d{D}.json`).
- TML is `unavailable`: it has no validated intervention path.
- Lane PB's engine (src/p1_engine.py) has two roles:
  - an independent second implementation, used in the gate;
  - a pass-through attention recorder for P2. Pass-through is bitwise, checked in the gate, and the recorded mass
    equals eager attention weights on the fixtures.

## Items and prefixes
- **O1** (primary population for P1-{m}): the frozen ledger's `o1_ledger.jsonl` blind synthetic rows (1,048 bases),
  worlds A and B. The prefix is the template, then the thinking header, then derivation + sep + cue, exactly as O2
  builds it (see tests/test_p1.py::test_builder_o1_matches_o2). The query is the last cue token. The candidates are
  `" " + value + terminator` vs `" " + foil + terminator`.
  - Secondary populations: O1 dev synthetic, and O1 natural (blind + dev, reported by dataset).
  - Pilot rows (8 per stratum) are excluded and used only for throughput.
- **N3 discovery**: the 400 bases from n3_run.items(), worlds A and B, pre-mention cut i for every update i = 1..L.
  - The prefix is N3's canonical text through tail(i-1) plus the N3 probe. The query is the last probe token.
  - The candidates are `" " + s_i + "."` (correct) vs `" " + other-world s_i + "."` (foil). `" " + s_{i-1} + "."` is
    recorded but not scored.
  - Cuts whose next value is already visible in the reasoning are dropped (N3 rule). Ties between correct and foil
    are dropped.
- **Actual next-token JS / log p**: the same arm edits applied to the text prefix ctx (history ctx[:-1], query ctx[-1]).
  The next token is the real continuation (N3: the first token of mention-prefix(i); O1: the first cue token).

## P1 arms (depth D)
| arm | definition |
|---|---|
| native | the unedited D reader |
| k = 1..D | passes 2..D read the native pass min(p, k) K and V, at every core layer and every history position. k = D is the identity through the same path and must be exactly 0 |
| prev | pass p reads pass p-1 (p >= 2) |
| q_only, r_only | k = 1 on the prompt slots (template and question), or on the reasoning slots (derivation, sep and cue except its last token) |
| S | native depth-S reader on the same ids |

Prelude and coda (Dory input and output layers) and the query's own K/V are never edited.

## P1 primary
- The contract is results/phase_p/primary_parts/CONTRACT.md: native D minus k = 1, pre-mention margin, O1 blind
  synthetic.
- Average worlds within each base; a base needs both worlds. Weight family x length equally (16 cells).
- Bootstrap: i_boot.Joint over bases within cell, 10,000 draws, seed 417, one draw matrix shared by every arm.
- Status is `available` only when every blind base has both worlds; otherwise it is `interim`.

## P1 secondary (BH within lane PB)
- Contrasts: native - k (k = 2..D), native - prev, native - q_only, native - r_only, D - S, k1 - S.
- Measures for each contrast:
  - margin, first-diverging-token margin, per-token margin and no-delimiter margin;
  - margin on the length-matched subset;
  - win rate, with ties counted as 1/2;
  - change in log p of the actual next token.
- Also reported: the level of each arm, JS at the query and actual next-token JS.

## P2 arms (depth D, same cuts; on N3 only the counterfactual mid-step cut of both worlds)
- **Global** (every core layer, passes 2..D, all history slots):
  - K only, V only or KV, from pass 1 (g_K1 / g_V1 / g_KV1);
  - adjacent donor, pass p <- p-1 (g_*adj);
  - matched alternate world (g_*alt): the same pass, taken from the other world's native history at every core layer
    and pass. Alt arms run only when both worlds have the same history length and prompt length (`alt_ok`).
- **Local**: one call at (site layer, pass D). Site layers are frozen as first / mid / last core layer:
  Dory 8 / 17 / 27, Ouro 0 / 23 / 47. The arms at each site are:
  - K1, V1 and KV1 (history K/V of that call <- pass 1);
  - KVid (must be exactly 0) and KVadj (from pass D-1);
  - Q1, the query projection at that call <- pass 1 of the same forward and positions (PA QSwap, before RoPE,
    re-encoded natively). Position-embedding equality is recorded as pe_ok;
  - Qid (must be exactly 0) and Qadj (from pass D-1);
  - QK1, Q and the history K both from pass 1 (secondary).
- **Measures**:
  - margin, win and JS at the query;
  - attention at the query row on the verified dependencies (the question line of this update and the written
    previous state, exact token spans), on question / reasoning, and the attention output norm. These are taken at
    pass D, averaged over passes 2..D, at pass 1, and at each site layer at pass D.
- **Contrasts** (p2_stats):
  - native - arm;
  - the 2x2 interaction KV - K - V + native (global, adjacent and local) on margin, win, dependency mass and output
    norm;
  - native dependency mass at pass D minus pass 1.

## Gate (lane PB, excluded items: one O1 pilot cut per stratum x world plus 16 N3 dev bases)
- Identity arms must be exactly 0, repeat must be exactly 0, the storage fingerprint must not change (no alias),
  recorder pass-through must be exactly 0, and pe_ok must hold for every Q arm.
- PA path vs lane PB engine: median <= 1e-4 and max <= 2e-3.
- PA path vs PB in-forward reference (for the native, k1, k2, prev, q_only, r_only, g_K1, g_V1, Q-swap and local arms):
  median <= .002 and p99 <= .02.
