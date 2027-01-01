# Phase O status — 2027-01-01 17:29 EST

Plan: docs/phase-o-intermediate-results.md. Lane files: script/lanes_o.json, script/lanes_oa.json, script/lanes_oc.json, script/lanes_od.json. Lanes (197): 110 completed, 4 quarantined, 80 queued, 3 running.

## Budget (first wave, from 2027-01-01T11:49:59)

| quantity | GPU-h |
|---|---|
| **allocated** to every wtg_i_* holder (GPUs x wall time, idle included) | **36.4 / 96** |
| active Phase O runners | 28.1 |
| active non-Phase-O lanes (I-N) on the same holders | 0.0 |
| idle holder time (allocated - all active) | 8.3 |
| remaining headroom, allocated basis | 59.6 |
| worst-case remaining of RUNNING holders (walltime x GPUs) | 91.6 |
| headroom after that reservation | -32.0 |
| pending holders' full limits (reservation if they all start) | 515.7 |
| Phase O lanes' worst-case remaining (active basis) | 4.4 |
| O0 active / cap (active basis) | 5.7 / 20 |
| O2-O4 active / reserve | 22.2 / 48 |

GPUs allocated right now: 7. At this allocation the 96 GPU-h ceiling (allocated basis) is exhausted after 8.5 more wall hours (about 2027-01-02 02:00); it allows 59.6 more GPU-hours in total, whether used or idle. Holders are kept and replenished continuously by user decision (2027-01-01 ~12:00; deviations_parts/a.md), so idle holder time counts against the ceiling. By user instruction (2027-01-01 12:10) the 96 GPU-h ceiling and the 20 GPU-h O0 cap are REPORTED ONLY, not gates: every runnable lane runs whenever GPUs are free. Over-ceiling use is shown here, never hidden. Details: [costs.csv](costs.csv).

| lane | file | group | status | job | launches | started | after | last progress |
|---|---|---|---|---|---|---|---|---|
| o0_pilot_ouro3 | lanes_oa.json | o0 | completed | 4491374 | 1 | 01-01 12:03 |  | [o0 w pilot ouro p3] done wall_hours=0.245 tokens=96831 jobs=64 |
| o0c_b0_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:03 |  | [o0 c b0 ouro p1] done wall_hours=0.055 tokens=159221 jobs=60 |
| o0w_b1_o1 | lanes_oa.json | o0 | completed | 4498484 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p1] done wall_hours=0.111 tokens=253461 jobs=80 |
| o0w_b1_o4 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p4] done wall_hours=0.363 tokens=81426 jobs=80 |
| o0c_b1_o1 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:25 | o0w_b1_o1,o0w_b1_o4 | [o0 c b1 ouro p1] done wall_hours=0.128 tokens=335683 jobs=164 |
| o0c_b1_o4 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:25 | o0w_b1_o1,o0w_b1_o4 | [o0 c b1 ouro p4] done wall_hours=0.657 tokens=263941 jobs=164 |
| o0w_b2_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:08 |  | [o0 w b2 ouro p1] done wall_hours=0.151 tokens=378604 jobs=120 |
| o0w_b2_o4 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:08 |  | [o0 w b2 ouro p4] done wall_hours=0.545 tokens=140559 jobs=120 |
| o0c_b2_o1 | lanes_oa.json | o0 | quarantined | 4510677 | 6 | 01-01 15:41 | o0w_b2_o1,o0w_b2_o4 | [o0 c b2 r1] REFUSED: 33 writer traces of this block are missing (e.g. depth 1); run the writer lanes first |
| o0c_b2_o4 | lanes_oa.json | o0 | quarantined | 4495595 | 6 | 01-01 15:51 | o0w_b2_o1,o0w_b2_o4 | [o0 c b2 r4] REFUSED: 33 writer traces of this block are missing (e.g. depth 1); run the writer lanes first |
| o0w_b3_o1 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:08 |  | [o0 w b3 ouro p1] done wall_hours=0.218 tokens=599866 jobs=200 |
| o0w_b3_o4 | lanes_oa.json | o0 | completed | 4495595 | 1 | 01-01 12:08 |  | [o0 w b3 ouro p4] done wall_hours=0.605 tokens=219295 jobs=200 |
| o0c_b3_o1 | lanes_oa.json | o0 | quarantined | 4510677 | 6 | 01-01 15:52 | o0w_b3_o1,o0w_b3_o4 | [o0 c b3 r1] REFUSED: 6 writer traces of this block are missing (e.g. depth 1); run the writer lanes first |
| o0c_b3_o4 | lanes_oa.json | o0 | quarantined | 4510677 | 6 | 01-01 15:54 | o0w_b3_o1,o0w_b3_o4 | [o0 c b3 r4] REFUSED: 6 writer traces of this block are missing (e.g. depth 1); run the writer lanes first |
| o0w_b4_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:18 |  | [o0 w b4 ouro p1] done wall_hours=0.118 tokens=298405 jobs=88 |
| o0w_b4_o4 | lanes_oa.json | o0 | completed | 4491374 | 1 | 01-01 12:19 |  | [o0 w b4 ouro p4] done wall_hours=0.388 tokens=89955 jobs=88 |
| o0c_b4_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0c_b4_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0w_s20_o3 | lanes_oa.json | o0 | completed | 4498484 | 1 | 01-01 12:10 |  | [o0 w s20 ouro p3] done wall_hours=0.291 tokens=135435 jobs=128 |
| o0c_s20_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:28 | o0w_s20_o3 | [o0 c s20 ouro p1] done wall_hours=0.078 tokens=184217 jobs=106 |
| o0c_s20_o4 | lanes_oa.json | o0 | completed | 4498484 | 1 | 01-01 12:28 | o0w_s20_o3 | [o0 c s20 ouro p4] done wall_hours=0.387 tokens=127141 jobs=106 |
| oc_v2_tml1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:42 |  | [o2 val dev tml d1] done wall_hours=0.003 jobs=100 failed=0 |
| oc_v_tml1 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 12:33 |  | [o3 gen pilot synthetic tml d1] done wall_hours=0.009 tokens=206922 jobs=320 failed=0 |
| oc_o2_tml1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:24 | oc_v_tml1,oc_v2_tml1 | [o2 score blind tml d1] done wall_hours=0.098 jobs=2269 failed=0 |
| oc_o3_tml1_b1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:24 | oc_v_tml1,oc_v2_tml1 | [o3 gen blind natural tml d1] done wall_hours=0.004 tokens=47132 jobs=240 failed=0 |
| oc_o3_tml1_b2 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:26 | oc_o3_tml1_b1 | [o3 gen blind natural tml d1] done wall_hours=0.003 tokens=44207 jobs=250 failed=0 |
| oc_o3_tml1_b3 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:45 | oc_o3_tml1_b2 | [o3 gen blind natural tml d1] done wall_hours=0.008 tokens=130420 jobs=500 failed=0 |
| oc_o3_tml1_b4 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:49 | oc_o3_tml1_b3 | [o3 gen blind natural tml d1] done wall_hours=0.008 tokens=136128 jobs=740 failed=0 |
| oc_o3dev_tml1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:52 | oc_o3_tml1_b1 | [o3 gen dev natural tml d1] done wall_hours=0.005 tokens=72464 jobs=410 failed=0 |
| oc_o3x_tml1 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_tml1_b4 |  |
| oc_o3syn_tml1 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_tml1_b4 |  |
| oc_v2_tml3 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:42 |  | [o2 val dev tml d3] done wall_hours=0.007 jobs=100 failed=0 |
| oc_v_tml3 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:33 |  | [o2 score pilot tml d3] done wall_hours=0.009 jobs=268 failed=0 |
| oc_o2_tml3 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:26 | oc_v_tml3,oc_v2_tml3 | [o2 score blind tml d3] done wall_hours=0.103 jobs=2269 failed=0 |
| oc_o3mid_tml3 | lanes_oc.json | o3 | queued |  |  |  | oc_v_tml3,oc_v2_tml3 |  |
| oc_v2_tml5 | lanes_oc.json | o2 | completed | 4491374 | 1 | 01-01 12:43 |  | [o2 val dev tml d5] done wall_hours=0.000 jobs=0 failed=0 |
| oc_v_tml5 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 12:38 |  | [o3 gen pilot synthetic tml d5] done wall_hours=0.024 tokens=170636 jobs=320 failed=0 |
| oc_o2_tml5 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:29 | oc_v_tml5,oc_v2_tml5 | [o2 score blind tml d5] done wall_hours=0.200 jobs=2269 failed=0 |
| oc_o3_tml5_b1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:33 | oc_v_tml5,oc_v2_tml5 | [o3 gen blind natural tml d5] done wall_hours=0.008 tokens=35488 jobs=240 failed=0 |
| oc_o3_tml5_b2 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:36 | oc_o3_tml5_b1 | [o3 gen blind natural tml d5] done wall_hours=0.011 tokens=40034 jobs=250 failed=0 |
| oc_o3_tml5_b3 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:53 | oc_o3_tml5_b2 | [o3 gen blind natural tml d5] done wall_hours=0.028 tokens=94466 jobs=500 failed=0 |
| oc_o3_tml5_b4 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:58 | oc_o3_tml5_b3 | [o3 gen blind natural tml d5] done wall_hours=0.036 tokens=129470 jobs=740 failed=0 |
| oc_o3dev_tml5 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:54 | oc_o3_tml5_b1 | [o3 gen dev natural tml d5] done wall_hours=0.013 tokens=69206 jobs=410 failed=0 |
| oc_o3x_tml5 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_tml5_b4 |  |
| oc_o3syn_tml5 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_tml5_b4 |  |
| oc_v2_dory1 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 12:44 |  | [o2 val dev dory d1] done wall_hours=0.013 jobs=100 failed=0 |
| oc_v_dory1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:38 |  | [o3 gen pilot synthetic dory d1] done wall_hours=0.011 tokens=549934 jobs=320 failed=0 |
| oc_o2_dory1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:36 | oc_v_dory1,oc_v2_dory1 | [o2 score blind dory d1] done wall_hours=0.063 jobs=2269 failed=0 |
| oc_o3_dory1_b1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:40 | oc_v_dory1,oc_v2_dory1 | [o3 gen blind natural dory d1] done wall_hours=0.010 tokens=275596 jobs=240 failed=0 |
| oc_o3_dory1_b2 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:42 | oc_o3_dory1_b1 | [o3 gen blind natural dory d1] done wall_hours=0.006 tokens=218542 jobs=250 failed=0 |
| oc_o3_dory1_b3 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:54 | oc_o3_dory1_b2 | [o3 gen blind natural dory d1] done wall_hours=0.008 tokens=490488 jobs=500 failed=0 |
| oc_o3_dory1_b4 | lanes_oc.json | o3 | completed | 4510677 | 1 | 01-01 15:57 | oc_o3_dory1_b3 | [o3 gen blind natural dory d1] done wall_hours=0.012 tokens=688374 jobs=740 failed=0 |
| oc_o3dev_dory1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:57 | oc_o3_dory1_b1 | [o3 gen dev natural dory d1] done wall_hours=0.008 tokens=448251 jobs=410 failed=0 |
| oc_o3x_dory1 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_dory1_b4 |  |
| oc_o3syn_dory1 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_dory1_b4 |  |
| oc_v2_dory2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:44 |  | [o2 val dev dory d2] done wall_hours=0.013 jobs=100 failed=0 |
| oc_v_dory2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:45 |  | [o2 score pilot dory d2] done wall_hours=0.017 jobs=268 failed=0 |
| oc_o2_dory2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:43 | oc_v_dory2,oc_v2_dory2 | [o2 score blind dory d2] done wall_hours=0.079 jobs=2269 failed=0 |
| oc_o3mid_dory2 | lanes_oc.json | o3 | queued |  |  |  | oc_v_dory2,oc_v2_dory2 |  |
| oc_v2_dory4 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:45 |  | [o2 val dev dory d4] done wall_hours=0.014 jobs=100 failed=0 |
| oc_v_dory4 | lanes_oc.json | o2 | completed | 4491374 | 1 | 01-01 12:46 |  | [o3 gen pilot synthetic dory d4] done wall_hours=0.029 tokens=533491 jobs=320 failed=0 |
| oc_o2_dory4 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:44 | oc_v_dory4,oc_v2_dory4 | [o2 score blind dory d4] done wall_hours=0.112 jobs=2269 failed=0 |
| oc_o3_dory4_b1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:44 | oc_v_dory4,oc_v2_dory4 | [o3 gen blind natural dory d4] done wall_hours=0.026 tokens=240338 jobs=240 failed=0 |
| oc_o3_dory4_b2 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:48 | oc_o3_dory4_b1 | [o3 gen blind natural dory d4] done wall_hours=0.019 tokens=192533 jobs=250 failed=0 |
| oc_o3_dory4_b3 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:58 | oc_o3_dory4_b2 | [o3 gen blind natural dory d4] done wall_hours=0.018 tokens=409842 jobs=500 failed=0 |
| oc_o3_dory4_b4 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 16:00 | oc_o3_dory4_b3 | [o3 gen blind natural dory d4] done wall_hours=0.025 tokens=593013 jobs=740 failed=0 |
| oc_o3dev_dory4 | lanes_oc.json | o3 | completed | 4510677 | 1 | 01-01 15:59 | oc_o3_dory4_b1 | [o3 gen dev natural dory d4] done wall_hours=0.016 tokens=352379 jobs=410 failed=0 |
| oc_o3x_dory4 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_dory4_b4 |  |
| oc_o3syn_dory4 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_dory4_b4 |  |
| oc_v2_ouro1 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:46 |  | [o2 val dev ouro d1] done wall_hours=0.029 jobs=100 failed=0 |
| oc_v_ouro1 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 12:47 |  | [o3 gen pilot synthetic ouro d1] done wall_hours=0.106 tokens=366390 jobs=320 failed=0 |
| oc_o2_ouro1 | lanes_oc.json | o2 | completed | 4496750 | 1 | 01-01 13:50 | oc_v_ouro1,oc_v2_ouro1 | [o2 score blind ouro d1] done wall_hours=0.758 jobs=2269 failed=0 |
| oc_o3_ouro1_b1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:50 | oc_v_ouro1,oc_v2_ouro1 | [o3 gen blind natural ouro d1] done wall_hours=0.099 tokens=159231 jobs=240 failed=0 |
| oc_o3_ouro1_b2 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 13:57 | oc_o3_ouro1_b1 | [o3 gen blind natural ouro d1] done wall_hours=0.100 tokens=123413 jobs=250 failed=0 |
| oc_o3_ouro1_b3 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 15:59 | oc_o3_ouro1_b2 | [o3 gen blind natural ouro d1] done wall_hours=0.150 tokens=290092 jobs=500 failed=0 |
| oc_o3_ouro1_b4 | lanes_oc.json | o3 | completed | 4510677 | 1 | 01-01 16:10 | oc_o3_ouro1_b3 | [o3 gen blind natural ouro d1] done wall_hours=0.540 tokens=437772 jobs=832 failed=0 |
| oc_o3dev_ouro1 | lanes_oc.json | o3 | completed | 4510677 | 1 | 01-01 16:01 | oc_o3_ouro1_b1 | [o3 gen dev natural ouro d1] done wall_hours=0.122 tokens=212482 jobs=410 failed=0 |
| oc_o3x_ouro1 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_ouro1_b4 |  |
| oc_o3syn_ouro1 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_ouro1_b4 |  |
| oc_v2_ouro2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:47 |  | [o2 val dev ouro d2] done wall_hours=0.056 jobs=100 failed=0 |
| oc_v_ouro2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:48 |  | [o2 score pilot ouro d2] done wall_hours=0.173 jobs=268 failed=0 |
| oc_o2_ouro2 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:50 | oc_v_ouro2,oc_v2_ouro2 | [o2 score blind ouro d2] done wall_hours=1.437 jobs=2269 failed=0 |
| oc_o3mid_ouro2_s0 | lanes_oc.json | o3 | queued |  |  |  | oc_v_ouro2,oc_v2_ouro2 |  |
| oc_o3mid_ouro2_s1 | lanes_oc.json | o3 | queued |  |  |  | oc_v_ouro2,oc_v2_ouro2 |  |
| oc_v2_ouro3 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:48 |  | [o2 val dev ouro d3] done wall_hours=0.120 jobs=100 failed=0 |
| oc_v_ouro3 | lanes_oc.json | o2 | completed | 4496750 | 2 | 01-01 13:04 |  | [o2 score pilot ouro d3] done wall_hours=0.197 jobs=210 failed=0 |
| oc_o2_ouro3 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 13:54 | oc_v_ouro3,oc_v2_ouro3 | [o2 score blind ouro d3] done wall_hours=2.126 jobs=2269 failed=0 |
| oc_o3mid_ouro3_s0 | lanes_oc.json | o3 | queued |  |  |  | oc_v_ouro3,oc_v2_ouro3 |  |
| oc_o3mid_ouro3_s1 | lanes_oc.json | o3 | queued |  |  |  | oc_v_ouro3,oc_v2_ouro3 |  |
| oc_v2_ouro4 | lanes_oc.json | o2 | completed | 4495595 | 1 | 01-01 12:52 |  | [o2 val dev ouro d4] done wall_hours=0.109 jobs=100 failed=0 |
| oc_v_ouro4 | lanes_oc.json | o2 | completed | 4498484 | 1 | 01-01 12:53 |  | [o3 gen pilot synthetic ouro d4] done wall_hours=0.589 tokens=182153 jobs=320 failed=0 |
| oc_o2_ouro4 | lanes_oc.json | o2 | completed | 4498484 | 1 | 01-01 14:12 | oc_v_ouro4,oc_v2_ouro4 | [o2 score blind ouro d4] done wall_hours=2.797 jobs=2269 failed=0 |
| oc_o3_ouro4_b1_s0 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 14:13 | oc_v_ouro4,oc_v2_ouro4 | [o3 gen blind natural ouro d4 shard 0/3] done wall_hours=0.168 tokens=46663 jobs=100 failed=0 |
| oc_o3_ouro4_b1_s1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 14:24 | oc_v_ouro4,oc_v2_ouro4 | [o3 gen blind natural ouro d4 shard 1/3] done wall_hours=0.211 tokens=42605 jobs=80 failed=0 |
| oc_o3_ouro4_b1_s2 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 14:38 | oc_v_ouro4,oc_v2_ouro4 | [o3 gen blind natural ouro d4 shard 2/3] done wall_hours=0.138 tokens=36860 jobs=60 failed=0 |
| oc_o3_ouro4_b2_s0 | lanes_oc.json | o3 | completed | 4510677 | 2 | 01-01 14:56 | oc_o3_ouro4_b1_s0,oc_o3_ouro4_b1_s1,oc_o3_ouro4_b1_s2 | [o3 gen blind natural ouro d4 shard 0/3] done wall_hours=0.062 tokens=13707 jobs=22 failed=0 |
| oc_o3_ouro4_b2_s1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 14:47 | oc_o3_ouro4_b1_s0,oc_o3_ouro4_b1_s1,oc_o3_ouro4_b1_s2 | [o3 gen blind natural ouro d4 shard 1/3] done wall_hours=0.243 tokens=55716 jobs=140 failed=0 |
| oc_o3_ouro4_b2_s2 | lanes_oc.json | o3 | completed | 4510677 | 1 | 01-01 15:01 | oc_o3_ouro4_b1_s0,oc_o3_ouro4_b1_s1,oc_o3_ouro4_b1_s2 | [o3 gen blind natural ouro d4 shard 2/3] done wall_hours=0.078 tokens=10551 jobs=50 failed=0 |
| oc_o3_ouro4_b3_s0 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 16:03 | oc_o3_ouro4_b2_s0,oc_o3_ouro4_b2_s1,oc_o3_ouro4_b2_s2 | [o3 gen blind natural ouro d4 shard 0/3] done wall_hours=0.383 tokens=73737 jobs=200 failed=0 |
| oc_o3_ouro4_b3_s1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 16:04 | oc_o3_ouro4_b2_s0,oc_o3_ouro4_b2_s1,oc_o3_ouro4_b2_s2 | [o3 gen blind natural ouro d4 shard 1/3] done wall_hours=0.320 tokens=76975 jobs=190 failed=0 |
| oc_o3_ouro4_b3_s2 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 16:10 | oc_o3_ouro4_b2_s0,oc_o3_ouro4_b2_s1,oc_o3_ouro4_b2_s2 | [o3 gen blind natural ouro d4 shard 2/3] done wall_hours=0.194 tokens=55453 jobs=110 failed=0 |
| oc_o3_ouro4_b4_s0 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 16:27 | oc_o3_ouro4_b3_s0,oc_o3_ouro4_b3_s1,oc_o3_ouro4_b3_s2 | [o3 gen blind natural ouro d4 shard 0/3] done wall_hours=0.426 tokens=108686 jobs=240 failed=0 |
| oc_o3_ouro4_b4_s1 | lanes_oc.json | o3 | completed | 4495595 | 1 | 01-01 16:27 | oc_o3_ouro4_b3_s0,oc_o3_ouro4_b3_s1,oc_o3_ouro4_b3_s2 | [o3 gen blind natural ouro d4 shard 1/3] done wall_hours=0.623 tokens=159356 jobs=340 failed=0 |
| oc_o3_ouro4_b4_s2 | lanes_oc.json | o3 | completed | 4510677 | 1 | 01-01 16:43 | oc_o3_ouro4_b3_s0,oc_o3_ouro4_b3_s1,oc_o3_ouro4_b3_s2 | [o3 gen blind natural ouro d4 shard 2/3] done wall_hours=0.320 tokens=77934 jobs=160 failed=0 |
| oc_o3dev_ouro4 | lanes_oc.json | o3 | completed | 4510678 | 1 | 01-01 16:14 | oc_o3_ouro4_b1_s0 | [o3 gen dev natural ouro d4] done wall_hours=0.650 tokens=166915 jobs=410 failed=0 |
| oc_o3x_ouro4 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| oc_o3syn_ouro4_s0 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| oc_o3syn_ouro4_s1 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| oc_o3syn_ouro4_s2 | lanes_oc.json | o3 | queued |  |  |  | oc_o3_ouro4_b4_s0,oc_o3_ouro4_b4_s1,oc_o3_ouro4_b4_s2 |  |
| od_o4w_tml1_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:05 |  | [o4 w dev tml p1] wall_hours=0.001 jobs=41 |
| od_o4w_tml5_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:07 |  | [o4 w dev tml p5] wall_hours=0.003 jobs=41 |
| od_o4c_tml1_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:11 | od_o4w_tml1_pd,od_o4w_tml5_pd | [o5 trace dev tml r1] wall_hours=0.000 jobs=0 |
| od_o4c_tml5_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:11 | od_o4w_tml1_pd,od_o4w_tml5_pd | [o5 trace dev tml r5] wall_hours=0.000 jobs=0 |
| od_o5tr_tml1_dev | lanes_od.json | o5 | completed | 4495595 | 1 | 01-01 17:00 | od_o4w_tml1_pd,od_o4w_tml5_pd | [o5 trace dev tml r1] wall_hours=0.000 jobs=0 |
| od_o5tr_tml5_dev | lanes_od.json | o5 | completed | 4495595 | 1 | 01-01 17:03 | od_o4w_tml1_pd,od_o4w_tml5_pd | [o5 trace dev tml r5] wall_hours=0.000 jobs=0 |
| od_o4w_tml1_b10 | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 17:10 | od_o4c_tml1_pd,od_o4c_tml5_pd | [o4 w blind tml p1] wall_hours=0.001 jobs=24 |
| od_o4w_tml5_b10 | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 17:12 | od_o4c_tml1_pd,od_o4c_tml5_pd | [o4 w blind tml p5] wall_hours=0.002 jobs=24 |
| od_o4c_tml1_b10 | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 17:16 | od_o4w_tml1_b10,od_o4w_tml5_b10 | [o4 c blind tml p1] wall_hours=0.000 jobs=14 |
| od_o4c_tml5_b10 | lanes_od.json | o4 | completed | 4510678 | 1 | 01-01 17:18 | od_o4w_tml1_b10,od_o4w_tml5_b10 | [o4 c blind tml p5] wall_hours=0.001 jobs=14 |
| od_o5_tml1_b10 | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_b10,od_o4w_tml5_b10 |  |
| od_o5_tml5_b10 | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_b10,od_o4w_tml5_b10 |  |
| od_o4w_tml1_b35 | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 17:18 | od_o4c_tml1_pd,od_o4c_tml5_pd | [o4 w blind tml p1] wall_hours=0.002 jobs=25 |
| od_o4w_tml5_b35 | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 17:20 | od_o4c_tml1_pd,od_o4c_tml5_pd | [o4 w blind tml p5] wall_hours=0.002 jobs=25 |
| od_o4c_tml1_b35 | lanes_od.json | o4 | completed | 4498484 | 1 | 01-01 17:24 | od_o4w_tml1_b35,od_o4w_tml5_b35,od_o4c_tml1_b10,od_o4c_tml5_b10 | [o4 c blind tml p1] wall_hours=0.001 jobs=26 |
| od_o4c_tml5_b35 | lanes_od.json | o4 | completed | 4510678 | 1 | 01-01 17:24 | od_o4w_tml1_b35,od_o4w_tml5_b35,od_o4c_tml1_b10,od_o4c_tml5_b10 | [o4 c blind tml p5] wall_hours=0.003 jobs=26 |
| od_o5_tml1_b35 | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_b35,od_o4w_tml5_b35 |  |
| od_o5_tml5_b35 | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_b35,od_o4w_tml5_b35 |  |
| od_o4w_tml1_b85 | lanes_od.json | o4 | completed | 4510678 | 1 | 01-01 17:22 | od_o4c_tml1_pd,od_o4c_tml5_pd | [o4 w blind tml p1] wall_hours=0.002 jobs=50 |
| od_o4w_tml5_b85 | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 17:24 | od_o4c_tml1_pd,od_o4c_tml5_pd | [o4 w blind tml p5] wall_hours=0.008 jobs=50 |
| od_o4c_tml1_b85 | lanes_od.json | o4 | running | 4510678 | 1 | 01-01 17:27 | od_o4w_tml1_b85,od_o4w_tml5_b85,od_o4c_tml1_b35,od_o4c_tml5_b35 |  |
| od_o4c_tml5_b85 | lanes_od.json | o4 | running | 4495595 | 1 | 01-01 17:27 | od_o4w_tml1_b85,od_o4w_tml5_b85,od_o4c_tml1_b35,od_o4c_tml5_b35 |  |
| od_o5_tml1_b85 | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_b85,od_o4w_tml5_b85 |  |
| od_o5_tml5_b85 | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_b85,od_o4w_tml5_b85 |  |
| od_o4w_tml1_ball | lanes_od.json | o4 | completed | 4498484 | 1 | 01-01 17:26 | od_o4c_tml1_pd,od_o4c_tml5_pd | [o4 w blind tml p1] wall_hours=0.002 jobs=74 |
| od_o4w_tml5_ball | lanes_od.json | o4 | running | 4498484 | 1 | 01-01 17:29 | od_o4c_tml1_pd,od_o4c_tml5_pd |  |
| od_o4c_tml1_ball | lanes_od.json | o4 | queued |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball,od_o4c_tml1_b85,od_o4c_tml5_b85 |  |
| od_o4c_tml5_ball | lanes_od.json | o4 | queued |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball,od_o4c_tml1_b85,od_o4c_tml5_b85 |  |
| od_o5_tml1_ball | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball |  |
| od_o5_tml5_ball | lanes_od.json | o5 | queued |  |  |  | od_o4w_tml1_ball,od_o4w_tml5_ball |  |
| od_o4w_dory1_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:09 |  | [o4 w dev dory p1] wall_hours=0.003 jobs=41 |
| od_o4w_dory4_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:15 |  | [o4 w dev dory p4] wall_hours=0.006 jobs=41 |
| od_o4c_dory1_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:18 | od_o4w_dory1_pd,od_o4w_dory4_pd | [o5 trace dev dory r1] wall_hours=0.000 jobs=0 |
| od_o4c_dory4_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:18 | od_o4w_dory1_pd,od_o4w_dory4_pd | [o5 trace dev dory r4] wall_hours=0.000 jobs=0 |
| od_o5tr_dory1_dev | lanes_od.json | o5 | completed | 4510677 | 1 | 01-01 17:04 | od_o4w_dory1_pd,od_o4w_dory4_pd | [o5 trace dev dory r1] wall_hours=0.003 jobs=24 |
| od_o5tr_dory4_dev | lanes_od.json | o5 | completed | 4495595 | 1 | 01-01 17:05 | od_o4w_dory1_pd,od_o4w_dory4_pd | [o5 trace dev dory r4] wall_hours=0.006 jobs=24 |
| od_o4w_dory1_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o4c_dory4_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o5_dory1_b10 | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o5_dory4_b10 | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_b10,od_o4w_dory4_b10 |  |
| od_o4w_dory1_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35,od_o4c_dory1_b10,od_o4c_dory4_b10 |  |
| od_o4c_dory4_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35,od_o4c_dory1_b10,od_o4c_dory4_b10 |  |
| od_o5_dory1_b35 | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35 |  |
| od_o5_dory4_b35 | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_b35,od_o4w_dory4_b35 |  |
| od_o4w_dory1_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85,od_o4c_dory1_b35,od_o4c_dory4_b35 |  |
| od_o4c_dory4_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85,od_o4c_dory1_b35,od_o4c_dory4_b35 |  |
| od_o5_dory1_b85 | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85 |  |
| od_o5_dory4_b85 | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_b85,od_o4w_dory4_b85 |  |
| od_o4w_dory1_ball | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4w_dory4_ball | lanes_od.json | o4 | queued |  |  |  | od_o4c_dory1_pd,od_o4c_dory4_pd |  |
| od_o4c_dory1_ball | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball,od_o4c_dory1_b85,od_o4c_dory4_b85 |  |
| od_o4c_dory4_ball | lanes_od.json | o4 | queued |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball,od_o4c_dory1_b85,od_o4c_dory4_b85 |  |
| od_o5_dory1_ball | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball |  |
| od_o5_dory4_ball | lanes_od.json | o5 | queued |  |  |  | od_o4w_dory1_ball,od_o4w_dory4_ball |  |
| od_o4w_ouro1_pd | lanes_od.json | o4 | completed | 4496750 | 1 | 01-01 13:16 |  | [o4 w dev ouro p1] done wall_hours=0.019 tokens=24751 jobs=41 |
| od_o4w_ouro4_pd | lanes_od.json | o4 | completed | 4496750 | 1 | 01-01 13:20 |  | [o4 w dev ouro p4] done wall_hours=0.057 tokens=18743 jobs=41 |
| od_o4c_ouro1_pd | lanes_od.json | o4 | completed | 4496750 | 1 | 01-01 13:25 | od_o4w_ouro1_pd,od_o4w_ouro4_pd | [o5 trace dev ouro r1] wall_hours=0.022 jobs=66 |
| od_o4c_ouro4_pd | lanes_od.json | o4 | completed | 4495595 | 1 | 01-01 13:25 | od_o4w_ouro1_pd,od_o4w_ouro4_pd | [o5 trace dev ouro r4] wall_hours=0.128 jobs=66 |
| od_o4w_ouro1_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o4c_ouro4_b10 | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o5_ouro1_b10 | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o5_ouro4_b10 | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_b10,od_o4w_ouro4_b10 |  |
| od_o4w_ouro1_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35,od_o4c_ouro1_b10,od_o4c_ouro4_b10 |  |
| od_o4c_ouro4_b35 | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35,od_o4c_ouro1_b10,od_o4c_ouro4_b10 |  |
| od_o5_ouro1_b35 | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35 |  |
| od_o5_ouro4_b35 | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_b35,od_o4w_ouro4_b35 |  |
| od_o4w_ouro1_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85,od_o4c_ouro1_b35,od_o4c_ouro4_b35 |  |
| od_o4c_ouro4_b85 | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85,od_o4c_ouro1_b35,od_o4c_ouro4_b35 |  |
| od_o5_ouro1_b85 | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85 |  |
| od_o5_ouro4_b85 | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_b85,od_o4w_ouro4_b85 |  |
| od_o4w_ouro1_ball | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4w_ouro4_ball | lanes_od.json | o4 | queued |  |  |  | od_o4c_ouro1_pd,od_o4c_ouro4_pd |  |
| od_o4c_ouro1_ball | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball,od_o4c_ouro1_b85,od_o4c_ouro4_b85 |  |
| od_o4c_ouro4_ball | lanes_od.json | o4 | queued |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball,od_o4c_ouro1_b85,od_o4c_ouro4_b85 |  |
| od_o5_ouro1_ball | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball |  |
| od_o5_ouro4_ball | lanes_od.json | o5 | queued |  |  |  | od_o4w_ouro1_ball,od_o4w_ouro4_ball |  |

## Coverage (unique keys; ids and text stay private under outputs/phase_o)

| kind | item | realized | target | pending |
|---|---|---|---|---|
| keys | c/o2_dory_d1.jsonl | 2882 |  |  |
| keys | c/o2_dory_d2.jsonl | 2882 |  |  |
| keys | c/o2_dory_d4.jsonl | 2882 |  |  |
| keys | c/o2_ouro_d1.jsonl | 2882 |  |  |
| keys | c/o2_ouro_d2.jsonl | 2882 |  |  |
| keys | c/o2_ouro_d3.jsonl | 2882 |  |  |
| keys | c/o2_ouro_d4.jsonl | 2882 |  |  |
| keys | c/o2_tml_d1.jsonl | 2882 |  |  |
| keys | c/o2_tml_d3.jsonl | 2882 |  |  |
| keys | c/o2_tml_d5.jsonl | 2882 |  |  |
| keys | c/o3_dory_d1.jsonl | 2170 |  |  |
| keys | c/o3_dory_d4.jsonl | 2580 |  |  |
| keys | c/o3_ouro_d1.jsonl | 2580 |  |  |
| keys | c/o3_ouro_d4.jsonl | 850 |  |  |
| keys | c/o3_ouro_d4.s0.jsonl | 600 |  |  |
| keys | c/o3_ouro_d4.s1.jsonl | 750 |  |  |
| keys | c/o3_ouro_d4.s2.jsonl | 380 |  |  |
| keys | c/o3_tml_d1.jsonl | 2580 |  |  |
| keys | c/o3_tml_d5.jsonl | 2580 |  |  |
| keys | c/o3val_dory_d1.jsonl | 200 |  |  |
| keys | c/o3val_dory_d4.jsonl | 200 |  |  |
| keys | c/o3val_ouro_d1.jsonl | 200 |  |  |
| keys | c/o3val_ouro_d4.jsonl | 200 |  |  |
| keys | c/o3val_tml_d1.jsonl | 200 |  |  |
| keys | c/o3val_tml_d5.jsonl | 200 |  |  |
| keys | c/val2_dory_d1.jsonl | 100 |  |  |
| keys | c/val2_dory_d2.jsonl | 100 |  |  |
| keys | c/val2_dory_d4.jsonl | 100 |  |  |
| keys | c/val2_ouro_d1.jsonl | 100 |  |  |
| keys | c/val2_ouro_d2.jsonl | 100 |  |  |
| keys | c/val2_ouro_d3.jsonl | 100 |  |  |
| keys | c/val2_ouro_d4.jsonl | 100 |  |  |
| keys | c/val2_tml_d1.jsonl | 100 |  |  |
| keys | c/val2_tml_d3.jsonl | 100 |  |  |
| keys | c/val2_tml_d5.jsonl | 100 |  |  |
| keys | c/val_dory_d1.jsonl | 100 |  |  |
| keys | c/val_tml_d1.jsonl | 100 |  |  |
| keys | c/val_tml_d3.jsonl | 100 |  |  |
| keys | o0/gen/c_ouro_r1.jsonl | 322 |  |  |
| keys | o0/gen/c_ouro_r4.jsonl | 206 |  |  |
| keys | o0/gen/w_nat_ouro_p1.jsonl | 449 |  |  |
| keys | o0/gen/w_nat_ouro_p3.jsonl | 128 |  |  |
| keys | o0/gen/w_nat_ouro_p4.jsonl | 457 |  |  |
| keys | o0/gen/w_pilot_ouro_p3.jsonl | 64 |  |  |
| keys | o4/gen/c_blind_tml_r1.jsonl | 184 |  |  |
| keys | o4/gen/c_blind_tml_r5.jsonl | 184 |  |  |
| keys | o4/gen/c_dev_dory_r1.jsonl | 476 |  |  |
| keys | o4/gen/c_dev_dory_r1_repeat.jsonl | 48 |  |  |
| keys | o4/gen/c_dev_dory_r4.jsonl | 476 |  |  |
| keys | o4/gen/c_dev_dory_r4_repeat.jsonl | 48 |  |  |
| keys | o4/gen/c_dev_ouro_r1.jsonl | 416 |  |  |
| keys | o4/gen/c_dev_ouro_r1_repeat.jsonl | 48 |  |  |
| keys | o4/gen/c_dev_ouro_r4.jsonl | 416 |  |  |
| keys | o4/gen/c_dev_ouro_r4_repeat.jsonl | 48 |  |  |
| keys | o4/gen/c_dev_tml_r1.jsonl | 104 |  |  |
| keys | o4/gen/c_dev_tml_r1_repeat.jsonl | 48 |  |  |
| keys | o4/gen/c_dev_tml_r5.jsonl | 104 |  |  |
| keys | o4/gen/c_dev_tml_r5_repeat.jsonl | 48 |  |  |
| keys | o4/gen/c_pilot_dory_r1.jsonl | 96 |  |  |
| keys | o4/gen/c_pilot_dory_r4.jsonl | 96 |  |  |
| keys | o4/gen/c_pilot_ouro_r1.jsonl | 96 |  |  |
| keys | o4/gen/c_pilot_ouro_r4.jsonl | 96 |  |  |
| keys | o4/gen/c_pilot_tml_r1.jsonl | 48 |  |  |
| keys | o4/gen/c_pilot_tml_r5.jsonl | 48 |  |  |
| keys | o4/gen/w_blind_tml_p1.jsonl | 173 |  |  |
| keys | o4/gen/w_blind_tml_p5.jsonl | 99 |  |  |
| keys | o4/gen/w_dev_dory_p1.jsonl | 41 |  |  |
| keys | o4/gen/w_dev_dory_p4.jsonl | 41 |  |  |
| keys | o4/gen/w_dev_ouro_p1.jsonl | 41 |  |  |
| keys | o4/gen/w_dev_ouro_p4.jsonl | 41 |  |  |
| keys | o4/gen/w_dev_tml_p1.jsonl | 41 |  |  |
| keys | o4/gen/w_dev_tml_p5.jsonl | 41 |  |  |
| keys | o4/gen/w_pilot_dory_p1.jsonl | 12 |  |  |
| keys | o4/gen/w_pilot_dory_p4.jsonl | 12 |  |  |
| keys | o4/gen/w_pilot_ouro_p1.jsonl | 12 |  |  |
| keys | o4/gen/w_pilot_ouro_p4.jsonl | 12 |  |  |
| keys | o4/gen/w_pilot_tml_p1.jsonl | 12 |  |  |
| keys | o4/gen/w_pilot_tml_p5.jsonl | 12 |  |  |
| keys | o5/gen/dory_r1_nat_dev.jsonl | 72 |  |  |
| keys | o5/gen/dory_r1_syn_dev.jsonl | 402 |  |  |
| keys | o5/gen/dory_r1_trace_dev.jsonl | 24 |  |  |
| keys | o5/gen/dory_r4_nat_dev.jsonl | 72 |  |  |
| keys | o5/gen/dory_r4_syn_dev.jsonl | 402 |  |  |
| keys | o5/gen/dory_r4_trace_dev.jsonl | 24 |  |  |
| keys | o5/gen/ouro_r1_nat_dev.jsonl | 72 |  |  |
| keys | o5/gen/ouro_r1_syn_dev.jsonl | 402 |  |  |
| keys | o5/gen/ouro_r1_trace_dev.jsonl | 66 |  |  |
| keys | o5/gen/ouro_r4_nat_dev.jsonl | 72 |  |  |
| keys | o5/gen/ouro_r4_syn_dev.jsonl | 402 |  |  |
| keys | o5/gen/ouro_r4_trace_dev.jsonl | 66 |  |  |
| keys | o5/gen/tml_r1_nat_dev.jsonl | 72 |  |  |
| keys | o5/gen/tml_r1_syn_dev.jsonl | 402 |  |  |
| keys | o5/gen/tml_r5_nat_dev.jsonl | 72 |  |  |
| keys | o5/gen/tml_r5_syn_dev.jsonl | 402 |  |  |
| keys | review/o1_review_queue.jsonl | 0 |  |  |
| o0_block_ids | b0 | 30 | 30 | 0 |
| o0_block_ids | b1 | 76 | 80 | 4 |
| o0_block_ids | b2 | 26 | 120 | 94 |
| o0_block_ids | b3 | 45 | 200 | 155 |
| o0_block_ids | b4 | 10 | 88 | 78 |
| o0_block_ids | s20 | 99 | 128 | 29 |

## Allocations since the Phase O start (sacct)

| job | name | state | GPUs | hours in window | GPU-h | worst-case reserve GPU-h |
|---|---|---|---|---|---|---|
| 4491374 | wtg_i_h200x1 | TIMEOUT | 1 | 1.151 | 1.151 | 0.0 |
| 4495595 | wtg_i_h200x4 | RUNNING | 4 | 5.663 | 22.653 | 37.27 |
| 4496750 | wtg_i_h200x1 | TIMEOUT | 1 | 3.084 | 3.084 | 0.0 |
| 4498484 | wtg_i_h200x1 | RUNNING | 1 | 5.663 | 5.663 | 10.2 |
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
| 4510677 | wtg_i_h200x1 | RUNNING | 1 | 2.568 | 2.568 | 21.43 |
| 4510678 | wtg_i_h200x1 | RUNNING | 1 | 1.266 | 1.266 | 22.73 |

## Outstanding lanes and exact resume commands

Runners skip keys already written. `bash script/phase_o.sh resume` checks the dispatcher and reporter; held lanes are released with `bash script/phase_o.sh submit --lanes TAG[,TAG]` (O0 blocks: automatically by the budget gate in `python src/o_status.py --release`).

- `o0c_b2_o1` (quarantined): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o1 'o0_ouro.py --task c --block b2 --depth 1'`
- `o0c_b2_o4` (quarantined): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o4 'o0_ouro.py --task c --block b2 --depth 4'`
- `o0c_b3_o1` (quarantined): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o1 'o0_ouro.py --task c --block b3 --depth 1'`
- `o0c_b3_o4` (quarantined): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o4 'o0_ouro.py --task c --block b3 --depth 4'`
- `o0c_b4_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o1 'o0_ouro.py --task c --block b4 --depth 1'`
- `o0c_b4_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o4 'o0_ouro.py --task c --block b4 --depth 4'`
- `oc_o3x_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3x_tml1 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 oc_o3syn_tml1 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_o3mid_tml3` (queued): `bash script/run_i.sh {gpu} {port} tml 3 oc_o3mid_tml3 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral'`
- `oc_o3x_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3x_tml5 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 oc_o3syn_tml5 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_o3x_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3x_dory1 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 oc_o3syn_dory1 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_o3mid_dory2` (queued): `bash script/run_i.sh {gpu} {port} dory 2 oc_o3mid_dory2 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral'`
- `oc_o3x_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3x_dory4 'o3_run.py --task ext --set blind --block 4'`
- `oc_o3syn_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 oc_o3syn_dory4 'o3_run.py --task gen --set blind --kind synthetic --block 4'`
- `oc_o3x_ouro1` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3x_ouro1 'o3_run.py --task ext --set blind --block 4 --dtype bf16 --model ouro --depth 1'`
- `oc_o3syn_ouro1` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro1 'o3_run.py --task gen --set blind --kind synthetic --block 4 --dtype bf16 --model ouro --depth 1'`
- `oc_o3mid_ouro2_s0` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro2_s0 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 0/2 --dtype bf16 --model ouro --depth 2'`
- `oc_o3mid_ouro2_s1` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro2_s1 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 1/2 --dtype bf16 --model ouro --depth 2'`
- `oc_o3mid_ouro3_s0` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro3_s0 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 0/2 --dtype bf16 --model ouro --depth 3'`
- `oc_o3mid_ouro3_s1` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3mid_ouro3_s1 'o3_run.py --task gen --set blind --block 4 --arms correct,neutral --shard 1/2 --dtype bf16 --model ouro --depth 3'`
- `oc_o3x_ouro4` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3x_ouro4 'o3_run.py --task ext --set blind --block 4 --dtype bf16 --model ouro --depth 4'`
- `oc_o3syn_ouro4_s0` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro4_s0 'o3_run.py --task gen --set blind --kind synthetic --block 4 --shard 0/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3syn_ouro4_s1` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro4_s1 'o3_run.py --task gen --set blind --kind synthetic --block 4 --shard 1/3 --dtype bf16 --model ouro --depth 4'`
- `oc_o3syn_ouro4_s2` (queued): `bash script/run_hf_ouro.sh {gpu} oc_o3syn_ouro4_s2 'o3_run.py --task gen --set blind --kind synthetic --block 4 --shard 2/3 --dtype bf16 --model ouro --depth 4'`
- `od_o5_tml1_b10` (queued): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o5_tml5_b10` (queued): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o5_tml1_b35` (queued): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o5_tml5_b35` (queued): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o4c_tml1_b85` (running): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_tml5_b85` (running): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_tml1_b85` (queued): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o5_tml5_b85` (queued): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o4w_tml5_ball` (running): `bash script/run_i.sh {gpu} {port} tml 5 od_o4w_tml5_ball 'o4_gen.py --task w --which blind'`
- `od_o4c_tml1_ball` (queued): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_tml5_ball` (queued): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_tml1_ball` (queued): `bash script/run_i.sh {gpu} {port} tml 1 od_o5_tml1_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o5_tml5_ball` (queued): `bash script/run_i.sh {gpu} {port} tml 5 od_o5_tml5_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o4w_dory1_b10` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_b10 'o4_gen.py --task w --which blind --per 10'`
- `od_o4w_dory4_b10` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_b10 'o4_gen.py --task w --which blind --per 10'`
- `od_o4c_dory1_b10` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_b10 'o4_gen.py --task c --which blind --per 10 --cuts 128' 'o4_gen.py --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_b10` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_b10 'o4_gen.py --task c --which blind --per 10 --cuts 128' 'o4_gen.py --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_b10` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o5_dory4_b10` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_b10 'o5_gen.py --set nat --which blind --per 10' 'o5_gen.py --set syn --which blind --per 10' 'o5_gen.py --set trace --which blind --per 10'`
- `od_o4w_dory1_b35` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_b35 'o4_gen.py --task w --which blind --per 35'`
- `od_o4w_dory4_b35` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_b35 'o4_gen.py --task w --which blind --per 35'`
- `od_o4c_dory1_b35` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_b35 'o4_gen.py --task c --which blind --per 35 --cuts 128' 'o4_gen.py --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_b35` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_b35 'o4_gen.py --task c --which blind --per 35 --cuts 128' 'o4_gen.py --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_b35` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o5_dory4_b35` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_b35 'o5_gen.py --set nat --which blind --per 35' 'o5_gen.py --set syn --which blind --per 35' 'o5_gen.py --set trace --which blind --per 35'`
- `od_o4w_dory1_b85` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_b85 'o4_gen.py --task w --which blind --per 85'`
- `od_o4w_dory4_b85` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_b85 'o4_gen.py --task w --which blind --per 85'`
- `od_o4c_dory1_b85` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_b85` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_b85 'o4_gen.py --task c --which blind --per 85 --cuts 128' 'o4_gen.py --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_b85` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o5_dory4_b85` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_b85 'o5_gen.py --set nat --which blind --per 85' 'o5_gen.py --set syn --which blind --per 85' 'o5_gen.py --set trace --which blind --per 85'`
- `od_o4w_dory1_ball` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_ball 'o4_gen.py --task w --which blind'`
- `od_o4w_dory4_ball` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_ball 'o4_gen.py --task w --which blind'`
- `od_o4c_dory1_ball` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_dory4_ball` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_ball 'o4_gen.py --task c --which blind  --cuts 128' 'o4_gen.py --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_dory1_ball` (queued): `bash script/run_i.sh {gpu} {port} dory 1 od_o5_dory1_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o5_dory4_ball` (queued): `bash script/run_i.sh {gpu} {port} dory 4 od_o5_dory4_ball 'o5_gen.py --set nat --which blind' 'o5_gen.py --set syn --which blind' 'o5_gen.py --set trace --which blind'`
- `od_o4w_ouro1_b10` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_b10 'o4_ouro.py --depth 1 --task w --which blind --per 10'`
- `od_o4w_ouro4_b10` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_b10 'o4_ouro.py --depth 4 --task w --which blind --per 10'`
- `od_o4c_ouro1_b10` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_b10 'o4_ouro.py --depth 1 --task c --which blind --per 10 --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_b10` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_b10 'o4_ouro.py --depth 4 --task c --which blind --per 10 --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind --per 10 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_b10` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_b10 'o5_gen.py --model ouro --depth 1 --set nat --which blind --per 10' 'o5_gen.py --model ouro --depth 1 --set syn --which blind --per 10' 'o5_gen.py --model ouro --depth 1 --set trace --which blind --per 10'`
- `od_o5_ouro4_b10` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_b10 'o5_gen.py --model ouro --depth 4 --set nat --which blind --per 10' 'o5_gen.py --model ouro --depth 4 --set syn --which blind --per 10' 'o5_gen.py --model ouro --depth 4 --set trace --which blind --per 10'`
- `od_o4w_ouro1_b35` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_b35 'o4_ouro.py --depth 1 --task w --which blind --per 35'`
- `od_o4w_ouro4_b35` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_b35 'o4_ouro.py --depth 4 --task w --which blind --per 35'`
- `od_o4c_ouro1_b35` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_b35 'o4_ouro.py --depth 1 --task c --which blind --per 35 --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_b35` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_b35 'o4_ouro.py --depth 4 --task c --which blind --per 35 --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind --per 35 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_b35` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_b35 'o5_gen.py --model ouro --depth 1 --set nat --which blind --per 35' 'o5_gen.py --model ouro --depth 1 --set syn --which blind --per 35' 'o5_gen.py --model ouro --depth 1 --set trace --which blind --per 35'`
- `od_o5_ouro4_b35` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_b35 'o5_gen.py --model ouro --depth 4 --set nat --which blind --per 35' 'o5_gen.py --model ouro --depth 4 --set syn --which blind --per 35' 'o5_gen.py --model ouro --depth 4 --set trace --which blind --per 35'`
- `od_o4w_ouro1_b85` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_b85 'o4_ouro.py --depth 1 --task w --which blind --per 85'`
- `od_o4w_ouro4_b85` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_b85 'o4_ouro.py --depth 4 --task w --which blind --per 85'`
- `od_o4c_ouro1_b85` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_b85 'o4_ouro.py --depth 1 --task c --which blind --per 85 --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_b85` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_b85 'o4_ouro.py --depth 4 --task c --which blind --per 85 --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind --per 85 --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_b85` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_b85 'o5_gen.py --model ouro --depth 1 --set nat --which blind --per 85' 'o5_gen.py --model ouro --depth 1 --set syn --which blind --per 85' 'o5_gen.py --model ouro --depth 1 --set trace --which blind --per 85'`
- `od_o5_ouro4_b85` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_b85 'o5_gen.py --model ouro --depth 4 --set nat --which blind --per 85' 'o5_gen.py --model ouro --depth 4 --set syn --which blind --per 85' 'o5_gen.py --model ouro --depth 4 --set trace --which blind --per 85'`
- `od_o4w_ouro1_ball` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_ball 'o4_ouro.py --depth 1 --task w --which blind'`
- `od_o4w_ouro4_ball` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_ball 'o4_ouro.py --depth 4 --task w --which blind'`
- `od_o4c_ouro1_ball` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_ball 'o4_ouro.py --depth 1 --task c --which blind  --cuts 128' 'o4_ouro.py --depth 1 --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o4c_ouro4_ball` (queued): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_ball 'o4_ouro.py --depth 4 --task c --which blind  --cuts 128' 'o4_ouro.py --depth 4 --task c --which blind  --cuts 128,256,512 --arms correct,neutral,sham'`
- `od_o5_ouro1_ball` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro1_ball 'o5_gen.py --model ouro --depth 1 --set nat --which blind' 'o5_gen.py --model ouro --depth 1 --set syn --which blind' 'o5_gen.py --model ouro --depth 1 --set trace --which blind'`
- `od_o5_ouro4_ball` (queued): `bash script/run_hf_ouro.sh {gpu} od_o5_ouro4_ball 'o5_gen.py --model ouro --depth 4 --set nat --which blind' 'o5_gen.py --model ouro --depth 4 --set syn --which blind' 'o5_gen.py --model ouro --depth 4 --set trace --which blind'`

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
4510677 wtg_i_h200x1 RUNNING 2:34:09 21:25:51 gres/gpu:1 aisciit05
4510678 wtg_i_h200x1 RUNNING 1:16:04 22:43:56 gres/gpu:1 aisciit05
4495595 wtg_i_h200x4 RUNNING 14:41:03 9:18:57 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 13:47:58 10:12:02 gres/gpu:1 aisciit04
4510930 wtgq_report PENDING 0:00 1-12:00:00 N/A 
4510924 wtgp_report PENDING 0:00 1-12:00:00 N/A 
4510918 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4510890 wtgr_report PENDING 0:00 1-12:00:00 N/A 
4510670 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4510684 wtgr_report RUNNING 1:10:03 1-10:49:57 N/A compt271
4505097 wtgn_report RUNNING 29:01 1-11:30:59 N/A compt301
4510928 wtgq_report RUNNING 23:00 1-11:37:00 N/A compt375
4510552 wtgp_report RUNNING 26:00 1-11:34:00 N/A compt304
4504495 wtgm_report RUNNING 3:39:13 1-08:20:47 N/A compt274
4510427 wtgo_report RUNNING 5:10:20 1-06:49:40 N/A compt387
4505065 wtgi_disp RUNNING 5:20:21 1-06:39:39 N/A compt266
4484752 cpu-workspace RUNNING 5-06:34:53 5-03:25:07 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
