# N5 resume (lane E)

All GPU work runs as dispatcher lanes in script/lanes_n5.json. Every runner resumes by key (outputs/phase_n/n5/<block>_<model>.jsonl), so relaunching a lane only completes the missing items.

**Final state 2027-01-01:** every lane in the table is completed (dev, core, nat, dose, bgate). n5_bench_ouro is held as superseded by n5_det_ouro. The table below is the 2026-12-31 07:10 snapshot. Final verdict: results/phase_n/verdict_parts/n5.md.

| lane | what | state 2026-12-31 07:10 |
|---|---|---|
| n5_det_dory / n5_det_ouro | determinism / integrity gate and dev pilot (M7 dev items) | done, gate pass |
| n5_prefix_dory / n5_prefix_ouro | frozen 64-token prefixes (outputs/phase_n/manifest/n5_prefix_<m>_n.jsonl) | done |
| n5_core_dory_s0 / _s1 | blind core, 767 items (2 shards) | s0 running, s1 queued |
| n5_core_ouro_s0 / _s1 | blind core, first 400 (25 per cell) | queued |
| n5_bgate_dory / n5_bgate_ouro | batched vs B=1 edit gate on dev prefixes | queued |
| n5_nat_dory | natural replication, 40 per set | queued (prio 3) |
| n5_dose_dory | dose block, first 96 of the 25% subset | queued (prio 4) |
| n5_dev_dory / n5_dev_ouro | Phase N dev split pilots (JS-matched random multipliers, dose pilot) | queued (prio 2) |

Analysis (CPU, any time; partial rows are labelled interim):

    PYTHONPATH=src .venv/bin/python src/n5_stats.py && PYTHONPATH=src .venv/bin/python src/n5_fig.py

Not in the first wave (untested): cap 4096 on the frozen 10% (block long), 512-site stress, Ouro dose and natural, and the gradient-subspace experiment. To add one, append a lane, for example:

    bash script/run_hf.sh {gpu} n5_long_dory 'n5_run.py --model dory --task run --block long --split blind'
    bash script/run_hf_ouro.sh {gpu} n5_nat_ouro 'n5_run.py --model ouro --task run --block nat --split blind'

Each needs its plan added in a new dated manifest note before it runs.
