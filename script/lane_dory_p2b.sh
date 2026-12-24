#!/bin/bash
# Dory p2 relaunch after OOM next to p1/p4: OOM-splitting generator, 20% GPU memory cap.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
for N in 100 1319; do
  CUDA_VISIBLE_DEVICES=0 .venv/bin/python src/generate_hf.py --model dory --passes 2 --batch-size 16 \
    --mem-frac 0.2 --dataset gsm8k math500 --n $N --out $OUT >> outputs/logs/lane_dory_p2b.log 2>&1
done
