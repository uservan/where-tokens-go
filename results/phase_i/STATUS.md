# Phase I status — 2026-12-27 11:45 EST

Lanes: 0 completed / 4 running / 16 queued of 20. Runner GPU-hours so far: 0.1 (excludes server start-up). Concurrent Phase I GPU cap: 4.

completed = '[i] TAG all done' logged; running = live Slurm allocation; queued = waiting for dependencies or a free GPU (never reported as completed). Failed task exits are listed; every runner resumes by key.

| lane | status | job | launches | started | failed task exits | last progress |
|---|---|---|---|---|---|---|
| i8a_tml1 | running | 4479132 | 1 | 12-27 11:37 |  | [i i8 tml p1] 600/876 failed=0 3.3m |
| i8a_tml5 | running | 4479133 | 1 | 12-27 11:37 |  | [i i8 tml p5] todo=876 |
| i8a_dory1 | running | 4479134 | 1 | 12-27 11:37 |  | [i i8 dory p1] 400/876 failed=0 4.1m |
| i8a_dory4 | running | 4479135 | 1 | 12-27 11:37 |  | [i i8 dory p4] todo=876 |
| i8r_tml1 | queued |  |  |  |  |  |
| i8r_tml5 | queued |  |  |  |  |  |
| i8r_dory1 | queued |  |  |  |  |  |
| i8r_dory4 | queued |  |  |  |  |  |
| hist_tml1 | queued |  |  |  |  |  |
| hist_tml5 | queued |  |  |  |  |  |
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
| dory | 1 | 9101 | 542 |
| dory | 4 | 9101 | 184 |
| tml | 1 | 9101 | 692 |
| tml | 5 | 9101 | 127 |

## Output files (unique keys)

| file | keys |
|---|---|
| i8_dory_p1 | 542 |
| i8_dory_p4 | 183 |
| i8_tml_p1 | 692 |
| i8_tml_p5 | 126 |

## Allocations

```
4471937 wtg_h200x4s RUNNING 7:30:31 4:29:29 gres/gpu:4
4467619 wtg_h200x4 RUNNING 1-19:09:09 4:50:51 gres/gpu:4
4479132 wtg_h200x1 RUNNING 3:26:05 8:33:55 gres/gpu:1
4479133 wtg_h200x1 RUNNING 3:26:05 8:33:55 gres/gpu:1
4479136 wtg_h200x2 RUNNING 2:27:57 9:32:03 gres/gpu:2
4479134 wtg_h200x1 RUNNING 2:47:58 9:12:02 gres/gpu:1
4479135 wtg_h200x1 RUNNING 2:47:58 9:12:02 gres/gpu:1
4484848 wtgi_disp RUNNING 8:50 1-11:51:10 N/A
4484752 cpu-workspace RUNNING 50:53 10-09:09:07 N/A
```

## Resume

All runners skip existing keys. `bash script/phase_i.sh resume` (re-submits the dispatcher job if it is not queued; it relaunches unfinished lanes). Lane commands: `script/lanes_i.json`.
