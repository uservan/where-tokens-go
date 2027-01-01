# O4 / O5 throughput and cost forecast (lane D)

Source: runner logs outputs/phase_i/logs/run_od_*.log (wall hours per task incl. model load) and token counts of the pilot + dev records. Forecast per blind block = expected generated tokens / measured tokens per GPU-second. Budget holds are not applied (user instruction 2027-01-01 12:10); this forecast is for reporting.

| lane | task | jobs | tokens | wall h | tok/s |
|---|---|---|---|---|---|
| od_o4c_dory1_pd | o4 c pilot dory p1 | 96 |  | 0.003 |  |
| od_o4c_dory1_pd | o4 c dev dory p1 | 476 |  | 0.007 |  |
| od_o4c_dory1_pd | o4 c dev dory p1 | 48 |  | 0.003 |  |
| od_o4c_dory1_pd | o5 nat dev dory r1 | 72 |  | 0.003 |  |
| od_o4c_dory1_pd | o5 syn dev dory r1 | 402 |  | 0.015 |  |
| od_o4c_dory1_pd | o5 trace dev dory r1 | 0 |  | 0.000 |  |
| od_o4c_dory4_pd | o4 c pilot dory p4 | 96 |  | 0.007 |  |
| od_o4c_dory4_pd | o4 c dev dory p4 | 476 |  | 0.015 |  |
| od_o4c_dory4_pd | o4 c dev dory p4 | 48 |  | 0.006 |  |
| od_o4c_dory4_pd | o5 nat dev dory r4 | 72 |  | 0.007 |  |
| od_o4c_dory4_pd | o5 syn dev dory r4 | 402 |  | 0.037 |  |
| od_o4c_dory4_pd | o5 trace dev dory r4 | 0 |  | 0.000 |  |
| od_o4c_ouro1_pd | o4 c pilot ouro p1 | 96 | 73381 | 0.025 | 815 |
| od_o4c_ouro1_pd | o4 c dev ouro p1 | 416 | 204061 | 0.151 | 375 |
| od_o4c_ouro1_pd | o4 c dev ouro p1 | 48 | 38606 | 0.018 | 596 |
| od_o4c_ouro1_pd | o5 nat dev ouro r1 | 72 |  | 0.023 |  |
| od_o4c_ouro1_pd | o5 syn dev ouro r1 | 402 |  | 0.133 |  |
| od_o4c_ouro1_pd | o5 trace dev ouro r1 | 66 |  | 0.022 |  |
| od_o4c_ouro4_pd | o4 c pilot ouro p4 | 96 | 45597 | 0.163 | 78 |
| od_o4c_ouro4_pd | o4 c dev ouro p4 | 416 | 133111 | 0.591 | 63 |
| od_o4c_ouro4_pd | o4 c dev ouro p4 | 48 | 25181 | 0.075 | 93 |
| od_o4c_ouro4_pd | o5 nat dev ouro r4 | 72 |  | 0.127 |  |
| od_o4c_ouro4_pd | o5 syn dev ouro r4 | 402 |  | 0.815 |  |
| od_o4c_ouro4_pd | o5 trace dev ouro r4 | 66 |  | 0.128 |  |
| od_o4c_tml1_pd | o4 c pilot tml p1 | 48 |  | 0.002 |  |
| od_o4c_tml1_pd | o4 c dev tml p1 | 104 |  | 0.003 |  |
| od_o4c_tml1_pd | o4 c dev tml p1 | 48 |  | 0.003 |  |
| od_o4c_tml1_pd | o5 nat dev tml r1 | 72 |  | 0.001 |  |
| od_o4c_tml1_pd | o5 syn dev tml r1 | 402 |  | 0.012 |  |
| od_o4c_tml1_pd | o5 trace dev tml r1 | 0 |  | 0.000 |  |
| od_o4c_tml5_pd | o4 c pilot tml p5 | 48 |  | 0.002 |  |
| od_o4c_tml5_pd | o4 c dev tml p5 | 104 |  | 0.008 |  |
| od_o4c_tml5_pd | o4 c dev tml p5 | 48 |  | 0.004 |  |
| od_o4c_tml5_pd | o5 nat dev tml r5 | 72 |  | 0.001 |  |
| od_o4c_tml5_pd | o5 syn dev tml r5 | 402 |  | 0.034 |  |
| od_o4c_tml5_pd | o5 trace dev tml r5 | 0 |  | 0.000 |  |
| od_o4w_dory1_pd | o4 w pilot dory p1 | 12 |  | 0.002 |  |
| od_o4w_dory1_pd | o4 w dev dory p1 | 41 |  | 0.003 |  |
| od_o4w_dory4_pd | o4 w pilot dory p4 | 12 |  | 0.006 |  |
| od_o4w_dory4_pd | o4 w dev dory p4 | 41 |  | 0.006 |  |
| od_o4w_ouro1_pd | o4 w pilot ouro p1 | 12 | 13860 | 0.017 | 226 |
| od_o4w_ouro1_pd | o4 w dev ouro p1 | 41 | 24751 | 0.019 | 362 |
| od_o4w_ouro4_pd | o4 w pilot ouro p4 | 12 | 5473 | 0.020 | 76 |
| od_o4w_ouro4_pd | o4 w dev ouro p4 | 41 | 18743 | 0.057 | 91 |
| od_o4w_tml1_pd | o4 w pilot tml p1 | 12 |  | 0.001 |  |
| od_o4w_tml1_pd | o4 w dev tml p1 | 41 |  | 0.001 |  |
| od_o4w_tml5_pd | o4 w pilot tml p5 | 12 |  | 0.001 |  |
| od_o4w_tml5_pd | o4 w dev tml p5 | 41 |  | 0.003 |  |

Per-model mean generated tokens (dev) and block forecast (O4 main design: 2 writers x 2 arms x 2 readers x 2 seeds per item; S writer and D writer traces at cap 2048):

| model | depth | writer tok/item | cont tok/job | items/block (10 per stratum) |
|---|---|---|---|---|
| tml | 1 | 198 (n=41) | 263 (n=104) | see STATUS |
| tml | 5 | 144 (n=41) | 183 (n=104) | see STATUS |
| dory | 1 | 1165 (n=41) | 746 (n=476) | see STATUS |
| dory | 4 | 871 (n=41) | 612 (n=476) | see STATUS |
| ouro | 1 | 604 (n=41) | 491 (n=416) | see STATUS |
| ouro | 4 | 457 (n=41) | 320 (n=416) | see STATUS |

Blind forecast (natural blind items 173, O5 sub25: natural 48, synthetic 278); GPU-hours per reader depth = dev wall hours x (blind items / dev items), model load included once per dev task:

| lane | task | dev wall h | scale | blind forecast GPU-h |
|---|---|---|---|---|
| od_o4c_dory1_pd | o4 c dev dory p1 | 0.007 | 4.22 | 0.03 |
| od_o4c_dory1_pd | o5 nat dev dory r1 | 0.003 | 5.33 | 0.02 |
| od_o4c_dory1_pd | o5 syn dev dory r1 | 0.015 | 7.94 | 0.12 |
| od_o4c_dory4_pd | o4 c dev dory p4 | 0.015 | 4.22 | 0.06 |
| od_o4c_dory4_pd | o5 nat dev dory r4 | 0.007 | 5.33 | 0.04 |
| od_o4c_dory4_pd | o5 syn dev dory r4 | 0.037 | 7.94 | 0.29 |
| od_o4c_ouro1_pd | o4 c dev ouro p1 | 0.151 | 4.22 | 0.64 |
| od_o4c_ouro1_pd | o5 nat dev ouro r1 | 0.023 | 5.33 | 0.12 |
| od_o4c_ouro1_pd | o5 syn dev ouro r1 | 0.133 | 7.94 | 1.06 |
| od_o4c_ouro1_pd | o5 trace dev ouro r1 | 0.022 | 5.33 | 0.12 |
| od_o4c_ouro4_pd | o4 c dev ouro p4 | 0.591 | 4.22 | 2.49 |
| od_o4c_ouro4_pd | o5 nat dev ouro r4 | 0.127 | 5.33 | 0.68 |
| od_o4c_ouro4_pd | o5 syn dev ouro r4 | 0.815 | 7.94 | 6.47 |
| od_o4c_ouro4_pd | o5 trace dev ouro r4 | 0.128 | 5.33 | 0.68 |
| od_o4c_tml1_pd | o4 c dev tml p1 | 0.003 | 4.22 | 0.01 |
| od_o4c_tml1_pd | o5 nat dev tml r1 | 0.001 | 5.33 | 0.01 |
| od_o4c_tml1_pd | o5 syn dev tml r1 | 0.012 | 7.94 | 0.10 |
| od_o4c_tml5_pd | o4 c dev tml p5 | 0.008 | 4.22 | 0.03 |
| od_o4c_tml5_pd | o5 nat dev tml r5 | 0.001 | 5.33 | 0.01 |
| od_o4c_tml5_pd | o5 syn dev tml r5 | 0.034 | 7.94 | 0.27 |
| od_o4w_dory1_pd | o4 w dev dory p1 | 0.003 | 4.22 | 0.01 |
| od_o4w_dory4_pd | o4 w dev dory p4 | 0.006 | 4.22 | 0.03 |
| od_o4w_ouro1_pd | o4 w dev ouro p1 | 0.019 | 4.22 | 0.08 |
| od_o4w_ouro4_pd | o4 w dev ouro p4 | 0.057 | 4.22 | 0.24 |
| od_o4w_tml1_pd | o4 w dev tml p1 | 0.001 | 4.22 | 0.00 |
| od_o4w_tml5_pd | o4 w dev tml p5 | 0.003 | 4.22 | 0.01 |

Total blind forecast per model x depth (GPU-h): dory1 0.2, dory4 0.4, ouro1 2.0, ouro4 10.6, tml1 0.1, tml5 0.3
