#!/bin/bash
# SenseNova full sets, passes 1 (no extra loop) and 2 (trained setting) only; 3/4 dropped.
# GPU 1: GSM8K p1 + p2 (48% memory each). GPU 2: MATH-500 p1 then p2.
# loops.load() CUDA-graphs the mHC sinkhorn for SenseNova (~2x, token-identical).
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
PY=envs/sensenova/.venv/bin/python
for P in 1 2; do
  CUDA_VISIBLE_DEVICES=1 $PY src/generate_hf.py --model sensenova --passes $P --batch-size 32 \
    --mem-frac 0.48 --dataset gsm8k --n 1319 --out $OUT >> outputs/logs/lane_sensenova_p${P}c.log 2>&1 &
done
( for P in 1 2; do
    CUDA_VISIBLE_DEVICES=2 $PY src/generate_hf.py --model sensenova --passes $P --batch-size 32 \
      --mem-frac 0.45 --dataset math500 --n 500 --shard 0/1 --out $OUT >> outputs/logs/extra_sensenova.log 2>&1
  done ) &
wait
