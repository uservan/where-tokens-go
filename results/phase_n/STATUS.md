# Phase N status — 2026-12-31 04:19 EST

Plan: docs/phase-n-cross-model-evidence.md. Lane files: script/lanes_n.json, script/lanes_n1.json, script/lanes_n2.json, script/lanes_n4.json, script/lanes_n5.json. Lanes (46): 3 completed, 4 held, 35 queued, 4 running.

**Budget (first wave from 2026-12-31T03:53:45).** Allocated GPU-hours of every wtg_i_* holder since then (sacct, clipped to the window): **1.7 / 96**. These hours include idle holders, which are kept queued and running on purpose (user instruction), and the Phase I / J-L / M lanes that share them. Active Phase N runner GPU-hours: 0.8 (N5 0.2; reserve 38.4). Details: [costs.csv](costs.csv).

Status meanings: completed = every task exited 0 ('[i] TAG all done'); running = live Slurm step; incomplete = failed tasks, relaunched and resumed by key; quarantined = launched 6 times; held = not released; queued = waiting for dependencies or a GPU. Queued work is never reported as complete.

| lane | file | group | status | Slurm job | launches | started | after | failed task exits | last progress |
|---|---|---|---|---|---|---|---|---|---|
| n1_srv_dory_p1 | lanes_n1.json | n1 | completed | 4488430 | 1 | 12-31 04:09 |  |  | [n1 score dory p1 b] done 100/100 failed=0 gpu_hours=0.01 |
| n1_srv_dory_p2 | lanes_n1.json | n1 | completed | 4491372 | 1 | 12-31 04:09 |  |  | [n1 score dory p2 b] done 100/100 failed=0 gpu_hours=0.01 |
| n1_srv_dory_p4 | lanes_n1.json | n1 | running | 4493787 | 1 | 12-31 04:09 |  |  | [n1 gen dory p4] todo=152 |
| n1_srv_tml_p1 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_srv_tml_p3 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_srv_tml_p5 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_gen_ouro_p1 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_gen_ouro_p2 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_gen_ouro_p3 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_gen_ouro_p4 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_hf_dory_p1 | lanes_n1.json | n1 | running | 4488676 | 1 | 12-31 04:16 | n1_srv_dory_p1 |  | [n1 hf dory p1] 4096-8192 n=5051 greedy=0.9867 ident=0.0 16.8s |
| n1_hf_dory_p2 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_dory_p2 |  |  |
| n1_hf_dory_p4 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_dory_p4 |  |  |
| n1_hf_ouro_p1 | lanes_n1.json | n1 | queued |  |  |  | n1_gen_ouro_p1 |  |  |
| n1_hf_ouro_p2 | lanes_n1.json | n1 | queued |  |  |  | n1_gen_ouro_p2 |  |  |
| n1_hf_ouro_p3 | lanes_n1.json | n1 | queued |  |  |  | n1_gen_ouro_p3 |  |  |
| n1_hf_ouro_p4 | lanes_n1.json | n1 | queued |  |  |  | n1_gen_ouro_p4 |  |  |
| n1_hf_tml_p1_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p1 |  |  |
| n1_hf_tml_p3_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p3 |  |  |
| n1_hf_tml_p5_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p5 |  |  |
| n2w_dory1 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2w_dory4 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2c_dory1 | lanes_n2.json | n2 | queued |  |  |  | n2w_dory1,n2w_dory4 |  |  |
| n2c_dory4 | lanes_n2.json | n2 | queued |  |  |  | n2w_dory1,n2w_dory4 |  |  |
| n2m_dory2 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2s_dory1 | lanes_n2.json | n2 | queued |  |  |  | n2w_dory1 |  |  |
| n2s_dory4 | lanes_n2.json | n2 | queued |  |  |  | n2w_dory4 |  |  |
| n2w_tml1 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2w_tml5 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2c_tml1 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml1,n2w_tml5 |  |  |
| n2c_tml5 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml1,n2w_tml5 |  |  |
| n2m_tml3 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2s_tml1 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml1 |  |  |
| n2s_tml5 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml5 |  |  |
| n2w_ouro1 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2w_ouro4 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2c_ouro1 | lanes_n2.json | n2 | queued |  |  |  | n2w_ouro1,n2w_ouro4 |  |  |
| n2c_ouro4 | lanes_n2.json | n2 | queued |  |  |  | n2w_ouro1,n2w_ouro4 |  |  |
| n2w2_ouro1 | lanes_n2.json | n2 | held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check) |  |  |  | n2c_ouro1,n2c_ouro4 |  |  |
| n2w2_ouro4 | lanes_n2.json | n2 | held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check) |  |  |  | n2c_ouro1,n2c_ouro4 |  |  |
| n4_dev_main | lanes_n4.json | n4 | running | 4488430 | 1 | 12-31 04:15 |  | n4_run.py:1x2 | [n4 qwen3] done 6 new texts in 0.6 min |
| n4_dev_ouro | lanes_n4.json | n4 | queued |  |  |  |  |  |  |
| n4_syn_main | lanes_n4.json | n4 | held (released after the dev gates pass) |  |  |  | n4_dev_main |  |  |
| n4_syn_ouro | lanes_n4.json | n4 | held (released after the dev gates pass) |  |  |  | n4_dev_ouro |  |  |
| n5_bench_dory | lanes_n5.json | n5 | completed | 4488430 | 1 | 12-31 04:07 |  |  |  |
| n5_bench_ouro | lanes_n5.json | n5 | running | 4491372 | 3 | 12-31 04:16 |  | n5_bench.py:1x7 |  |

## Outputs (unique keys under outputs/phase_n; ids and text stay private)

| file | keys | target | pending keys |
|---|---|---|---|
| n1/gen/dory_p1.jsonl | 160 |  |  |
| n1/gen/dory_p2.jsonl | 160 |  |  |
| n1/gen/dory_p4.jsonl | 106 |  |  |
| n1/hf/dory_p1_fp32/index.jsonl | 6 |  |  |
| n1/prefixes/dory_p1.jsonl | 100 |  |  |
| n1/prefixes/dory_p2.jsonl | 100 |  |  |
| n1/ref/dory_p1_a/index.jsonl | 100 |  |  |
| n1/ref/dory_p1_b/index.jsonl | 100 |  |  |
| n1/ref/dory_p2_a/index.jsonl | 100 |  |  |
| n1/ref/dory_p2_b/index.jsonl | 100 |  |  |
| n2/pilot_items.jsonl | 0 |  |  |
| n4/panel_phase_m_dev.jsonl | 0 |  |  |
| n4/panel_phase_n_syn.jsonl | 0 |  |  |
| n4/phase_m_dev/qwen3/index.jsonl | 6 |  |  |

## Allocations since the Phase N start (sacct, real job IDs)

| job | name | state | node | GPUs | hours in window | GPU-h | CPU-h |
|---|---|---|---|---|---|---|---|
| 4488430 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 0.425 | 0.425 | 5.101 |
| 4488676 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 0.425 | 0.425 | 5.101 |
| 4491372 | wtg_i_h200x1 | RUNNING | aisciit04 | 1 | 0.425 | 0.425 | 5.101 |
| 4493787 | wtg_i_h100x1 | RUNNING | gput073 | 1 | 0.425 | 0.425 | 3.401 |
| 4505076 | wtgn_report | RUNNING | compt312 | 0 | 0.001 | 0.0 | 0.002 |

## Outstanding lanes and exact resume commands

Every runner skips keys already written. `bash script/phase_n.sh resume` checks that the shared dispatcher and the reporter are queued; the dispatcher relaunches the lanes below (holders stay queued):

- `n1_srv_dory_p4` (running): `bash script/run_i.sh {gpu} {port} dory 4 n1_srv_dory_p4 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`
- `n1_srv_tml_p1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n1_srv_tml_p1 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`
- `n1_srv_tml_p3` (queued): `bash script/run_i.sh {gpu} {port} tml 3 n1_srv_tml_p3 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`
- `n1_srv_tml_p5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 n1_srv_tml_p5 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`
- `n1_gen_ouro_p1` (queued): `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p1 'n1_ouro_gen.py --depth 1 --limit 8' 'n1_ouro_gen.py --depth 1'`
- `n1_gen_ouro_p2` (queued): `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p2 'n1_ouro_gen.py --depth 2 --limit 8' 'n1_ouro_gen.py --depth 2'`
- `n1_gen_ouro_p3` (queued): `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p3 'n1_ouro_gen.py --depth 3 --limit 8' 'n1_ouro_gen.py --depth 3'`
- `n1_gen_ouro_p4` (queued): `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p4 'n1_ouro_gen.py --depth 4 --limit 8' 'n1_ouro_gen.py --depth 4'`
- `n1_hf_dory_p1` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_hf_dory_p1 'n1_hf.py --model dory --depth 1 --limit 4' 'n1_hf.py --model dory --depth 1'`
- `n1_hf_dory_p2` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_hf_dory_p2 'n1_hf.py --model dory --depth 2 --limit 4' 'n1_hf.py --model dory --depth 2'`
- `n1_hf_dory_p4` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_hf_dory_p4 'n1_hf.py --model dory --depth 4 --limit 4' 'n1_hf.py --model dory --depth 4'`
- `n1_hf_ouro_p1` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p1 'n1_hf.py --model ouro --depth 1 --limit 4' 'n1_hf.py --model ouro --depth 1'`
- `n1_hf_ouro_p2` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p2 'n1_hf.py --model ouro --depth 2 --limit 4' 'n1_hf.py --model ouro --depth 2'`
- `n1_hf_ouro_p3` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p3 'n1_hf.py --model ouro --depth 3 --limit 4' 'n1_hf.py --model ouro --depth 3'`
- `n1_hf_ouro_p4` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p4 'n1_hf.py --model ouro --depth 4 --limit 4' 'n1_hf.py --model ouro --depth 4'`
- `n1_hf_tml_p1_bf16` (queued): `bash script/run_hf.sh {gpu} n1_hf_tml_p1_bf16 'n1_hf.py --model tml --depth 1 --limit 4' 'n1_hf.py --model tml --depth 1'`
- `n1_hf_tml_p3_bf16` (queued): `bash script/run_hf.sh {gpu} n1_hf_tml_p3_bf16 'n1_hf.py --model tml --depth 3 --limit 4' 'n1_hf.py --model tml --depth 3'`
- `n1_hf_tml_p5_bf16` (queued): `bash script/run_hf.sh {gpu} n1_hf_tml_p5_bf16 'n1_hf.py --model tml --depth 5 --limit 4' 'n1_hf.py --model tml --depth 5'`
- `n2w_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 n2w_dory1 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`
- `n2w_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 n2w_dory4 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`
- `n2c_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 n2c_dory1 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`
- `n2c_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 n2c_dory4 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`
- `n2m_dory2` (queued): `bash script/run_i.sh {gpu} {port} dory 2 n2m_dory2 'n2_gen.py --task w --set nat --sub20'`
- `n2s_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 n2s_dory1 'n2_gen.py --task w --set syn'`
- `n2s_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 n2s_dory4 'n2_gen.py --task w --set syn'`
- `n2w_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n2w_tml1 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`
- `n2w_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 n2w_tml5 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`
- `n2c_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n2c_tml1 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`
- `n2c_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 n2c_tml5 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`
- `n2m_tml3` (queued): `bash script/run_i.sh {gpu} {port} tml 3 n2m_tml3 'n2_gen.py --task w --set nat --sub20'`
- `n2s_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n2s_tml1 'n2_gen.py --task w --set syn'`
- `n2s_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 n2s_tml5 'n2_gen.py --task w --set syn'`
- `n2w_ouro1` (queued): `bash script/run_hf_ouro.sh {gpu} n2w_ouro1 'n2_ouro.py --task w --depth 1 --set pilot' 'n2_ouro.py --task w --depth 1 --set nat --per 10'`
- `n2w_ouro4` (queued): `bash script/run_hf_ouro.sh {gpu} n2w_ouro4 'n2_ouro.py --task w --depth 4 --set pilot' 'n2_ouro.py --task w --depth 4 --set nat --per 10'`
- `n2c_ouro1` (queued): `bash script/run_hf_ouro.sh {gpu} n2c_ouro1 'n2_ouro.py --task c --depth 1 --per 10'`
- `n2c_ouro4` (queued): `bash script/run_hf_ouro.sh {gpu} n2c_ouro4 'n2_ouro.py --task c --depth 4 --per 10'`
- `n2w2_ouro1` (held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check)): `bash script/run_hf_ouro.sh {gpu} n2w2_ouro1 'n2_ouro.py --task w --depth 1 --set nat --per 25' 'n2_ouro.py --task c --depth 1 --per 25'`
- `n2w2_ouro4` (held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check)): `bash script/run_hf_ouro.sh {gpu} n2w2_ouro4 'n2_ouro.py --task w --depth 4 --set nat --per 25' 'n2_ouro.py --task c --depth 4 --per 25'`
- `n4_dev_main` (running): `bash script/run_hf.sh {gpu} n4_dev_main 'n4_run.py --model qwen3 --task gate --n_gate 6' 'n4_run.py --model qwen3 --task run --limit 6' 'n4_run.py --model qwen3 --task run' 'n4_run.py --model olmo2 --task gate --n_gate 6' 'n4_run.py --model olmo2 --task run' 'n4_run.py --model dory --task gate --n_gate 6' 'n4_run.py --model dory --task run' 'n4_run.py --model phi4m --task gate --n_gate 6' 'n4_run.py --model phi4m --task run'`
- `n4_dev_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} n4_dev_ouro 'n4_run.py --model ouro --task gate --n_gate 6' 'n4_run.py --model ouro --task run'`
- `n4_syn_main` (held (released after the dev gates pass)): `bash script/run_hf.sh {gpu} n4_syn_main 'n4_run.py --model qwen3 --task run --source phase_n_syn' 'n4_run.py --model olmo2 --task run --source phase_n_syn' 'n4_run.py --model dory --task run --source phase_n_syn' 'n4_run.py --model phi4m --task run --source phase_n_syn'`
- `n4_syn_ouro` (held (released after the dev gates pass)): `bash script/run_hf_ouro.sh {gpu} n4_syn_ouro 'n4_run.py --model ouro --task run --source phase_n_syn'`
- `n5_bench_ouro` (running): `bash script/run_hf_ouro.sh {gpu} n5_bench_ouro 'n5_bench.py --model ouro'`

## Live queue

```
4491374 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4495595 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4 
4496750 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498484 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498655 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498711 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501256 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501259 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4505062 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488430 wtg_i_h200x1 RUNNING 14:19:08 9:40:52 gres/gpu:1 aisciit03
4488676 wtg_i_h200x1 RUNNING 14:19:08 9:40:52 gres/gpu:1 aisciit03
4491372 wtg_i_h200x1 RUNNING 38:05 23:21:55 gres/gpu:1 aisciit04
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4505065 wtgi_disp PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4495576 wtgjkl_report PENDING 0:00 1-12:00:00 N/A 
4495575 wtgi_disp RUNNING 4:10:23 1-07:49:37 N/A compt266
4496363 wtgm_report RUNNING 2:29:14 1-09:30:46 N/A compt361
4488168 wtgjkl_report RUNNING 1-11:20:03 39:57 N/A compt336
4505076 wtgn_report RUNNING 0:02 1-11:59:58 N/A compt312
4484752 cpu-workspace RUNNING 3-17:24:16 6-16:35:44 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4493787 wtg_i_h100x1 RUNNING 1:37:50 22:22:10 gres/gpu:1 gput073
```
