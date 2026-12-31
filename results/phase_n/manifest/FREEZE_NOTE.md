# Phase N panel freeze note (lane C)

Frozen 2026-12-31 (synthetic 2026-12-31T04:08:02-0500, natural 2026-12-31T04:10:49-0500, ledger 2026-12-31T04:11:07-0500), before any Phase N prediction or outcome existed for these items. Code: src/n_panel.py, src/n_panel_verify.py (tests/test_n2.py). Private manifests: outputs/phase_n/manifest/.

| file | sha256[:16] |
|---|---|
| n_synth.jsonl | bf28d08ff1b10c7d |
| n_natural.jsonl | 8ae7684a2f96736d |
| n_natural_stress.jsonl | e6f1ecfe41d7abf9 |
| ledger.jsonl | 1b548f10636380f0 |

## Synthetic

960 = 4 H2 families x lengths 4/8/12/16 x 60 base instances (seed range [900001, 901008]); all intermediate states of both worlds re-derived from text by an independent simulator; world B = counterfactual (midpoint and answer changed) for every base. dev 187 / blind 773 (grouped by base); sub20 192. Rejections: {'shortcut_or_degenerate': 1441, 'no_change': 467}. No overlap with G2/H/JKL/M7 problems or trajectories.

## Natural

| set | domain | role | pool | eligible | selected | deficit | dev | blind | sub20 | splits |
|---|---|---|---|---|---|---|---|---|---|---|
| logiqa2 | logic | primary | 3141 | 2388 | 100 | 0 | 18 | 82 | 17 | {'test': 98, 'dev': 2} |
| reclor | logic | primary | 500 | 0 | 0 | 100 | 0 | 0 | 0 | {} |
| logiqa1 | logic | fallback | 1302 | 682 | 100 | 0 | 24 | 76 | 18 | {'test': 44, 'validation': 56} |
| arc | science | primary | 1471 | 1065 | 100 | 0 | 12 | 88 | 17 | {'test': 100} |
| obqa | science | primary | 1000 | 596 | 100 | 0 | 13 | 87 | 26 | {'test': 98, 'validation': 2} |
| gpqa | science | primary | 198 | 0 | 0 | 100 | 0 | 0 | 0 | {} |
| sciq | science | fallback | 2000 | 1999 | 100 | 0 | 16 | 84 | 23 | {'test': 100} |
| gsm8k | arithmetic | primary | 1319 | 0 | 0 | 100 | 0 | 0 | 0 | {} |
| svamp | arithmetic | primary | 300 | 176 | 100 | 0 | 21 | 79 | 16 | {'test': 100} |
| asdiv | arithmetic | fallback | 2167 | 2144 | 100 | 0 | 24 | 76 | 20 | {'validation': 100} |
| mmlupro | general | primary | 12032 | 10383 | 100 | 0 | 22 | 78 | 16 | {'test': 100} |

Stress sets (training splits, never pooled with primaries): reclor_train 100, gsm8k_train 100, svamp_train 100

Fallback decisions (from availability only):

- logic: logiqa1 USED (1/2 full sets before; selected 100)
- logic: arlsat not used (2/2 full sets)
- science: sciq USED (2/3 full sets before; selected 100)
- science: arc_easy not used (3/3 full sets)
- arithmetic: asdiv USED (1/2 full sets before; selected 100)
- arithmetic: mawps not used (2/2 full sets)
- general: csqa not used (1/1 full sets)
- general: piqa not used (1/1 full sets)

Transfer limited: False (8 natural sets, domains ['arithmetic', 'general', 'logic', 'science']). Prior items checked: 17118 (+2551 prior gsm8k/mmlupro/gpqa qids found in outputs).
Primary-set shortfalls: reclor (validation fully used by G1/H6), gpqa (diamond fully used; main/extended gated and not local), gsm8k (test fully used in Phases D/F/I). Replaced by the preordered fallbacks logiqa1, sciq, asdiv.
