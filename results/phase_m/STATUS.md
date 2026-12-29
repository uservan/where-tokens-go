# Phase M status — 2026-12-29 13:46 EST

Lane files: script/lanes_m.json, script/lanes_m7.json, script/lanes_m_tml.json. Lanes (30): 2 completed, 11 held, 14 queued, 3 running.

Allocated GPU-hours since 2026-12-29T12:00 (sacct, every wtg_i_* holder incl. idle; shared with I/J-L lanes): **46.8**; active Phase M runner GPU-hours: 0.2.

Status meanings: completed = every task exited 0; incomplete = failed tasks, relaunched and resumed by key; quarantined = launched 6 times, needs inspection; queued = waiting for dependencies or a GPU. Queued work is never reported as complete.

| lane | file | group | status | job | launches | started | after | failed task exits | last progress |
|---|---|---|---|---|---|---|---|---|---|
| m_gate_dory | lanes_m.json | m_dory | queued |  |  |  |  |  |  |
| m_gate_ouro | lanes_m.json | m_ouro | queued |  |  |  |  |  |  |
| m1_dory_s0 | lanes_m.json | m_dory | queued |  |  |  | m_gate_dory |  |  |
| m1_dory_s1 | lanes_m.json | m_dory | queued |  |  |  | m_gate_dory |  |  |
| m6_dory | lanes_m.json | m_dory | queued |  |  |  | m_gate_dory |  |  |
| m1_ouro_s0 | lanes_m.json | m_ouro | queued |  |  |  | m_gate_ouro |  |  |
| m1_ouro_s1 | lanes_m.json | m_ouro | queued |  |  |  | m_gate_ouro |  |  |
| m6_ouro | lanes_m.json | m_ouro | queued |  |  |  | m_gate_ouro |  |  |
| m7_w_dory4 | lanes_m7.json | m7 | completed | 4488103 | 1 | 12-29 13:21 |  |  | [m7w dory p4] done 1023/1023 failed=0 gpu_hours=0.19 |
| m7_w_tml5 | lanes_m7.json | m7 | running | 4488080 | 1 | 12-29 13:25 |  |  | [m7w tml p5] 800/1023 failed=0 15.2m |
| m7_det_dory | lanes_m7.json | m7 | completed | 4488103 | 1 | 12-29 13:36 | m7_w_dory4 |  |  |
| m7_B_dory_s0 | lanes_m7.json | m7 | held (rebuilding Dory sites with the committed explicit-answer rule (lane D)) |  |  |  | m7_det_dory |  |  |
| m7_B_dory_s1 | lanes_m7.json | m7 | held (rebuilding Dory sites with the committed explicit-answer rule (lane D)) |  |  |  | m7_det_dory |  |  |
| m7_C_dory | lanes_m7.json | m7 | held (rebuilding Dory sites with the committed explicit-answer rule (lane D)) |  |  |  | m7_det_dory |  |  |
| m7_N_dory | lanes_m7.json | m7 | held (rebuilding Dory sites with the committed explicit-answer rule (lane D)) |  |  |  | m7_det_dory |  |  |
| m7_L_dory | lanes_m7.json | m7 | held (rebuilding Dory sites with the committed explicit-answer rule (lane D)) |  |  |  | m7_det_dory |  |  |
| m7_det_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_w_tml5 |  |  |
| m7_B_tml_s0 | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_B_tml_s1 | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_C_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_N_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_L_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m_j0_tml_fp32 | lanes_m_tml.json | m_tml | running | 4488081 | 1 | 12-29 13:16 |  |  | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| m_tml_det_fp32 | lanes_m_tml.json | m_tml | running | 4488103 | 1 | 12-29 13:42 |  | m_tml_diag.py:1x1 | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| m_tml_det_bf16 | lanes_m_tml.json | m_tml | queued |  |  |  |  |  |  |
| m_tml_det_fp32_det | lanes_m_tml.json | m_tml | queued |  |  |  |  |  |  |
| m_tml_serve1 | lanes_m_tml.json | m_tml | queued |  |  |  |  |  |  |
| m_tml_serve5 | lanes_m_tml.json | m_tml | queued |  |  |  |  |  |  |
| m_tml_det_fp32_nok | lanes_m_tml.json | m_tml | queued |  |  |  |  |  |  |
| m_j0_tml_fp32_nok | lanes_m_tml.json | m_tml | queued |  |  |  |  |  |  |

## Outputs (unique keys under outputs/phase_m)

| file | keys | target |
|---|---|---|
| gen/m7w_dory_p4.jsonl | 1099 |  |
| gen/m7w_tml_p5.jsonl | 921 |  |
| m0/per_trace_dory.jsonl | 3538 |  |
| m0/per_trace_ouro.jsonl | 1340 |  |
| m0/per_trace_tml.jsonl | 3538 |  |
| manifest/m1_panel_dory.jsonl | 0 |  |
| manifest/m1_panel_ouro.jsonl | 0 |  |
| manifest/m1_panel_tml.jsonl | 0 |  |
| manifest/m7_natural.jsonl | 0 |  |
| manifest/m7_natural_overlap.jsonl | 0 |  |
| manifest/m7_sites_dory.jsonl | 0 |  |
| manifest/m7_sites_dory.v0_intermediate_rule.jsonl | 0 |  |
| manifest/m7_synth.jsonl | 0 |  |

## Allocations since Phase M start

| job | name | state | node | GPUs | GPU-h | CPU-h |
|---|---|---|---|---|---|---|
| 4488080 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 17.841 | 214.09 |
| 4488081 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 17.841 | 214.09 |
| 4488084 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4488088 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4488103 | wtg_i_h100x1 | RUNNING | gput073 | 1 | 11.096 | 88.76 |
| 4488107 | wtg_i_h100x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4488428 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4488429 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4488430 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4488676 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4491372 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4491374 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4493787 | wtg_i_h100x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4495595 | wtg_i_h200x4 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4496225 | wtgm_m0 | CANCELLED by 1311709 | None assigned | 0 | 0.0 | 0.0 |
| 4496234 | wtgm_m0 | CANCELLED by 1311709 | None assigned | 0 | 0.0 | 0.0 |
| 4496235 | wtgm_m0 | CANCELLED by 1311709 | None assigned | 0 | 0.0 | 0.0 |
| 4496236 | wtgm_m0 | COMPLETED | compt271 | 0 | 0.0 | 1.34 |
| 4496246 | wtgm_report | RUNNING | compt377 | 0 | 0.0 | 0.07 |

## Outstanding lanes and exact resume commands

Every runner skips keys already written. `bash script/phase_m.sh resume` re-submits the shared dispatcher if it is not queued, which relaunches the lanes below (holders stay queued):

- `m_gate_dory` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_gate_dory 'm1_capture.py --model dory --task gate --n_gate 8' 'm1_capture.py --model dory --task gate'`
- `m_gate_ouro` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m_gate_ouro 'm1_capture.py --model ouro --task gate --n_gate 8' 'm1_capture.py --model ouro --task gate'`
- `m1_dory_s0` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m1_dory_s0 'm1_capture.py --model dory --task capture --shard 0/2 --limit 8' 'm1_capture.py --model dory --task capture --shard 0/2'`
- `m1_dory_s1` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m1_dory_s1 'm1_capture.py --model dory --task capture --shard 1/2 --limit 8' 'm1_capture.py --model dory --task capture --shard 1/2'`
- `m6_dory` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m6_dory 'm1_capture.py --model dory --task m6 --limit 4' 'm1_capture.py --model dory --task m6'`
- `m1_ouro_s0` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m1_ouro_s0 'm1_capture.py --model ouro --task capture --shard 0/2 --limit 8' 'm1_capture.py --model ouro --task capture --shard 0/2'`
- `m1_ouro_s1` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m1_ouro_s1 'm1_capture.py --model ouro --task capture --shard 1/2 --limit 8' 'm1_capture.py --model ouro --task capture --shard 1/2'`
- `m6_ouro` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m6_ouro 'm1_capture.py --model ouro --task m6 --limit 4' 'm1_capture.py --model ouro --task m6'`
- `m7_w_tml5` (running): `bash script/run_i.sh {gpu} {port} tml 5 m7_w_tml5 'm7_gen.py --limit 4' 'm7_gen.py'`
- `m7_B_dory_s0` (held (rebuilding Dory sites with the committed explicit-answer rule (lane D))): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_B_dory_s0 'm7_run.py --model dory --task run --block B --split dev --limit 4 --shard 0/2' 'm7_run.py --model dory --task run --block B --split dev --shard 0/2' 'm7_run.py --model dory --task run --block B --split blind --shard 0/2'`
- `m7_B_dory_s1` (held (rebuilding Dory sites with the committed explicit-answer rule (lane D))): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_B_dory_s1 'm7_run.py --model dory --task run --block B --split dev --limit 4 --shard 1/2' 'm7_run.py --model dory --task run --block B --split dev --shard 1/2' 'm7_run.py --model dory --task run --block B --split blind --shard 1/2'`
- `m7_C_dory` (held (rebuilding Dory sites with the committed explicit-answer rule (lane D))): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_C_dory 'm7_run.py --model dory --task run --block C --split dev' 'm7_run.py --model dory --task run --block C --split blind'`
- `m7_N_dory` (held (rebuilding Dory sites with the committed explicit-answer rule (lane D))): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_N_dory 'm7_run.py --model dory --task run --block N --split dev' 'm7_run.py --model dory --task run --block N --split blind'`
- `m7_L_dory` (held (rebuilding Dory sites with the committed explicit-answer rule (lane D))): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_L_dory 'm7_run.py --model dory --task run --block L --split dev' 'm7_run.py --model dory --task run --block L --split blind'`
- `m7_det_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_det_tml 'm7_run.py --model tml --task sites' 'm7_run.py --model tml --task det'`
- `m7_B_tml_s0` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_B_tml_s0 'm7_run.py --model tml --task run --block B --split dev --limit 4 --shard 0/2' 'm7_run.py --model tml --task run --block B --split dev --shard 0/2' 'm7_run.py --model tml --task run --block B --split blind --shard 0/2'`
- `m7_B_tml_s1` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_B_tml_s1 'm7_run.py --model tml --task run --block B --split dev --limit 4 --shard 1/2' 'm7_run.py --model tml --task run --block B --split dev --shard 1/2' 'm7_run.py --model tml --task run --block B --split blind --shard 1/2'`
- `m7_C_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_C_tml 'm7_run.py --model tml --task run --block C --split dev' 'm7_run.py --model tml --task run --block C --split blind'`
- `m7_N_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_N_tml 'm7_run.py --model tml --task run --block N --split dev' 'm7_run.py --model tml --task run --block N --split blind'`
- `m7_L_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_L_tml 'm7_run.py --model tml --task run --block L --split dev' 'm7_run.py --model tml --task run --block L --split blind'`
- `m_j0_tml_fp32` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_j0_tml_fp32 'jkl_hf.py --model tml --task j0 --n_j0 8' 'jkl_hf.py --model tml --task j0'`
- `m_tml_det_fp32` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_det_fp32 'm_tml_diag.py --task determinism --n 2' 'm_tml_diag.py --task determinism --n 8'`
- `m_tml_det_bf16` (queued): `bash script/run_hf.sh {gpu} m_tml_det_bf16 'm_tml_diag.py --task determinism --n 2' 'm_tml_diag.py --task determinism --n 8'`
- `m_tml_det_fp32_det` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_det_fp32_det 'm_tml_diag.py --task determinism --n 2 --deterministic' 'm_tml_diag.py --task determinism --n 8 --deterministic'`
- `m_tml_serve1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 m_tml_serve1 'm_tml_diag.py --task serve --n 100'`
- `m_tml_serve5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 m_tml_serve5 'm_tml_diag.py --task serve --n 100'`
- `m_tml_det_fp32_nok` (queued): `USE_HUB_KERNELS=NO JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_det_fp32_nok 'm_tml_diag.py --task determinism --n 2' 'm_tml_diag.py --task determinism --n 8'`
- `m_j0_tml_fp32_nok` (queued): `USE_HUB_KERNELS=NO JKL_J0_TAG=_nokernels JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_j0_tml_fp32_nok 'jkl_hf.py --model tml --task j0 --n_j0 8' 'jkl_hf.py --model tml --task j0'`

## Live queue

```
4488088 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488084 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488429 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488428 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488430 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488676 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4491372 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4491374 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4495595 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4 
4488080 wtg_i_h200x1 RUNNING 17:50:30 6:09:30 gres/gpu:1 aisciit03
4488081 wtg_i_h200x1 RUNNING 17:50:30 6:09:30 gres/gpu:1 aisciit03
4496339 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4495576 wtgjkl_report PENDING 0:00 1-12:00:00 N/A 
4495575 wtgi_disp PENDING 0:00 1-12:00:00 N/A 
4488168 wtgjkl_report PENDING 0:00 1-12:00:00 N/A 
4488166 wtgjkl_report RUNNING 1-08:47:46 3:12:14 N/A compt343
4496246 wtgm_report RUNNING 2:06 1-11:57:54 N/A compt377
4488167 wtgi_disp RUNNING 1:38:11 1-10:21:49 N/A compt266
4484752 cpu-workspace RUNNING 2-02:51:06 8-07:08:54 N/A compt369
4488107 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4493787 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488103 wtg_i_h100x1 RUNNING 11:05:47 12:54:13 gres/gpu:1 gput073
```
