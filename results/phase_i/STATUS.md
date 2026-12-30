# Phase I status — 2026-12-30 17:56 EST

Lanes: 33 completed / 0 running / 1 queued of 34. Runner GPU-hours so far: 64.8 (excludes server start-up). Concurrent Phase I GPU cap: 4.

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
| ouro_p4b | completed | 4488102 | 1 | 12-28 04:45 |  | [ouro gen nat p4] done gpu_hours=8.29 tokens=805561 |
| ouro_p1 | completed | 4479134 | 1 | 12-27 13:35 |  | [ouro gen nat p1] done gpu_hours=2.02 tokens=2685189 |
| i8s23_tml1 | completed | 4479135 | 1 | 12-27 14:22 |  | [i i8 tml p1] done 1800/1800 failed=0 gpu_hours=0.27 |
| i8s23_tml5 | completed | 4479135 | 1 | 12-27 14:40 |  | [i i8 tml p5] done 1800/1800 failed=0 gpu_hours=0.53 |
| i8s23_dory1 | completed | 4479133 | 1 | 12-27 15:04 |  | [i i8 dory p1] done 1800/1800 failed=0 gpu_hours=2.06 |
| i8s23_dory4 | completed | 4479135 | 1 | 12-27 15:15 |  | [i i8 dory p4] done 1800/1800 failed=0 gpu_hours=0.70 |
| i6_tml1 | completed | 4479135 | 1 | 12-27 15:58 |  | [i i6 tml p1] done 7500/7500 failed=0 gpu_hours=0.62 |
| i6_tml5 | completed | 4479135 | 1 | 12-27 16:40 |  | [i i6 tml p5] done 7500/7500 failed=0 gpu_hours=1.78 |
| i6_dory1 | completed | 4479136 | 2 | 12-27 20:20 |  | [i i6 dory p1] done 2800/2800 failed=0 gpu_hours=0.42 |
| i6_dory4 | completed | 4488102 | 2 | 12-28 00:22 |  | [i i6 dory p4] done 581/581 failed=0 gpu_hours=0.40 |
| i7_tml2 | completed | 4479134 | 1 | 12-27 19:13 |  | [i3_hist_i7_mc_tml_r2] done 1318/1318 failed=0 gpu_hours=0.02 |
| i7_tml4 | completed | 4479134 | 1 | 12-27 19:26 |  | [i3_hist_i7_mc_tml_r4] done 1318/1318 failed=0 gpu_hours=0.03 |
| i7_tml3 | completed | 4479134 | 1 | 12-27 19:42 |  | [i3_hist_i7_mc_tml_r3] done 1318/1318 failed=0 gpu_hours=0.02 |
| i7_dory2 | completed | 4479134 | 1 | 12-27 19:53 |  | [i3_hist_i7_mc_dory_r2] done 1345/1345 failed=0 gpu_hours=0.06 |
| ouro_read_r1b | completed | 4486147 | 1 | 12-28 16:21 |  | [ouro read r1] done gpu_hours=1.20 |
| ouro_read_r4b | completed | 4488102 | 1 | 12-28 14:54 |  | [ouro read r4] done gpu_hours=3.99 |
| ouro_p2 | completed | 4486147 | 2 | 12-28 05:18 |  | [ouro gen nat p2] done gpu_hours=10.88 tokens=1394312 |
| ouro_p3 | completed | 4486146 | 2 | 12-28 05:50 |  | [ouro gen nat p3] done gpu_hours=15.15 tokens=1158502 |
| i2aud_qwen | completed | 4486146 | 3 | 12-28 02:54 |  | [i2aud qwen] todo=595 |
| i2aud_glm | queued |  |  |  |  |  |

## I8 trajectories (target 900 per model x depth x seed)

| model | depth | seed | done |
|---|---|---|---|
| dory | 1 | 9101 | 900 |
| dory | 1 | 9102 | 900 |
| dory | 1 | 9103 | 900 |
| dory | 4 | 9101 | 900 |
| dory | 4 | 9102 | 900 |
| dory | 4 | 9103 | 900 |
| tml | 1 | 9101 | 900 |
| tml | 1 | 9102 | 900 |
| tml | 1 | 9103 | 900 |
| tml | 5 | 9101 | 900 |
| tml | 5 | 9102 | 900 |
| tml | 5 | 9103 | 900 |

## Output files (unique keys)

| file | keys |
|---|---|
| bench_dory_p1 | 0 |
| bench_dory_p2 | 0 |
| bench_dory_p4 | 0 |
| bench_tml_p1 | 0 |
| bench_tml_p2 | 0 |
| bench_tml_p3 | 0 |
| bench_tml_p4 | 0 |
| bench_tml_p5 | 0 |
| direct_dory_p1 | 8480 |
| direct_dory_p4 | 8480 |
| direct_tml_p1 | 8480 |
| direct_tml_p5 | 8480 |
| i3_hist_dory_r1 | 28198 |
| i3_hist_dory_r4 | 28198 |
| i3_hist_i7_mc_dory_r2 | 1345 |
| i3_hist_i7_mc_tml_r2 | 1318 |
| i3_hist_i7_mc_tml_r3 | 1318 |
| i3_hist_i7_mc_tml_r4 | 1318 |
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
| i6p_hist_dory_r1 | 2500 |
| i6p_hist_dory_r4 | 2500 |
| i6p_hist_tml_r1 | 2500 |
| i6p_hist_tml_r5 | 2500 |
| i8_dory_p1 | 2700 |
| i8_dory_p4 | 2700 |
| i8_tml_p1 | 2700 |
| i8_tml_p5 | 2700 |
| mc8192_dory_p1 | 7500 |
| mc8192_dory_p2 | 600 |
| mc8192_dory_p4 | 7500 |
| mc8192_tml_p1 | 7500 |
| mc8192_tml_p2 | 600 |
| mc8192_tml_p3 | 600 |
| mc8192_tml_p4 | 600 |
| mc8192_tml_p5 | 7500 |
| ouro_logic_p1 | 300 |
| ouro_logic_p4 | 300 |
| ouro_nat_p1 | 300 |
| ouro_nat_p2 | 300 |
| ouro_nat_p3 | 300 |
| ouro_nat_p4 | 300 |
| ouro_read_r1 | 8235 |
| ouro_read_r4 | 8235 |
| ouro_syn_p1 | 400 |
| ouro_syn_p2 | 400 |
| ouro_syn_p3 | 400 |
| ouro_syn_p4 | 400 |

## Allocations

```
4491374 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4491372 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4495595 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4
4496750 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4498484 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4498655 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4498711 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4501259 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4501256 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4488430 wtg_i_h200x1 RUNNING 3:56:01 20:03:59 gres/gpu:1
4488676 wtg_i_h200x1 RUNNING 3:56:01 20:03:59 gres/gpu:1
4488088 wtg_i_h200x1 RUNNING 20:45:35 3:14:25 gres/gpu:1
4488429 wtg_i_h200x1 RUNNING 19:15:28 4:44:32 gres/gpu:1
4488428 wtg_i_h200x1 RUNNING 19:38:30 4:21:30 gres/gpu:1
4496363 wtgm_report PENDING 0:00 1-12:00:00 N/A
4495576 wtgjkl_report PENDING 0:00 1-12:00:00 N/A
4495575 wtgi_disp PENDING 0:00 1-12:00:00 N/A
4488168 wtgjkl_report RUNNING 1-00:56:56 11:03:04 N/A
4496339 wtgm_report RUNNING 1-04:07:08 7:52:52 N/A
4488167 wtgi_disp RUNNING 1-05:48:14 6:11:46 N/A
4484752 cpu-workspace RUNNING 3-07:01:09 7-02:58:51 N/A
4493787 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4488107 wtg_i_h100x1 RUNNING 15:15:06 8:44:54 gres/gpu:1
```

## Resume

All runners skip existing keys. `bash script/phase_i.sh resume` (re-submits the dispatcher job if it is not queued; it relaunches unfinished lanes). Lane commands: `script/lanes_i.json`.
