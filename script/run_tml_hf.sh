#!/bin/bash
# TML via HF (eager attention: per-token sinks block FA/SDPA). Pilot first, then full sets.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
for N in 100 1319; do
  CUDA_VISIBLE_DEVICES=2 .venv/bin/python src/generate_hf.py --model tml --batch-size 50 --attn eager \
    --dataset gsm8k math500 --n $N --out $OUT >> outputs/logs/lane_tml.log 2>&1
done
