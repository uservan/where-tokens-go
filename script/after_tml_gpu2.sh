#!/bin/bash
# When TML/SGLang is done, GPU 2 runs (a) the SenseNova p4 lane (OOM'd on GPU 3 next to p3)
# and (b) SenseNova MATH-500 for passes 1 and 2 ahead of their GSM8K-bound lanes.
cd /home/wxy320/ondemand/program/where-tokens-go
until grep -q "all done" outputs/logs/tml_sglang.log 2>/dev/null; do sleep 120; done
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
PY=envs/sensenova/.venv/bin/python
echo "[gpu2] start $(date)" >> outputs/logs/extra.log
( for N in 100 1319; do
    CUDA_VISIBLE_DEVICES=2 $PY src/generate_hf.py --model sensenova --passes 4 --batch-size 32 \
      --dataset gsm8k math500 --n $N --out $OUT >> outputs/logs/lane_sensenova_p4b.log 2>&1
  done ) &
( for N in 100 500; do for P in 1 2; do
    CUDA_VISIBLE_DEVICES=2 $PY src/generate_hf.py --model sensenova --passes $P --batch-size 32 \
      --dataset math500 --n $N --shard 0/1 --out $OUT >> outputs/logs/extra_sensenova.log 2>&1
  done; done ) &
wait
echo "[gpu2] done $(date)" >> outputs/logs/extra.log
