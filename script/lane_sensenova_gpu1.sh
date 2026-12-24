#!/bin/bash
# SenseNova p1/p2 full-set lanes on GPU 1, each capped at 48% memory so neither starves the other.
# (MATH-500 for p1/p2 is handled by after_tml_gpu2.sh on GPU 2.)
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
for P in 1 2; do
  CUDA_VISIBLE_DEVICES=1 envs/sensenova/.venv/bin/python src/generate_hf.py --model sensenova --passes $P \
    --batch-size 32 --mem-frac 0.48 --dataset gsm8k --n 1319 --out $OUT >> outputs/logs/lane_sensenova_p${P}c.log 2>&1 &
done
wait
