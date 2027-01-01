# Phase O status — 2027-01-01 12:51 EST

Plan: docs/phase-o-intermediate-results.md. Lane files: script/lanes_o.json, script/lanes_oa.json, script/lanes_oc.json, script/lanes_od.json, script/lanes_op.json, script/lanes_opa.json, script/lanes_oq.json, script/lanes_oqa.json, script/lanes_oqb.json. Lanes (232): 25 completed, 142 held, 58 queued, 7 running.

## Budget (first wave, from 2027-01-01T11:49:59)

| quantity | GPU-h |
|---|---|
| **allocated** to every wtg_i_* holder (GPUs x wall time, idle included) | **7.2 / 96** |
| active Phase O runners | 5.3 |
| active non-Phase-O lanes (I-N) on the same holders | 0.0 |
| idle holder time (allocated - all active) | 1.9 |
| remaining headroom, allocated basis | 88.8 |
| worst-case remaining of RUNNING holders (walltime x GPUs) | 72.8 |
| headroom after that reservation | 16.0 |
| pending holders' full limits (reservation if they all start) | 515.7 |
| Phase O lanes' worst-case remaining (active basis) | 7.0 |
| O0 active / cap (active basis) | 4.3 / 20 |
| O2-O4 active / reserve | 1.0 / 48 |

GPUs allocated right now: 7. At this allocation the 96 GPU-h ceiling (allocated basis) is exhausted after 12.7 more wall hours (about 2027-01-02 01:32); it allows 88.8 more GPU-hours in total, whether used or idle. Holders are kept and replenished continuously by user decision (2027-01-01 ~12:00; deviations_parts/a.md), so idle holder time counts against the ceiling. By user instruction (2027-01-01 12:10) the 96 GPU-h ceiling and the 20 GPU-h O0 cap are REPORTED ONLY, not gates: every runnable lane runs whenever GPUs are free. Over-ceiling use is shown here, never hidden. Details: [costs.csv](costs.csv).

| lane | file | group | status | job | launches | started | after | last progress |
|---|---|---|---|---|---|---|---|---|
| o0_pilot_ouro3 | lanes_oa.json | o0 | completed | 4491374 | 1 | 01-01 12:03 |  | [o0 w pilot ouro p3] done wall_hours=0.245 tokens=96831 jobs=64 |
| o0c_b0_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:03 |  | [o0 c b0 ouro p1] done wall_hours=0.055 tokens=159221 jobs=60 |
| o0w_b1_o1 | lanes_oa.json | o0 | completed | 4498484 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p1] done wall_hours=0.111 tokens=253461 jobs=80 |
| o0w_b1_o4 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p4] done wall_hours=0.363 tokens=81426 jobs=80 |
| o0c_b1_o1 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:25 | o0w_b1_o1,o0w_b1_o4 | [o0 c b1 ouro p1] done wall_hours=0.128 tokens=335683 jobs=164 |
| o0c_b1_o4 | lanes_oa.json | o0 | running | 4495595 | 1 | 01-01 12:25 | o0w_b1_o1,o0w_b1_o4 | [o0 c b1 ouro p4] round B=17 maxlen=2976 228s 83 tok/s active=54 |
| o0w_b2_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:08 |  | [o0 w b2 ouro p1] done wall_hours=0.151 tokens=378604 jobs=120 |
| o0w_b2_o4 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:08 |  | [o0 w b2 ouro p4] done wall_hours=0.545 tokens=140559 jobs=120 |
| o0c_b2_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b2_o1,o0w_b2_o4 |  |
| o0c_b2_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b2_o1,o0w_b2_o4 |  |
| o0w_b3_o1 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:08 |  | [o0 w b3 ouro p1] done wall_hours=0.218 tokens=599866 jobs=200 |
| o0w_b3_o4 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:08 |  | [o0 w b3 ouro p4] done wall_hours=0.605 tokens=219295 jobs=200 |
| o0c_b3_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b3_o1,o0w_b3_o4 |  |
| o0c_b3_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b3_o1,o0w_b3_o4 |  |
| o0w_b4_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:18 |  | [o0 w b4 ouro p1] done wall_hours=0.118 tokens=298405 jobs=88 |
| o0w_b4_o4 | lanes_oa.json | o0 | completed | 4491374 | 1 | 01-01 12:19 |  | [o0 w b4 ouro p4] done wall_hours=0.388 tokens=89955 jobs=88 |
| o0c_b4_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0c_b4_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0w_s20_o3 | lanes_oa.json | o0 | completed | 4498484 | 1 | 01-01 12:10 |  | [o0 w s20 ouro p3] done wall_hours=0.291 tokens=135435 jobs=128 |
| o0c_s20_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:28 | o0w_s20_o3 | [o0 c s20 ouro p1] done wall_hours=0.078 tokens=184217 jobs=106 |
| o0c_s20_o4 | lanes_oa.json | o0 | running | 4498484 | 1 | 01-01 12:28 | o0w_s20_o3 | [o0 c s20 ouro p4] round B=17 maxlen=4859 262s 82 tok/s active=10 |
| oc_v2_tml1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:42 |  | [o2 val dev tml d1] done wall_hours=0.003 jobs=100 failed=0 |
| oc_v_tml1 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 12:33 |  | [o3 gen pilot synthetic tml d1] done wall_hours=0.009 tokens=206922 jobs=320 failed=0 |
| oc_o2_tml1 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_tml1,oc_v2_tml1 |  |
| oc_o3_tml1_b1 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_tml1 |  |
| oc_o3_tml1_b2 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml1_b1 |  |
| oc_o3_tml1_b3 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml1_b2 |  |
| oc_o3_tml1_b4 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml1_b3 |  |
| oc_o3dev_tml1 | lanes_oc.json | o3 | held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml1_b1 |  |
| oc_o3x_tml1 | lanes_oc.json | o3 | held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml1_b4 |  |
| oc_o3syn_tml1 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml1_b4 |  |
| oc_v2_tml3 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:42 |  | [o2 val dev tml d3] done wall_hours=0.007 jobs=100 failed=0 |
| oc_v_tml3 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:33 |  | [o2 score pilot tml d3] done wall_hours=0.009 jobs=268 failed=0 |
| oc_o2_tml3 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_tml3,oc_v2_tml3 |  |
| oc_o3mid_tml3 | lanes_oc.json | o3 | held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_tml3 |  |
| oc_v2_tml5 | lanes_oc.json | o2 | completed | 4491374 | 1 | 01-01 12:43 |  | [o2 val dev tml d5] done wall_hours=0.000 jobs=0 failed=0 |
| oc_v_tml5 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 12:38 |  | [o3 gen pilot synthetic tml d5] done wall_hours=0.024 tokens=170636 jobs=320 failed=0 |
| oc_o2_tml5 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_tml5,oc_v2_tml5 |  |
| oc_o3_tml5_b1 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_tml5 |  |
| oc_o3_tml5_b2 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml5_b1 |  |
| oc_o3_tml5_b3 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml5_b2 |  |
| oc_o3_tml5_b4 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml5_b3 |  |
| oc_o3dev_tml5 | lanes_oc.json | o3 | held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml5_b1 |  |
| oc_o3x_tml5 | lanes_oc.json | o3 | held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml5_b4 |  |
| oc_o3syn_tml5 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_tml5_b4 |  |
| oc_v2_dory1 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 12:44 |  | [o2 val dev dory d1] done wall_hours=0.013 jobs=100 failed=0 |
| oc_v_dory1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:38 |  | [o3 gen pilot synthetic dory d1] done wall_hours=0.011 tokens=549934 jobs=320 failed=0 |
| oc_o2_dory1 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_dory1,oc_v2_dory1 |  |
| oc_o3_dory1_b1 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_dory1 |  |
| oc_o3_dory1_b2 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory1_b1 |  |
| oc_o3_dory1_b3 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory1_b2 |  |
| oc_o3_dory1_b4 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory1_b3 |  |
| oc_o3dev_dory1 | lanes_oc.json | o3 | held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory1_b1 |  |
| oc_o3x_dory1 | lanes_oc.json | o3 | held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory1_b4 |  |
| oc_o3syn_dory1 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory1_b4 |  |
| oc_v2_dory2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:44 |  | [o2 val dev dory d2] done wall_hours=0.013 jobs=100 failed=0 |
| oc_v_dory2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:45 |  | [o2 score pilot dory d2] done wall_hours=0.017 jobs=268 failed=0 |
| oc_o2_dory2 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_dory2,oc_v2_dory2 |  |
| oc_o3mid_dory2 | lanes_oc.json | o3 | held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_dory2 |  |
| oc_v2_dory4 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:45 |  | [o2 val dev dory d4] done wall_hours=0.014 jobs=100 failed=0 |
| oc_v_dory4 | lanes_oc.json | o2 | running | 4491374 | 1 | 01-01 12:46 |  | [o3 gen pilot synthetic dory d4] todo=320 runtime=dory_vllm_bf16_native |
| oc_o2_dory4 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_dory4,oc_v2_dory4 |  |
| oc_o3_dory4_b1 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_dory4 |  |
| oc_o3_dory4_b2 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory4_b1 |  |
| oc_o3_dory4_b3 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory4_b2 |  |
| oc_o3_dory4_b4 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory4_b3 |  |
| oc_o3dev_dory4 | lanes_oc.json | o3 | held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory4_b1 |  |
| oc_o3x_dory4 | lanes_oc.json | o3 | held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory4_b4 |  |
| oc_o3syn_dory4 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_dory4_b4 |  |
| oc_v2_ouro1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:46 |  | [o2 val dev ouro d1] done wall_hours=0.029 jobs=100 failed=0 |
| oc_v_ouro1 | lanes_oc.json | o2 | running | 4496750 | 1 | 01-01 12:47 |  | [o2 score pilot ouro d1] todo=268 runtime=ouro_hf_fp32_official_uncached |
| oc_o2_ouro1 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro1,oc_v2_ouro1 |  |
| oc_o3_ouro1_b1 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro1 |  |
| oc_o3_ouro1_b2 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro1_b1 |  |
| oc_o3_ouro1_b3 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro1_b2 |  |
| oc_o3_ouro1_b4 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro1_b3 |  |
| oc_o3dev_ouro1 | lanes_oc.json | o3 | held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro1_b1 |  |
| oc_o3x_ouro1 | lanes_oc.json | o3 | held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro1_b4 |  |
| oc_o3syn_ouro1 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro1_b4 |  |
| oc_v2_ouro2 | lanes_oc.json | o2 | running | 4495595 | 1 | 01-01 12:47 |  | [o2 val dev ouro d2] todo=100 runtime=ouro_hf_fp32_official_uncached |
| oc_v_ouro2 | lanes_oc.json | o2 | running | 4495595 | 1 | 01-01 12:48 |  | [o2 val dev ouro d2] done wall_hours=0.036 jobs=47 failed=0 |
| oc_o2_ouro2 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro2,oc_v2_ouro2 |  |
| oc_o3mid_ouro2_s0 | lanes_oc.json | o3 | held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro2 |  |
| oc_o3mid_ouro2_s1 | lanes_oc.json | o3 | held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro2 |  |
| oc_v2_ouro3 | lanes_oc.json | o2 | running | 4495595 | 1 | 01-01 12:48 |  | [o2 val dev ouro d3] todo=100 runtime=ouro_hf_fp32_official_uncached |
| oc_v_ouro3 | lanes_oc.json | o2 | queued |  |  |  |  |  |
| oc_o2_ouro3 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro3,oc_v2_ouro3 |  |
| oc_o3mid_ouro3_s0 | lanes_oc.json | o3 | held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro3 |  |
| oc_o3mid_ouro3_s1 | lanes_oc.json | o3 | held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro3 |  |
| oc_v2_ouro4 | lanes_oc.json | o2 | queued |  |  |  |  |  |
| oc_v_ouro4 | lanes_oc.json | o2 | queued |  |  |  |  |  |
| oc_o2_ouro4 | lanes_oc.json | o2 | held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro4,oc_v2_ouro4 |  |
| oc_o3_ouro4_b1_s0 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro4 |  |
| oc_o3_ouro4_b1_s1 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro4 |  |
| oc_o3_ouro4_b1_s2 | lanes_oc.json | o3 | held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_v_ouro4 |  |
| oc_o3_ouro4_b2_s0 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b1_s0,oc_o3_ouro4_b1_s1,oc_o3_ouro4_b1_s2 |  |
| oc_o3_ouro4_b2_s1 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b1_s0,oc_o3_ouro4_b1_s1,oc_o3_ouro4_b1_s2 |  |
| oc_o3_ouro4_b2_s2 | lanes_oc.json | o3 | held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b1_s0,oc_o3_ouro4_b1_s1,oc_o3_ouro4_b1_s2 |  |
| oc_o3_ouro4_b3_s0 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b2_s0,oc_o3_ouro4_b2_s1,oc_o3_ouro4_b2_s2 |  |
| oc_o3_ouro4_b3_s1 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b2_s0,oc_o3_ouro4_b2_s1,oc_o3_ouro4_b2_s2 |  |
| oc_o3_ouro4_b3_s2 | lanes_oc.json | o3 | held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b2_s0,oc_o3_ouro4_b2_s1,oc_o3_ouro4_b2_s2 |  |
| oc_o3_ouro4_b4_s0 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b3_s0,oc_o3_ouro4_b3_s1,oc_o3_ouro4_b3_s2 |  |
| oc_o3_ouro4_b4_s1 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b3_s0,oc_o3_ouro4_b3_s1,oc_o3_ouro4_b3_s2 |  |
| oc_o3_ouro4_b4_s2 | lanes_oc.json | o3 | held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b3_s0,oc_o3_ouro4_b3_s1,oc_o3_ouro4_b3_s2 |  |
| oc_o3dev_ouro4 | lanes_oc.json | o3 | held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b1_s0 |  |
| oc_o3x_ouro4 | lanes_oc.json | o3 | held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| oc_o3syn_ouro4_s0 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| oc_o3syn_ouro4_s1 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| oc_o3syn_ouro4_s2 | lanes_oc.json | o3 | held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold)) |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| od_o4w_tml1_pd | lanes_od.json | o4 | queued |  |  |  |  |  |
| od_o4w_tml5_pd | lanes_od.json | o4 | queued |  |  |  |  |  |
| od_o4c_tml1_pd | lanes_od.json | o4 | queued |  |  |  | od_o4w_tml1_pd,od_o4w_tml5_pd |  |
| od_o4c_tml5_pd | lanes_od.json | o4 | queued |  |  |  | od_o4w_tml1_pd,od_o4w_tml5_pd |  |
| od_o4w_tml1_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4w_tml5_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4c_tml1_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b10,od_o4w_tml5_b10 |  |
| od_o4c_tml5_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b10,od_o4w_tml5_b10 |  |
| od_o5_tml1_b10 | lanes_od.json | o5 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b10,od_o4w_tml5_b10 |  |
| od_o5_tml5_b10 | lanes_od.json | o5 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b10,od_o4w_tml5_b10 |  |
| od_o4w_tml1_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4w_tml5_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4c_tml1_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b35,od_o4w_tml5_b35,od_o4c_tml1_b10,od_o4c_tml5_b10 |  |
| od_o4c_tml5_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b35,od_o4w_tml5_b35,od_o4c_tml1_b10,od_o4c_tml5_b10 |  |
| od_o5_tml1_b35 | lanes_od.json | o5 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b35,od_o4w_tml5_b35 |  |
| od_o5_tml5_b35 | lanes_od.json | o5 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b35,od_o4w_tml5_b35 |  |
| od_o4w_tml1_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4w_tml5_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4c_tml1_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b85,od_o4w_tml5_b85,od_o4c_tml1_b35,od_o4c_tml5_b35 |  |
| od_o4c_tml5_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b85,od_o4w_tml5_b85,od_o4c_tml1_b35,od_o4c_tml5_b35 |  |
| od_o5_tml1_b85 | lanes_od.json | o5 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b85,od_o4w_tml5_b85 |  |
| od_o5_tml5_b85 | lanes_od.json | o5 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_b85,od_o4w_tml5_b85 |  |
| od_o4w_tml1_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4w_tml5_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4c_tml1_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball,od_o4c_tml1_b85,od_o4c_tml5_b85 |  |
| od_o4c_tml5_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball,od_o4c_tml1_b85,od_o4c_tml5_b85 |  |
| od_o5_tml1_ball | lanes_od.json | o5 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball |  |
| od_o5_tml5_ball | lanes_od.json | o5 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball |  |
| od_o4w_dory1_pd | lanes_od.json | o4 | queued |  |  |  |  |  |
| od_o4w_dory4_pd | lanes_od.json | o4 | queued |  |  |  |  |  |
| od_o4c_dory1_pd | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_pd,od_o4w_dory4_pd |  |
| od_o4c_dory4_pd | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_pd,od_o4w_dory4_pd |  |
| od_o4w_dory1_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o4c_dory4_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o5_dory1_b10 | lanes_od.json | o5 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o5_dory4_b10 | lanes_od.json | o5 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o4w_dory1_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35,od_o4c_dory1_b10,od_o4c_dory4_b10 |  |
| od_o4c_dory4_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35,od_o4c_dory1_b10,od_o4c_dory4_b10 |  |
| od_o5_dory1_b35 | lanes_od.json | o5 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35 |  |
| od_o5_dory4_b35 | lanes_od.json | o5 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35 |  |
| od_o4w_dory1_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85,od_o4c_dory1_b35,od_o4c_dory4_b35 |  |
| od_o4c_dory4_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85,od_o4c_dory1_b35,od_o4c_dory4_b35 |  |
| od_o5_dory1_b85 | lanes_od.json | o5 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85 |  |
| od_o5_dory4_b85 | lanes_od.json | o5 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85 |  |
| od_o4w_dory1_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball,od_o4c_dory1_b85,od_o4c_dory4_b85 |  |
| od_o4c_dory4_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball,od_o4c_dory1_b85,od_o4c_dory4_b85 |  |
| od_o5_dory1_ball | lanes_od.json | o5 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball |  |
| od_o5_dory4_ball | lanes_od.json | o5 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball |  |
| od_o4w_ouro1_pd | lanes_od.json | o4 | queued |  |  |  |  |  |
| od_o4w_ouro4_pd | lanes_od.json | o4 | queued |  |  |  |  |  |
| od_o4c_ouro1_pd | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_pd,od_o4w_ouro4_pd |  |
| od_o4c_ouro4_pd | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_pd,od_o4w_ouro4_pd |  |
| od_o4w_ouro1_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o4c_ouro4_b10 | lanes_od.json | o4 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o5_ouro1_b10 | lanes_od.json | o5 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o5_ouro4_b10 | lanes_od.json | o5 | held (lane D stage b10: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o4w_ouro1_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35,od_o4c_ouro1_b10,od_o4c_ouro4_b10 |  |
| od_o4c_ouro4_b35 | lanes_od.json | o4 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35,od_o4c_ouro1_b10,od_o4c_ouro4_b10 |  |
| od_o5_ouro1_b35 | lanes_od.json | o5 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35 |  |
| od_o5_ouro4_b35 | lanes_od.json | o5 | held (lane D stage b35: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35 |  |
| od_o4w_ouro1_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85,od_o4c_ouro1_b35,od_o4c_ouro4_b35 |  |
| od_o4c_ouro4_b85 | lanes_od.json | o4 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85,od_o4c_ouro1_b35,od_o4c_ouro4_b35 |  |
| od_o5_ouro1_b85 | lanes_od.json | o5 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85 |  |
| od_o5_ouro4_b85 | lanes_od.json | o5 | held (lane D stage b85: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85 |  |
| od_o4w_ouro1_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball,od_o4c_ouro1_b85,od_o4c_ouro4_b85 |  |
| od_o4c_ouro4_ball | lanes_od.json | o4 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball,od_o4c_ouro1_b85,od_o4c_ouro4_b85 |  |
| od_o5_ouro1_ball | lanes_od.json | o5 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball |  |
| od_o5_ouro4_ball | lanes_od.json | o5 | held (lane D stage ball: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball |  |
| phasep_p0_val_dory_p4 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_ouro_p4 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_dory_p1 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_ouro_p1 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_ouro_p3 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_tml_p1 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phasep_p0_val_tml_p5 | lanes_opa.json | p0 | queued |  |  |  |  |  |
| phaseq_q1v_tml1 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_tml1 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_tml1 |  |
| phaseq_q1v_tml2 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_tml2 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_tml2 |  |
| phaseq_q1v_tml3 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_tml3 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_tml3 |  |
| phaseq_q1v_tml4 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_tml4 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_tml4 |  |
| phaseq_q1v_tml5 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_tml5 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_tml5 |  |
| phaseq_q1v_dory1 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_dory1 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_dory1 |  |
| phaseq_q1v_dory2 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_dory2 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_dory2 |  |
| phaseq_q1v_dory4 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_dory4 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_dory4 |  |
| phaseq_q1v_ouro1 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_ouro1_s0 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro1 |  |
| phaseq_q1_ouro1_s1 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro1 |  |
| phaseq_q1v_ouro2 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_ouro2_s0 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro2 |  |
| phaseq_q1_ouro2_s1 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro2 |  |
| phaseq_q1v_ouro3 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_ouro3_s0 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro3 |  |
| phaseq_q1_ouro3_s1 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro3 |  |
| phaseq_q1v_ouro4 | lanes_oqa.json | q1 | queued |  |  |  |  |  |
| phaseq_q1_ouro4_s0 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro4 |  |
| phaseq_q1_ouro4_s1 | lanes_oqa.json | q1 | queued |  |  |  | phaseq_q1v_ouro4 |  |
| phaseq_q3_gate_dory | lanes_oqb.json | q3 | queued |  |  |  |  |  |
| phaseq_q3_gate_ouro | lanes_oqb.json | q3 | queued |  |  |  |  |  |
| phaseq_q3_blind_dory | lanes_oqb.json | q3 | held (validity: Phase P lane PA P0 validation for dory depths 1/2/4 not yet passed (results/phase_p/validation_parts/pa.csv absent)) |  |  |  | phaseq_q3_gate_dory |  |
| phaseq_q3_blind_ouro | lanes_oqb.json | q3 | held (validity: Phase P lane PA P0 validation for ouro depths 1-4 not yet passed (results/phase_p/validation_parts/pa.csv absent)) |  |  |  | phaseq_q3_gate_ouro |  |

## Coverage (unique keys; ids and text stay private under outputs/phase_o)

| kind | item | realized | target | pending |
|---|---|---|---|---|
| keys | c/o2_dory_d1.jsonl | 268 |  |  |
| keys | c/o2_dory_d2.jsonl | 268 |  |  |
| keys | c/o2_dory_d4.jsonl | 268 |  |  |
| keys | c/o2_ouro_d1.jsonl | 117 |  |  |
| keys | c/o2_tml_d1.jsonl | 268 |  |  |
| keys | c/o2_tml_d3.jsonl | 268 |  |  |
| keys | c/o2_tml_d5.jsonl | 268 |  |  |
| keys | c/o3_dory_d1.jsonl | 440 |  |  |
| keys | c/o3_dory_d4.jsonl | 218 |  |  |
| keys | c/o3_tml_d1.jsonl | 440 |  |  |
| keys | c/o3_tml_d5.jsonl | 440 |  |  |
| keys | c/o3val_dory_d1.jsonl | 200 |  |  |
| keys | c/o3val_dory_d4.jsonl | 200 |  |  |
| keys | c/o3val_tml_d1.jsonl | 200 |  |  |
| keys | c/o3val_tml_d5.jsonl | 200 |  |  |
| keys | c/val2_dory_d1.jsonl | 100 |  |  |
| keys | c/val2_dory_d2.jsonl | 100 |  |  |
| keys | c/val2_dory_d4.jsonl | 100 |  |  |
| keys | c/val2_ouro_d1.jsonl | 100 |  |  |
| keys | c/val2_ouro_d2.jsonl | 100 |  |  |
| keys | c/val2_ouro_d3.jsonl | 54 |  |  |
| keys | c/val2_tml_d1.jsonl | 100 |  |  |
| keys | c/val2_tml_d3.jsonl | 100 |  |  |
| keys | c/val2_tml_d5.jsonl | 100 |  |  |
| keys | c/val_dory_d1.jsonl | 100 |  |  |
| keys | c/val_tml_d1.jsonl | 100 |  |  |
| keys | c/val_tml_d3.jsonl | 100 |  |  |
| keys | o0/gen/c_ouro_r1.jsonl | 322 |  |  |
| keys | o0/gen/c_ouro_r4.jsonl | 142 |  |  |
| keys | o0/gen/w_nat_ouro_p1.jsonl | 449 |  |  |
| keys | o0/gen/w_nat_ouro_p3.jsonl | 128 |  |  |
| keys | o0/gen/w_nat_ouro_p4.jsonl | 457 |  |  |
| keys | o0/gen/w_pilot_ouro_p3.jsonl | 64 |  |  |
| keys | review/o1_review_queue.jsonl | 0 |  |  |
| o0_block_ids | b0 | 30 | 30 | 0 |
| o0_block_ids | b1 | 51 | 80 | 29 |
| o0_block_ids | b2 | 26 | 120 | 94 |
| o0_block_ids | b3 | 45 | 200 | 155 |
| o0_block_ids | b4 | 10 | 88 | 78 |
| o0_block_ids | s20 | 92 | 128 | 36 |

## Allocations since the Phase O start (sacct)

| job | name | state | GPUs | hours in window | GPU-h | worst-case reserve GPU-h |
|---|---|---|---|---|---|---|
| 4491374 | wtg_i_h200x1 | RUNNING | 1 | 1.025 | 1.025 | 0.12 |
| 4495595 | wtg_i_h200x4 | RUNNING | 4 | 1.025 | 4.099 | 55.82 |
| 4496750 | wtg_i_h200x1 | RUNNING | 1 | 1.025 | 1.025 | 2.06 |
| 4498484 | wtg_i_h200x1 | RUNNING | 1 | 1.025 | 1.025 | 14.84 |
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

- `o0c_b1_o4` (running): `bash script/run_hf_ouro.sh {gpu} o0c_b1_o4 'o0_ouro.py --task c --block b1 --depth 4'`
- `o0c_b2_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o1 'o0_ouro.py --task c --block b2 --depth 1'`
- `o0c_b2_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o4 'o0_ouro.py --task c --block b2 --depth 4'`
- `o0c_b3_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o1 'o0_ouro.py --task c --block b3 --depth 1'`
- `o0c_b3_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o4 'o0_ouro.py --task c --block b3 --depth 4'`
- `o0c_b4_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o1 'o0_ouro.py --task c --block b4 --depth 1'`
- `o0c_b4_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o4 'o0_ouro.py --task c --block b4 --depth 4'`
- `o0c_s20_o4` (running): `bash script/run_hf_ouro.sh {gpu} o0c_s20_o4 'o0_ouro.py --task c --block s20 --depth 4 --writers 3'`
- `oc_o2_tml1` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o2_tml1 'o2_run.py --task score --set dev' 'o2_run.py --task score --set blind'`
- `oc_o3_tml1_b1` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3_tml1_b1 'o3_run.py --task gen --set blind --block 1'`
- `oc_o3_tml1_b2` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3_tml1_b2 'o3_run.py --task gen --set blind --block 2'`
- `oc_o3_tml1_b3` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3_tml1_b3 'o3_run.py --task gen --set blind --block 3'`
- `oc_o3_tml1_b4` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3_tml1_b4 'o3_run.py --task gen --set blind --block 4'`
- `oc_o3dev_tml1` (held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3dev_tml1 'o3_run.py --task gen --set dev'`
- `oc_o3x_tml1` (held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3x_tml1 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_tml1` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3syn_tml1 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_o2_tml3` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 3 oc_o2_tml3 'o2_run.py --task score --set dev' 'o2_run.py --task score --set blind'`
- `oc_o3mid_tml3` (held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 3 oc_o3mid_tml3 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral'`
- `oc_o2_tml5` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o2_tml5 'o2_run.py --task score --set dev' 'o2_run.py --task score --set blind'`
- `oc_o3_tml5_b1` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3_tml5_b1 'o3_run.py --task gen --set blind --block 1'`
- `oc_o3_tml5_b2` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3_tml5_b2 'o3_run.py --task gen --set blind --block 2'`
- `oc_o3_tml5_b3` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3_tml5_b3 'o3_run.py --task gen --set blind --block 3'`
- `oc_o3_tml5_b4` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3_tml5_b4 'o3_run.py --task gen --set blind --block 4'`
- `oc_o3dev_tml5` (held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3dev_tml5 'o3_run.py --task gen --set dev'`
- `oc_o3x_tml5` (held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3x_tml5 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_tml5` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3syn_tml5 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_o2_dory1` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o2_dory1 'o2_run.py --task score --set dev' 'o2_run.py --task score --set blind'`
- `oc_o3_dory1_b1` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3_dory1_b1 'o3_run.py --task gen --set blind --block 1'`
- `oc_o3_dory1_b2` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3_dory1_b2 'o3_run.py --task gen --set blind --block 2'`
- `oc_o3_dory1_b3` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3_dory1_b3 'o3_run.py --task gen --set blind --block 3'`
- `oc_o3_dory1_b4` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3_dory1_b4 'o3_run.py --task gen --set blind --block 4'`
- `oc_o3dev_dory1` (held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3dev_dory1 'o3_run.py --task gen --set dev'`
- `oc_o3x_dory1` (held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3x_dory1 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_dory1` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3syn_dory1 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_o2_dory2` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 2 oc_o2_dory2 'o2_run.py --task score --set dev' 'o2_run.py --task score --set blind'`
- `oc_o3mid_dory2` (held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 2 oc_o3mid_dory2 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral'`
- `oc_v_dory4` (running): `bash script/run_i.sh {gpu} {port} dory 4 oc_v_dory4 'o2_run.py --task val' 'o2_run.py --task score --set pilot' 'o3_run.py --task val' 'o3_run.py --task gen --set pilot' 'o3_run.py --task gen --set pilot --kind synthetic --per 2'`
- `oc_o2_dory4` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o2_dory4 'o2_run.py --task score --set dev' 'o2_run.py --task score --set blind'`
- `oc_o3_dory4_b1` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3_dory4_b1 'o3_run.py --task gen --set blind --block 1'`
- `oc_o3_dory4_b2` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3_dory4_b2 'o3_run.py --task gen --set blind --block 2'`
- `oc_o3_dory4_b3` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3_dory4_b3 'o3_run.py --task gen --set blind --block 3'`
- `oc_o3_dory4_b4` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3_dory4_b4 'o3_run.py --task gen --set blind --block 4'`
- `oc_o3dev_dory4` (held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3dev_dory4 'o3_run.py --task gen --set dev'`
- `oc_o3x_dory4` (held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3x_dory4 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_dory4` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3syn_dory4 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_v_ouro1` (running): `bash script/run_hf_ouro.sh {gpu} oc_v_ouro1 'o2_run.py --task val --dtype fp32 --model ouro --depth 1' 'o2_run.py --task score --set pilot --dtype fp32 --model ouro --depth 1' 'o3_run.py --task val --dtype bf16 --model ouro --depth 1' 'o3_run.py --task gen --set pilot --dtype bf16 --model ouro --depth 1' 'o3_run.py --task gen --set pilot --kind synthetic --per 2 --dtype bf16 --model ouro --depth 1'`
- `oc_o2_ouro1` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o2_ouro1 'o2_run.py --task score --set dev --dtype fp32 --model ouro --depth 1' 'o2_run.py --task score --set blind --dtype fp32 --model ouro --depth 1'`
- `oc_o3_ouro1_b1` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro1_b1 'o3_run.py --task gen --set blind --block 1 --dtype bf16 --model ouro --depth 1'`
- `oc_o3_ouro1_b2` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro1_b2 'o3_run.py --task gen --set blind --block 2 --dtype bf16 --model ouro --depth 1'`
- `oc_o3_ouro1_b3` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro1_b3 'o3_run.py --task gen --set blind --block 3 --dtype bf16 --model ouro --depth 1'`
- `oc_o3_ouro1_b4` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro1_b4 'o3_run.py --task gen --set blind --block 4 --dtype bf16 --model ouro --depth 1'`
- `oc_o3dev_ouro1` (held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3dev_ouro1 'o3_run.py --task gen --set dev --dtype bf16 --model ouro --depth 1'`
- `oc_o3x_ouro1` (held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3x_ouro1 'o3_run.py --task ext --set blind --block 4 --dtype bf16 --model ouro --depth 1'`
- `oc_o3syn_ouro1` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro1 'o3_run.py --task gen --set blind --kind synthetic --block 4 --dtype bf16 --model ouro --depth 1'`
- `oc_v2_ouro2` (running): `bash script/run_hf_ouro.sh {gpu} oc_v2_ouro2 'o2_run.py --task val --dtype fp32 --model ouro --depth 2'`
- `oc_v_ouro2` (running): `bash script/run_hf_ouro.sh {gpu} oc_v_ouro2 'o2_run.py --task val --dtype fp32 --model ouro --depth 2' 'o2_run.py --task score --set pilot --dtype fp32 --model ouro --depth 2'`
- `oc_o2_ouro2` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o2_ouro2 'o2_run.py --task score --set dev --dtype fp32 --model ouro --depth 2' 'o2_run.py --task score --set blind --dtype fp32 --model ouro --depth 2'`
- `oc_o3mid_ouro2_s0` (held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro2_s0 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 0/2 --dtype bf16 --model ouro --depth 2'`
- `oc_o3mid_ouro2_s1` (held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro2_s1 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 1/2 --dtype bf16 --model ouro --depth 2'`
- `oc_v2_ouro3` (running): `bash script/run_hf_ouro.sh {gpu} oc_v2_ouro3 'o2_run.py --task val --dtype fp32 --model ouro --depth 3'`
- `oc_v_ouro3` (queued): `bash script/run_hf_ouro.sh {gpu} oc_v_ouro3 'o2_run.py --task val --dtype fp32 --model ouro --depth 3' 'o2_run.py --task score --set pilot --dtype fp32 --model ouro --depth 3'`
- `oc_o2_ouro3` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o2_ouro3 'o2_run.py --task score --set dev --dtype fp32 --model ouro --depth 3' 'o2_run.py --task score --set blind --dtype fp32 --model ouro --depth 3'`
- `oc_o3mid_ouro3_s0` (held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro3_s0 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 0/2 --dtype bf16 --model ouro --depth 3'`
- `oc_o3mid_ouro3_s1` (held (lane C stage mid: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro3_s1 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 1/2 --dtype bf16 --model ouro --depth 3'`
- `oc_v2_ouro4` (queued): `bash script/run_hf_ouro.sh {gpu} oc_v2_ouro4 'o2_run.py --task val --dtype fp32 --model ouro --depth 4'`
- `oc_v_ouro4` (queued): `bash script/run_hf_ouro.sh {gpu} oc_v_ouro4 'o2_run.py --task val --dtype fp32 --model ouro --depth 4' 'o2_run.py --task score --set pilot --dtype fp32 --model ouro --depth 4' 'o3_run.py --task val --dtype bf16 --model ouro --depth 4' 'o3_run.py --task gen --set pilot --dtype bf16 --model ouro --depth 4' 'o3_run.py --task gen --set pilot --kind synthetic --per 2 --dtype bf16 --model ouro --depth 4'`
- `oc_o2_ouro4` (held (lane C stage o2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o2_ouro4 'o2_run.py --task score --set dev --dtype fp32 --model ouro --depth 4' 'o2_run.py --task score --set blind --dtype fp32 --model ouro --depth 4'`
- `oc_o3_ouro4_b1_s0` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b1_s0 'o3_run.py --task gen --set blind --block 1 --shard 0/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b1_s1` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b1_s1 'o3_run.py --task gen --set blind --block 1 --shard 1/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b1_s2` (held (lane C stage b1: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b1_s2 'o3_run.py --task gen --set blind --block 1 --shard 2/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b2_s0` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b2_s0 'o3_run.py --task gen --set blind --block 2 --shard 0/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b2_s1` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b2_s1 'o3_run.py --task gen --set blind --block 2 --shard 1/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b2_s2` (held (lane C stage b2: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b2_s2 'o3_run.py --task gen --set blind --block 2 --shard 2/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b3_s0` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b3_s0 'o3_run.py --task gen --set blind --block 3 --shard 0/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b3_s1` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b3_s1 'o3_run.py --task gen --set blind --block 3 --shard 1/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b3_s2` (held (lane C stage b3: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b3_s2 'o3_run.py --task gen --set blind --block 3 --shard 2/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b4_s0` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b4_s0 'o3_run.py --task gen --set blind --block 4 --shard 0/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b4_s1` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b4_s1 'o3_run.py --task gen --set blind --block 4 --shard 1/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3_ouro4_b4_s2` (held (lane C stage b4: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3_ouro4_b4_s2 'o3_run.py --task gen --set blind --block 4 --shard 2/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3dev_ouro4` (held (lane C stage dev: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3dev_ouro4 'o3_run.py --task gen --set dev --dtype bf16 --model ouro --depth 4'`
- `oc_o3x_ouro4` (held (lane C stage ext: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3x_ouro4 'o3_run.py --task ext --set blind --block 4 --dtype bf16 --model ouro --depth 4'`
- `oc_o3syn_ouro4_s0` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro4_s0 'o3_run.py --task gen --set blind --kind synthetic --block 4 --shard 0/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3syn_ouro4_s1` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro4_s1 'o3_run.py --task gen --set blind --kind synthetic --block 4 --shard 1/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3syn_ouro4_s2` (held (lane C stage syn: waiting for lane C validation + pilot review (no budget hold))): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro4_s2 'o3_run.py --task gen --set blind --kind synthetic --block 4 --shard 2/3 --dtype bf16 --model ouro --depth 4'`
- `od_o4w_tml1_pd` (queued): `bash script/run_i.sh {gpu} {port} tml 1 od_o4w_tml1_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev'`
- `od_o4w_tml5_pd` (queued): `bash script/run_i.sh {gpu} {port} tml 5 od_o4w_tml5_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev'`
- `od_o4c_tml1_pd` (queued): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev' 'o5_gen.py --set syn --which dev' 'o5_gen.py --set trace --which dev'`
- `od_o4c_tml5_pd` (queued): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev' 'o5_gen.py --set syn --which dev' 'o5_gen.py --set trace --which dev'`
- `od_o4w_tml1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4w_tml1_b10 'o4_gen.py --task w --which blind --per 10'`
- `od_o4w_tml5_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4w_tml5_b10 'o4_gen.py --task w --which blind --per 10'`
- `od_o4c_tml1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_b10 'o4_gen.py --task c --which blind --per 10 --cuts 128' 'o4_gen.py --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_tml5_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_b10 'o4_gen.py --task c --which blind --per 10 --cuts 128' 'o4_gen.py --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_tml1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o5_tml5_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o4w_tml1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4w_tml1_b35 'o4_gen.py --task w --which blind --per 35'`
- `od_o4w_tml5_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4w_tml5_b35 'o4_gen.py --task w --which blind --per 35'`
- `od_o4c_tml1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_b35 'o4_gen.py --task c --which blind --per 35 --cuts 128' 'o4_gen.py --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_tml5_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_b35 'o4_gen.py --task c --which blind --per 35 --cuts 128' 'o4_gen.py --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_tml1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o5_tml5_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o4w_tml1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4w_tml1_b85 'o4_gen.py --task w --which blind --per 85'`
- `od_o4w_tml5_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4w_tml5_b85 'o4_gen.py --task w --which blind --per 85'`
- `od_o4c_tml1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_tml5_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_tml1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o5_tml5_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o4w_tml1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4w_tml1_ball 'o4_gen.py --task w --which blind'`
- `od_o4w_tml5_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4w_tml5_ball 'o4_gen.py --task w --which blind'`
- `od_o4c_tml1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_tml5_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_tml1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o5_tml5_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o4w_dory1_pd` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev'`
- `od_o4w_dory4_pd` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev'`
- `od_o4c_dory1_pd` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev' 'o5_gen.py --set syn --which dev' 'o5_gen.py --set trace --which dev'`
- `od_o4c_dory4_pd` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev' 'o5_gen.py --set syn --which dev' 'o5_gen.py --set trace --which dev'`
- `od_o4w_dory1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_b10 'o4_gen.py --task w --which blind --per 10'`
- `od_o4w_dory4_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_b10 'o4_gen.py --task w --which blind --per 10'`
- `od_o4c_dory1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_b10 'o4_gen.py --task c --which blind --per 10 --cuts 128' 'o4_gen.py --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_b10 'o4_gen.py --task c --which blind --per 10 --cuts 128' 'o4_gen.py --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o5_dory4_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o4w_dory1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_b35 'o4_gen.py --task w --which blind --per 35'`
- `od_o4w_dory4_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_b35 'o4_gen.py --task w --which blind --per 35'`
- `od_o4c_dory1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_b35 'o4_gen.py --task c --which blind --per 35 --cuts 128' 'o4_gen.py --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_b35 'o4_gen.py --task c --which blind --per 35 --cuts 128' 'o4_gen.py --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o5_dory4_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o4w_dory1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_b85 'o4_gen.py --task w --which blind --per 85'`
- `od_o4w_dory4_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_b85 'o4_gen.py --task w --which blind --per 85'`
- `od_o4c_dory1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o5_dory4_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o4w_dory1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_ball 'o4_gen.py --task w --which blind'`
- `od_o4w_dory4_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_ball 'o4_gen.py --task w --which blind'`
- `od_o4c_dory1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o5_dory4_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o4w_ouro1_pd` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_pd 'o4_ouro.py --depth 1 --task w --which pilot' 'o4_ouro.py --depth 1 --task w --which dev'`
- `od_o4w_ouro4_pd` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_pd 'o4_ouro.py --depth 4 --task w --which pilot' 'o4_ouro.py --depth 4 --task w --which dev'`
- `od_o4c_ouro1_pd` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_pd 'o4_ouro.py --depth 1 --task c --which pilot --cuts 128' 'o4_ouro.py --depth 1 --task c --which dev --cuts 128,256,512 --arms correct,neutral,sham' 'o4_ouro.py --depth 1 --task c --which dev --cuts 128 --repeat 48' 'o5_gen.py --model ouro --depth 1 --set nat --which dev' 'o5_gen.py --model ouro --depth 1 --set syn --which dev' 'o5_gen.py --model ouro --depth 1 --set trace --which dev'`
- `od_o4c_ouro4_pd` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_pd 'o4_ouro.py --depth 4 --task c --which pilot --cuts 128' 'o4_ouro.py --depth 4 --task c --which dev --cuts 128,256,512 --arms correct,neutral,sham' 'o4_ouro.py --depth 4 --task c --which dev --cuts 128 --repeat 48' 'o5_gen.py --model ouro --depth 4 --set nat --which dev' 'o5_gen.py --model ouro --depth 4 --set syn --which dev' 'o5_gen.py --model ouro --depth 4 --set trace --which dev'`
- `od_o4w_ouro1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_b10 'o4_ouro.py --depth 1 --task w --which blind --per 10'`
- `od_o4w_ouro4_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_b10 'o4_ouro.py --depth 4 --task w --which blind --per 10'`
- `od_o4c_ouro1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_b10 'o4_ouro.py --depth 1 --task c --which blind --per 10 --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_b10 'o4_ouro.py --depth 4 --task c --which blind --per 10 --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_b10 'o5_gen.py --model ouro --depth 1 --set nat --which blind --per 10' 'o5_gen.py --model ouro --depth 1 --set syn --which blind --per 10' 'o5_gen.py --model ouro --depth 1 --set trace --which blind --per 10'`
- `od_o5_ouro4_b10` (held (lane D stage b10: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_b10 'o5_gen.py --model ouro --depth 4 --set nat --which blind --per 10' 'o5_gen.py --model ouro --depth 4 --set syn --which blind --per 10' 'o5_gen.py --model ouro --depth 4 --set trace --which blind --per 10'`
- `od_o4w_ouro1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_b35 'o4_ouro.py --depth 1 --task w --which blind --per 35'`
- `od_o4w_ouro4_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_b35 'o4_ouro.py --depth 4 --task w --which blind --per 35'`
- `od_o4c_ouro1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_b35 'o4_ouro.py --depth 1 --task c --which blind --per 35 --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_b35 'o4_ouro.py --depth 4 --task c --which blind --per 35 --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_b35 'o5_gen.py --model ouro --depth 1 --set nat --which blind --per 35' 'o5_gen.py --model ouro --depth 1 --set syn --which blind --per 35' 'o5_gen.py --model ouro --depth 1 --set trace --which blind --per 35'`
- `od_o5_ouro4_b35` (held (lane D stage b35: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_b35 'o5_gen.py --model ouro --depth 4 --set nat --which blind --per 35' 'o5_gen.py --model ouro --depth 4 --set syn --which blind --per 35' 'o5_gen.py --model ouro --depth 4 --set trace --which blind --per 35'`
- `od_o4w_ouro1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_b85 'o4_ouro.py --depth 1 --task w --which blind --per 85'`
- `od_o4w_ouro4_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_b85 'o4_ouro.py --depth 4 --task w --which blind --per 85'`
- `od_o4c_ouro1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_b85 'o4_ouro.py --depth 1 --task c --which blind --per 85 --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_b85 'o4_ouro.py --depth 4 --task c --which blind --per 85 --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_b85 'o5_gen.py --model ouro --depth 1 --set nat --which blind --per 85' 'o5_gen.py --model ouro --depth 1 --set syn --which blind --per 85' 'o5_gen.py --model ouro --depth 1 --set trace --which blind --per 85'`
- `od_o5_ouro4_b85` (held (lane D stage b85: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_b85 'o5_gen.py --model ouro --depth 4 --set nat --which blind --per 85' 'o5_gen.py --model ouro --depth 4 --set syn --which blind --per 85' 'o5_gen.py --model ouro --depth 4 --set trace --which blind --per 85'`
- `od_o4w_ouro1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_ball 'o4_ouro.py --depth 1 --task w --which blind'`
- `od_o4w_ouro4_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_ball 'o4_ouro.py --depth 4 --task w --which blind'`
- `od_o4c_ouro1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_ball 'o4_ouro.py --depth 1 --task c --which blind  --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_ball 'o4_ouro.py --depth 4 --task c --which blind  --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_ball 'o5_gen.py --model ouro --depth 1 --set nat --which blind' 'o5_gen.py --model ouro --depth 1 --set syn --which blind' 'o5_gen.py --model ouro --depth 1 --set trace --which blind'`
- `od_o5_ouro4_ball` (held (lane D stage ball: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_ball 'o5_gen.py --model ouro --depth 4 --set nat --which blind' 'o5_gen.py --model ouro --depth 4 --set syn --which blind' 'o5_gen.py --model ouro --depth 4 --set trace --which blind'`
- `phasep_p0_val_dory_p4` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} phasep_p0_val_dory_p4 'p0_validate.py --task hf --model dory --depth 4 --limit 4' 'p0_validate.py --task hf --model dory --depth 4' 'p0_validate.py --task verdict'`
- `phasep_p0_val_ouro_p4` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} phasep_p0_val_ouro_p4 'p0_validate.py --task hf --model ouro --depth 4 --limit 4' 'p0_validate.py --task hf --model ouro --depth 4' 'p0_validate.py --task verdict'`
- `phasep_p0_val_dory_p1` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} phasep_p0_val_dory_p1 'p0_validate.py --task hf --model dory --depth 1 --limit 4' 'p0_validate.py --task hf --model dory --depth 1' 'p0_validate.py --task verdict'`
- `phasep_p0_val_ouro_p1` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} phasep_p0_val_ouro_p1 'p0_validate.py --task hf --model ouro --depth 1 --limit 4' 'p0_validate.py --task hf --model ouro --depth 1' 'p0_validate.py --task verdict'`
- `phasep_p0_val_ouro_p3` (queued): `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} phasep_p0_val_ouro_p3 'p0_validate.py --task hf --model ouro --depth 3 --limit 4' 'p0_validate.py --task hf --model ouro --depth 3' 'p0_validate.py --task verdict'`
- `phasep_p0_val_tml_p1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 phasep_p0_val_tml_p1 'p0_validate.py --task tml --limit 4' 'p0_validate.py --task tml' 'p0_validate.py --task verdict'`
- `phasep_p0_val_tml_p5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 phasep_p0_val_tml_p5 'p0_validate.py --task tml --limit 4' 'p0_validate.py --task tml' 'p0_validate.py --task verdict'`
- `phaseq_q1v_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 phaseq_q1v_tml1 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 phaseq_q1_tml1 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_tml2` (queued): `bash script/run_i.sh {gpu} {port} tml 2 phaseq_q1v_tml2 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_tml2` (queued): `bash script/run_i.sh {gpu} {port} tml 2 phaseq_q1_tml2 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_tml3` (queued): `bash script/run_i.sh {gpu} {port} tml 3 phaseq_q1v_tml3 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_tml3` (queued): `bash script/run_i.sh {gpu} {port} tml 3 phaseq_q1_tml3 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_tml4` (queued): `bash script/run_i.sh {gpu} {port} tml 4 phaseq_q1v_tml4 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_tml4` (queued): `bash script/run_i.sh {gpu} {port} tml 4 phaseq_q1_tml4 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 phaseq_q1v_tml5 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 phaseq_q1_tml5 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 phaseq_q1v_dory1 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 phaseq_q1_dory1 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_dory2` (queued): `bash script/run_i.sh {gpu} {port} dory 2 phaseq_q1v_dory2 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_dory2` (queued): `bash script/run_i.sh {gpu} {port} dory 2 phaseq_q1_dory2 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 phaseq_q1v_dory4 'q1_run.py --task val' 'q1_run.py --task gate' 'q1_run.py --task score --set pilot --require-gate'`
- `phaseq_q1_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 phaseq_q1_dory4 'q1_run.py --task score --set dev --require-gate' 'q1_run.py --task score --set blind --require-gate'`
- `phaseq_q1v_ouro1` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1v_ouro1 'q1_run.py --task val --model ouro --depth 1 --dtype fp32' 'q1_run.py --task gate --model ouro --depth 1 --dtype fp32' 'q1_run.py --task score --set pilot --require-gate --model ouro --depth 1 --dtype fp32'`
- `phaseq_q1_ouro1_s0` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro1_s0 'q1_run.py --task score --set dev --require-gate --shard 0/2 --model ouro --depth 1 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 0/2 --model ouro --depth 1 --dtype fp32'`
- `phaseq_q1_ouro1_s1` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro1_s1 'q1_run.py --task score --set dev --require-gate --shard 1/2 --model ouro --depth 1 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 1/2 --model ouro --depth 1 --dtype fp32'`
- `phaseq_q1v_ouro2` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1v_ouro2 'q1_run.py --task val --model ouro --depth 2 --dtype fp32' 'q1_run.py --task gate --model ouro --depth 2 --dtype fp32' 'q1_run.py --task score --set pilot --require-gate --model ouro --depth 2 --dtype fp32'`
- `phaseq_q1_ouro2_s0` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro2_s0 'q1_run.py --task score --set dev --require-gate --shard 0/2 --model ouro --depth 2 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 0/2 --model ouro --depth 2 --dtype fp32'`
- `phaseq_q1_ouro2_s1` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro2_s1 'q1_run.py --task score --set dev --require-gate --shard 1/2 --model ouro --depth 2 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 1/2 --model ouro --depth 2 --dtype fp32'`
- `phaseq_q1v_ouro3` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1v_ouro3 'q1_run.py --task val --model ouro --depth 3 --dtype fp32' 'q1_run.py --task gate --model ouro --depth 3 --dtype fp32' 'q1_run.py --task score --set pilot --require-gate --model ouro --depth 3 --dtype fp32'`
- `phaseq_q1_ouro3_s0` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro3_s0 'q1_run.py --task score --set dev --require-gate --shard 0/2 --model ouro --depth 3 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 0/2 --model ouro --depth 3 --dtype fp32'`
- `phaseq_q1_ouro3_s1` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro3_s1 'q1_run.py --task score --set dev --require-gate --shard 1/2 --model ouro --depth 3 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 1/2 --model ouro --depth 3 --dtype fp32'`
- `phaseq_q1v_ouro4` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1v_ouro4 'q1_run.py --task val --model ouro --depth 4 --dtype fp32' 'q1_run.py --task gate --model ouro --depth 4 --dtype fp32' 'q1_run.py --task score --set pilot --require-gate --model ouro --depth 4 --dtype fp32'`
- `phaseq_q1_ouro4_s0` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro4_s0 'q1_run.py --task score --set dev --require-gate --shard 0/2 --model ouro --depth 4 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 0/2 --model ouro --depth 4 --dtype fp32'`
- `phaseq_q1_ouro4_s1` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q1_ouro4_s1 'q1_run.py --task score --set dev --require-gate --shard 1/2 --model ouro --depth 4 --dtype fp32' 'q1_run.py --task score --set blind --require-gate --shard 1/2 --model ouro --depth 4 --dtype fp32'`
- `phaseq_q3_gate_dory` (queued): `bash script/run_hf.sh {gpu} phaseq_q3_gate_dory 'q3_run.py --model dory --task gate' 'q3_run.py --model dory --task run --set dev --controls all'`
- `phaseq_q3_gate_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} phaseq_q3_gate_ouro 'q3_run.py --model ouro --task gate' 'q3_run.py --model ouro --task run --set dev --controls all'`
- `phaseq_q3_blind_dory` (held (validity: Phase P lane PA P0 validation for dory depths 1/2/4 not yet passed (results/phase_p/validation_parts/pa.csv absent))): `bash script/run_hf.sh {gpu} phaseq_q3_blind_dory 'q3_run.py --model dory --task run --set blind --controls sub25'`
- `phaseq_q3_blind_ouro` (held (validity: Phase P lane PA P0 validation for ouro depths 1-4 not yet passed (results/phase_p/validation_parts/pa.csv absent))): `bash script/run_hf_ouro.sh {gpu} phaseq_q3_blind_ouro 'q3_run.py --model ouro --task run --set blind --controls sub25'`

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
4491374 wtg_i_h200x1 RUNNING 23:52:40 7:20 gres/gpu:1 aisciit04
4495595 wtg_i_h200x4 RUNNING 10:02:43 13:57:17 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 9:09:38 14:50:22 gres/gpu:1 aisciit04
4496750 wtg_i_h200x1 RUNNING 21:56:31 2:03:29 gres/gpu:1 aisciit05
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4496363 wtgm_report RUNNING 1-11:01:31 58:29 N/A compt361
4505076 wtgn_report RUNNING 1-08:32:19 3:27:41 N/A compt312
4495576 wtgjkl_report RUNNING 1-07:51:16 4:08:44 N/A compt273
4510427 wtgo_report RUNNING 32:00 1-11:28:00 N/A compt387
4505065 wtgi_disp RUNNING 42:01 1-11:17:59 N/A compt266
4484752 cpu-workspace RUNNING 5-01:56:33 5-08:03:27 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
