# Phase P status — 2027-01-02 02:11 EST

Plan: docs/phase-p-kv-information-flow.md. Lane files: script/lanes_op.json, script/lanes_opa.json, script/lanes_opb.json, script/lanes_opc.json. Group caps: {'p0': 4, 'p1': 4, 'p2': 3, 'p3': 4, 'p4': 2, 'p5': 4}. Lanes (62): 22 completed, 37 queued, 3 running.

## GPU-hours (telemetry only; no Phase P limits)

| quantity | GPU-h |
|---|---|
| allocated to every wtg_i_* holder since 2027-01-01T12:35:00 (idle included) | 104.7 |
| active Phase P lanes | 9.5 |
| active O lanes | 75.6 |
| active Q lanes | 11.8 |
| active prior lanes | 0.0 |
| idle holder time | 7.8 |

GPUs allocated right now: 10. Shared global cap 8. Details: [costs.csv](costs.csv).

| lane | file | group | status | job | launches | started | after | last progress |
|---|---|---|---|---|---|---|---|---|
| phasep_p0_val_dory_p4 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 12:56 |  | [p0 val dory p4] done failed=0 hours=0.33 |
| phasep_p0_val_ouro_p4 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:00 |  | [p0 val ouro p4] done failed=0 hours=0.17 |
| phasep_p0_val_dory_p1 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:18 | phasep_p0_val_dory_p4 | [p0 val dory p1] done failed=0 hours=0.09 |
| phasep_p0_val_ouro_p1 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:12 | phasep_p0_val_ouro_p4 | [p0 val ouro p1] done failed=0 hours=0.04 |
| phasep_p0_val_ouro_p3 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:15 | phasep_p0_val_ouro_p1 | [p0 val ouro p3] done failed=0 hours=0.11 |
| phasep_p0_val_tml_p1 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:02 |  | [p0 val tml p1] done hours=0.01 |
| phasep_p0_val_tml_p5 | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 13:05 | phasep_p0_val_tml_p1 | [p0 val tml p5] done hours=0.01 |
| phasep_p0_readfix_dory | lanes_opa.json | p0 | completed | 4510678 | 1 | 01-01 16:53 |  | [p0 readfix dory p1] n=321 id=0.0 rs=0.0 |
| phasep_p0_readfix_ouro | lanes_opa.json | p0 | completed | 4495595 | 1 | 01-01 16:53 |  | [p0 readfix ouro p3] n=337 id=0.0 rs=0.0 |
| phasep_p1_gate_dory | lanes_opb.json | p1 | completed | 4510677 | 1 | 01-01 17:06 |  | [p2 dory4 o1] done 268 new rows in 60.4 min |
| phasep_p1_dory_b10 | lanes_opb.json | p1 | completed | 4509330 | 1 | 01-01 23:22 | phasep_p1_gate_dory | [p1 dory4 o1] done 344 new rows in 19.2 min |
| phasep_p2_dory_b10 | lanes_opb.json | p2 | running | 4498655 | 1 | 01-02 00:58 | phasep_p1_gate_dory | [p2 dory4 o1] 300 rows 68.8 min |
| phasep_p1_dory_b25 | lanes_opb.json | p1 | completed | 4510677 | 1 | 01-02 01:11 | phasep_p1_gate_dory | [p1 dory4 o1] done 825 new rows in 45.3 min |
| phasep_p2_dory_b25 | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p1_dory_b50 | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p2_dory_b50 | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p1_dory_rest | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p2_dory_rest | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p1_dory_dev | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p2_dory_dev | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p1_dory_n3_s0of2 | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p1_dory_n3_s1of2 | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p2_dory_n3 | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_dory |  |
| phasep_p1_gate_ouro | lanes_opb.json | p1 | completed | 4495595 | 1 | 01-01 17:06 |  | [p2 ouro4 o1] done 268 new rows in 75.1 min |
| phasep_p1_ouro_b10 | lanes_opb.json | p1 | completed | 4498655 | 1 | 01-01 23:36 | phasep_p1_gate_ouro | [p1 ouro4 o1] done 344 new rows in 19.7 min |
| phasep_p2_ouro_b10 | lanes_opb.json | p2 | running | 4495595 | 1 | 01-02 01:48 | phasep_p1_gate_ouro | [p2 ouro4 o1] 75 rows 20.6 min |
| phasep_p1_ouro_b25 | lanes_opb.json | p1 | running | 4510677 | 1 | 01-02 01:57 | phasep_p1_gate_ouro | [p1 ouro4 o1] 200 rows 11.7 min |
| phasep_p2_ouro_b25 | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p1_ouro_b50 | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p2_ouro_b50 | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p1_ouro_rest | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p2_ouro_rest | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p1_ouro_dev | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p2_ouro_dev | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p1_ouro_n3_s0of2 | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p1_ouro_n3_s1of2 | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p2_ouro_n3 | lanes_opb.json | p2 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p1_ouro3 | lanes_opb.json | p1 | queued |  |  |  | phasep_p1_gate_ouro |  |
| phasep_p3_val_dory | lanes_opc.json | p3 | completed | 4495595 | 1 | 01-01 13:22 |  |  |
| phasep_p3_dev_dory | lanes_opc.json | p3 | completed | 4510678 | 1 | 01-01 16:58 | phasep_p3_val_dory | [p3 run dory dev] done 334 units in 0.31 h |
| phasep_p3_dory_b10 | lanes_opc.json | p3 | completed | 4509330 | 1 | 01-01 23:42 | phasep_p3_val_dory | [p3 run dory blind] done 337 units in 0.31 h |
| phasep_p3_dory_b25 | lanes_opc.json | p3 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_b50 | lanes_opc.json | p3 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_dory_rest | lanes_opc.json | p3 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p45_smoke_dory | lanes_opc.json | p4 | completed | 4495595 | 1 | 01-01 17:07 | phasep_p3_val_dory | [p5 dory pilot] done 1 items 0.01 h |
| phasep_p4_dory | lanes_opc.json | p4 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p5_dory_s0 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p5_dory_s1 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p5_dory_s2 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p5_dory_s3 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_dory |  |
| phasep_p3_val_ouro | lanes_opc.json | p3 | completed | 4495595 | 1 | 01-01 13:23 |  |  |
| phasep_p3_dev_ouro | lanes_opc.json | p3 | completed | 4510677 | 1 | 01-01 23:43 | phasep_p3_val_ouro | [p3 run ouro dev] done 334 units in 0.31 h |
| phasep_p3_ouro_b10 | lanes_opc.json | p3 | completed | 4498655 | 1 | 01-01 23:57 | phasep_p3_val_ouro | [p3 run ouro blind] done 337 units in 0.33 h |
| phasep_p3_ouro_b25 | lanes_opc.json | p3 | queued |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_b50 | lanes_opc.json | p3 | queued |  |  |  | phasep_p3_val_ouro |  |
| phasep_p3_ouro_rest | lanes_opc.json | p3 | queued |  |  |  | phasep_p3_val_ouro |  |
| phasep_p45_smoke_ouro | lanes_opc.json | p4 | completed | 4495595 | 1 | 01-01 18:05 | phasep_p3_val_ouro | [p5 ouro pilot] done 1 items 0.02 h |
| phasep_p4_ouro | lanes_opc.json | p4 | queued |  |  |  | phasep_p3_val_ouro |  |
| phasep_p5_ouro_s0 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_ouro |  |
| phasep_p5_ouro_s1 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_ouro |  |
| phasep_p5_ouro_s2 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_ouro |  |
| phasep_p5_ouro_s3 | lanes_opc.json | p5 | queued |  |  |  | phasep_p3_val_ouro |  |

## Coverage (unique keys; private rows under outputs/phase_p)

| kind | item | realized | target | pending |
|---|---|---|---|---|
| keys | p0/val/dory_p1/index.jsonl | 100 |  |  |
| keys | p0/val/dory_p1/readfix.jsonl | 100 |  |  |
| keys | p0/val/dory_p4/index.jsonl | 100 |  |  |
| keys | p0/val/dory_p4/readfix.jsonl | 100 |  |  |
| keys | p0/val/ouro_p1/index.jsonl | 100 |  |  |
| keys | p0/val/ouro_p1/readfix.jsonl | 100 |  |  |
| keys | p0/val/ouro_p3/index.jsonl | 100 |  |  |
| keys | p0/val/ouro_p3/readfix.jsonl | 100 |  |  |
| keys | p0/val/ouro_p4/index.jsonl | 100 |  |  |
| keys | p0/val/ouro_p4/readfix.jsonl | 100 |  |  |
| keys | p0/val/tml_p1/index.jsonl | 100 |  |  |
| keys | p0/val/tml_p5/index.jsonl | 100 |  |  |
| keys | p3/run_dory.jsonl | 689 |  |  |
| keys | p3/run_ouro.jsonl | 689 |  |  |
| keys | p3/sal_dory.jsonl | 345 |  |  |
| keys | p3/sal_ouro.jsonl | 345 |  |  |
| keys | p4/run_dory.jsonl | 3 |  |  |
| keys | p4/run_ouro.jsonl | 3 |  |  |
| keys | p5/run_dory_pilot.jsonl | 12 |  |  |
| keys | p5/run_ouro_pilot.jsonl | 16 |  |  |
| keys | pb/p1/dory_d4_o1_blind_b10.jsonl | 344 |  |  |
| keys | pb/p1/dory_d4_o1_blind_b25.jsonl | 825 |  |  |
| keys | pb/p1/dory_d4_o1_pilot.jsonl | 268 |  |  |
| keys | pb/p1/ouro_d4_o1_blind_b10.jsonl | 344 |  |  |
| keys | pb/p1/ouro_d4_o1_blind_b25.jsonl | 225 |  |  |
| keys | pb/p1/ouro_d4_o1_pilot.jsonl | 268 |  |  |
| keys | pb/p2/dory_d4_o1_blind_b10.jsonl | 316 |  |  |
| keys | pb/p2/dory_d4_o1_pilot.jsonl | 268 |  |  |
| keys | pb/p2/ouro_d4_o1_blind_b10.jsonl | 81 |  |  |
| keys | pb/p2/ouro_d4_o1_pilot.jsonl | 268 |  |  |

## Outstanding lanes and exact resume commands

Runners skip keys already written; the dispatcher relaunches incomplete lanes (max 6 launches). `bash script/phase_p.sh resume` checks the dispatcher and reporter; held lanes are released with `bash script/phase_p.sh submit --lanes TAG[,TAG]` only after their validity gate passes.

- `phasep_p2_dory_b10` (running): `bash script/run_hf.sh {gpu} phasep_p2_dory_b10 'p2_run.py --model dory --set o1 --split blind --blocks b10'`
- `phasep_p2_dory_b25` (queued): `bash script/run_hf.sh {gpu} phasep_p2_dory_b25 'p2_run.py --model dory --set o1 --split blind --blocks b25'`
- `phasep_p1_dory_b50` (queued): `bash script/run_hf.sh {gpu} phasep_p1_dory_b50 'p1_run.py --model dory --set o1 --split blind --blocks b50'`
- `phasep_p2_dory_b50` (queued): `bash script/run_hf.sh {gpu} phasep_p2_dory_b50 'p2_run.py --model dory --set o1 --split blind --blocks b50'`
- `phasep_p1_dory_rest` (queued): `bash script/run_hf.sh {gpu} phasep_p1_dory_rest 'p1_run.py --model dory --set o1 --split blind --blocks rest'`
- `phasep_p2_dory_rest` (queued): `bash script/run_hf.sh {gpu} phasep_p2_dory_rest 'p2_run.py --model dory --set o1 --split blind --blocks rest'`
- `phasep_p1_dory_dev` (queued): `bash script/run_hf.sh {gpu} phasep_p1_dory_dev 'p1_run.py --model dory --set o1 --split dev'`
- `phasep_p2_dory_dev` (queued): `bash script/run_hf.sh {gpu} phasep_p2_dory_dev 'p2_run.py --model dory --set o1 --split dev'`
- `phasep_p1_dory_n3_s0of2` (queued): `bash script/run_hf.sh {gpu} phasep_p1_dory_n3_s0of2 'p1_run.py --model dory --set n3 --shard 0/2'`
- `phasep_p1_dory_n3_s1of2` (queued): `bash script/run_hf.sh {gpu} phasep_p1_dory_n3_s1of2 'p1_run.py --model dory --set n3 --shard 1/2'`
- `phasep_p2_dory_n3` (queued): `bash script/run_hf.sh {gpu} phasep_p2_dory_n3 'p2_run.py --model dory --set n3'`
- `phasep_p2_ouro_b10` (running): `bash script/run_hf_ouro.sh {gpu} phasep_p2_ouro_b10 'p2_run.py --model ouro --set o1 --split blind --blocks b10'`
- `phasep_p1_ouro_b25` (running): `bash script/run_hf_ouro.sh {gpu} phasep_p1_ouro_b25 'p1_run.py --model ouro --set o1 --split blind --blocks b25'`
- `phasep_p2_ouro_b25` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p2_ouro_b25 'p2_run.py --model ouro --set o1 --split blind --blocks b25'`
- `phasep_p1_ouro_b50` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p1_ouro_b50 'p1_run.py --model ouro --set o1 --split blind --blocks b50'`
- `phasep_p2_ouro_b50` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p2_ouro_b50 'p2_run.py --model ouro --set o1 --split blind --blocks b50'`
- `phasep_p1_ouro_rest` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p1_ouro_rest 'p1_run.py --model ouro --set o1 --split blind --blocks rest'`
- `phasep_p2_ouro_rest` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p2_ouro_rest 'p2_run.py --model ouro --set o1 --split blind --blocks rest'`
- `phasep_p1_ouro_dev` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p1_ouro_dev 'p1_run.py --model ouro --set o1 --split dev'`
- `phasep_p2_ouro_dev` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p2_ouro_dev 'p2_run.py --model ouro --set o1 --split dev'`
- `phasep_p1_ouro_n3_s0of2` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p1_ouro_n3_s0of2 'p1_run.py --model ouro --set n3 --shard 0/2'`
- `phasep_p1_ouro_n3_s1of2` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p1_ouro_n3_s1of2 'p1_run.py --model ouro --set n3 --shard 1/2'`
- `phasep_p2_ouro_n3` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p2_ouro_n3 'p2_run.py --model ouro --set n3'`
- `phasep_p1_ouro3` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p1_ouro3 'p1_run.py --model ouro --depth 3 --task gate' 'p1_run.py --model ouro --depth 3 --set o1 --split blind'`
- `phasep_p3_dory_b25` (queued): `bash script/run_hf.sh {gpu} phasep_p3_dory_b25 'p3_run.py --model dory --task run --set blind --blocks b25'`
- `phasep_p3_dory_b50` (queued): `bash script/run_hf.sh {gpu} phasep_p3_dory_b50 'p3_run.py --model dory --task run --set blind --blocks b50'`
- `phasep_p3_dory_rest` (queued): `bash script/run_hf.sh {gpu} phasep_p3_dory_rest 'p3_run.py --model dory --task run --set blind --blocks b50_2,b50_3,b50_4,b50_5,b50_6,b50_7,b50_8,b50_9,b50_10,b50_11'`
- `phasep_p4_dory` (queued): `bash script/run_hf.sh {gpu} phasep_p4_dory 'p4_run.py --model dory --set pilot --limit 2' 'p4_run.py --model dory --set blind'`
- `phasep_p5_dory_s0` (queued): `bash script/run_hf.sh {gpu} phasep_p5_dory_s0 'p5_run.py --model dory --set pilot --limit 1 --cap 48' 'p5_run.py --model dory --set blind --shard 0/4'`
- `phasep_p5_dory_s1` (queued): `bash script/run_hf.sh {gpu} phasep_p5_dory_s1 'p5_run.py --model dory --set blind --shard 1/4'`
- `phasep_p5_dory_s2` (queued): `bash script/run_hf.sh {gpu} phasep_p5_dory_s2 'p5_run.py --model dory --set blind --shard 2/4'`
- `phasep_p5_dory_s3` (queued): `bash script/run_hf.sh {gpu} phasep_p5_dory_s3 'p5_run.py --model dory --set blind --shard 3/4'`
- `phasep_p3_ouro_b25` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b25 'p3_run.py --model ouro --task run --set blind --blocks b25'`
- `phasep_p3_ouro_b50` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_b50 'p3_run.py --model ouro --task run --set blind --blocks b50'`
- `phasep_p3_ouro_rest` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p3_ouro_rest 'p3_run.py --model ouro --task run --set blind --blocks b50_2,b50_3,b50_4,b50_5,b50_6,b50_7,b50_8,b50_9,b50_10,b50_11'`
- `phasep_p4_ouro` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p4_ouro 'p4_run.py --model ouro --set pilot --limit 2' 'p4_run.py --model ouro --set blind'`
- `phasep_p5_ouro_s0` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p5_ouro_s0 'p5_run.py --model ouro --set pilot --limit 1 --cap 48' 'p5_run.py --model ouro --set blind --shard 0/4'`
- `phasep_p5_ouro_s1` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p5_ouro_s1 'p5_run.py --model ouro --set blind --shard 1/4'`
- `phasep_p5_ouro_s2` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p5_ouro_s2 'p5_run.py --model ouro --set blind --shard 2/4'`
- `phasep_p5_ouro_s3` (queued): `bash script/run_hf_ouro.sh {gpu} phasep_p5_ouro_s3 'p5_run.py --model ouro --set blind --shard 3/4'`

## Live queue

```
4501259 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4501256 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4505062 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4506811 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4507046 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4509814 wtg_i_h200x4 PENDING 0:00 1-00:00:00 gres/gpu:4 
4510275 wtg_i_h200x8 PENDING 0:00 1-00:00:00 gres/gpu:8 
4512197 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4512351 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4512393 wtg_i_h200x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4498655 wtg_i_h200x1 RUNNING 5:05:10 18:54:50 gres/gpu:1 aisciit05
4510677 wtg_i_h200x1 RUNNING 11:15:37 12:44:23 gres/gpu:1 aisciit05
4495595 wtg_i_h200x4 RUNNING 23:22:31 37:29 gres/gpu:4 aisciit01
4498484 wtg_i_h200x1 RUNNING 22:29:26 1:30:34 gres/gpu:1 aisciit04
4509330 wtg_i_h200x1 RUNNING 2:48:59 6:01 gres/gpu:1 aisciit[01,03-04]
4510930 wtgq_report PENDING 0:00 1-12:00:00 N/A 
4510924 wtgp_report PENDING 0:00 1-12:00:00 N/A 
4510890 wtgr_report PENDING 0:00 1-12:00:00 N/A 
4510431 wtgo_report PENDING 0:00 1-12:00:00 N/A 
4510684 wtgr_report RUNNING 9:51:31 1-02:08:29 N/A compt271
4510928 wtgq_report RUNNING 9:04:28 1-02:55:32 N/A compt375
4510552 wtgp_report RUNNING 9:07:28 1-02:52:32 N/A compt304
4510427 wtgo_report RUNNING 13:51:48 22:08:12 N/A compt387
4505065 wtgi_disp RUNNING 14:01:49 21:58:11 N/A compt266
4484752 cpu-workspace RUNNING 5-15:16:21 4-18:43:39 N/A compt369
4499350 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
4504868 wtg_i_h100x1 PENDING 0:00 1-00:00:00 gres/gpu:1 
```
