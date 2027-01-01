# Phase P status — 2027-01-01 16:26 EST

Plan: docs/phase-p-kv-information-flow.md. Lane files: script/lanes_op.json, script/lanes_opa.json, script/lanes_opc.json. Group caps: {'p0': 4, 'p1': 4, 'p2': 3, 'p3': 4, 'p4': 2, 'p5': 4}. Lanes (19): 9 completed, 10 held.

## GPU-hours (telemetry only; no Phase P limits)

| quantity | GPU-h |
|---|---|
| allocated to every wtg_i_* holder since 2027-01-01T12:35:00 (idle included) | 23.8 |
| active Phase P lanes | 1.1 |
| active O lanes | 20.8 |
| active Q lanes | 2.0 |
| active prior lanes | 0.0 |
| idle holder time | 0.0 |

GPUs allocated right now: 7. Shared global cap 8. Details: [costs.csv](costs.csv).

| lane | file | group | status | job | launches | started | after | last progress |
|---|---|---|---|---|---|---|---|---|
| phasep_p0_val_dory_p4 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 12:56 |  | [p0 val dory p4] done failed=0 hours=0.33 |
| phasep_p0_val_ouro_p4 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:00 |  | [p0 val ouro p4] done failed=0 hours=0.17 |
| phasep_p0_val_dory_p1 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:18 | phasep_p0_val_dory_p4 | [p0 val dory p1] done failed=0 hours=0.09 |
| phasep_p0_val_ouro_p1 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:12 | phasep_p0_val_ouro_p4 | [p0 val ouro p1] done failed=0 hours=0.04 |
| phasep_p0_val_ouro_p3 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:15 | phasep_p0_val_ouro_p1 | [p0 val ouro p3] done failed=0 hours=0.11 |
| phasep_p0_val_tml_p1 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:02 |  | [p0 val tml p1] done hours=0.01 |
| phasep_p0_val_tml_p5 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:05 | phasep_p0_val_tml_p1 | [p0 val tml p5] done hours=0.01 |
| phasep_p3_val_dory | lanes_opc.json | p3 | completed | 4495595 | 1 | 01-01 13:22 |  |  |
| phasep_p3_dev_dory | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_b10 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_b25 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_b50 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_rest | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_val_ouro | lanes_opc.json | p3 | completed | 4495595 | 1 | 01-01 13:23 |  |  |
| phasep_p3_dev_ouro | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_b10 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_b25 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_b50 | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_rest | lanes_opc.json | p3 | held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed) |  |  |  | phasep_p3_val_ouro |  |

## Coverage (unique keys; private rows under outputs/phase_p)

| kind | item | realized | target | pending |
|---|---|---|---|---|
| keys | p0/val/dory_p1/index.jsonl | 100 |  |  |
| keys | p0/val/dory_p4/index.jsonl | 100 |  |  |
| keys | p0/val/ouro_p1/index.jsonl | 100 |  |  |
| keys | p0/val/ouro_p3/index.jsonl | 100 |  |  |
| keys | p0/val/ouro_p4/index.jsonl | 100 |  |  |
| keys | p0/val/tml_p1/index.jsonl | 100 |  |  |
| keys | p0/val/tml_p5/index.jsonl | 100 |  |  |
| keys | p3/sal_dory.jsonl | 345 |  |  |
| keys | p3/sal_ouro.jsonl | 345 |  |  |

## Outstanding lanes and exact resume commands

Runners skip keys already written; the dispatcher relaunches incomplete lanes (max 6 launches). `bash script/phase_p.sh resume` checks the dispatcher and reporter; held lanes are released with `bash script/phase_p.sh submit --lanes TAG[,TAG]` only after their validity gate passes.

- `phasep_p3_dev_dory` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed)): `bash script/run_hf.sh {gpu} phasep_p3_dev_dory 'p3_run.py --model dory --task run --set dev'`
- `phasep_p3_dory_b10` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b10 'p3_run.py --model dory --task run --set blind --blocks b10'`
- `phasep_p3_dory_b25` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b25 'p3_run.py --model dory --task run --set blind --blocks b25'`
- `phasep_p3_dory_b50` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b50 'p3_run.py --model dory --task run --set blind --blocks b50'`
- `phasep_p3_dory_rest` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_rest 'p3_run.py --model dory --task run --set blind --blocks b50_2,b50_3,b50_4,b50_5,b50_6,b50_7,b50_8,b50_9,b50_10,b50_11'`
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
4510677 wtg_i_h200x1 RUNNING 1:30:50 22:29:10 gres/gpu:1 aisciit05
4510678 wtg_i_h200x1 RUNNING 12:45 23:47:15 gres/gpu:1 aisciit05
4495595 wtg_i_h200x4 RUNNING 13:37:44 10:22:16 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 12:44:39 11:15:21 gres/gpu:1 aisciit04
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4510890 wtgr_report PENDING 0:00 1-12:00:00 N/A 
4510670 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4510552 wtgp_report PENDING 0:00 1-12:00:00 N/A 
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4495576 wtgjkl_report RUNNING 1-11:26:17 33:43 N/A compt273
4510684 wtgr_report RUNNING 6:44 1-11:53:16 N/A compt271
4504495 wtgm_report RUNNING 2:35:54 1-09:24:06 N/A compt274
4510550 wtgp_report RUNNING 3:31:58 1-08:28:02 N/A compt339
4510427 wtgo_report RUNNING 4:07:01 1-07:52:59 N/A compt387
4505065 wtgi_disp RUNNING 4:17:02 1-07:42:58 N/A compt266
4484752 cpu-workspace RUNNING 5-05:31:34 5-04:28:26 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
