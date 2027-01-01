# Phase P status — 2027-01-01 13:24 EST

Plan: docs/phase-p-kv-information-flow.md. Lane files: script/lanes_op.json, script/lanes_opa.json, script/lanes_opc.json. Group caps: {'p0': 4, 'p1': 4, 'p2': 3, 'p3': 4, 'p4': 2, 'p5': 4}. Lanes (19): 8 completed, 10 held, 1 running.

## GPU-hours (telemetry only; no Phase P limits)

| quantity | GPU-h |
|---|---|
| allocated to every wtg_i_* holder since 2027-01-01T12:35:00 (idle included) | 5.4 |
| active Phase P lanes | 1.1 |
| active O lanes | 4.3 |
| active Q lanes | 0.0 |
| active prior lanes | 0.0 |
| idle holder time | 0.0 |

GPUs allocated right now: 6. Shared global cap 8. Details: [costs.csv](costs.csv).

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
| phasep_p3_val_ouro | lanes_opc.json | p3 | running | 4495595 | 1 | 01-01 13:23 |  |  |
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
| keys | p3/sal_ouro.jsonl | 31 |  |  |

## Outstanding lanes and exact resume commands

Runners skip keys already written; the dispatcher relaunches incomplete lanes (max 6 launches). `bash script/phase_p.sh resume` checks the dispatcher and reporter; held lanes are released with `bash script/phase_p.sh submit --lanes TAG[,TAG]` only after their validity gate passes.

- `phasep_p3_dev_dory` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed)): `bash script/run_hf.sh {gpu} phasep_p3_dev_dory 'p3_run.py --model dory --task run --set dev'`
- `phasep_p3_dory_b10` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b10 'p3_run.py --model dory --task run --set blind --blocks b10'`
- `phasep_p3_dory_b25` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b25 'p3_run.py --model dory --task run --set blind --blocks b25'`
- `phasep_p3_dory_b50` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_b50 'p3_run.py --model dory --task run --set blind --blocks b50'`
- `phasep_p3_dory_rest` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf.sh {gpu} phasep_p3_dory_rest 'p3_run.py --model dory --task run --set blind --blocks b50_2,b50_3,b50_4,b50_5,b50_6,b50_7,b50_8,b50_9,b50_10,b50_11'`
- `phasep_p3_val_ouro` (running): `bash script/run_hf_ouro.sh {gpu} phasep_p3_val_ouro 'p3_run.py --model ouro --task val' 'p3_run.py --model ouro --task sal --set dev' 'p3_run.py --model ouro --task calib'`
- `phasep_p3_dev_ouro` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_dev_ouro 'p3_run.py --model ouro --task run --set dev'`
- `phasep_p3_ouro_b10` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b10 'p3_run.py --model ouro --task run --set blind --blocks b10'`
- `phasep_p3_ouro_b25` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b25 'p3_run.py --model ouro --task run --set blind --blocks b25'`
- `phasep_p3_ouro_b50` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b50 'p3_run.py --model ouro --task run --set blind --blocks b50'`
- `phasep_p3_ouro_rest` (held (validity: lane PA P0 intervention gate (p0_backend.intervention_ok) and lane PC val not yet passed; calipers + P3 FROZEN.md committed)): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_rest 'p3_run.py --model ouro --task run --set blind --blocks b50_2,b50_3,b50_4,b50_5,b50_6,b50_7,b50_8,b50_9,b50_10,b50_11'`

## Live queue

```
4498655 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498711 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501256 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501259 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4505062 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4506811 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4507046 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4509330 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509329 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509328 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509327 wtg_i_h200x1 PENDING 0:00 2:55:00 gres/gpu:1 
4509814 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4 
4510275 wtg_i_h200x8 PENDING 0:00 1-00:00:00 gres/gpu:8 
4495595 wtg_i_h200x4 RUNNING 10:36:05 13:23:55 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 9:43:00 14:17:00 gres/gpu:1 aisciit04
4496750 wtg_i_h200x1 RUNNING 22:29:53 1:30:07 gres/gpu:1 aisciit05
4510552 wtgp_report PENDING 0:00 1-12:00:00 N/A 
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4496363 wtgm_report RUNNING 1-11:34:53 25:07 N/A compt361
4505076 wtgn_report RUNNING 1-09:05:41 2:54:19 N/A compt312
4495576 wtgjkl_report RUNNING 1-08:24:38 3:35:22 N/A compt273
4510550 wtgp_report RUNNING 30:19 1-11:29:41 N/A compt339
4510427 wtgo_report RUNNING 1:05:22 1-10:54:38 N/A compt387
4505065 wtgi_disp RUNNING 1:15:23 1-10:44:37 N/A compt266
4484752 cpu-workspace RUNNING 5-02:29:55 5-07:30:05 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
