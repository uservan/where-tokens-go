#!/bin/bash
# When TML/SGLang has finished, reuse GPU 2 for SenseNova MATH-500 (slowest model) so the
# HF lanes find those items done when they reach MATH-500.
cd /home/wxy320/ondemand/program/where-tokens-go
until grep -q "all done" outputs/logs/tml_sglang.log 2>/dev/null; do sleep 120; done
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
echo "[extra] start $(date)" >> outputs/logs/extra.log
for PP in "1 2" "3 4"; do
  ( for N in 100 500; do for P in $PP; do
      CUDA_VISIBLE_DEVICES=2 envs/sensenova/.venv/bin/python src/generate_hf.py --model sensenova --passes $P \
        --batch-size 48 --dataset math500 --n $N --shard 0/1 --out $OUT >> outputs/logs/extra_sensenova.log 2>&1
  done; done ) &
done
wait
echo "[extra] done $(date)" >> outputs/logs/extra.log
