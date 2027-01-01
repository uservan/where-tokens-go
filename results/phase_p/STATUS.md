# Phase P status — 2027-01-01 12:52 EST

Plan: docs/phase-p-kv-information-flow.md. Lane files: script/lanes_op.json, script/lanes_opa.json. Group caps: {'p0': 4, 'p1': 4, 'p2': 3, 'p3': 4, 'p4': 2, 'p5': 4}. Lanes (7): 7 queued.

## GPU-hours (telemetry only; no Phase P limits)

| quantity | GPU-h |
|---|---|
| allocated to every wtg_i_* holder since 2027-01-01T12:35:00 (idle included) | 2.0 |
| active Phase P lanes | 0.0 |
| active O lanes | 2.0 |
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
4491374 wtg_i_h200x1 RUNNING 23:53:35 6:25 gres/gpu:1 aisciit04
4495595 wtg_i_h200x4 RUNNING 10:03:38 13:56:22 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 9:10:33 14:49:27 gres/gpu:1 aisciit04
4496750 wtg_i_h200x1 RUNNING 21:57:26 2:02:34 gres/gpu:1 aisciit05
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4496363 wtgm_report RUNNING 1-11:02:26 57:34 N/A compt361
4505076 wtgn_report RUNNING 1-08:33:14 3:26:46 N/A compt312
4495576 wtgjkl_report RUNNING 1-07:52:11 4:07:49 N/A compt273
4510427 wtgo_report RUNNING 32:55 1-11:27:05 N/A compt387
4505065 wtgi_disp RUNNING 42:56 1-11:17:04 N/A compt266
4484752 cpu-workspace RUNNING 5-01:57:28 5-08:02:32 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
