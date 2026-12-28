# Phases J-L status — 2026-12-28 00:42 EST

Lanes (50: Phase I repair + J-L): 26 completed, 23 queued, 1 running.

GPU cap 8 (soft group caps {'tml': 2, 'dory': 2, 'ouro': 1, 'phase_i': 1, 'interv': 2}). Allocated GPU-hours since 2026-12-28: **0.4** (sacct, idle included); active J-L runner GPU-hours: 0.0.

Status meanings: completed = every task of the lane exited 0; incomplete = a run ended with failed tasks (relaunched, resume by key); quarantined = relaunched too often, needs inspection; queued = waiting for dependencies or a GPU. Queued work is never reported as complete.

| lane | src | group | status | job | host | launches | started | failed task exits | last progress |
|---|---|---|---|---|---|---|---|---|---|
| ouro_val2 | phase_i | ouro | completed | 4479132 |  | 1 | 12-27 12:18 |  |  |
| i8a_tml1 | phase_i |  | completed | 4479132 |  | 1 | 12-27 11:37 |  | [i i8 tml p1] done 876/876 failed=0 gpu_hours=0.13 |
| i8a_tml5 | phase_i |  | completed | 4479133 |  | 1 | 12-27 11:37 |  | [i i8 tml p5] done 876/876 failed=0 gpu_hours=0.67 |
| i8a_dory1 | phase_i |  | completed | 4479134 |  | 1 | 12-27 11:37 |  | [i i8 dory p1] done 876/876 failed=0 gpu_hours=0.17 |
| i8a_dory4 | phase_i |  | completed | 4479135 |  | 1 | 12-27 11:37 |  | [i i8 dory p4] done 876/876 failed=0 gpu_hours=0.35 |
| ouro_val | phase_i | ouro | completed | 4479135 |  | 1 | 12-27 12:04 | ouro_hf.py:1x3 |  |
| i8r_tml1 | phase_i |  | completed | 4479133 |  | 1 | 12-27 12:24 |  | [i5_i8_tml_r1] done 8100/8100 failed=0 gpu_hours=0.11 |
| i8r_tml5 | phase_i |  | completed | 4479132 |  | 1 | 12-27 12:37 |  | [i5_i8_tml_r5] done 8100/8100 failed=0 gpu_hours=0.10 |
| i8r_dory1 | phase_i |  | completed | 4479135 |  | 1 | 12-27 12:08 |  | [i5_i8_dory_r1] done 8100/8100 failed=0 gpu_hours=0.03 |
| i8r_dory4 | phase_i |  | completed | 4479134 |  | 1 | 12-27 12:46 |  | [i5_i8_dory_r4] done 8100/8100 failed=0 gpu_hours=0.04 |
| hist_tml1 | phase_i |  | completed | 4479132 |  | 1 | 12-27 11:50 | i_read.py:143x1 | [i direct tml p1] done 8480/8480 failed=0 gpu_hours=0.01 |
| hist_tml5 | phase_i |  | completed | 4479134 |  | 1 | 12-27 11:51 | i_read.py:143x1 | [i direct tml p5] done 8480/8480 failed=0 gpu_hours=0.03 |
| hist_dory1 | phase_i |  | completed | 4479135 |  | 1 | 12-27 12:57 |  | [i direct dory p1] done 8480/8480 failed=0 gpu_hours=0.01 |
| hist_dory4 | phase_i |  | completed | 4479133 |  | 1 | 12-27 13:00 |  | [i direct dory p4] done 8480/8480 failed=0 gpu_hours=0.03 |
| ouro_p4b | phase_i | ouro | queued |  |  |  |  |  |  |
| ouro_p1 | phase_i | ouro | completed | 4479134 |  | 1 | 12-27 13:35 |  | [ouro gen nat p1] done gpu_hours=2.02 tokens=2685189 |
| i8s23_tml1 | phase_i |  | completed | 4479135 |  | 1 | 12-27 14:22 |  | [i i8 tml p1] done 1800/1800 failed=0 gpu_hours=0.27 |
| i8s23_tml5 | phase_i |  | completed | 4479135 |  | 1 | 12-27 14:40 |  | [i i8 tml p5] done 1800/1800 failed=0 gpu_hours=0.53 |
| i8s23_dory1 | phase_i |  | completed | 4479133 |  | 1 | 12-27 15:04 |  | [i i8 dory p1] done 1800/1800 failed=0 gpu_hours=2.06 |
| i8s23_dory4 | phase_i |  | completed | 4479135 |  | 1 | 12-27 15:15 |  | [i i8 dory p4] done 1800/1800 failed=0 gpu_hours=0.70 |
| i6_tml1 | phase_i |  | completed | 4479135 |  | 1 | 12-27 15:58 |  | [i i6 tml p1] done 7500/7500 failed=0 gpu_hours=0.62 |
| i6_tml5 | phase_i |  | completed | 4479135 |  | 1 | 12-27 16:40 |  | [i i6 tml p5] done 7500/7500 failed=0 gpu_hours=1.78 |
| i6_dory1 | phase_i |  | completed | 4479136 |  | 2 | 12-27 20:20 |  | [i i6 dory p1] done 2800/2800 failed=0 gpu_hours=0.42 |
| i6_dory4 | phase_i | phase_i | running | 4488102 |  | 2 | 12-28 00:22 |  | [i i6 dory p4] 200/581 failed=0 10.7m |
| i7_tml2 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:13 |  | [i3_hist_i7_mc_tml_r2] done 1318/1318 failed=0 gpu_hours=0.02 |
| i7_tml4 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:26 |  | [i3_hist_i7_mc_tml_r4] done 1318/1318 failed=0 gpu_hours=0.03 |
| i7_tml3 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:42 |  | [i3_hist_i7_mc_tml_r3] done 1318/1318 failed=0 gpu_hours=0.02 |
| i7_dory2 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:53 |  | [i3_hist_i7_mc_dory_r2] done 1345/1345 failed=0 gpu_hours=0.06 |
| ouro_read_r1 | phase_i | ouro | queued |  |  |  |  |  |  |
| ouro_read_r4 | phase_i | ouro | queued |  |  |  |  |  |  |
| ouro_p2 | phase_i | ouro | queued (allocation ended, will relaunch) | 4479134 |  | 1 | 12-27 20:07 |  | [ouro gen syn p2] round B=27 maxlen=4477 143s 218 tok/s active=18 |
| ouro_p3 | phase_i | ouro | queued (allocation ended, will relaunch) | 4479136 |  | 1 | 12-27 20:48 |  | [ouro gen syn p3] round B=34 maxlen=2430 178s 259 tok/s active=41 |
| i2aud_qwen | phase_i | phase_i | queued |  |  |  |  |  |  |
| i2aud_glm | phase_i | phase_i | queued |  |  |  |  |  |  |
| jkl_w_tml1 | jkl | tml | queued |  |  |  |  |  |  |
| jkl_w_tml5 | jkl | tml | queued |  |  |  |  |  |  |
| jkl_j1s_tml1 | jkl | tml | queued |  |  |  |  |  |  |
| jkl_j1s_tml5 | jkl | tml | queued |  |  |  |  |  |  |
| jkl_l1c_tml1 | jkl | tml | queued |  |  |  |  |  |  |
| jkl_l1c_tml5 | jkl | tml | queued |  |  |  |  |  |  |
| jkl_w_dory1 | jkl | dory | queued |  |  |  |  |  |  |
| jkl_w_dory4 | jkl | dory | queued |  |  |  |  |  |  |
| jkl_j1s_dory1 | jkl | dory | queued |  |  |  |  |  |  |
| jkl_j1s_dory4 | jkl | dory | queued |  |  |  |  |  |  |
| jkl_l1c_dory1 | jkl | dory | queued |  |  |  |  |  |  |
| jkl_l1c_dory4 | jkl | dory | queued |  |  |  |  |  |  |
| jkl_j0_dory | jkl | interv | queued |  |  |  |  |  |  |
| jkl_j1hf_dory | jkl | interv | queued |  |  |  |  |  |  |
| jkl_j0_tml | jkl | interv | queued |  |  |  |  |  |  |
| jkl_j1hf_tml | jkl | interv | queued |  |  |  |  |  |  |

## J-L outputs (unique keys)

| file | keys | target |
|---|---|---|

## Allocations (sacct, since J-L start)

| job | name | state | node | GPUs | GPU-h |
|---|---|---|---|---|---|
| 4486146 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4486147 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4486148 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4487919 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4488080 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4488081 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4488084 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4488088 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4488102 | wtg_i_h100x1 | RUNNING | gput072 | 1 | 0.422 |
| 4488103 | wtg_i_h100x1 | PENDING | None assigned | 0 | 0.0 |
| 4488107 | wtg_i_h100x1 | PENDING | None assigned | 0 | 0.0 |

## Live queue

```
4486148 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4486147 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4486146 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4487919 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488084 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488081 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488080 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488088 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488067 wtgi_disp RUNNING 35:19 1-11:24:41 N/A compt271
4484752 cpu-workspace RUNNING 13:47:18 9-20:12:42 N/A compt369
4488103 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488107 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488102 wtg_i_h100x1 RUNNING 25:19 23:34:41 gres/gpu:1 gput072
```

## Resume

All runners skip existing keys. `bash script/phase_jkl.sh resume` re-submits the shared dispatcher job if it is not queued; it relaunches unfinished lanes of script/lanes_i.json and script/lanes_jkl.json and keeps holders queued.
