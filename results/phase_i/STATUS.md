# Phase I status — 2027-01-01 16:01 EST

Lanes: 34 completed / 0 running / 0 queued of 34. Runner GPU-hours so far: 64.8 (excludes server start-up). Concurrent Phase I GPU cap: 4.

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
| i2aud_glm | completed | 4495595 | 7 | 01-01 11:34 |  | [i2aud glm] todo=595 |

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
4510678 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1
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
4510677 wtg_i_h200x1 RUNNING 1:05:27 22:54:33 gres/gpu:1
4495595 wtg_i_h200x4 RUNNING 13:12:21 10:47:39 gres/gpu:4
4498484 wtg_i_h200x1 RUNNING 12:19:16 11:40:44 gres/gpu:1
4510684 wtgr_report PENDING 0:00 1-12:00:00 N/A
4510670 wtgm_report PENDING 0:00 1-12:00:00 N/A
4510552 wtgp_report PENDING 0:00 1-12:00:00 N/A
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A
4505076 wtgn_report RUNNING 1-11:41:57 18:03 N/A
4495576 wtgjkl_report RUNNING 1-11:00:54 59:06 N/A
4504495 wtgm_report RUNNING 2:10:31 1-09:49:29 N/A
4510550 wtgp_report RUNNING 3:06:35 1-08:53:25 N/A
4510427 wtgo_report RUNNING 3:41:38 1-08:18:22 N/A
4505065 wtgi_disp RUNNING 3:51:39 1-08:08:21 N/A
4484752 cpu-workspace RUNNING 5-05:06:11 5-04:53:49 N/A
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1
```

## Resume

All runners skip existing keys. `bash script/phase_i.sh resume` (re-submits the dispatcher job if it is not queued; it relaunches unfinished lanes). Lane commands: `script/lanes_i.json`.
