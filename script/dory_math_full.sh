#!/bin/bash
# Dory full MATH-500 on freed GPUs (GPU 3: passes 1,2; GPU 2: passes 4), while GPU 0 lanes do GSM8K.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
run() { # gpu passes memfrac
  CUDA_VISIBLE_DEVICES=$1 .venv/bin/python src/generate_hf.py --model dory --passes $2 --batch-size 24 \
    --mem-frac $3 --dataset math500 --n 500 --shard 0/1 --out $OUT >> outputs/logs/dory_math_p$2.log 2>&1 &
}
run 3 1 0.45
run 3 2 0.45
run 2 4 0.5
wait
