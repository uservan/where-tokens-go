# O1 shared question ledger: field schema (lane B)

Consumers: lanes C (O2/O3) and D (O4/O5). Code against this file. Fields are added, never renamed or removed
after the first freeze; `schema_version` is bumped for additive changes.

## Files (private, never committed)

| file | content |
|---|---|
| `outputs/phase_o/manifest/o1_ledger.jsonl` | PRIMARY ledger: fresh natural + fresh synthetic items, splits `pilot` / `dev` / `blind`. Frozen once (write refuses if the file exists). |
| `outputs/phase_o/manifest/o1_pilot.jsonl` | convenience copy of the `split == "pilot"` rows (8 per stratum). Pilot rows are excluded from every analysis. |
| `outputs/phase_o/manifest/o1_ledger_exploratory.jsonl` | historical items (used in F-N) and training splits, same schema, `exploratory` set. Never pooled with primaries. |
| `outputs/phase_o/manifest/o1_funnel.jsonl` | per-candidate eligibility decisions (reason codes). |
| `outputs/phase_o/review/o1_review_queue.jsonl` | private audit review queue (200 blinded natural anchors). |

Committed: `results/phase_o/manifest/o1_manifest.json` (IDs, hashes, counts; no text), `results/phase_o/o1/*.csv`.

Loader: `from o1_common import load_ledger; rows = load_ledger(split="blind", kind="natural")` (PYTHONPATH=src).

## Row fields (one JSON object per base item)

Identity and bookkeeping

| field | type | meaning |
|---|---|---|
| `schema_version` | int | 1 |
| `id` | str | stable ID. Natural `o1-<dataset>-<native_id>`; synthetic `o1s-<family>-<L>-<base>` |
| `hash` | str | `sha256("o1", id)[:16]`, the stable order key (blocks are formed in ascending `hash` within stratum) |
| `kind` | str | `natural` or `synthetic` |
| `dataset` | str | natural: `asdiv`, `svamp`, `mawps`, `bbh_ld`, ... ; synthetic: `h2_<family>_<L>` |
| `domain` | str | `arithmetic`, `logic`, `synthetic` |
| `stratum` | str | pilot/block stratum: natural = dataset; synthetic = `<family>_<L>` |
| `group` | str | split unit: problem group (normalized-problem hash), passage group, or synthetic counterfactual pair base. All rows of a group share the split. |
| `split` | str | `pilot` (8 per stratum, excluded), `dev` (~20%), `blind` (~80%) |
| `rank` | int | 0-based position in ascending `hash` within (stratum, split). Balanced blocks of 10/25/50 = ranks [0,10), [10,35), [35,85)... |
| `sub10`, `sub20`, `sub25` | bool | frozen hash subsets (independent salt, outcome-free) for the O3 4096 repeat (10%), O2/O4 20% checks, O5 25% |
| `source` | str | `<dataset>:<source_split>:<native_id>` |
| `source_split`, `revision` | str | source split and dataset snapshot revision |
| `exploratory` | str or null | null in the primary ledger; `historical` or `training_split` in the exploratory ledger |

Question and grading

| field | type | meaning |
|---|---|---|
| `question` | str | canonical English problem text (no instruction line, no options) |
| `options` | list[str] or null | MC options in canonical order (BBH LD, synthetic); null for numeric |
| `prompt_text` | str | canonical user prompt = instruction + question (+ `(A) ...` option lines). Numeric instruction: `Solve the following problem. Put your final answer as a number in \boxed{}.`; MC: `Answer the following multiple-choice question. Put the letter of your final answer in \boxed{}.` (identical to Phase N) |
| `answer` | str | final answer: number string (numeric) or option letter (MC) |
| `answer_text` | str | numeric value string, or the gold option text (MC) |
| `grader` | dict | `{"type": "numeric", "value": float, "rel_tol": 1e-4}` or `{"type": "mc", "letter": "B", "n_options": 5, "text": ...}` |

Anchor (the single intermediate result; all strings are canonical, plain text)

| field | type | meaning |
|---|---|---|
| `anchor.kind` | str | `arith_equation`, `logic_relation`, `synthetic_midpoint` |
| `anchor.derivation` | str | canonical partial derivation BEFORE the anchor ("" when the anchor is the first step). Ends without trailing whitespace. Contains no later solution text. |
| `anchor.cue` | str | single canonical relation cue that ends immediately before the masked value, e.g. `12 - 5 =`, `After step 4, x =`, `The object that is the leftmost is the`. |
| `anchor.value` | str | masked correct value (as it would be written right after `cue` + one space) |
| `anchor.foil` | str | plausible foil of the same type (O2 competitor; also the value changed in the wrong note) |
| `anchor.terminator` | str | fixed terminator scored after the candidate (e.g. ` rooms.` or `.`); same for value and foil |
| `anchor.statement` | str | full statement with value: `cue + " " + value + terminator` |
| `anchor.masked` | str | `cue + " [MASK]" + terminator` |
| `anchor.unit` | str or null | unit of the quantity (arithmetic); null for logic/synthetic |
| `anchor.unit_source` | str | `reference_text`, `formula_annotation`, `np_heuristic`, `n/a` |
| `anchor.expr` | str or null | arithmetic expression whose value is masked (operands visible in the question or derivation) |
| `anchor.step_index` | int | index of the anchor in the frozen derivation order (0 = first step) |
| `anchor.n_steps` | int | number of steps in the reference derivation |
| `anchor.downstream` | str | canonical text of the next dependent step that uses the anchor (the O2 "after one downstream step" cut appends `" " + downstream` to `statement`) |
| `anchor.next_value` | str | value produced by that downstream step (the O2 NEXT-unmentioned-state target) |
| `anchor.next_is_final` | bool | the downstream step produces the final answer (then the post-downstream cut reveals it) |
| `anchor.provenance` | str | where the anchor comes from (e.g. `svamp Equation post-order node 0`) |
| `anchor.verifier` | str | primary verifier (e.g. `o1_arith.Fraction evaluator + tree dependency`, `o1_logic permutation enumeration + negation contradiction`) |
| `anchor.verified` | bool | primary verification passed (always true in the ledger) |

Prefix helpers for O2 cuts (derived; all concatenations use exactly these strings)

| field | meaning |
|---|---|
| `o2.pre` | `derivation` + sep + `cue` : score `" " + value + terminator` vs `" " + foil + terminator` |
| `o2.post` | `derivation` + sep + `statement` (immediately after first full mention) |
| `o2.down` | `o2.post + " " + downstream` (after one downstream step) |
| `o2.sep` | separator used: `"\n"` if `derivation` is non-empty, else `""` |

Notes for O3/O4 (each a single short sentence; inserted at the same boundary = end of `derivation`)

| field | meaning |
|---|---|
| `notes.correct` | verified intermediate result, e.g. `Note: 12 - 5 = 7 rooms.` |
| `notes.wrong` | same wording, the value replaced by `anchor.foil` |
| `notes.neutral` | matched-length restatement of an already visible fact (from the question) |
| `notes.irrelevant` | true, non-informative fact of the same type, length-matched |
| `notes.len_chars` | dict arm -> character length |
| `note_checks` | dict: `unit`, `syntax`, `plausible`, `no_leak`, `len_ratio_ok` (bool each) + `len_ratio` (max/min chars over the four notes). Every ledger row has all booleans true except `len_ratio_ok`, which is reported, not filtered; tokenizer lengths are checked by C/D per model. |

Synthetic-only fields

| field | meaning |
|---|---|
| `family`, `length`, `template`, `gen_seed` | Phase H generator keys |
| `worlds.A`, `worlds.B` | `{prompt_text, gold, answer, mid, states}`; A is the evaluated question, B the paired counterfactual (changed upstream input, midpoint and answer; same rules and options) |
| `locked.midpoint` | A midpoint (= `anchor.value`) |
| `locked.distractor` | B midpoint (the counterfactual state; = `anchor.foil`) |
| `locked.alternative` | equal-length alternative state (same format, neither A nor B midpoint) |
| `locked.irrelevant_fact` | true, answer-independent fact (Phase G FACTS, closest length) |
| `cf_anchor` | the anchor block for world B (cue/value/foil swapped: value = B midpoint, foil = A midpoint) |

Natural-only fields

| field | meaning |
|---|---|
| `native_id` | source-native ID |
| `audit` | `{label, reason, verifier2}` from the independent second path (o1_audit). Ledger rows are `correct` or `ambiguous` (implicit constant / operand mentioned with two nouns); `unsupported` and `leaking` anchors were excluded before selection. Primary analyses may use all ledger rows; `audit.label == "correct"` is a sensitivity subset. |
| `solver` | BBH LD only: `{n_models, answer_obj}` |

Synthetic extra fields: `gen_index` (seed), `inst` (generator instance), `counterfactual` (`{world, mid_changed, answer_changed, label_changed, mid_step}`).

## Frozen state (2027-01-01)

Ledger frozen once by `src/o1_build.py build`; hashes in `results/phase_o/manifest/o1_manifest.json`
(`ledger_sha`, `pilot_sha`, `exploratory_sha`, `code_sha`). Counts and deficits: `results/phase_o/o1/funnel.csv`.
Natural primary: asdiv 200 (+8 pilot), svamp 5 (+1), mawps 6 (+1), bbh_ld 3 (+2); every other pool is historical,
training-only or has no deterministic anchor (see funnel). Natural transfer is LIMITED (one domain, one dataset with
>= 10 blind items). Synthetic: 16 cells x 75 (+8 pilot).

Conventions for consumers: strata are `stratum`; blocks by `rank` within (stratum, split); pilot rows never enter an
analysis; natural and synthetic rows are never pooled.
