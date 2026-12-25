#!/bin/bash
# Phase C confirmation half: lanes on job $1 (GPU 0) sequentially, then blind annotation via Qwen on job $2 port 32200.
cd /home/wxy320/ondemand/program/where-tokens-go
JL=$1; JA=$2; export CDIR=outputs/prob_v2c
until [ -s $CDIR/manifest_tml.jsonl ] && [ -s $CDIR/manifest_dory.jsonl ] && ! pgrep -f "c_manifest.py" >/dev/null; do sleep 30; done
for L in "tml 1" "tml 5" "dory 1" "dory 4"; do
  set -- $L
  srun --jobid=$JL --overlap --ntasks=1 --cpus-per-task=8 --export=ALL bash script/run_c.sh 0 31800 $1 $2
done
echo "[c] confirm lanes done $(date)" >> outputs/logs/c.log
until grep -q "ready to accept" outputs/logs/c3c_qwen_server.log; do sleep 30; done
srun --jobid=$JA --overlap --ntasks=1 --cpus-per-task=4 env PYTHONPATH=src .venv/bin/python src/c_annotate.py \
  --samples $CDIR/raw/tml_d1_sample.jsonl $CDIR/raw/tml_d5_sample.jsonl $CDIR/raw/dory_d1_sample.jsonl $CDIR/raw/dory_d4_sample.jsonl \
  --port 32200 --name qwen --out $CDIR/c3_labels_qwen.jsonl > outputs/logs/c3c_annot_qwen.log 2>&1
echo "[c] confirm annotation done $(date)" >> outputs/logs/c.log
