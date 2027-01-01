# Phase P status — 2027-01-01 12:54 EST

Plan: docs/phase-p-kv-information-flow.md. Lane files: script/lanes_op.json, script/lanes_opa.json, script/lanes_opc.json. Group caps: {'p0': 4, 'p1': 4, 'p2': 3, 'p3': 4, 'p4': 2, 'p5': 4}. Lanes (19): 10 held, 9 queued.

## GPU-hours (telemetry only; no Phase P limits)

| quantity | GPU-h |
|---|---|
| allocated to every wtg_i_* holder since 2027-01-01T12:35:00 (idle included) | 2.3 |
| active Phase P lanes | 0.0 |
| active O lanes | 2.2 |
| active Q lanes | 0.0 |
| active prior lanes | 0.0 |
| idle holder time | 0.0 |

GPUs allocated right now: 7. Shared global cap 8. Details: [costs.csv](costs.csv).

| lane | file | group | status | job | launches | started | after | last progress |
|---|---|---|---|---|---|---|---|---|
| phasep_p0_val_dory_p4 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_ouro_p4 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_dory_p1 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_ouro_p1 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_ouro_p3 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_tml_p1 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_tml_p5 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p3_val_dory | lanes_opc.json | p3 | queued |  |  |  |  |  |
| phasep_p3_dev_dory | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_b10 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_b25 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_b50 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_rest | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_val_ouro | lanes_opc.json | p3 | queued |  |  |  |  |  |
| phasep_p3_dev_ouro | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_b10 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_b25 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_b50 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_rest | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |

## Coverage (unique keys; private rows under outputs/phase_p)

| kind | item | realized | target | pending |
|---|---|---|---|---|

## Outstanding lanes and exact resume commands

Runners skip keys already written; the dispatcher relaunches incomplete lanes (max 6 launches). `bash script/phase_p.sh resume` checks the dispatcher and reporter; held lanes are released with `bash script/phase_p.sh submit --lanes TAG[,TAG]` only after their validity gate passes.

- `phasep_p0_val_dory_p4` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} phasep_p0_val_dory_p4 'p0_validate.py --task hf --model dory --depth 4 --limit 4' 'p0_validate.py --task hf --model dory --depth 4' 'p0_validate.py --task verdict'`
- `phasep_p0_val_ouro_p4` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} phasep_p0_val_ouro_p4 'p0_validate.py --task hf --model ouro --depth 4 --limit 4' 'p0_validate.py --task hf --model ouro --depth 4' 'p0_validate.py --task verdict'`
- `phasep_p0_val_dory_p1` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} phasep_p0_val_dory_p1 'p0_validate.py --task hf --model dory --depth 1 --limit 4' 'p0_validate.py --task hf --model dory --depth 1' 'p0_validate.py --task verdict'`
- `phasep_p0_val_ouro_p1` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} phasep_p0_val_ouro_p1 'p0_validate.py --task hf --model ouro --depth 1 --limit 4' 'p0_validate.py --task hf --model ouro --depth 1' 'p0_validate.py --task verdict'`
- `phasep_p0_val_ouro_p3` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} phasep_p0_val_ouro_p3 'p0_validate.py --task hf --model ouro --depth 3 --limit 4' 'p0_validate.py --task hf --model ouro --depth 3' 'p0_validate.py --task verdict'`
- `phasep_p0_val_tml_p1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 phasep_p0_val_tml_p1 'p0_validate.py --task tml --limit 4' 'p0_validate.py --task tml' 'p0_validate.py --task verdict'`
- `phasep_p0_val_tml_p5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 phasep_p0_val_tml_p5 'p0_validate.py --task tml --limit 4' 'p0_validate.py --task tml' 'p0_validate.py --task verdict'`
- `phasep_p3_val_dory` (queued): `bash script/run_hf.sh {gpu} phasep_p3_val_dory 'p3_run.py --model dory --task val' 'p3_run.py --model dory --task sal --set dev' 'p3_run.py --model dory --task calib'`
- `phasep_p3_dev_dory` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed)): `bash script/run_hf.sh {gpu} phasep_p3_dev_dory 'p3_run.py --model dory --task run --set dev'`
- `phasep_p3_dory_b10` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b10 'p3_run.py --model dory --task run --set blind --blocks b10'`
- `phasep_p3_dory_b25` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b25 'p3_run.py --model dory --task run --set blind --blocks b25'`
- `phasep_p3_dory_b50` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b50 'p3_run.py --model dory --task run --set blind --blocks b50'`
- `phasep_p3_dory_rest` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_rest 'p3_run.py --model dory --task run --set blind --blocks b50_2,b50_3,b50_4,b50_5,b50_6,b50_7,b50_8,b50_9,b50_10,b50_11'`
- `phasep_p3_val_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p3_val_ouro 'p3_run.py --model ouro --task val' 'p3_run.py --model ouro --task sal --set dev' 'p3_run.py --model ouro --task calib'`
- `phasep_p3_dev_ouro` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_dev_ouro 'p3_run.py --model ouro --task run --set dev'`
- `phasep_p3_ouro_b10` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b10 'p3_run.py --model ouro --task run --set blind --blocks b10'`
- `phasep_p3_ouro_b25` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b25 'p3_run.py --model ouro --task run --set blind --blocks b25'`
- `phasep_p3_ouro_b50` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b50 'p3_run.py --model ouro --task run --set blind --blocks b50'`
- `phasep_p3_ouro_rest` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_rest 'p3_run.py --model ouro --task run --set blind --blocks b50_2,b50_3,b50_4,b50_5,b50_6,b50_7,b50_8,b50_9,b50_10,b50_11'`

## Live queue

```
4498655 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498711 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501259 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501256 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4505062 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4506811 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4507046 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4509330 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509329 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509328 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509327 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509814 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4 
4510275 wtg_i_h200x8 PENDING 0:00 1-00:00:00 gres/gpu:8 
4491374 wtg_i_h200x1 RUNNING 23:55:46 4:14 gres/gpu:1 aisciit04
4495595 wtg_i_h200x4 RUNNING 10:05:49 13:54:11 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 9:12:44 14:47:16 gres/gpu:1 aisciit04
4496750 wtg_i_h200x1 RUNNING 21:59:37 2:00:23 gres/gpu:1 aisciit05
4510552 wtgp_report PENDING 0:00 1-12:00:00 N/A 
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4496363 wtgm_report RUNNING 1-11:04:37 55:23 N/A compt361
4505076 wtgn_report RUNNING 1-08:35:25 3:24:35 N/A compt312
4495576 wtgjkl_report RUNNING 1-07:54:22 4:05:38 N/A compt273
4510550 wtgp_report RUNNING 0:03 1-11:59:57 N/A compt339
4510427 wtgo_report RUNNING 35:06 1-11:24:54 N/A compt387
4505065 wtgi_disp RUNNING 45:07 1-11:14:53 N/A compt266
4484752 cpu-workspace RUNNING 5-01:59:39 5-08:00:21 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
