# Phase O status — 2027-01-01 12:07 EST

Plan: docs/phase-o-intermediate-results.md. Lane files: script/lanes_o.json, script/lanes_oa.json. Lanes (21): 1 completed, 4 held, 13 queued, 3 running.

## Budget (first wave, from 2027-01-01T11:49:59)

| quantity | GPU-h |
|---|---|
| **allocated** to every wtg_i_* holder (GPUs x wall time, idle included) | **2.1 / 96** |
| active Phase O runners | 0.3 |
| active non-Phase-O lanes (I-N) on the same holders | 0.0 |
| idle holder time (allocated - all active) | 1.7 |
| remaining headroom, allocated basis | 93.9 |
| worst-case remaining of RUNNING holders (walltime x GPUs) | 78.0 |
| headroom after that reservation | 16.0 |
| pending holders' full limits (reservation if they all start) | 515.7 |
| Phase O lanes' worst-case remaining (active basis) | 19.8 |
| O0 active / cap (active basis) | 0.3 / 20 |
| O2-O4 active / reserve | 0.0 / 48 |

GPUs allocated right now: 7. At this allocation the 96 GPU-h ceiling (allocated basis) is exhausted after 13.4 more wall hours (about 2027-01-02 01:32); it allows 93.9 more GPU-hours in total, whether used or idle. Holders are kept and replenished continuously by user decision (2027-01-01 ~12:00; deviations_parts/a.md), so idle holder time counts against the ceiling. Lane A does not cancel holders; it gates only Phase O block releases (O0 on its own 20 GPU-h active cap). Details: [costs.csv](costs.csv).

Releases this run: 2027-01-01 12:07 EST: released O0 stage b2+s20 (7 lanes): active 0.32 + reserved 3.30 + worst-case 6.58 <= 20.0; 2027-01-01 12:07 EST: released O0 stage b3 (4 lanes): active 0.32 + reserved 9.88 + worst-case 6.72 <= 20.0; O0 stage ['b4'] NOT released: active 0.32 + reserved 16.60 + worst 3.22 > 20.0 GPU-h cap

| lane | file | group | status | job | launches | started | after | last progress |
|---|---|---|---|---|---|---|---|---|
| o0_pilot_ouro3 | lanes_oa.json | o0 | running | 4491374 | 1 | 01-01 12:03 |  | [o0 w pilot ouro p3] round B=46 maxlen=2346 184s 253 tok/s active=21 |
| o0c_b0_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:03 |  | [o0 c b0 ouro p1] done wall_hours=0.055 tokens=159221 jobs=60 |
| o0w_b1_o1 | lanes_oa.json | o0 | running | 4498484 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p1] round B=31 maxlen=4512 79s 729 tok/s active=25 |
| o0w_b1_o4 | lanes_oa.json | o0 | running | 4495595 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p4] round B=38 maxlen=1961 208s 76 tok/s active=42 |
| o0c_b1_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b1_o1,o0w_b1_o4 |  |
| o0c_b1_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b1_o1,o0w_b1_o4 |  |
| o0w_b2_o1 | lanes_oa.json | o0 | queued (released) |  |  |  |  |  |
| o0w_b2_o4 | lanes_oa.json | o0 | queued (released) |  |  |  |  |  |
| o0c_b2_o1 | lanes_oa.json | o0 | queued (released) |  |  |  | o0w_b2_o1,o0w_b2_o4 |  |
| o0c_b2_o4 | lanes_oa.json | o0 | queued (released) |  |  |  | o0w_b2_o1,o0w_b2_o4 |  |
| o0w_b3_o1 | lanes_oa.json | o0 | queued (released) |  |  |  |  |  |
| o0w_b3_o4 | lanes_oa.json | o0 | queued (released) |  |  |  |  |  |
| o0c_b3_o1 | lanes_oa.json | o0 | queued (released) |  |  |  | o0w_b3_o1,o0w_b3_o4 |  |
| o0c_b3_o4 | lanes_oa.json | o0 | queued (released) |  |  |  | o0w_b3_o1,o0w_b3_o4 |  |
| o0w_b4_o1 | lanes_oa.json | o0 | held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows) |  |  |  |  |  |
| o0w_b4_o4 | lanes_oa.json | o0 | held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows) |  |  |  |  |  |
| o0c_b4_o1 | lanes_oa.json | o0 | held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows) |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0c_b4_o4 | lanes_oa.json | o0 | held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows) |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0w_s20_o3 | lanes_oa.json | o0 | queued (released) |  |  |  |  |  |
| o0c_s20_o1 | lanes_oa.json | o0 | queued (released) |  |  |  | o0w_s20_o3 |  |
| o0c_s20_o4 | lanes_oa.json | o0 | queued (released) |  |  |  | o0w_s20_o3 |  |

## Coverage (unique keys; ids and text stay private under outputs/phase_o)

| kind | item | realized | target | pending |
|---|---|---|---|---|
| keys | o0/gen/c_ouro_r1.jsonl | 60 |  |  |
| keys | o0/gen/w_nat_ouro_p1.jsonl | 55 |  |  |
| keys | o0/gen/w_nat_ouro_p4.jsonl | 38 |  |  |
| keys | o0/gen/w_pilot_ouro_p3.jsonl | 43 |  |  |
| o0_block_ids | b0 | 30 | 30 | 0 |
| o0_block_ids | b1 | 24 | 80 | 56 |
| o0_block_ids | b2 | 0 | 120 | 120 |
| o0_block_ids | b3 | 0 | 200 | 200 |
| o0_block_ids | b4 | 0 | 88 | 88 |
| o0_block_ids | s20 | 0 | 128 | 128 |

## Allocations since the Phase O start (sacct)

| job | name | state | GPUs | hours in window | GPU-h | worst-case reserve GPU-h |
|---|---|---|---|---|---|---|
| 4491374 | wtg_i_h200x1 | RUNNING | 1 | 0.295 | 0.295 | 0.85 |
| 4495595 | wtg_i_h200x4 | RUNNING | 4 | 0.295 | 1.179 | 58.74 |
| 4496750 | wtg_i_h200x1 | RUNNING | 1 | 0.295 | 0.295 | 2.79 |
| 4498484 | wtg_i_h200x1 | RUNNING | 1 | 0.295 | 0.295 | 15.57 |
| 4498655 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4498711 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4499350 | wtg_i_h100x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4501256 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4501259 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4504868 | wtg_i_h100x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4505062 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4506811 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4507046 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 24.0 |
| 4509327 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 2.92 |
| 4509328 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 2.92 |
| 4509329 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 2.92 |
| 4509330 | wtg_i_h200x1 | PENDING | 1 | 0.0 | 0.0 | 2.92 |
| 4509814 | wtg_i_h200x4 | PENDING | 4 | 0.0 | 0.0 | 96.0 |
| 4510275 | wtg_i_h200x8 | PENDING | 8 | 0.0 | 0.0 | 192.0 |

## Outstanding lanes and exact resume commands

Runners skip keys already written. `bash script/phase_o.sh resume` checks the dispatcher and reporter; held lanes are released with `bash script/phase_o.sh submit --lanes TAG[,TAG]` (O0 blocks: automatically by the budget gate in `python src/o_status.py --release`).

- `o0_pilot_ouro3` (running): `bash script/run_hf_ouro.sh {gpu} o0_pilot_ouro3 'o0_ouro.py --task w --set pilot --depth 3'`
- `o0w_b1_o1` (running): `bash script/run_hf_ouro.sh {gpu} o0w_b1_o1 'o0_ouro.py --task w --block b1 --depth 1'`
- `o0w_b1_o4` (running): `bash script/run_hf_ouro.sh {gpu} o0w_b1_o4 'o0_ouro.py --task w --block b1 --depth 4'`
- `o0c_b1_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b1_o1 'o0_ouro.py --task c --block b1 --depth 1'`
- `o0c_b1_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b1_o4 'o0_ouro.py --task c --block b1 --depth 4'`
- `o0w_b2_o1` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0w_b2_o1 'o0_ouro.py --task w --block b2 --depth 1'`
- `o0w_b2_o4` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0w_b2_o4 'o0_ouro.py --task w --block b2 --depth 4'`
- `o0c_b2_o1` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o1 'o0_ouro.py --task c --block b2 --depth 1'`
- `o0c_b2_o4` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o4 'o0_ouro.py --task c --block b2 --depth 4'`
- `o0w_b3_o1` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0w_b3_o1 'o0_ouro.py --task w --block b3 --depth 1'`
- `o0w_b3_o4` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0w_b3_o4 'o0_ouro.py --task w --block b3 --depth 4'`
- `o0c_b3_o1` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o1 'o0_ouro.py --task c --block b3 --depth 1'`
- `o0c_b3_o4` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o4 'o0_ouro.py --task c --block b3 --depth 4'`
- `o0w_b4_o1` (held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows)): `bash script/run_hf_ouro.sh {gpu} o0w_b4_o1 'o0_ouro.py --task w --block b4 --depth 1'`
- `o0w_b4_o4` (held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows)): `bash script/run_hf_ouro.sh {gpu} o0w_b4_o4 'o0_ouro.py --task w --block b4 --depth 4'`
- `o0c_b4_o1` (held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows)): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o1 'o0_ouro.py --task c --block b4 --depth 1'`
- `o0c_b4_o4` (held (budget: released by lane A (o_status.py --release) after the previous block completes and the O0 20 GPU-h cap allows)): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o4 'o0_ouro.py --task c --block b4 --depth 4'`
- `o0w_s20_o3` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0w_s20_o3 'o0_ouro.py --task w --block s20 --depth 3'`
- `o0c_s20_o1` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0c_s20_o1 'o0_ouro.py --task c --block s20 --depth 1 --writers 3'`
- `o0c_s20_o4` (queued (released)): `bash script/run_hf_ouro.sh {gpu} o0c_s20_o4 'o0_ouro.py --task c --block s20 --depth 4 --writers 3'`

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
4491374 wtg_i_h200x1 RUNNING 23:08:50 51:10 gres/gpu:1 aisciit04
4495595 wtg_i_h200x4 RUNNING 9:18:53 14:41:07 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 8:25:48 15:34:12 gres/gpu:1 aisciit04
4496750 wtg_i_h200x1 RUNNING 21:12:41 2:47:19 gres/gpu:1 aisciit05
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4505065 wtgi_disp PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4495575 wtgi_disp RUNNING 1-11:58:50 1:10 N/A compt266
4496363 wtgm_report RUNNING 1-10:17:41 1:42:19 N/A compt361
4505076 wtgn_report RUNNING 1-07:48:29 4:11:31 N/A compt312
4495576 wtgjkl_report RUNNING 1-07:07:26 4:52:34 N/A compt273
4484752 cpu-workspace RUNNING 5-01:12:43 5-08:47:17 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
