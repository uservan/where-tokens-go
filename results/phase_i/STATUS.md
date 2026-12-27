# Phase I status — 2026-12-27 15:35 EST

Lanes: 16 completed / 4 running / 14 queued of 34. Runner GPU-hours so far: 8.9 (excludes server start-up). Concurrent Phase I GPU cap: 4.

completed = '[i] TAG all done' logged; running = live Slurm allocation; queued = waiting for dependencies or a free GPU (never reported as completed). Failed task exits are listed; every runner resumes by key.

| lane | status | job | launches | started | failed task exits | last progress |
|---|---|---|---|---|---|---|
| ouro_val2 | completed | 4479132 | 1 | 12-27 12:18 |  |  |
| i8a_tml1 | completed | 4479132 | 1 | 12-27 11:37 |  | [i i8 tml p1] done 876/876 failed=0 gpu_hours=0.13 |
| i8a_tml5 | completed | 4479133 | 1 | 12-27 11:37 |  | [i i8 tml p5] done 876/876 failed=0 gpu_hours=0.67 |
| i8a_dory1 | completed | 4479134 | 1 | 12-27 11:37 |  | [i i8 dory p1] done 876/876 failed=0 gpu_hours=0.17 |
| i8a_dory4 | completed | 4479135 | 1 | 12-27 11:37 |  | [i i8 dory p4] done 876/876 failed=0 gpu_hours=0.35 |
| ouro_val | completed | 4479135 | 1 | 12-27 12:04 | ouro_hf.py:1;ouro_hf.py:1;ouro_hf.py:1 |  |
| i8r_tml1 | completed | 4479133 | 1 | 12-27 12:24 |  | [i5_i8_tml_r1] done 8100/8100 failed=0 gpu_hours=0.11 |
| i8r_tml5 | completed | 4479132 | 1 | 12-27 12:37 |  | [i5_i8_tml_r5] done 8100/8100 failed=0 gpu_hours=0.10 |
| i8r_dory1 | completed | 4479135 | 1 | 12-27 12:08 |  | [i5_i8_dory_r1] done 8100/8100 failed=0 gpu_hours=0.03 |
| i8r_dory4 | completed | 4479134 | 1 | 12-27 12:46 |  | [i5_i8_dory_r4] done 8100/8100 failed=0 gpu_hours=0.04 |
| hist_tml1 | completed | 4479132 | 1 | 12-27 11:50 | i_read.py:143 | [i direct tml p1] done 8480/8480 failed=0 gpu_hours=0.01 |
| hist_tml5 | completed | 4479134 | 1 | 12-27 11:51 | i_read.py:143 | [i direct tml p5] done 8480/8480 failed=0 gpu_hours=0.03 |
| hist_dory1 | completed | 4479135 | 1 | 12-27 12:57 |  | [i direct dory p1] done 8480/8480 failed=0 gpu_hours=0.01 |
| hist_dory4 | completed | 4479133 | 1 | 12-27 13:00 |  | [i direct dory p4] done 8480/8480 failed=0 gpu_hours=0.03 |
| ouro_p4 | running | 4479132 | 1 | 12-27 13:11 | ouro_hf.py:143 | [ouro gen logic p4] round B=4 maxlen=14543 322s 17 tok/s active=3 |
| ouro_p1 | running | 4479134 | 1 | 12-27 13:35 |  | [ouro gen logic p1] round B=20 maxlen=12549 152s 265 tok/s active=57 |
| i8s23_tml1 | completed | 4479135 | 1 | 12-27 14:22 |  | [i i8 tml p1] done 1800/1800 failed=0 gpu_hours=0.27 |
| i8s23_tml5 | completed | 4479135 | 1 | 12-27 14:40 |  | [i i8 tml p5] done 1800/1800 failed=0 gpu_hours=0.53 |
| i8s23_dory1 | running | 4479133 | 1 | 12-27 15:04 |  | [i i8 dory p1] 400/1800 failed=0 18.6m |
| i8s23_dory4 | running | 4479135 | 1 | 12-27 15:15 |  | [i i8 dory p4] 800/1800 failed=0 17.4m |
| i6_tml1 | queued |  |  |  |  |  |
| i6_tml5 | queued |  |  |  |  |  |
| i6_dory1 | queued |  |  |  |  |  |
| i6_dory4 | queued |  |  |  |  |  |
| i7_tml2 | queued |  |  |  |  |  |
| i7_tml4 | queued |  |  |  |  |  |
| i7_tml3 | queued |  |  |  |  |  |
| i7_dory2 | queued |  |  |  |  |  |
| ouro_read_r1 | queued |  |  |  |  |  |
| ouro_read_r4 | queued |  |  |  |  |  |
| ouro_p2 | queued |  |  |  |  |  |
| ouro_p3 | queued |  |  |  |  |  |
| i2aud_qwen | queued |  |  |  |  |  |
| i2aud_glm | queued |  |  |  |  |  |

## I8 trajectories (target 900 per model x depth x seed)

| model | depth | seed | done |
|---|---|---|---|
| dory | 1 | 9101 | 900 |
| dory | 1 | 9102 | 538 |
| dory | 4 | 9101 | 900 |
| dory | 4 | 9102 | 825 |
| dory | 4 | 9103 | 24 |
| tml | 1 | 9101 | 900 |
| tml | 1 | 9102 | 900 |
| tml | 1 | 9103 | 900 |
| tml | 5 | 9101 | 900 |
| tml | 5 | 9102 | 900 |
| tml | 5 | 9103 | 900 |

## Output files (unique keys)

| file | keys |
|---|---|
| direct_dory_p1 | 8480 |
| direct_dory_p4 | 8480 |
| direct_tml_p1 | 8480 |
| direct_tml_p5 | 8480 |
| i3_hist_dory_r1 | 28198 |
| i3_hist_dory_r4 | 28198 |
| i3_hist_tml_r1 | 28106 |
| i3_hist_tml_r5 | 28106 |
| i3_i8_dory_r1 | 18745 |
| i3_i8_dory_r4 | 18745 |
| i3_i8_tml_r1 | 18733 |
| i3_i8_tml_r5 | 18733 |
| i4mc_hist_dory_r1 | 2098 |
| i4mc_hist_dory_r4 | 2098 |
| i4mc_hist_tml_r1 | 2098 |
| i4mc_hist_tml_r5 | 2098 |
| i5_hist_dory_r1 | 12339 |
| i5_hist_dory_r4 | 12339 |
| i5_hist_tml_r1 | 12339 |
| i5_hist_tml_r5 | 12339 |
| i5_i8_dory_r1 | 8100 |
| i5_i8_dory_r4 | 8100 |
| i5_i8_tml_r1 | 8100 |
| i5_i8_tml_r5 | 8100 |
| i8_dory_p1 | 1436 |
| i8_dory_p4 | 1749 |
| i8_tml_p1 | 2700 |
| i8_tml_p5 | 2700 |
| ouro_logic_p1 | 231 |
| ouro_logic_p4 | 192 |

## Allocations

```
4471937 wtg_h200x4s RUNNING 11:20:06 39:54 gres/gpu:4
4467619 wtg_h200x4 RUNNING 1-22:58:44 1:01:16 gres/gpu:4
4479132 wtg_h200x1 RUNNING 7:15:40 4:44:20 gres/gpu:1
4479133 wtg_h200x1 RUNNING 7:15:40 4:44:20 gres/gpu:1
4479136 wtg_h200x2 RUNNING 6:17:32 5:42:28 gres/gpu:2
4479134 wtg_h200x1 RUNNING 6:37:33 5:22:27 gres/gpu:1
4479135 wtg_h200x1 RUNNING 6:37:33 5:22:27 gres/gpu:1
4484848 wtgi_disp RUNNING 3:58:25 1-08:01:35 N/A
4484752 cpu-workspace RUNNING 4:40:28 10-05:19:32 N/A
```

## Resume

All runners skip existing keys. `bash script/phase_i.sh resume` (re-submits the dispatcher job if it is not queued; it relaunches unfinished lanes). Lane commands: `script/lanes_i.json`.
