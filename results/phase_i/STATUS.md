# Phase I status — 2026-12-27 12:19 EST

Lanes: 5 completed / 4 running / 13 queued of 22. Runner GPU-hours so far: 1.0 (excludes server start-up). Concurrent Phase I GPU cap: 4.

completed = '[i] TAG all done' logged; running = live Slurm allocation; queued = waiting for dependencies or a free GPU (never reported as completed). Failed task exits are listed; every runner resumes by key.

| lane | status | job | launches | started | failed task exits | last progress |
|---|---|---|---|---|---|---|
| ouro_val2 | running | 4479132 | 1 | 12-27 12:18 |  |  |
| i8a_tml1 | completed | 4479132 | 1 | 12-27 11:37 |  | [i i8 tml p1] done 876/876 failed=0 gpu_hours=0.13 |
| i8a_tml5 | running | 4479133 | 1 | 12-27 11:37 |  | [i i8 tml p5] 800/876 failed=0 28.7m |
| i8a_dory1 | completed | 4479134 | 1 | 12-27 11:37 |  | [i i8 dory p1] done 876/876 failed=0 gpu_hours=0.17 |
| i8a_dory4 | completed | 4479135 | 1 | 12-27 11:37 |  | [i i8 dory p4] done 876/876 failed=0 gpu_hours=0.35 |
| ouro_val | completed | 4479135 | 1 | 12-27 12:04 | ouro_hf.py:1;ouro_hf.py:1;ouro_hf.py:1 |  |
| i8r_tml1 | queued |  |  |  |  |  |
| i8r_tml5 | queued |  |  |  |  |  |
| i8r_dory1 | running | 4479135 | 1 | 12-27 12:08 |  | [i3_i8_dory_r1] 2000/18745 failed=0 5.4m |
| i8r_dory4 | queued |  |  |  |  |  |
| hist_tml1 | completed | 4479132 | 1 | 12-27 11:50 | i_read.py:143 | [i direct tml p1] done 8480/8480 failed=0 gpu_hours=0.01 |
| hist_tml5 | running | 4479134 | 1 | 12-27 11:51 | i_read.py:143 | [i3_hist_tml_r5] 16000/24408 failed=0 16.7m |
| hist_dory1 | queued |  |  |  |  |  |
| hist_dory4 | queued |  |  |  |  |  |
| i8s23_tml1 | queued |  |  |  |  |  |
| i8s23_tml5 | queued |  |  |  |  |  |
| i8s23_dory1 | queued |  |  |  |  |  |
| i8s23_dory4 | queued |  |  |  |  |  |
| i6_tml1 | queued |  |  |  |  |  |
| i6_tml5 | queued |  |  |  |  |  |
| i6_dory1 | queued |  |  |  |  |  |
| i6_dory4 | queued |  |  |  |  |  |

## I8 trajectories (target 900 per model x depth x seed)

| model | depth | seed | done |
|---|---|---|---|
| dory | 1 | 9101 | 900 |
| dory | 4 | 9101 | 900 |
| tml | 1 | 9101 | 900 |
| tml | 5 | 9101 | 885 |

## Output files (unique keys)

| file | keys |
|---|---|
| direct_tml_p1 | 8480 |
| i3_hist_tml_r1 | 28106 |
| i3_hist_tml_r5 | 21642 |
| i3_i8_dory_r1 | 3396 |
| i4mc_hist_tml_r1 | 2098 |
| i5_hist_tml_r1 | 12339 |
| i8_dory_p1 | 900 |
| i8_dory_p4 | 900 |
| i8_tml_p1 | 900 |
| i8_tml_p5 | 885 |

## Allocations

```
4471937 wtg_h200x4s RUNNING 8:03:42 3:56:18 gres/gpu:4
4467619 wtg_h200x4 RUNNING 1-19:42:20 4:17:40 gres/gpu:4
4479132 wtg_h200x1 RUNNING 3:59:16 8:00:44 gres/gpu:1
4479133 wtg_h200x1 RUNNING 3:59:16 8:00:44 gres/gpu:1
4479136 wtg_h200x2 RUNNING 3:01:08 8:58:52 gres/gpu:2
4479134 wtg_h200x1 RUNNING 3:21:09 8:38:51 gres/gpu:1
4479135 wtg_h200x1 RUNNING 3:21:09 8:38:51 gres/gpu:1
4484848 wtgi_disp RUNNING 42:01 1-11:17:59 N/A
4484752 cpu-workspace RUNNING 1:24:04 10-08:35:56 N/A
```

## Resume

All runners skip existing keys. `bash script/phase_i.sh resume` (re-submits the dispatcher job if it is not queued; it relaunches unfinished lanes). Lane commands: `script/lanes_i.json`.
