# Phase N status — 2026-12-31 04:00 EST

Plan: docs/phase-n-cross-model-evidence.md. Lane files: script/lanes_n.json. Lanes (0): none.

**Budget (first wave from 2026-12-31T03:53:45).** Allocated GPU-hours of every wtg_i_* holder since then (sacct, clipped to the window): **0.4 / 96**. These hours include idle holders, which are kept queued and running on purpose (user instruction), and the Phase I / J-L / M lanes that share them. Active Phase N runner GPU-hours: 0.0 (N5 0.0; reserve 38.4). Details: [costs.csv](costs.csv).

Status meanings: completed = every task exited 0 ('[i] TAG all done'); running = live Slurm step; incomplete = failed tasks, relaunched and resumed by key; quarantined = launched 6 times; held = not released; queued = waiting for dependencies or a GPU. Queued work is never reported as complete.

| lane | file | group | status | Slurm job | launches | started | after | failed task exits | last progress |
|---|---|---|---|---|---|---|---|---|---|
| (no Phase N GPU lanes yet) | | | | | | | | | |

## Outputs (unique keys under outputs/phase_n; ids and text stay private)

| file | keys | target | pending keys |
|---|---|---|---|
| (none yet) | | | |

## Allocations since the Phase N start (sacct, real job IDs)

| job | name | state | node | GPUs | hours in window | GPU-h | CPU-h |
|---|---|---|---|---|---|---|---|
| 4488430 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 0.106 | 0.106 | 1.278 |
| 4488676 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 0.106 | 0.106 | 1.278 |
| 4491372 | wtg_i_h200x1 | RUNNING | aisciit04 | 1 | 0.106 | 0.106 | 1.278 |
| 4493787 | wtg_i_h100x1 | RUNNING | gput073 | 1 | 0.106 | 0.106 | 0.852 |

## Outstanding lanes and exact resume commands

No Phase N GPU lanes submitted yet.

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
4488430 wtg_i_h200x1 RUNNING 14:00:01 9:59:59 gres/gpu:1 aisciit03
4488676 wtg_i_h200x1 RUNNING 14:00:01 9:59:59 gres/gpu:1 aisciit03
4491372 wtg_i_h200x1 RUNNING 18:58 23:41:02 gres/gpu:1 aisciit04
4505065 wtgi_disp PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4495576 wtgjkl_report PENDING 0:00 1-12:00:00 N/A 
4495575 wtgi_disp RUNNING 3:51:16 1-08:08:44 N/A compt266
4496363 wtgm_report RUNNING 2:10:07 1-09:49:53 N/A compt361
4488168 wtgjkl_report RUNNING 1-11:00:56 59:04 N/A compt336
4484752 cpu-workspace RUNNING 3-17:05:09 6-16:54:51 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4493787 wtg_i_h100x1 RUNNING 1:18:43 22:41:17 gres/gpu:1 gput073
```
