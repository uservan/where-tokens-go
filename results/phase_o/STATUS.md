# Phase O status — 2027-01-01 12:18 EST

Plan: docs/phase-o-intermediate-results.md. Lane files: script/lanes_o.json, script/lanes_oa.json, script/lanes_od.json. Lanes (105): 4 completed, 84 held, 11 queued, 6 running.

## Budget (first wave, from 2027-01-01T11:49:59)

| quantity | GPU-h |
|---|---|
| **allocated** to every wtg_i_* holder (GPUs x wall time, idle included) | **3.3 / 96** |
| active Phase O runners | 1.6 |
| active non-Phase-O lanes (I-N) on the same holders | 0.0 |
| idle holder time (allocated - all active) | 1.8 |
| remaining headroom, allocated basis | 92.7 |
| worst-case remaining of RUNNING holders (walltime x GPUs) | 76.7 |
| headroom after that reservation | 16.0 |
| pending holders' full limits (reservation if they all start) | 515.7 |
| Phase O lanes' worst-case remaining (active basis) | 16.8 |
| O0 active / cap (active basis) | 1.6 / 20 |
| O2-O4 active / reserve | 0.0 / 48 |

GPUs allocated right now: 7. At this allocation the 96 GPU-h ceiling (allocated basis) is exhausted after 13.2 more wall hours (about 2027-01-02 01:32); it allows 92.7 more GPU-hours in total, whether used or idle. Holders are kept and replenished continuously by user decision (2027-01-01 ~12:00; deviations_parts/a.md), so idle holder time counts against the ceiling. By user instruction (2027-01-01 12:10) the 96 GPU-h ceiling and the 20 GPU-h O0 cap are REPORTED ONLY, not gates: every runnable lane runs whenever GPUs are free. Over-ceiling use is shown here, never hidden. Details: [costs.csv](costs.csv).

| lane | file | group | status | job | launches | started | after | last progress |
|---|---|---|---|---|---|---|---|---|
| o0_pilot_ouro3 | lanes_oa.json | o0 | completed | 4491374 | 1 | 01-01 12:03 |  | [o0 w pilot ouro p3] done wall_hours=0.245 tokens=96831 jobs=64 |
| o0c_b0_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:03 |  | [o0 c b0 ouro p1] done wall_hours=0.055 tokens=159221 jobs=60 |
| o0w_b1_o1 | lanes_oa.json | o0 | completed | 4498484 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p1] done wall_hours=0.111 tokens=253461 jobs=80 |
| o0w_b1_o4 | lanes_oa.json | o0 | running | 4495595 | 1 | 01-01 12:03 |  | [o0 w b1 ouro p4] round B=4 maxlen=6350 222s 32 tok/s active=2 |
| o0c_b1_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b1_o1,o0w_b1_o4 |  |
| o0c_b1_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b1_o1,o0w_b1_o4 |  |
| o0w_b2_o1 | lanes_oa.json | o0 | completed | 4496750 | 1 | 01-01 12:08 |  | [o0 w b2 ouro p1] done wall_hours=0.151 tokens=378604 jobs=120 |
| o0w_b2_o4 | lanes_oa.json | o0 | running | 4495595 | 1 | 01-01 12:08 |  | [o0 w b2 ouro p4] round B=37 maxlen=2169 270s 94 tok/s active=50 |
| o0c_b2_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b2_o1,o0w_b2_o4 |  |
| o0c_b2_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b2_o1,o0w_b2_o4 |  |
| o0w_b3_o1 | lanes_oa.json | o0 | running | 4495595 | 1 | 01-01 12:08 |  | [o0 w b3 ouro p1] round B=51 maxlen=6412 158s 625 tok/s active=51 |
| o0w_b3_o4 | lanes_oa.json | o0 | running | 4495595 | 1 | 01-01 12:08 |  | [o0 w b3 ouro p4] round B=38 maxlen=2127 239s 87 tok/s active=126 |
| o0c_b3_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b3_o1,o0w_b3_o4 |  |
| o0c_b3_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b3_o1,o0w_b3_o4 |  |
| o0w_b4_o1 | lanes_oa.json | o0 | running | 4496750 | 1 | 01-01 12:18 |  |  |
| o0w_b4_o4 | lanes_oa.json | o0 | queued |  |  |  |  |  |
| o0c_b4_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0c_b4_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_b4_o1,o0w_b4_o4 |  |
| o0w_s20_o3 | lanes_oa.json | o0 | running | 4498484 | 1 | 01-01 12:10 |  | [o0 w s20 ouro p3] round B=48 maxlen=2157 180s 167 tok/s active=31 |
| o0c_s20_o1 | lanes_oa.json | o0 | queued |  |  |  | o0w_s20_o3 |  |
| o0c_s20_o4 | lanes_oa.json | o0 | queued |  |  |  | o0w_s20_o3 |  |
| od_o4w_tml1_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  |  |  |
| od_o4w_tml5_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  |  |  |
| od_o4c_tml1_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_pd,od_o4w_tml5_pd |  |
| od_o4c_tml5_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_tml1_pd,od_o4w_tml5_pd |  |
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
| od_o4w_dory1_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  |  |  |
| od_o4w_dory4_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  |  |  |
| od_o4c_dory1_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_pd,od_o4w_dory4_pd |  |
| od_o4c_dory4_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_dory1_pd,od_o4w_dory4_pd |  |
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
| od_o4w_ouro1_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  |  |  |
| od_o4w_ouro4_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  |  |  |
| od_o4c_ouro1_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_pd,od_o4w_ouro4_pd |  |
| od_o4c_ouro4_pd | lanes_od.json | o4 | held (lane D stage pd: waiting for frozen O1 ledger / dev validation) |  |  |  | od_o4w_ouro1_pd,od_o4w_ouro4_pd |  |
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

## Coverage (unique keys; ids and text stay private under outputs/phase_o)

| kind | item | realized | target | pending |
|---|---|---|---|---|
| keys | o0/gen/c_ouro_r1.jsonl | 60 |  |  |
| keys | o0/gen/w_nat_ouro_p1.jsonl | 316 |  |  |
| keys | o0/gen/w_nat_ouro_p3.jsonl | 97 |  |  |
| keys | o0/gen/w_nat_ouro_p4.jsonl | 222 |  |  |
| keys | o0/gen/w_pilot_ouro_p3.jsonl | 64 |  |  |
| o0_block_ids | b0 | 30 | 30 | 0 |
| o0_block_ids | b1 | 28 | 80 | 52 |
| o0_block_ids | b2 | 24 | 120 | 96 |
| o0_block_ids | b3 | 29 | 200 | 171 |
| o0_block_ids | b4 | 0 | 88 | 88 |
| o0_block_ids | s20 | 72 | 128 | 56 |

## Allocations since the Phase O start (sacct)

| job | name | state | GPUs | hours in window | GPU-h | worst-case reserve GPU-h |
|---|---|---|---|---|---|---|
| 4491374 | wtg_i_h200x1 | RUNNING | 1 | 0.472 | 0.472 | 0.68 |
| 4495595 | wtg_i_h200x4 | RUNNING | 4 | 0.472 | 1.888 | 58.03 |
| 4496750 | wtg_i_h200x1 | RUNNING | 1 | 0.472 | 0.472 | 2.61 |
| 4498484 | wtg_i_h200x1 | RUNNING | 1 | 0.472 | 0.472 | 15.39 |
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

- `o0w_b1_o4` (running): `bash script/run_hf_ouro.sh {gpu} o0w_b1_o4 'o0_ouro.py --task w --block b1 --depth 4'`
- `o0c_b1_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b1_o1 'o0_ouro.py --task c --block b1 --depth 1'`
- `o0c_b1_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b1_o4 'o0_ouro.py --task c --block b1 --depth 4'`
- `o0w_b2_o4` (running): `bash script/run_hf_ouro.sh {gpu} o0w_b2_o4 'o0_ouro.py --task w --block b2 --depth 4'`
- `o0c_b2_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o1 'o0_ouro.py --task c --block b2 --depth 1'`
- `o0c_b2_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b2_o4 'o0_ouro.py --task c --block b2 --depth 4'`
- `o0w_b3_o1` (running): `bash script/run_hf_ouro.sh {gpu} o0w_b3_o1 'o0_ouro.py --task w --block b3 --depth 1'`
- `o0w_b3_o4` (running): `bash script/run_hf_ouro.sh {gpu} o0w_b3_o4 'o0_ouro.py --task w --block b3 --depth 4'`
- `o0c_b3_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o1 'o0_ouro.py --task c --block b3 --depth 1'`
- `o0c_b3_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b3_o4 'o0_ouro.py --task c --block b3 --depth 4'`
- `o0w_b4_o1` (running): `bash script/run_hf_ouro.sh {gpu} o0w_b4_o1 'o0_ouro.py --task w --block b4 --depth 1'`
- `o0w_b4_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0w_b4_o4 'o0_ouro.py --task w --block b4 --depth 4'`
- `o0c_b4_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o1 'o0_ouro.py --task c --block b4 --depth 1'`
- `o0c_b4_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_b4_o4 'o0_ouro.py --task c --block b4 --depth 4'`
- `o0w_s20_o3` (running): `bash script/run_hf_ouro.sh {gpu} o0w_s20_o3 'o0_ouro.py --task w --block s20 --depth 3'`
- `o0c_s20_o1` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_s20_o1 'o0_ouro.py --task c --block s20 --depth 1 --writers 3'`
- `o0c_s20_o4` (queued): `bash script/run_hf_ouro.sh {gpu} o0c_s20_o4 'o0_ouro.py --task c --block s20 --depth 4 --writers 3'`
- `od_o4w_tml1_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4w_tml1_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev --per 10'`
- `od_o4w_tml5_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4w_tml5_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev --per 10'`
- `od_o4c_tml1_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 1 od_o4c_tml1_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --per 10 --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --per 10 --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev --per 10' 'o5_gen.py --set syn --which dev --per 10' 'o5_gen.py --set trace --which dev --per 10'`
- `od_o4c_tml5_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} tml 5 od_o4c_tml5_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --per 10 --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --per 10 --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev --per 10' 'o5_gen.py --set syn --which dev --per 10' 'o5_gen.py --set trace --which dev --per 10'`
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
- `od_o4w_dory1_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4w_dory1_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev --per 10'`
- `od_o4w_dory4_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4w_dory4_pd 'o4_gen.py --task w --which pilot' 'o4_gen.py --task w --which dev --per 10'`
- `od_o4c_dory1_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 1 od_o4c_dory1_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --per 10 --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --per 10 --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev --per 10' 'o5_gen.py --set syn --which dev --per 10' 'o5_gen.py --set trace --which dev --per 10'`
- `od_o4c_dory4_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_i.sh {gpu} {port} dory 4 od_o4c_dory4_pd 'o4_gen.py --task c --which pilot --cuts 128' 'o4_gen.py --task c --which dev --per 10 --cuts 128,256,512 --arms correct,neutral,sham' 'o4_gen.py --task c --which dev --per 10 --cuts 128 --repeat 48' 'o5_gen.py --set nat --which dev --per 10' 'o5_gen.py --set syn --which dev --per 10' 'o5_gen.py --set trace --which dev --per 10'`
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
- `od_o4w_ouro1_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro1_pd 'o4_ouro.py --depth 1 --task w --which pilot' 'o4_ouro.py --depth 1 --task w --which dev --per 10'`
- `od_o4w_ouro4_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4w_ouro4_pd 'o4_ouro.py --depth 4 --task w --which pilot' 'o4_ouro.py --depth 4 --task w --which dev --per 10'`
- `od_o4c_ouro1_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro1_pd 'o4_ouro.py --depth 1 --task c --which pilot --cuts 128' 'o4_ouro.py --depth 1 --task c --which dev --per 10 --cuts 128,256,512 --arms correct,neutral,sham' 'o4_ouro.py --depth 1 --task c --which dev --per 10 --cuts 128 --repeat 48' 'o5_gen.py --model ouro --depth 1 --set nat --which dev --per 10' 'o5_gen.py --model ouro --depth 1 --set syn --which dev --per 10' 'o5_gen.py --model ouro --depth 1 --set trace --which dev --per 10'`
- `od_o4c_ouro4_pd` (held (lane D stage pd: waiting for frozen O1 ledger / dev validation)): `bash script/run_hf_ouro.sh {gpu} od_o4c_ouro4_pd 'o4_ouro.py --depth 4 --task c --which pilot --cuts 128' 'o4_ouro.py --depth 4 --task c --which dev --per 10 --cuts 128,256,512 --arms correct,neutral,sham' 'o4_ouro.py --depth 4 --task c --which dev --per 10 --cuts 128 --repeat 48' 'o5_gen.py --model ouro --depth 4 --set nat --which dev --per 10' 'o5_gen.py --model ouro --depth 4 --set syn --which dev --per 10' 'o5_gen.py --model ouro --depth 4 --set trace --which dev --per 10'`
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
4491374 wtg_i_h200x1 RUNNING 23:19:29 40:31 gres/gpu:1 aisciit04
4495595 wtg_i_h200x4 RUNNING 9:29:32 14:30:28 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 8:36:27 15:23:33 gres/gpu:1 aisciit04
4496750 wtg_i_h200x1 RUNNING 21:23:20 2:36:40 gres/gpu:1 aisciit05
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4496363 wtgm_report RUNNING 1-10:28:20 1:31:40 N/A compt361
4505076 wtgn_report RUNNING 1-07:59:08 4:00:52 N/A compt312
4495576 wtgjkl_report RUNNING 1-07:18:05 4:41:55 N/A compt273
4505065 wtgi_disp RUNNING 8:50 1-11:51:10 N/A compt266
4484752 cpu-workspace RUNNING 5-01:23:22 5-08:36:38 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
