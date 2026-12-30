# Phase M status — 2026-12-30 02:10 EST

Lane files: script/lanes_m.json, script/lanes_m7.json, script/lanes_m_tml.json. Lanes (36): 23 completed, 7 held, 1 queued, 5 running.

Allocated GPU-hours since 2026-12-29T12:00 (sacct, every wtg_i_* holder incl. idle; shared with I/J-L lanes): **114.6**; active Phase M runner GPU-hours: 42.5.

Status meanings: completed = every task exited 0; incomplete = failed tasks, relaunched and resumed by key; quarantined = launched 6 times, needs inspection; queued = waiting for dependencies or a GPU. Queued work is never reported as complete.

| lane | file | group | status | job | launches | started | after | failed task exits | last progress |
|---|---|---|---|---|---|---|---|---|---|
| m_gate_dory | lanes_m.json | m_dory | completed | 4488103 | 1 | 12-29 13:56 |  |  | [m gate dory] 80/100 56.5m |
| m_gate_ouro | lanes_m.json | m_ouro | completed | 4488081 | 1 | 12-29 13:57 |  |  | [m gate ouro] 70/100 37.3m |
| m1_dory_s0 | lanes_m.json | m_dory | completed | 4488103 | 1 | 12-29 15:29 | m_gate_dory |  | [m1 dory] done failed=0 omitted=67 gpu_hours=1.19 |
| m1_dory_s1 | lanes_m.json | m_dory | completed | 4488081 | 1 | 12-29 16:01 | m_gate_dory |  | [m1 dory] done failed=0 omitted=58 gpu_hours=0.91 |
| m6_dory | lanes_m.json | m_dory | completed | 4488103 | 1 | 12-29 16:43 | m_gate_dory |  |  |
| m1_ouro_s0 | lanes_m.json | m_ouro | completed | 4488103 | 1 | 12-29 16:57 | m_gate_ouro |  | [m1 ouro] done failed=0 omitted=174 gpu_hours=1.86 |
| m1_ouro_s1 | lanes_m.json | m_ouro | completed | 4488081 | 1 | 12-29 16:58 | m_gate_ouro |  | [m1 ouro] done failed=0 omitted=12 gpu_hours=0.76 |
| m6_ouro | lanes_m.json | m_ouro | completed | 4488081 | 1 | 12-29 17:44 | m_gate_ouro |  |  |
| m4mc_dory | lanes_m.json | m_dory | running | 4488429 | 1 | 12-30 01:37 | m_gate_dory |  |  |
| m4mc_ouro | lanes_m.json | m_ouro | queued |  |  |  | m_gate_ouro |  |  |
| m7_w_dory4 | lanes_m7.json | m7 | completed | 4488103 | 1 | 12-29 13:21 |  |  | [m7w dory p4] done 1023/1023 failed=0 gpu_hours=0.19 |
| m7_w_tml5 | lanes_m7.json | m7 | completed | 4488080 | 1 | 12-29 13:25 |  |  | [m7w tml p5] done 1023/1023 failed=0 gpu_hours=0.30 |
| m7_det_dory | lanes_m7.json | m7 | completed | 4488103 | 1 | 12-29 13:36 | m7_w_dory4 |  |  |
| m7_det2_dory | lanes_m7.json | m7 | completed | 4488080 | 1 | 12-29 14:03 | m7_det_dory |  |  |
| m7_B_dory_s0 | lanes_m7.json | m7 | running | 4488088 | 4 | 12-29 21:10 | m7_det2_dory |  | [m7 dory B] 40 items 4.92 h |
| m7_B_dory_s1 | lanes_m7.json | m7 | running | 4488084 | 1 | 12-29 14:31 | m7_det2_dory |  | [m7 dory B] 60 items 9.17 h |
| m7_C_dory | lanes_m7.json | m7 | running | 4488428 | 2 | 12-29 22:18 | m7_det2_dory |  | [m7 dory C] workers exit [0, 0, 0] |
| m7_N_dory | lanes_m7.json | m7 | running | 4488103 | 1 | 12-29 18:52 | m7_det2_dory |  | [m7 dory N] 30 items 3.77 h |
| m7_L_dory | lanes_m7.json | m7 | completed | 4488429 | 1 | 12-29 22:41 | m7_det2_dory |  | [m7 dory L] workers exit [0, 0, 0] |
| m7_det_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_w_tml5 |  |  |
| m7_B_tml_s0 | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_B_tml_s1 | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_C_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_N_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m7_L_tml | lanes_m7.json | m7 | held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)) |  |  |  | m7_det_tml |  |  |
| m_j0_tml_fp32 | lanes_m_tml.json | m_tml | completed | 4488081 | 1 | 12-29 13:16 |  |  | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| m_tml_det_fp32 | lanes_m_tml.json | m_tml | completed | 4488081 | 2 | 12-29 14:44 |  | m_tml_diag.py:1x6 | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| m_tml_det_bf16 | lanes_m_tml.json | m_tml | completed | 4488080 | 1 | 12-29 13:48 |  |  | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| m_tml_det_fp32_det | lanes_m_tml.json | m_tml | completed | 4488081 | 1 | 12-29 14:47 |  |  | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| m_tml_serve1 | lanes_m_tml.json | m_tml | completed | 4488081 | 1 | 12-29 14:50 |  |  | [m_tml serve r1 c32] done 100/100 failed=0 gpu_hours=0.00 |
| m_tml_serve5 | lanes_m_tml.json | m_tml | completed | 4488081 | 1 | 12-29 14:53 |  |  | [m_tml serve r5 c32] done 100/100 failed=0 gpu_hours=0.01 |
| m_tml_det_fp32_nok | lanes_m_tml.json | m_tml | completed | 4488081 | 1 | 12-29 14:58 |  |  | [transformers] `causal_conv1d_fn` is falling back to its reference PyTorch implementation because `causal_conv |
| m_j0_tml_fp32_nok | lanes_m_tml.json | m_tml | completed | 4488081 | 1 | 12-29 15:01 |  |  | [transformers] `causal_conv1d_update` is falling back to its reference PyTorch implementation because `causal_ |
| m_tml_det_bf16b | lanes_m_tml.json | m_tml | completed | 4488081 | 3 | 12-29 15:43 |  | m_tml_diag.py:1x7 | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| m_tml_dump_bf16 | lanes_m_tml.json | m_tml | completed | 4488081 | 1 | 12-29 15:46 |  |  | [m_tml dump bf16] 40 traces |
| m_tml_dump_fp32 | lanes_m_tml.json | m_tml | held (36/40 traces dumped; the longest 4 OOM at an 8k fp32 one-shot forward; cross-check done on 36 (see deviations_parts/tml.md)) | 4488081 | 2 | 12-29 15:57 |  | m_tml_diag.py:1x9 | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |

## Outputs (unique keys under outputs/phase_m)

| file | keys | target |
|---|---|---|
| gen/m7w_dory_p4.jsonl | 1099 |  |
| gen/m7w_tml_p5.jsonl | 1099 |  |
| m0/per_trace_dory.jsonl | 3538 |  |
| m0/per_trace_ouro.jsonl | 1340 |  |
| m0/per_trace_tml.jsonl | 3538 |  |
| m1/dory/index.jsonl | 1521 |  |
| m1/ouro/index.jsonl | 1399 |  |
| m4/dory_mc.jsonl | 595 |  |
| m6/dory.jsonl | 200 |  |
| m6/ouro.jsonl | 198 |  |
| m7/B_dory.jsonl | 421 |  |
| m7/C_dory.jsonl | 46 |  |
| m7/L_dory.jsonl | 55 |  |
| m7/N_dory.jsonl | 117 |  |
| manifest/m1_panel_dory.jsonl | 0 |  |
| manifest/m1_panel_ouro.jsonl | 0 |  |
| manifest/m1_panel_tml.jsonl | 0 |  |
| manifest/m7_natural.jsonl | 0 |  |
| manifest/m7_natural_overlap.jsonl | 0 |  |
| manifest/m7_sites_dory.jsonl | 0 |  |
| manifest/m7_sites_dory.v0_intermediate_rule.jsonl | 0 |  |
| manifest/m7_sites_tml.jsonl | 0 |  |
| manifest/m7_synth.jsonl | 0 |  |
| tml_diag/serve_r1_c1/index.jsonl | 100 |  |
| tml_diag/serve_r1_c32/index.jsonl | 100 |  |
| tml_diag/serve_r5_c1/index.jsonl | 100 |  |
| tml_diag/serve_r5_c32/index.jsonl | 100 |  |

## Allocations since Phase M start

| job | name | state | node | GPUs | GPU-h | CPU-h |
|---|---|---|---|---|---|---|
| 4488080 | wtg_i_h200x1 | TIMEOUT | aisciit03 | 1 | 24.002 | 288.02 |
| 4488081 | wtg_i_h200x1 | TIMEOUT | aisciit03 | 1 | 24.002 | 288.02 |
| 4488084 | wtg_i_h200x1 | RUNNING | aisciit[04-05] | 2 | 23.312 | 139.87 |
| 4488088 | wtg_i_h200x1 | RUNNING | aisciit05 | 1 | 4.997 | 59.97 |
| 4488103 | wtg_i_h100x1 | RUNNING | gput073 | 1 | 23.502 | 188.01 |
| 4488107 | wtg_i_h100x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4488428 | wtg_i_h200x1 | RUNNING | aisciit[03-04] | 2 | 7.759 | 46.55 |
| 4488429 | wtg_i_h200x1 | RUNNING | aisciit[03-04] | 2 | 6.991 | 41.95 |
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
| 4496246 | wtgm_report | CANCELLED by 1311709 | compt377 | 0 | 0.0 | 0.16 |
| 4496339 | wtgm_report | RUNNING | compt377 | 0 | 0.0 | 24.71 |
| 4496750 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4498484 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4498655 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |
| 4498711 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 | 0.0 |

## Outstanding lanes and exact resume commands

Every runner skips keys already written. `bash script/phase_m.sh resume` re-submits the shared dispatcher if it is not queued, which relaunches the lanes below (holders stay queued):

- `m4mc_dory` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m4mc_dory 'm1_capture.py --model dory --task m4mc --limit 4' 'm1_capture.py --model dory --task m4mc'`
- `m4mc_ouro` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m4mc_ouro 'm1_capture.py --model ouro --task m4mc --limit 4' 'm1_capture.py --model ouro --task m4mc'`
- `m7_B_dory_s0` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_B_dory_s0 'm7_run.py --model dory --task run --block B --split dev --limit 4 --shard 0/2' 'm7_run.py --model dory --task run --block B --split dev --limit 64 --shard 0/2' 'm7_run.py --model dory --task run --block B --split blind --shard 0/2'`
- `m7_B_dory_s1` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_B_dory_s1 'm7_run.py --model dory --task run --block B --split dev --limit 4 --shard 1/2' 'm7_run.py --model dory --task run --block B --split dev --limit 64 --shard 1/2' 'm7_run.py --model dory --task run --block B --split blind --shard 1/2'`
- `m7_C_dory` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_C_dory 'm7_run.py --model dory --task run --block C --split dev' 'm7_run.py --model dory --task run --block C --split blind'`
- `m7_N_dory` (running): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_N_dory 'm7_run.py --model dory --task run --block N --split dev' 'm7_run.py --model dory --task run --block N --split blind'`
- `m7_det_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_det_tml 'm7_run.py --model tml --task sites' 'm7_run.py --model tml --task det'`
- `m7_B_tml_s0` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_B_tml_s0 'm7_run.py --model tml --task run --block B --split dev --limit 4 --shard 0/2' 'm7_run.py --model tml --task run --block B --split dev --limit 64 --shard 0/2' 'm7_run.py --model tml --task run --block B --split blind --shard 0/2'`
- `m7_B_tml_s1` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_B_tml_s1 'm7_run.py --model tml --task run --block B --split dev --limit 4 --shard 1/2' 'm7_run.py --model tml --task run --block B --split dev --limit 64 --shard 1/2' 'm7_run.py --model tml --task run --block B --split blind --shard 1/2'`
- `m7_C_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_C_tml 'm7_run.py --model tml --task run --block C --split dev' 'm7_run.py --model tml --task run --block C --split blind'`
- `m7_N_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_N_tml 'm7_run.py --model tml --task run --block N --split dev' 'm7_run.py --model tml --task run --block N --split blind'`
- `m7_L_tml` (held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here))): `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_L_tml 'm7_run.py --model tml --task run --block L --split dev' 'm7_run.py --model tml --task run --block L --split blind'`
- `m_tml_dump_fp32` (held (36/40 traces dumped; the longest 4 OOM at an 8k fp32 one-shot forward; cross-check done on 36 (see deviations_parts/tml.md))): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_dump_fp32 'm_tml_diag.py --task dump --n 2' 'm_tml_diag.py --task dump --n 40'`

## Live queue

```
4488430 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488676 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4491374 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4491372 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4495595 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4 
4496750 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498484 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498655 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498711 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488088 wtg_i_h200x1 RUNNING 4:59:52 19:00:08 gres/gpu:1 aisciit05
4488429 wtg_i_h200x1 RUNNING 3:29:45 20:30:15 gres/gpu:1 aisciit[03-04]
4488428 wtg_i_h200x1 RUNNING 3:52:47 20:07:13 gres/gpu:1 aisciit[03-04]
4488084 wtg_i_h200x1 RUNNING 11:39:23 12:20:37 gres/gpu:1 aisciit[04-05]
4496363 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4495576 wtgjkl_report PENDING 0:00 1-12:00:00 N/A 
4495575 wtgi_disp PENDING 0:00 1-12:00:00 N/A 
4488168 wtgjkl_report RUNNING 9:11:13 1-02:48:47 N/A compt336
4496339 wtgm_report RUNNING 12:21:25 23:38:35 N/A compt377
4488167 wtgi_disp RUNNING 14:02:31 21:57:29 N/A compt266
4484752 cpu-workspace RUNNING 2-15:15:26 7-18:44:34 N/A compt369
4488107 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4493787 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488103 wtg_i_h100x1 RUNNING 23:30:07 29:53 gres/gpu:1 gput073
```
