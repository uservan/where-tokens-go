# P3 operational definitions (lane PC), frozen before any P3 intervention outcome

Written 2027-01-01 before any P3 arm was run on any item. Code: `src/p3_graph.py` (graph, spans, matching, calipers),
`src/p3_run.py` (arms), `src/p3_kv.py` (adapter over `src/p0_backend.py`), `src/p3_stats.py` (analysis),
`tests/test_p3.py`. The primary definition is lane PA's `results/phase_p/primary_parts/CONTRACT.md` (P3); this file only
adds the operational detail it delegates to lane PC.

## Items and prefix
- O1 ledger f9093b4250e423cf (`outputs/phase_o/manifest/o1_ledger.jsonl`). Primary: `kind == synthetic`, `split == blind`,
  both worlds (A = `anchor`, B = `cf_anchor` + `worlds.B`). Natural replication: arithmetic anchors (asdiv, svamp,
  mawps) whose operands are grounded uniquely. Dev = calibration + exploratory; pilot = integrity checks only.
- Prefix ids = the O2 pre cut: `prompt_ids(prompt_text)` (chat template + native thinking header; Ouro opens
  `<think>\n` explicitly, as O2/O3/N5) + `enc(derivation)` + `enc(sep + cue)`, pieces tokenized separately. Query = the
  last cue token; cached history = ids[:-1]. Candidates `" " + value + terminator` vs `" " + foil + terminator`.
- Depth: native D (Dory 4, Ouro 4), B = 1, HF fp32 (`p0_backend.Backend`). TML: no validated intervention path ->
  `P3-tml` unavailable.

## Dependency graph of the next update (state s+1; s = anchor.step_index)
| family | operator parent (prompt) | state parent |
|---|---|---|
| bool | text of line `Rule s+1:` (without the label and final period) | truth word of the previous variable (initial fact or derivation line s) |
| modaff | expression `(a * x + b) mod 97` of line `Step s+1:` | value after step s |
| pointer | table line `<state s> -> <state s+1>` | key after s arrows |
| swap | operands `box p and box q` of line `Step s+1:` | full box list after step s (initial sentence when s = 0) |
| natural arithmetic | - | every operand of `anchor.expr`, at its unique mention in question / derivation results |

Roles: `parent`; `earlier_result` (earlier verified states, not parents); `same_type` (operators of other steps; other
numbers for natural); `alternative` (spans containing the value / foil / locked alternative string outside the
parents: never controls); `overlap` (shares a token with a parent: never a control); `irrelevant_input` (instruction
sentence; negative arm only). Exact token spans = every token whose decoded character range overlaps the span's
character range (all subword pieces); decoded text is verified to contain the span.

## Matched controls
- Per parent component: candidates of the same type (state / operator / number) with role `earlier_result` or
  `same_type`, in the same prefix.
- Covariates: visible token count (`|n_c - n_t|`), recency (`|log((r_c + 1) / (r_t + 1))|`, r = tokens from the span's
  last token to the query), baseline salience (`|log(s_c / s_t)|`, s = mean over the span's tokens, core layers and
  passes 2..D of (|K_p - K_1| / |K_p| + |V_p - V_1| / |V_p|) / 2 on the native cache: the size of the rollback itself).
- Calipers per type and covariate = dev q90 of the absolute difference to the nearest same-type candidate on that
  covariate alone (ntok rounded up), per model: `results/phase_p/p3/calipers_<model>.json`, written once from
  the dev salience pass (native only, no outcome) and committed before any blind arm.
- Admissible candidates pass every caliper; ranked by the sum of caliper-scaled distances (ties: sha256 of uid + span);
  control set j = the j-th admissible candidate of every component; up to 5 sets; units with 0 sets leave the primary
  contrast only (count reported).

## Arms (all on independent deep copies of the native prefix cache; edits = p0_backend EditOps, immutable donor)
native_D, native_S, identity (k = D through the same path), rel_{K,V,KV}, ctl{j}_{K,V,KV}, per-component
relc_<comp>_KV / ctlc{j}_<comp>_KV, neg_instr_KV, and for aligned synthetic worlds (same length, same parent token
positions) cf_state / cf_op / cf_ctl0 (every pass of the stored K/V at those slots <- the other world's native cache;
cf_op carries identical rule text computed in the other context: label-unchanged negative).

## Analysis (src/p3_stats.py)
Primary per model: mean over bases (worlds averaged) of mean_j margin(ctl{j}_KV) - margin(rel_KV), cells weighted
1/16, cluster bootstrap over bases (10,000 draws, seed 417), two-sided centered plus-one p. Secondary (BH within
lane): K / V versions, relevant / control vs native, first-diverging-token version, per component, negatives,
donors, D - S, natural replication by dataset.
