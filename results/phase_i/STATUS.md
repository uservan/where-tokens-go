# Phase I status — 2026-12-27 13:41 EST

Lanes: 12 completed / 4 running / 18 queued of 34. Runner GPU-hours so far: 4.9 (excludes server start-up). Concurrent Phase I GPU cap: 4.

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
| hist_dory1 | running | 4479135 | 1 | 12-27 12:57 |  | [i3_hist_dory_r1] 20000/28198 failed=0 39.5m |
| hist_dory4 | running | 4479133 | 1 | 12-27 13:00 |  | [i3_hist_dory_r4] 14000/28198 failed=0 35.7m |
| ouro_p4 | running | 4479132 | 1 | 12-27 13:11 | ouro_hf.py:143 | [ouro gen logic p4] round B=27 maxlen=2323 226s 202 tok/s active=45 |
| ouro_p1 | running | 4479134 | 1 | 12-27 13:35 |  | [ouro gen logic p1] round B=48 maxlen=4341 101s 945 tok/s active=76 |
| i8s23_tml1 | queued |  |  |  |  |  |
| i8s23_tml5 | queued |  |  |  |  |  |
| i8s23_dory1 | queued |  |  |  |  |  |
| i8s23_dory4 | queued |  |  |  |  |  |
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
| dory | 4 | 9101 | 900 |
| tml | 1 | 9101 | 900 |
| tml | 5 | 9101 | 900 |

## Output files (unique keys)

| file | keys |
|---|---|
| direct_tml_p1 | 8480 |
| direct_tml_p5 | 8480 |
| i3_hist_dory_r1 | 21195 |
| i3_hist_dory_r4 | 15671 |
| i3_hist_tml_r1 | 28106 |
| i3_hist_tml_r5 | 28106 |
| i3_i8_dory_r1 | 18745 |
| i3_i8_dory_r4 | 18745 |
| i3_i8_tml_r1 | 18733 |
| i3_i8_tml_r5 | 18733 |
| i4mc_hist_tml_r1 | 2098 |
| i4mc_hist_tml_r5 | 2098 |
| i5_hist_tml_r1 | 12339 |
| i5_hist_tml_r5 | 12339 |
| i5_i8_dory_r1 | 8100 |
| i5_i8_dory_r4 | 8100 |
| i5_i8_tml_r1 | 8100 |
| i5_i8_tml_r5 | 8100 |
| i8_dory_p1 | 900 |
| i8_dory_p4 | 900 |
| i8_tml_p1 | 900 |
| i8_tml_p5 | 900 |
| ouro_logic_p1 | 20 |
| ouro_logic_p4 | 54 |

## Allocations

```
4471937 wtg_h200x4s RUNNING 9:26:12 2:33:48 gres/gpu:4
4467619 wtg_h200x4 RUNNING 1-21:04:50 2:55:10 gres/gpu:4
4479132 wtg_h200x1 RUNNING 5:21:46 6:38:14 gres/gpu:1
4479133 wtg_h200x1 RUNNING 5:21:46 6:38:14 gres/gpu:1
4479136 wtg_h200x2 RUNNING 4:23:38 7:36:22 gres/gpu:2
4479134 wtg_h200x1 RUNNING 4:43:39 7:16:21 gres/gpu:1
4479135 wtg_h200x1 RUNNING 4:43:39 7:16:21 gres/gpu:1
4484848 wtgi_disp RUNNING 2:04:31 1-09:55:29 N/A
4484752 cpu-workspace RUNNING 2:46:34 10-07:13:26 N/A
```

## Resume

All runners skip existing keys. `bash script/phase_i.sh resume` (re-submits the dispatcher job if it is not queued; it relaunches unfinished lanes). Lane commands: `script/lanes_i.json`.
