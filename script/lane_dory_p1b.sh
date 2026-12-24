#!/bin/bash
# Dory p1 relaunch: finish MATH-500 pilot first, then full sets. OOM-splitting, 25% memory cap.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
run() { CUDA_VISIBLE_DEVICES=0 .venv/bin/python src/generate_hf.py --model dory --passes 1 --batch-size 24 \
  --mem-frac 0.25 --out $OUT "$@" >> outputs/logs/lane_dory_p1b.log 2>&1; }
run --dataset math500 --n 100
run --dataset gsm8k math500 --n 1319
