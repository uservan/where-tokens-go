# Phases J-L status — 2027-01-01 15:42 EST

Lanes (71: Phase I repair + J-L): 70 completed, 1 queued.

GPU cap 8 (soft group caps {'tml': 2, 'dory': 2, 'ouro': 1, 'phase_i': 1, 'interv': 2}). Allocated GPU-hours since 2026-12-28: **592.4** (sacct, idle included); active J-L runner GPU-hours: 56.1.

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
| ouro_p4b | phase_i | ouro | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 04:45 |  | [ouro gen nat p4] done gpu_hours=8.29 tokens=805561 |
| ouro_p1 | phase_i | ouro | completed | 4479134 |  | 1 | 12-27 13:35 |  | [ouro gen nat p1] done gpu_hours=2.02 tokens=2685189 |
| i8s23_tml1 | phase_i |  | completed | 4479135 |  | 1 | 12-27 14:22 |  | [i i8 tml p1] done 1800/1800 failed=0 gpu_hours=0.27 |
| i8s23_tml5 | phase_i |  | completed | 4479135 |  | 1 | 12-27 14:40 |  | [i i8 tml p5] done 1800/1800 failed=0 gpu_hours=0.53 |
| i8s23_dory1 | phase_i |  | completed | 4479133 |  | 1 | 12-27 15:04 |  | [i i8 dory p1] done 1800/1800 failed=0 gpu_hours=2.06 |
| i8s23_dory4 | phase_i |  | completed | 4479135 |  | 1 | 12-27 15:15 |  | [i i8 dory p4] done 1800/1800 failed=0 gpu_hours=0.70 |
| i6_tml1 | phase_i |  | completed | 4479135 |  | 1 | 12-27 15:58 |  | [i i6 tml p1] done 7500/7500 failed=0 gpu_hours=0.62 |
| i6_tml5 | phase_i |  | completed | 4479135 |  | 1 | 12-27 16:40 |  | [i i6 tml p5] done 7500/7500 failed=0 gpu_hours=1.78 |
| i6_dory1 | phase_i |  | completed | 4479136 |  | 2 | 12-27 20:20 |  | [i i6 dory p1] done 2800/2800 failed=0 gpu_hours=0.42 |
| i6_dory4 | phase_i | phase_i | completed | 4488102 |  | 2 | 12-28 00:22 |  | [i i6 dory p4] done 581/581 failed=0 gpu_hours=0.40 |
| i7_tml2 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:13 |  | [i3_hist_i7_mc_tml_r2] done 1318/1318 failed=0 gpu_hours=0.02 |
| i7_tml4 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:26 |  | [i3_hist_i7_mc_tml_r4] done 1318/1318 failed=0 gpu_hours=0.03 |
| i7_tml3 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:42 |  | [i3_hist_i7_mc_tml_r3] done 1318/1318 failed=0 gpu_hours=0.02 |
| i7_dory2 | phase_i |  | completed | 4479134 |  | 1 | 12-27 19:53 |  | [i3_hist_i7_mc_dory_r2] done 1345/1345 failed=0 gpu_hours=0.06 |
| ouro_read_r1b | phase_i | ouro | completed | 4486147 | wtg_i_h200x1 | 1 | 12-28 16:21 |  | [ouro read r1] done gpu_hours=1.20 |
| ouro_read_r4b | phase_i | ouro | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 14:54 |  | [ouro read r4] done gpu_hours=3.99 |
| ouro_p2 | phase_i | ouro | completed | 4486147 | wtg_i_h200x1 | 2 | 12-28 05:18 |  | [ouro gen nat p2] done gpu_hours=10.88 tokens=1394312 |
| ouro_p3 | phase_i | ouro | completed | 4486146 | wtg_i_h200x1 | 2 | 12-28 05:50 |  | [ouro gen nat p3] done gpu_hours=15.15 tokens=1158502 |
| i2aud_qwen | phase_i | phase_i | completed | 4486146 | wtg_i_h200x1 | 3 | 12-28 02:54 |  | [i2aud qwen] todo=595 |
| i2aud_glm | phase_i | phase_i | completed | 4495595 | wtg_i_h200x4 | 7 | 01-01 11:34 |  | [i2aud glm] todo=595 |
| jkl_w_tml1 | jkl | tml | completed | 4486147 | wtg_i_h200x1 | 1 | 12-28 02:54 |  | [jkl l2w tml p1] done 1600/1600 failed=0 gpu_hours=0.06 |
| jkl_w_tml5 | jkl | tml | completed | 4486148 | wtg_i_h200x1 | 1 | 12-28 02:54 |  | [jkl l2w tml p5] done 1600/1600 failed=0 gpu_hours=0.16 |
| jkl_j1s_tml1 | jkl | tml | completed | 4486147 | wtg_i_h200x1 | 1 | 12-28 03:14 |  | [jkl j1s tml p1] done 4681/4681 failed=0 gpu_hours=0.15 |
| jkl_j1s_tml5 | jkl | tml | completed | 4486147 | wtg_i_h200x1 | 1 | 12-28 03:26 |  | [jkl j1s tml p5] done 4681/4681 failed=0 gpu_hours=0.37 |
| jkl_l1c_tml1 | jkl | tml | completed | 4486148 | wtg_i_h200x1 | 1 | 12-28 03:28 |  | [jkl l1c tml p1] done 1078/1078 failed=0 gpu_hours=0.08 |
| jkl_l1c_tml5 | jkl | tml | completed | 4486147 | wtg_i_h200x1 | 1 | 12-28 03:51 |  | [jkl l1c tml p5] done 1078/1078 failed=0 gpu_hours=0.25 |
| jkl_w_dory1 | jkl | dory | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 01:04 |  | [jkl l2w dory p1] done 1600/1600 failed=0 gpu_hours=0.16 |
| jkl_w_dory4 | jkl | dory | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 01:36 |  | [jkl l2w dory p4] done 1600/1600 failed=0 gpu_hours=0.37 |
| jkl_j1s_dory1 | jkl | dory | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 02:46 |  | [jkl j1s dory p1] done 4681/4681 failed=0 gpu_hours=1.00 |
| jkl_j1s_dory4 | jkl | dory | completed | 4486146 | wtg_i_h200x1 | 1 | 12-28 03:05 |  | [jkl j1s dory p4] done 4681/4681 failed=0 gpu_hours=1.22 |
| jkl_l1c_dory1 | jkl | dory | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 03:48 |  | [jkl l1c dory p1] done 1564/1564 failed=0 gpu_hours=0.21 |
| jkl_l1c_dory4 | jkl | dory | completed | 4486146 | wtg_i_h200x1 | 1 | 12-28 04:21 |  | [jkl l1c dory p4] done 1564/1564 failed=0 gpu_hours=0.33 |
| jkl2_j0_dory | jkl | interv | completed | 4486148 | wtg_i_h200x1 | 2 | 12-28 09:51 |  |  |
| jkl2_j1hf_dory | jkl | interv | completed | 4486148 | wtg_i_h200x1 | 1 | 12-28 11:06 |  | [jkl j1 dory] done 4454 failed=0 gpu_hours=6.19 |
| jkl2_j0_tml | jkl | interv | completed | 4487919 | wtg_i_h200x1 | 2 | 12-28 09:51 |  | [transformers] Unknown quantization type, got modelopt - supported types are: ['awq', 'bitsandbytes_4bit', 'bi |
| jkl2_j1hf_tml | jkl | interv | completed | 4487919 | wtg_i_h200x1 | 1 | 12-28 15:31 |  | [jkl j1 tml] done 4454 failed=0 gpu_hours=2.39 |
| jkl3_k1_dory | jkl | interv | completed | 4487919 | wtg_i_h200x1 | 1 | 12-28 15:07 |  | [jkl k1 dory] done gpu_hours=0.38 |
| jkl2_l2_dory_s0 | jkl | interv | completed | 4488081 | wtg_i_h200x1 | 3 | 12-29 02:53 |  | [jkl l2 dory] done gpu_hours=4.71 |
| jkl2_l2_dory_s1 | jkl | interv | completed | 4488103 | wtg_i_h100x1 | 2 | 12-29 02:53 |  | [jkl l2 dory] done gpu_hours=6.68 |
| jkl2_k1_tml | jkl | interv | completed | 4487919 | wtg_i_h200x1 | 1 | 12-28 17:56 |  | [jkl k1 tml] done gpu_hours=0.56 |
| jkl2_l2_tml_s0 | jkl | interv | completed | 4488081 | wtg_i_h200x1 | 2 | 12-29 07:37 |  | [jkl l2 tml] done gpu_hours=1.02 |
| jkl2_l2_tml_s1 | jkl | interv | completed | 4488081 | wtg_i_h200x1 | 2 | 12-29 16:00 |  | [jkl l2 tml] done gpu_hours=0.00 |
| jkl2_sites_dory | jkl | interv | completed | 4487919 | wtg_i_h200x1 | 1 | 12-28 14:51 |  | [jkl sites dory] done gpu_hours=0.23 |
| jkl2_sites_tml | jkl | interv | completed | 4488081 | wtg_i_h200x1 | 1 | 12-28 19:56 |  | [jkl sites tml] done gpu_hours=0.11 |
| jkl_ir3_tml1 | jkl | phase_i | completed | 4486148 | wtg_i_h200x1 | 1 | 12-28 04:20 |  | [i5g256_i8_tml_r1] done 6300/6300 failed=0 gpu_hours=0.05 |
| jkl_ir3_tml5 | jkl | phase_i | completed | 4486148 | wtg_i_h200x1 | 1 | 12-28 04:45 |  | [i5g256_i8_tml_r5] done 6300/6300 failed=0 gpu_hours=0.13 |
| jkl_ir3_dory1 | jkl | phase_i | completed | 4486148 | wtg_i_h200x1 | 1 | 12-28 05:00 |  | [i5g256_i8_dory_r1] done 6300/6300 failed=0 gpu_hours=0.02 |
| jkl_ir3_dory4 | jkl | phase_i | completed | 4486148 | wtg_i_h200x1 | 1 | 12-28 05:04 |  | [i5g256_i8_dory_r4] done 6300/6300 failed=0 gpu_hours=0.05 |
| jkl2_j0_tml_fq | jkl | interv | queued (allocation ended, will relaunch) | 4487919 | wtg_i_h200x1 | 1 | 12-28 10:16 |  | [jkl] TML fake-quant experts patched |
| jkl2_j0_dory_fp32 | jkl | interv | completed | 4486148 | wtg_i_h200x1 | 2 | 12-28 10:26 |  |  |
| jkl_k2_dory | jkl | interv | completed | 4488081 | wtg_i_h200x1 | 1 | 12-28 20:44 |  | [jkl k2 dory] done gpu_hours=0.63 |
| jkl_k3_dory | jkl | interv | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 20:44 |  | [jkl k3 dory] done gpu_hours=0.65 |
| jkl_k2_tml | jkl | interv | completed | 4488081 | wtg_i_h200x1 | 1 | 12-28 21:24 |  | [jkl k2 tml] done gpu_hours=0.89 |
| jkl_k3_tml | jkl | interv | completed | 4488081 | wtg_i_h200x1 | 2 | 12-28 23:16 |  | [jkl k3 tml] done gpu_hours=0.00 |
| jkl_j0_ouro_fp32 | jkl | ouro | completed | 4488102 | wtg_i_h100x1 | 3 | 12-28 22:54 |  |  |
| jkl_j1hf_ouro | jkl | ouro | completed | 4488081 | wtg_i_h200x1 | 1 | 12-28 23:32 |  | [jkl j1 ouro] done 1336 failed=0 gpu_hours=1.94 |
| jkl_k1_ouro | jkl | ouro | completed | 4488102 | wtg_i_h100x1 | 1 | 12-28 23:32 |  | [jkl k1 ouro] done gpu_hours=0.55 |

## J-L outputs (unique keys)

| file | keys | target |
|---|---|---|
| ir3_i5cue_i8_dory_r1 | 6300 |  |
| ir3_i5cue_i8_dory_r4 | 6300 |  |
| ir3_i5cue_i8_tml_r1 | 6300 |  |
| ir3_i5cue_i8_tml_r5 | 6300 |  |
| ir3_i5g256_i8_dory_r1 | 6300 |  |
| ir3_i5g256_i8_dory_r4 | 6300 |  |
| ir3_i5g256_i8_tml_r1 | 6300 |  |
| ir3_i5g256_i8_tml_r5 | 6300 |  |
| l1c_dory_r1 | 6888 |  |
| l1c_dory_r4 | 6888 |  |
| l1c_tml_r1 | 4924 |  |
| l1c_tml_r5 | 4924 |  |
| l1w_dory_p1 | 919 | 919 |
| l1w_dory_p4 | 919 | 919 |
| l1w_tml_p1 | 919 | 919 |
| l1w_tml_p5 | 919 | 919 |
| l2w_dory_p1 | 1600 | 1600 |
| l2w_dory_p4 | 1600 | 1600 |
| l2w_tml_p1 | 1600 | 1600 |
| l2w_tml_p5 | 1600 | 1600 |
| j1s_dory_r1 | 4697 | 4697 |
| j1s_dory_r4 | 4697 | 4697 |
| j1s_tml_r1 | 4697 | 4697 |
| j1s_tml_r5 | 4697 | 4697 |

## Allocations (sacct, since J-L start)

| job | name | state | node | GPUs | GPU-h |
|---|---|---|---|---|---|
| 4486146 | wtg_i_h200x1 | TIMEOUT | aisciit05 | 1 | 24.001 |
| 4486147 | wtg_i_h200x1 | TIMEOUT | aisciit05 | 1 | 24.001 |
| 4486148 | wtg_i_h200x1 | TIMEOUT | aisciit05 | 1 | 24.001 |
| 4487919 | wtg_i_h200x1 | TIMEOUT | aisciit05 | 1 | 24.006 |
| 4488080 | wtg_i_h200x1 | TIMEOUT | aisciit03 | 1 | 24.002 |
| 4488081 | wtg_i_h200x1 | TIMEOUT | aisciit03 | 1 | 24.002 |
| 4488084 | wtg_i_h200x1 | TIMEOUT | aisciit[04-05] | 2 | 48.006 |
| 4488088 | wtg_i_h200x1 | TIMEOUT | aisciit05 | 1 | 24.003 |
| 4488102 | wtg_i_h100x1 | TIMEOUT | gput072 | 1 | 24.004 |
| 4488103 | wtg_i_h100x1 | TIMEOUT | gput073 | 1 | 24.007 |
| 4488107 | wtg_i_h100x1 | TIMEOUT | gput073 | 1 | 24.004 |
| 4488428 | wtg_i_h200x1 | TIMEOUT | aisciit[03-04] | 2 | 48.004 |
| 4488429 | wtg_i_h200x1 | TIMEOUT | aisciit[03-04] | 2 | 48.003 |
| 4488430 | wtg_i_h200x1 | TIMEOUT | aisciit03 | 1 | 24.004 |
| 4488676 | wtg_i_h200x1 | TIMEOUT | aisciit03 | 1 | 24.004 |
| 4491372 | wtg_i_h200x1 | TIMEOUT | aisciit04 | 1 | 24.006 |
| 4491374 | wtg_i_h200x1 | TIMEOUT | aisciit04 | 1 | 24.003 |
| 4493787 | wtg_i_h100x1 | TIMEOUT | gput073 | 1 | 24.001 |
| 4495595 | wtg_i_h200x4 | RUNNING | aisciit01 | 4 | 51.583 |
| 4496750 | wtg_i_h200x1 | TIMEOUT | aisciit05 | 1 | 24.0 |
| 4498484 | wtg_i_h200x1 | RUNNING | aisciit04 | 1 | 12.011 |
| 4498655 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4498711 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4499350 | wtg_i_h100x1 | PENDING | None assigned | 0 | 0.0 |
| 4501256 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4501259 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4504868 | wtg_i_h100x1 | PENDING | None assigned | 0 | 0.0 |
| 4505062 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4506811 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4507046 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4509327 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4509328 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4509329 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4509330 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |
| 4509814 | wtg_i_h200x4 | PENDING | None assigned | 0 | 0.0 |
| 4510275 | wtg_i_h200x8 | PENDING | None assigned | 0 | 0.0 |
| 4510677 | wtg_i_h200x1 | RUNNING | aisciit05 | 1 | 0.781 |
| 4510678 | wtg_i_h200x1 | PENDING | None assigned | 0 | 0.0 |

## Live queue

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
4510677 wtg_i_h200x1 RUNNING 46:49 23:13:11 gres/gpu:1 aisciit05
4495595 wtg_i_h200x4 RUNNING 12:53:43 11:06:17 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 12:00:38 11:59:22 gres/gpu:1 aisciit04
4510684 wtgr_report PENDING 0:00 1-12:00:00 N/A 
4510670 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4510552 wtgp_report PENDING 0:00 1-12:00:00 N/A 
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4505076 wtgn_report RUNNING 1-11:23:19 36:41 N/A compt312
4495576 wtgjkl_report RUNNING 1-10:42:16 1:17:44 N/A compt273
4504495 wtgm_report RUNNING 1:51:53 1-10:08:07 N/A compt274
4510550 wtgp_report RUNNING 2:47:57 1-09:12:03 N/A compt339
4510427 wtgo_report RUNNING 3:23:00 1-08:37:00 N/A compt387
4505065 wtgi_disp RUNNING 3:33:01 1-08:26:59 N/A compt266
4484752 cpu-workspace RUNNING 5-04:47:33 5-05:12:27 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```

## Resume

All runners skip existing keys. `bash script/phase_jkl.sh resume` re-submits the shared dispatcher job if it is not queued; it relaunches unfinished lanes of script/lanes_i.json and script/lanes_jkl.json and keeps holders queued.
