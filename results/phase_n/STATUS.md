# Phase N status — 2026-12-31 12:53 EST

Plan: docs/phase-n-cross-model-evidence.md. Lane files: script/lanes_n.json, script/lanes_n1.json, script/lanes_n2.json, script/lanes_n3.json, script/lanes_n4.json, script/lanes_n5.json. Lanes (75): 32 completed, 3 held, 36 queued, 4 running.

**Budget (first wave from 2026-12-31T03:53:45).** Allocated GPU-hours of every wtg_i_* holder since then (sacct, clipped to the window): **36.0 / 96**. These hours include idle holders, which are kept queued and running on purpose (user instruction), and the Phase I / J-L / M lanes that share them. Active Phase N runner GPU-hours: 35.0 (N5 18.3; reserve 38.4). Details: [costs.csv](costs.csv).

Status meanings: completed = every task exited 0 ('[i] TAG all done'); running = live Slurm step; incomplete = failed tasks, relaunched and resumed by key; quarantined = launched 6 times; held = not released; queued = waiting for dependencies or a GPU. Queued work is never reported as complete.

| lane | file | group | status | Slurm job | launches | started | after | failed task exits | last progress |
|---|---|---|---|---|---|---|---|---|---|
| n1_srv_dory_p1 | lanes_n1.json | n1 | completed | 4488430 | 1 | 12-31 04:09 |  |  | [n1 score dory p1 b] done 100/100 failed=0 gpu_hours=0.01 |
| n1_srv_dory_p2 | lanes_n1.json | n1 | completed | 4491372 | 1 | 12-31 04:09 |  |  | [n1 score dory p2 b] done 100/100 failed=0 gpu_hours=0.01 |
| n1_srv_dory_p4 | lanes_n1.json | n1 | completed | 4493787 | 1 | 12-31 04:09 |  |  | [n1 score dory p4 b] done 100/100 failed=0 gpu_hours=0.01 |
| n1_srv_tml_p1 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_srv_tml_p3 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_srv_tml_p5 | lanes_n1.json | n1 | completed | 4488676 | 1 | 12-31 04:37 |  |  | [n1 score tml p5 b] done 100/100 failed=0 gpu_hours=0.01 |
| n1_gen_ouro_p1 | lanes_n1.json | n1 | completed | 4488676 | 1 | 12-31 04:43 |  |  | [n1 select ouro p1] 100 prefixes shortfall={} |
| n1_gen_ouro_p2 | lanes_n1.json | n1 | completed | 4493787 | 1 | 12-31 05:02 |  |  | [n1 select ouro p2] 100 prefixes shortfall={'4096-8192': 2} |
| n1_gen_ouro_p3 | lanes_n1.json | n1 | completed | 4493787 | 1 | 12-31 05:27 |  |  | [n1 select ouro p3] 100 prefixes shortfall={'4096-8192': 19, '2048-4096': 3} |
| n1_gen_ouro_p4 | lanes_n1.json | n1 | completed | 4488676 | 2 | 12-31 07:33 |  |  | [n1 select ouro p4] 100 prefixes shortfall={'4096-8192': 14, '2048-4096': 10} |
| n1_hf_dory_p1 | lanes_n1.json | n1 | completed | 4488676 | 1 | 12-31 04:16 | n1_srv_dory_p1 |  | [n1 hf dory p1 fp32] done failed=0 hours=0.29 |
| n1_hf_dory_p2 | lanes_n1.json | n1 | completed | 4493787 | 1 | 12-31 04:24 | n1_srv_dory_p2 |  | [n1 hf dory p2 fp32] done failed=0 hours=0.56 |
| n1_hf_dory_p4 | lanes_n1.json | n1 | completed | 4488676 | 1 | 12-31 05:45 | n1_srv_dory_p4 |  | [n1 hf dory p4 fp32] done failed=0 hours=1.02 |
| n1_hf_ouro_p1 | lanes_n1.json | n1 | completed | 4493787 | 2 | 12-31 05:59 | n1_gen_ouro_p1 | n1_hf.py:1x6 | [n1 hf ouro p1 fp32] done failed=0 hours=0.31 |
| n1_hf_ouro_p2 | lanes_n1.json | n1 | completed | 4493787 | 1 | 12-31 06:21 | n1_gen_ouro_p2 |  | [n1 hf ouro p2 fp32] done failed=0 hours=0.69 |
| n1_hf_ouro_p3 | lanes_n1.json | n1 | completed | 4488676 | 1 | 12-31 06:49 | n1_gen_ouro_p3 |  | [n1 hf ouro p3 fp32] done failed=0 hours=0.67 |
| n1_hf_ouro_p4 | lanes_n1.json | n1 | completed | 4488676 | 1 | 12-31 08:05 | n1_gen_ouro_p4 |  | [n1 hf ouro p4 fp32] done failed=0 hours=0.90 |
| n1_hf_tml_p1_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p1 |  |  |
| n1_hf_tml_p3_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p3 |  |  |
| n1_hf_tml_p5_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p5 |  |  |
| n1_nat_tml_p1 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p1 |  |  |
| n1_nat_tml_p3 | lanes_n1.json | n1 | queued |  |  |  | n1_srv_tml_p3 |  |  |
| n1_nat_tml_p5 | lanes_n1.json | n1 | running | 4488430 | 3 | 12-31 12:45 | n1_srv_tml_p5 |  | [n1 tml native p5] 1024-2048 n=1336 ident_tf=0.0 ident_dec=True re_none=1.000 re_rb=1.0 139.4s |
| n1_trace_tml_p1_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_nat_tml_p1 |  |  |
| n1_trace_tml_p1_fp32 | lanes_n1.json | n1 | queued |  |  |  | n1_nat_tml_p1 |  |  |
| n1_trace_tml_p3_bf16 | lanes_n1.json | n1 | queued |  |  |  | n1_nat_tml_p3 |  |  |
| n1_trace_tml_p3_fp32 | lanes_n1.json | n1 | queued |  |  |  | n1_nat_tml_p3 |  |  |
| n1_trace_tml_p5_bf16 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_trace_tml_p5_fp32 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n1_tml_oom4 | lanes_n1.json | n1 | queued |  |  |  |  |  |  |
| n2w_dory1 | lanes_n2.json | n2 | completed | 4491372 | 1 | 12-31 04:23 |  |  | [n2 w nat dory p1] wall_hours=0.072 jobs=800 |
| n2w_dory4 | lanes_n2.json | n2 | completed | 4491372 | 1 | 12-31 04:30 |  |  | [n2 w nat dory p4] wall_hours=0.167 jobs=800 |
| n2c_dory1 | lanes_n2.json | n2 | completed | 4488430 | 1 | 12-31 05:57 | n2w_dory1,n2w_dory4 |  | [n2 c nat dory p1] wall_hours=0.085 jobs=1572 |
| n2c_dory4 | lanes_n2.json | n2 | completed | 4493787 | 1 | 12-31 08:00 | n2w_dory1,n2w_dory4 |  | [n2 c nat dory p4] wall_hours=0.332 jobs=1572 |
| n2m_dory2 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2s_dory1 | lanes_n2.json | n2 | queued |  |  |  | n2w_dory1 |  |  |
| n2s_dory4 | lanes_n2.json | n2 | queued |  |  |  | n2w_dory4 |  |  |
| n2w_tml1 | lanes_n2.json | n2 | completed | 4488430 | 1 | 12-31 04:41 |  |  | [n2 w nat tml p1] wall_hours=0.045 jobs=800 |
| n2w_tml5 | lanes_n2.json | n2 | completed | 4491372 | 1 | 12-31 04:44 |  |  | [n2 w nat tml p5] wall_hours=0.104 jobs=800 |
| n2c_tml1 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml1,n2w_tml5 |  |  |
| n2c_tml5 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml1,n2w_tml5 |  |  |
| n2m_tml3 | lanes_n2.json | n2 | queued |  |  |  |  |  |  |
| n2s_tml1 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml1 |  |  |
| n2s_tml5 | lanes_n2.json | n2 | queued |  |  |  | n2w_tml5 |  |  |
| n2w_ouro1 | lanes_n2.json | n2 | completed | 4493787 | 1 | 12-31 09:12 |  |  | [n2 w nat ouro p1] done wall_hours=0.140 tokens=283724 jobs=80 |
| n2w_ouro4 | lanes_n2.json | n2 | completed | 4493787 | 1 | 12-31 09:31 |  |  | [n2 w nat ouro p4] done wall_hours=0.374 tokens=104745 jobs=80 |
| n2c_ouro1 | lanes_n2.json | n2 | queued |  |  |  | n2w_ouro1,n2w_ouro4 |  |  |
| n2c_ouro4 | lanes_n2.json | n2 | queued |  |  |  | n2w_ouro1,n2w_ouro4 |  |  |
| n2w2_ouro1 | lanes_n2.json | n2 | held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check) |  |  |  | n2c_ouro1,n2c_ouro4 |  |  |
| n2w2_ouro4 | lanes_n2.json | n2 | held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check) |  |  |  | n2c_ouro1,n2c_ouro4 |  |  |
| n3_canon_dory | lanes_n3.json | n3 | running | 4493787 | 1 | 12-31 10:18 |  |  | [n3 dory] 1140 texts 148.5 min |
| n3_canon_ouro | lanes_n3.json | n3 | queued |  |  |  |  |  |  |
| n3_serve_tml1 | lanes_n3.json | n3 | queued |  |  |  |  |  |  |
| n3_serve_tml5 | lanes_n3.json | n3 | queued |  |  |  |  |  |  |
| n3_serve_dory4 | lanes_n3.json | n3 | queued |  |  |  | n3_canon_dory |  |  |
| n4_dev_main | lanes_n4.json | n4 | completed | 4491372 | 2 | 12-31 04:56 |  | n4_run.py:1x9;n4_run.py:137x4 | [n4 phi4m] done 0 new texts in 0.0 min |
| n4_dev_ouro | lanes_n4.json | n4 | queued |  |  |  |  |  |  |
| n4_syn_main | lanes_n4.json | n4 | completed | 4491372 | 1 | 12-31 05:14 | n4_dev_main |  | [n4 phi4m] done 320 new texts in 10.7 min |
| n4_syn_ouro | lanes_n4.json | n4 | queued |  |  |  | n4_dev_ouro |  |  |
| n5_bench_dory | lanes_n5.json | n5 | completed | 4488430 | 1 | 12-31 04:07 |  |  |  |
| n5_bench_ouro | lanes_n5.json | n5 | held (superseded by n5_det_ouro (bench OOMed at B=32 with the official concatenating cache; static fp32 cache now)) | 4491372 | 3 | 12-31 04:16 |  | n5_bench.py:1x9 |  |
| n5_det_dory | lanes_n5.json | n5 | completed | 4488430 | 2 | 12-31 04:57 |  | n5_run.py:1x3 | [n5 dory core] done 16 wall_hours=0.32 |
| n5_det_ouro | lanes_n5.json | n5 | completed | 4488430 | 1 | 12-31 05:23 |  |  | [n5 ouro core] done 8 wall_hours=0.42 |
| n5_prefix_dory | lanes_n5.json | n5 | completed | 4488430 | 1 | 12-31 06:17 | n5_det_dory |  | [n5 prefix dory] 1760/1760 |
| n5_prefix_ouro | lanes_n5.json | n5 | completed | 4488430 | 1 | 12-31 06:29 | n5_det_ouro |  | [n5 prefix ouro] 1760/1760 |
| n5_dev_dory | lanes_n5.json | n5 | queued |  |  |  | n5_prefix_dory |  |  |
| n5_dev_ouro | lanes_n5.json | n5 | queued |  |  |  | n5_prefix_ouro |  |  |
| n5_core_dory_s0 | lanes_n5.json | n5 | completed | 4488430 | 1 | 12-31 06:48 | n5_prefix_dory |  | [n5 dory core] done 384 wall_hours=5.93 |
| n5_core_ouro_s0 | lanes_n5.json | n5 | running | 4491372 | 1 | 12-31 07:16 | n5_prefix_ouro |  | [n5 ouro core] 147/200 items 5.59 h (210 s last pack of 1) |
| n5_core_dory_s1 | lanes_n5.json | n5 | running | 4488676 | 1 | 12-31 09:04 | n5_prefix_dory |  | [n5 dory core] 236/383 items 3.76 h (233 s last pack of 4) |
| n5_core_ouro_s1 | lanes_n5.json | n5 | queued |  |  |  | n5_prefix_ouro |  |  |
| n5_nat_dory | lanes_n5.json | n5 | queued |  |  |  | n5_prefix_dory |  |  |
| n5_dose_dory | lanes_n5.json | n5 | queued |  |  |  | n5_prefix_dory |  |  |
| n5_bgate_dory | lanes_n5.json | n5 | completed | 4493787 | 1 | 12-31 07:06 | n5_prefix_dory |  | [n5 bgate dory] 100/100 max_dlogp so far 4.76e-03 |
| n5_bgate_ouro | lanes_n5.json | n5 | queued |  |  |  | n5_prefix_ouro |  |  |

## Outputs (unique keys under outputs/phase_n; ids and text stay private)

| file | keys | target | pending keys |
|---|---|---|---|
| n1/gen/dory_p1.jsonl | 160 |  |  |
| n1/gen/dory_p2.jsonl | 160 |  |  |
| n1/gen/dory_p4.jsonl | 160 |  |  |
| n1/gen/ouro_p1.jsonl | 160 |  |  |
| n1/gen/ouro_p2.jsonl | 160 |  |  |
| n1/gen/ouro_p3.jsonl | 160 |  |  |
| n1/gen/ouro_p4.jsonl | 160 |  |  |
| n1/gen/tml_p5.jsonl | 160 |  |  |
| n1/hf/dory_p1_fp32/index.jsonl | 100 |  |  |
| n1/hf/dory_p2_fp32/index.jsonl | 100 |  |  |
| n1/hf/dory_p4_fp32/index.jsonl | 100 |  |  |
| n1/hf/ouro_p1_fp32/index.jsonl | 100 |  |  |
| n1/hf/ouro_p2_fp32/index.jsonl | 100 |  |  |
| n1/hf/ouro_p3_fp32/index.jsonl | 100 |  |  |
| n1/hf/ouro_p4_fp32/index.jsonl | 100 |  |  |
| n1/native/tml_p5/index.jsonl | 3 |  |  |
| n1/native/tml_p5_dump/index.jsonl | 12 |  |  |
| n1/native/tml_p5_v2/index.jsonl | 14 |  |  |
| n1/prefixes/dory_p1.jsonl | 100 |  |  |
| n1/prefixes/dory_p2.jsonl | 100 |  |  |
| n1/prefixes/dory_p4.jsonl | 100 |  |  |
| n1/prefixes/ouro_p1.jsonl | 100 |  |  |
| n1/prefixes/ouro_p2.jsonl | 100 |  |  |
| n1/prefixes/ouro_p3.jsonl | 100 |  |  |
| n1/prefixes/ouro_p4.jsonl | 100 |  |  |
| n1/prefixes/tml_p5.jsonl | 100 |  |  |
| n1/ref/dory_p1_a/index.jsonl | 100 |  |  |
| n1/ref/dory_p1_b/index.jsonl | 100 |  |  |
| n1/ref/dory_p2_a/index.jsonl | 100 |  |  |
| n1/ref/dory_p2_b/index.jsonl | 100 |  |  |
| n1/ref/dory_p4_a/index.jsonl | 100 |  |  |
| n1/ref/dory_p4_b/index.jsonl | 100 |  |  |
| n1/ref/tml_p5_a/index.jsonl | 100 |  |  |
| n1/ref/tml_p5_b/index.jsonl | 100 |  |  |
| n1/ref/tml_p5_h/index.jsonl | 100 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0044a6ff4bdd46528684f2e48356dae1.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/01303a1e9a6047f9a08678eccf882b82.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0472cfd3823f48f99d0077f65124fe94.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0529cb0aa09949a3b97cd474b82eecb6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0613b29b4f1f418ca5d369e35404904d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/064fd3becaf34f76a283edc9160c4b68.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/07fbbd4f5d7f45a4abaec1e12cb787a0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0d952a168f1f43cab44a53e5a3888f63.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0e364ba44f4b4bbeaf076bb97fec33a3.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0e56e50eeac34ed89a1bb3fda8118531.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0e8828e361124116a5b8e62985a7f0a1.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/0ecd2cbb56e44ded8c132975dc06c797.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/10ccbbea6ed24627b07679003356773e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1121949b7ca14ea6bfbc8fe40fb90e89.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/114dfb902abd43bc8d16898a9b0d995f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/13b1fe575fbb4249b7e4b5c76240ceec.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/13f63ca1caf443a2b1f0f7c6b366e77a.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/140f83c9cab84c3b8491c6c580e54a9c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1512291118a645ff95f55a2876ac735d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/157a8a7c244d4e80b0613ddc4c4322ad.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/166e819790694806acff696e4a24ddbb.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1704d44094d84e8ea3f3e4896d53a459.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1802d93c51d64389ab0bc556aac27380.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/186811c39bc24569a34a3bdba6883c3d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1a55461057ef4c32a9e457c1466561c7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1c8cc54f96e34dcfb434399a11968085.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1d06545ed1f941eaab9787e20665f034.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1d5cb0d69abe4890b261294ab6c352d7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/1d9d0c41c19f4b7681f525180b55f0cd.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/202347c399af44829260d724b7e5e147.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/26a601f7022c4a549233ac86fcad683d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/2817256ec399496e9047757dccbb316d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/2b7bbccf89ea44ec84e2f6074f023712.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/2b90fdc69b954cce9fa258808378135e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/2d3b8ab181454b0080549860194fa178.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/2f2253968fe54be8afee2872d3e65074.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3059933776774af3830adf5e03876477.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/306007ec38964fcaacd58dec7caebc2b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/30fa81ba01754327b57af40bc2f11eb1.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/328e45b3253e4702a6f81a70ff302ae0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3306535757394fa28412d7571790d7b9.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/35e375f1c57849f18f3c8225a0b0073b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/36de7f5a93e842708e98efa1bac859ab.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3757855e8af64fd9a5b141768a80e560.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/37ca6a1eab1b4b2193000e26d0e68c31.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/38e22598548e498cbb169112f0ac8e5d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/39cfb0030a3646f3858dab73912e5d74.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3b8ffc7a24e647679eb5549a645f7a1f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3c1bee630489432a9961077df0c6b8fa.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3cabd29834414cb589c56de3ad1fdaff.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3daa860025014002a66110257dd0732d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/3ff337a1358d48aa8cc8cf34175a6c84.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/41352cc9c28b4768aa43c0c21b734f70.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4159df3fe85248fda1b8aa046b64ac9e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4196d885a13f48329b88318c80f4c539.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/42581b4e05d94c168d2844a36a21c2b0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/44a8eb9e3b62430ea52d96f435fc6465.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/45a71f92ac814a91a68a1a5c456d1f4b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/465f4b50c124420eac4914b4fcaacd4d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4679ca6ea80942d8bc57d4bfdcf56738.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/46b2425bf8214c84b235a1816d04aaa7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4743d53aec5b467e87dbd14da21f1e5e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/47dfb0bea84e4121ba89f1709b62a42b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4a04b608755a46968ab13d3620d8c23e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4a9512c5c5774e48b10ae54461d2c5fe.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4af833b23d36468f8e8bfb07188fc1c2.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4b12e1d61273434497c18e31d8b87178.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4b739340c7b141b99a334732d6c44eee.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4d705d0cd25e4345bf9ec60fa741b4b8.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4ea9b22869c24f0584b56a01f6355d6c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/4f1b9b2f96d741f68663b6fd158de553.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/51d9aaa336f546bc8a10b3c779109dc7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/52b80bf4b4e2446ba884951768ac2f36.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/52c9372d90d7491ab92093206cae68f6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/52facdae7a2c43f28d968c1bb8f93244.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/56013d126202430981fa60af76b735a6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/585dd4ede01645e89b31400c0ff6cf1a.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/5b4f6b790797492f8e2401d88f31ea6f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/5b6c95a2f69c47af9408e6dd8a4e5c21.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/5bd58bd354b847e596d85a3978d10da7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/5c1e5e8829144c3eb5877b32588f0ce1.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/5e24f10a3c6d45e390ac6ad69a79e58e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/5ed004e49d5346bd98cde2d929627f0f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/60512aedcdfc4f40bc0c0fc5f1cdf822.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/60b51a8804014ed5b6dea8fee3eab350.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/60f6aca1ad4d42be96bab3e059fd3f94.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/619667fd30d34fe78f7b0ab1b73024bd.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/62fe15071df04214909296717f38455d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/630955a325814f21a9a6734986c9c829.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/63fbf802a19b4187ae4e36ab19b71db9.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/66c8a41e912f4e63bd7373875bd4b1c7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/6d26e74c1cdf45b7ba8c7dc0b27d6d30.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/6d8d7bb5709f4f198bd09f7e0c3b0a52.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/6f11ca47d352495a8afc25861cbe8f3d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/6f581d4e6ebe40279b58f3d27efdb520.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/70182146e5f647f9ab5c99ffbd5fb49a.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/73eed72d5ff34395aebdd936257dc1bc.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7634b5e2767348fdba8528d0ef23b529.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/776101701ee34aa5ac3d18bc98150230.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7a66430a7c5f45d9920c3daed611b0f4.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7a8c26042f6341fa8c546c94c890b78a.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7b456fb10c294ca3a323c1ffea04ccbb.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7d06eaa50f834cf89dfa7a449be82347.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7d5b9dc4af25433cb54beb9098216778.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7e8dabc72d7c4db7a416e2860fdc6547.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/7ea90a2656b341b4a17dd1b45379d013.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/80197a1bfc1349659b3f156013f9df3b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/81efd5011efe46c9a40bfbfb24c248ac.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8327691189814c38b63015ad1478269a.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/85cf56b7410940208555f44786cb74ef.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8795deb221094bb7a13dcf5f35220fdd.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/87a5a415b8654109b9bc2917089dd54c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/88854e4d07444b92afc250ebf90a340f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8a8a7d15b4c24c68a390c19357d91984.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8af2b0bf268048a8a46760f4dec2ef82.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8bf706222c0b40d3a51161419243a15e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8c8a1f957ff9498e925915b330e8d7eb.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8d637d80de744454849835ef7bf3ed05.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8f531d78343048b2be37cc1956ad2183.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/8fb2c81e10cf4da8b9d45b2792650116.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/90193965073443f884addf24b87638d8.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9048d07467614e03bb8d07524b7021d7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/904e8c0e0626477da8f35696248238ef.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/90acaaabb7cc419c8b180a155b2aa4cf.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/936d78054c194fba9f324829469e11d0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/93dd04260b6c449aacbc18f1b3bcc0a0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9466c9cdece8495d81929b1c30993de6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9501bdc083724249834f8d92c2d60735.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/958a84bedb524a24a6cfabcaa90fdea3.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/960010015996421aa2a5354345234b72.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/97ad3411ea1e40079ee72fb51fe916ec.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/988e779b9c194df68d85ca77694a04f0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/98bfca9ab5e44c9ab2c7ca22fd880427.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/98d8a7ca2160409ea8886fe179f1a2d9.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/99c3f2d0d08240d6abd4654616cd1638.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9a952e4dfd0d4576b8cef9cc736345c3.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9d9da79b8dfb43d69c58963a34b22d5c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9e061f5da0a0429680d63458f6c51ce3.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9ef880dd37ec43e383fc052a82215df2.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/9f8c10c03f524d8d9251542e6d9612dc.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a20ec8adb37840998df58e819fda07b0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a253144afe8f408db1a650214fcc5af6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a3a16f58b1e847f69b27d299f62893ff.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a41f5cb8d3024f89874cdacad2e0cdb6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a7a215bbfa6548c3b00bffd80f4becf9.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a828b92aaed34d06b6b64cc322ac1b92.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a83577bd511849d2970f5f91bea1b731.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a95c795fed7c456991c4295e9f8c7744.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/a9aacc2bd3df48deabbc630321aead6c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/aab01038be514b3cae945ad4db6afa6c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ab0ac4e1a5de4c0bbdea0dc3489612fa.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ac36dddf03a7455098a3117287b2e1db.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/adf9bc7ba7904da89e04dcddbb8fef1b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/aee27bf8cfae4249b52b7394110e3945.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/b07a5533910e48fbad07cb20651a56b4.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/b1f3632c925740ebad5457b08d601713.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/b232f70c03cd4a849325cb313c7215b0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/b2eee5fbb2004394b82c0298f8941f89.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/b58220d8c84d46afa2e43ea62ebb14d3.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/b5953261a901497c8dce40c77a6e4cd6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/b5b19a43e438445f80a3a4dd4730bf87.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/bb196076bbf345b3903acbbaecbe7bbe.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/bb2f4bb0f05342ce87f823632d372846.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/bb41429b9c1145ed8c42d9bb53146e10.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/bc9d999a755146d0b7162bc2c2b5c892.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/bd6de7c89a9a44c2a746426bef40fb25.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/be7266ec79524f66bf1fcdb57a890ea2.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/bf89e95a7a0a4665a347910fef4ecee9.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/c4c6cb9f6cf24a9da93a0f384b3092a9.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/c6b255a38bdb4d23a525c6591f9f95e4.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/c97b2476c4df42d2b9d22145159eb901.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ca31372b94e94ebf9c7820dc06dab8e1.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ca6419e34a434e9a9a089a23ad1602e6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ca7521c923f4474ba571197740a62a9e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ccf32a1d24bb420b9c9af15aad10c97b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/cd59794811e14f3b9194c4bc4b90b61d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/cdd74de431b24dbaa468716fb68fb302.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/cf7409fc347e40db9ac6fd8c367ca3ec.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d092d2757ba64916bf5287fe9572ef45.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d277a2ebba1e4283af43aab88476f797.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d519b47e3c4a4f21be89618ad15e7c18.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d55ffd273b694956bc95746c25781fe3.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d571921dc1e74c72a9ec9a0f47e68b7c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d60f5fea77bc41f18eba42974f02a9b7.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d70c3caabc144553954d2d17b0bf77bd.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d7b011dc4f564178bfcc809adfb6a963.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/d9733f3316bd4b67b574e2ea7b1cb075.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/da1e2209130b403aa21e55e3087129a5.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/db76599fb5354692b63a853f0a1282b6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/dd98ece550744aa19e8876763e58965e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/de5aa0709c094766b62270e5aefd43d6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/defda2f86e2e4031807b06cabc95e1fb.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e0c9ff2d2ff14c5c808a89a3482079b2.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e1b17acb670e4825a4b8e2162f87a620.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e28131ef968b4defaecc081e7e7f9d4d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e2817033f9774ef99fc620d0a9c3dcb9.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e3a06a82c54d4f3683eb6693c1b02c8c.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e874107b347a4267a31d86db1bd855a6.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e885a007b6ca439e886bb718712a3c1f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/e9d6281f889e455cb1d4bf776580820e.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/eb85b89530f742ba8a1909dbd56aa014.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ed91792e7f0445ac84c55e7e6a17c645.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/edefffb1142b47b9824dd82a05196b2f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/eef459d0857e4cefbadbfd6bcf9d5350.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/ef445033a2bd420d905492509e617fbc.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f180e882f201413191c56d83f7c3e001.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f29accf3f259430793c558c75d9350d5.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f37a59d72c6f4d33b9613f7e39b63f3d.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f4a78f2594f849558e81746552715659.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f600dec8cc494293a72aa274677f956b.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f6d70e91ed584c7daee637598a43e976.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f75254559ed84319b17c5737e285a516.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f82694ed9ec34e0cb39c3071456d7e75.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f954a6b300a84b4fb9eb7060b4610344.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/f975bf035c884ef0b1d046b72429aa5f.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/fc776624f2754992b027d4279df3c37a.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/fcfd5c85c10a477c8709bd3371a5fcd4.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/fdb5309cc10d4b10916bcdae1e885de0.jsonl | 0 |  |  |
| n1/sgl/n1_nat_tml_p5/edits/fe0eccbe9c1642c982dab909fff9aaf8.jsonl | 0 |  |  |
| n2/gen/c_dory_r1.jsonl | 5290 | 2652 | 0 |
| n2/gen/c_dory_r4.jsonl | 5290 | 2652 | 0 |
| n2/gen/w_nat_dory_p1.jsonl | 800 | 800 | 0 |
| n2/gen/w_nat_dory_p4.jsonl | 800 | 800 | 0 |
| n2/gen/w_nat_ouro_p1.jsonl | 80 | 80 | 0 |
| n2/gen/w_nat_ouro_p4.jsonl | 80 | 80 | 0 |
| n2/gen/w_nat_tml_p1.jsonl | 800 | 800 | 0 |
| n2/gen/w_nat_tml_p5.jsonl | 800 | 800 | 0 |
| n2/gen/w_pilot_dory_p1.jsonl | 64 |  |  |
| n2/gen/w_pilot_dory_p4.jsonl | 64 |  |  |
| n2/gen/w_pilot_ouro_p1.jsonl | 64 |  |  |
| n2/gen/w_pilot_ouro_p4.jsonl | 64 |  |  |
| n2/gen/w_pilot_tml_p1.jsonl | 64 |  |  |
| n2/gen/w_pilot_tml_p5.jsonl | 64 |  |  |
| n2/per_id.jsonl | 0 |  |  |
| n2/pilot_items.jsonl | 0 |  |  |
| n3/canon/dory_d1.jsonl | 800 |  |  |
| n3/canon/dory_d4.jsonl | 364 |  |  |
| n4/panel_phase_m_dev.jsonl | 0 |  |  |
| n4/panel_phase_n_nat.jsonl | 0 |  |  |
| n4/panel_phase_n_syn.jsonl | 0 |  |  |
| n4/phase_m_dev/dory/index.jsonl | 88 |  |  |
| n4/phase_m_dev/olmo2/index.jsonl | 88 |  |  |
| n4/phase_m_dev/phi4m/index.jsonl | 88 |  |  |
| n4/phase_m_dev/qwen3/index.jsonl | 176 |  |  |
| n4/phase_n_nat/dory/index.jsonl | 320 |  |  |
| n4/phase_n_nat/olmo2/index.jsonl | 320 |  |  |
| n4/phase_n_nat/phi4m/index.jsonl | 320 |  |  |
| n4/phase_n_nat/qwen3/index.jsonl | 320 |  |  |
| n4/phase_n_syn/dory/index.jsonl | 400 |  |  |
| n4/phase_n_syn/olmo2/index.jsonl | 400 |  |  |
| n4/phase_n_syn/phi4m/index.jsonl | 400 |  |  |
| n4/phase_n_syn/qwen3/index.jsonl | 400 |  |  |
| n5/core_dory.jsonl | 620 |  |  |
| n5/core_dory_m7dev.jsonl | 16 |  |  |
| n5/core_ouro.jsonl | 147 |  |  |
| n5/core_ouro_m7dev.jsonl | 8 |  |  |

## Allocations since the Phase N start (sacct, real job IDs)

| job | name | state | node | GPUs | hours in window | GPU-h | CPU-h |
|---|---|---|---|---|---|---|---|
| 4488430 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 8.998 | 8.998 | 107.971 |
| 4488676 | wtg_i_h200x1 | RUNNING | aisciit03 | 1 | 8.998 | 8.998 | 107.971 |
| 4491372 | wtg_i_h200x1 | RUNNING | aisciit04 | 1 | 8.998 | 8.998 | 107.971 |
| 4493787 | wtg_i_h100x1 | RUNNING | gput073 | 1 | 8.998 | 8.998 | 71.981 |
| 4505076 | wtgn_report | RUNNING | compt312 | 0 | 8.573 | 0.0 | 34.293 |

## Outstanding lanes and exact resume commands

Every runner skips keys already written. `bash script/phase_n.sh resume` checks that the shared dispatcher and the reporter are queued; the dispatcher relaunches the lanes below (holders stay queued):

- `n1_srv_tml_p1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n1_srv_tml_p1 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`
- `n1_srv_tml_p3` (queued): `bash script/run_i.sh {gpu} {port} tml 3 n1_srv_tml_p3 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`
- `n1_hf_tml_p1_bf16` (queued): `bash script/run_hf.sh {gpu} n1_hf_tml_p1_bf16 'n1_hf.py --model tml --depth 1 --limit 4' 'n1_hf.py --model tml --depth 1'`
- `n1_hf_tml_p3_bf16` (queued): `bash script/run_hf.sh {gpu} n1_hf_tml_p3_bf16 'n1_hf.py --model tml --depth 3 --limit 4' 'n1_hf.py --model tml --depth 3'`
- `n1_hf_tml_p5_bf16` (queued): `bash script/run_hf.sh {gpu} n1_hf_tml_p5_bf16 'n1_hf.py --model tml --depth 5 --limit 4' 'n1_hf.py --model tml --depth 5'`
- `n1_nat_tml_p1` (queued): `bash script/run_n1_sgl.sh {gpu} {port} tmlhook 1 n1_nat_tml_p1 'n1_tml_native.py --task edit --limit 3 --tag n1_nat_tml_p1' 'n1_tml_native.py --task ref --tag n1_nat_tml_p1' 'n1_tml_native.py --task dump --tag n1_nat_tml_p1' 'n1_tml_native.py --task edit --tag n1_nat_tml_p1'`
- `n1_nat_tml_p3` (queued): `bash script/run_n1_sgl.sh {gpu} {port} tmlhook 3 n1_nat_tml_p3 'n1_tml_native.py --task edit --limit 3 --tag n1_nat_tml_p3' 'n1_tml_native.py --task ref --tag n1_nat_tml_p3' 'n1_tml_native.py --task dump --tag n1_nat_tml_p3' 'n1_tml_native.py --task edit --tag n1_nat_tml_p3'`
- `n1_nat_tml_p5` (running): `bash script/run_n1_sgl.sh {gpu} {port} tmlhook 5 n1_nat_tml_p5 'n1_tml_native.py --task edit --limit 3 --tag n1_nat_tml_p5' 'n1_tml_native.py --task ref --tag n1_nat_tml_p5' 'n1_tml_native.py --task dump --tag n1_nat_tml_p5' 'n1_tml_native.py --task edit --tag n1_nat_tml_p5'`
- `n1_trace_tml_p1_bf16` (queued): `bash script/run_hf.sh {gpu} n1_trace_tml_p1_bf16 'n1_tml_trace.py --task layers --depth 1'`
- `n1_trace_tml_p1_fp32` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_trace_tml_p1_fp32 'n1_tml_trace.py --task layers --depth 1'`
- `n1_trace_tml_p3_bf16` (queued): `bash script/run_hf.sh {gpu} n1_trace_tml_p3_bf16 'n1_tml_trace.py --task layers --depth 3'`
- `n1_trace_tml_p3_fp32` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_trace_tml_p3_fp32 'n1_tml_trace.py --task layers --depth 3'`
- `n1_trace_tml_p5_bf16` (queued): `bash script/run_hf.sh {gpu} n1_trace_tml_p5_bf16 'n1_tml_trace.py --task layers --depth 5'`
- `n1_trace_tml_p5_fp32` (queued): `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_trace_tml_p5_fp32 'n1_tml_trace.py --task layers --depth 5'`
- `n1_tml_oom4` (queued): `bash script/run_hf.sh {gpu} n1_tml_oom4 'n1_tml_trace.py --task oom4'`
- `n2m_dory2` (queued): `bash script/run_i.sh {gpu} {port} dory 2 n2m_dory2 'n2_gen.py --task w --set nat --sub20'`
- `n2s_dory1` (queued): `bash script/run_i.sh {gpu} {port} dory 1 n2s_dory1 'n2_gen.py --task w --set syn'`
- `n2s_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 n2s_dory4 'n2_gen.py --task w --set syn'`
- `n2c_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n2c_tml1 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`
- `n2c_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 n2c_tml5 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`
- `n2m_tml3` (queued): `bash script/run_i.sh {gpu} {port} tml 3 n2m_tml3 'n2_gen.py --task w --set nat --sub20'`
- `n2s_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n2s_tml1 'n2_gen.py --task w --set syn'`
- `n2s_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 n2s_tml5 'n2_gen.py --task w --set syn'`
- `n2c_ouro1` (queued): `bash script/run_hf_ouro.sh {gpu} n2c_ouro1 'n2_ouro.py --task c --depth 1 --per 10'`
- `n2c_ouro4` (queued): `bash script/run_hf_ouro.sh {gpu} n2c_ouro4 'n2_ouro.py --task c --depth 4 --per 10'`
- `n2w2_ouro1` (held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check)): `bash script/run_hf_ouro.sh {gpu} n2w2_ouro1 'n2_ouro.py --task w --depth 1 --set nat --per 25' 'n2_ouro.py --task c --depth 1 --per 25'`
- `n2w2_ouro4` (held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check)): `bash script/run_hf_ouro.sh {gpu} n2w2_ouro4 'n2_ouro.py --task w --depth 4 --set nat --per 25' 'n2_ouro.py --task c --depth 4 --per 25'`
- `n3_canon_dory` (running): `bash script/run_hf.sh {gpu} n3_canon_dory 'n3_run.py --model dory --task gate --depths 1,4' 'n3_run.py --model dory --task run --depths 1,4 --limit 4' 'n3_run.py --model dory --task run --depths 1,4'`
- `n3_canon_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} n3_canon_ouro 'n3_run.py --model ouro --task gate --depths 1,4' 'n3_run.py --model ouro --task run --depths 1,4 --limit 4' 'n3_run.py --model ouro --task run --depths 1,4'`
- `n3_serve_tml1` (queued): `bash script/run_i.sh {gpu} {port} tml 1 n3_serve_tml1 'n3_serve.py --limit 4' 'n3_serve.py'`
- `n3_serve_tml5` (queued): `bash script/run_i.sh {gpu} {port} tml 5 n3_serve_tml5 'n3_serve.py --limit 4' 'n3_serve.py'`
- `n3_serve_dory4` (queued): `bash script/run_i.sh {gpu} {port} dory 4 n3_serve_dory4 'n3_serve.py --limit 4' 'n3_serve.py'`
- `n4_dev_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} n4_dev_ouro 'n4_run.py --model ouro --task gate --n_gate 6' 'n4_run.py --model ouro --task run'`
- `n4_syn_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} n4_syn_ouro 'n4_run.py --model ouro --task run --source phase_n_syn' 'n4_run.py --model ouro --task run --source phase_n_nat'`
- `n5_bench_ouro` (held (superseded by n5_det_ouro (bench OOMed at B=32 with the official concatenating cache; static fp32 cache now))): `bash script/run_hf_ouro.sh {gpu} n5_bench_ouro 'n5_bench.py --model ouro'`
- `n5_dev_dory` (queued): `bash script/run_hf.sh {gpu} n5_dev_dory 'n5_run.py --model dory --task run --block core --split dev --limit 32' 'n5_run.py --model dory --task run --block dose --split dev --limit 16'`
- `n5_dev_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} n5_dev_ouro 'n5_run.py --model ouro --task run --block core --split dev --limit 16'`
- `n5_core_ouro_s0` (running): `bash script/run_hf_ouro.sh {gpu} n5_core_ouro_s0 'n5_run.py --model ouro --task run --block core --split blind --shard 0/2 --limit 400'`
- `n5_core_dory_s1` (running): `bash script/run_hf.sh {gpu} n5_core_dory_s1 'n5_run.py --model dory --task run --block core --split blind --shard 1/2'`
- `n5_core_ouro_s1` (queued): `bash script/run_hf_ouro.sh {gpu} n5_core_ouro_s1 'n5_run.py --model ouro --task run --block core --split blind --shard 1/2 --limit 400'`
- `n5_nat_dory` (queued): `bash script/run_hf.sh {gpu} n5_nat_dory 'n5_run.py --model dory --task run --block nat --split blind'`
- `n5_dose_dory` (queued): `bash script/run_hf.sh {gpu} n5_dose_dory 'n5_run.py --model dory --task run --block dose --split blind --limit 96'`
- `n5_bgate_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} n5_bgate_ouro 'n5_run.py --model ouro --task bgate --limit 50'`

## Live queue

```
4491374 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4495595 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4 
4496750 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498484 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498655 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498711 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501259 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501256 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4505062 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4488430 wtg_i_h200x1 RUNNING 22:53:37 1:06:23 gres/gpu:1 aisciit03
4488676 wtg_i_h200x1 RUNNING 22:53:37 1:06:23 gres/gpu:1 aisciit03
4491372 wtg_i_h200x1 RUNNING 9:12:34 14:47:26 gres/gpu:1 aisciit04
4504495 wtgm_report PENDING 0:00 1-12:00:00 N/A 
4505097 wtgn_report PENDING 0:00 1-12:00:00 N/A 
4505065 wtgi_disp PENDING 0:00 1-12:00:00 N/A 
4495575 wtgi_disp RUNNING 12:44:52 23:15:08 N/A compt266
4496363 wtgm_report RUNNING 11:03:43 1-00:56:17 N/A compt361
4505076 wtgn_report RUNNING 8:34:31 1-03:25:29 N/A compt312
4495576 wtgjkl_report RUNNING 7:53:28 1-04:06:32 N/A compt273
4484752 cpu-workspace RUNNING 4-01:58:45 6-08:01:15 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4493787 wtg_i_h100x1 RUNNING 10:12:19 13:47:41 gres/gpu:1 gput073
```
