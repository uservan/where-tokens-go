# Phase P frozen test definitions (lane PA, 2027-01-01)

This file was committed before any Phase P intervention outcome on any P item. Lane PA has not inspected any
P1–P5 intervention outcome on N3, O1 or natural items. Phase JKL K1/K2/K3 ran related KV swaps on DIFFERENT items:
the JKL discovery traces and L2 items. Those results were inspected in JKL. Any P analysis of those earlier items
would be exploratory.

## P0 gates (src/p0_validate.py `GATES`, frozen)

Each gate is computed per model x depth over 100 excluded N1 prefixes (all five length bins, up to 8k generated
tokens).

**Readout gates** (required for every (model, depth) used in scoring):
- greedy agreement pooled over positions >= .99 vs the native reference;
- median of per-prefix median |emitted-token log p error| <= .02;
- cached branch vs full forward: median <= .02 and max <= .1;
- repeat exactly 0.

**Intervention gates** (Dory and Ouro HF fp32, B = 1):
- identity exactly 0: k = D rollback for kv / k / v, single-pass self copy, read-override self and Q-swap self;
- empty-set mask exactly 0;
- slots changed == slots requested;
- restore and no alias exactly 0;
- future invariance <= 1e-4;
- prefix property (deep-run pass <= S history == native depth-S history, non-coda) <= 1e-5;
- edited incremental vs edited one-forward <= max(1e-3, 3 x the native floor of the same comparison);
- positive control: k = 1 changes the query distribution (JS > 1e-6) on >= 50% of prefixes.

**Readout-only for TML.** It uses native SGLang with the same readout gates, comparing a new scoring rep against N1
rep a. It has no intervention gate, so TML primaries are unavailable.

Batched edit rows are not validated by P0. All P edits run at B = 1.

## P1–P5 definitions

- The primary definitions of P1 and P3 are in `results/phase_p/primary_parts/CONTRACT.md`.
- Secondary definitions follow the plan text of docs/phase-p-kv-information-flow.md (sections P1–P5) verbatim.
- Lanes PB and PC may add operational detail: calipers, spans, layers. They must commit it in their own
  `p<k>/FROZEN.md` before their blind blocks run.

## ID sets

- `results/phase_p/manifest/p_ids_manifest.json` lists counts and hashes only. The private ID rows are in
  `outputs/phase_p/manifest/p_ids.jsonl`.
- **Discovery:** the N3 400 bases x worlds A/B. N3 already inspected native readouts of these items, so their native
  results are not new. Interventions on them are new, but they count as discovery, not confirmation.
- **Replication:** O1 synthetic blind (1,048 bases x 2 worlds), O1 natural blind (173), and O1 dev as dev.
- Blocks are formed per stratum in ascending ledger `hash` with ranks [0, 10), [10, 35) and [35, 85), and the rest
  in further 50-blocks.
- P5 uses the frozen `sub25` subset. P4 uses up to 25 per stratum in hash order.
