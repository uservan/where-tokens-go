#!/bin/bash
# GPU 1: SenseNova passes 1 and 2 -> GPQA pilot (100), GPQA full (198), then GSM8K full.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
PY=envs/sensenova/.venv/bin/python
for P in 1 2; do
  ( for J in "gpqa 100" "gpqa 198" "gsm8k 1319"; do set -- $J
      CUDA_VISIBLE_DEVICES=1 $PY src/generate_hf.py --model sensenova --passes $P --batch-size 32 \
        --mem-frac 0.48 --dataset $1 --n $2 --out $OUT >> outputs/logs/lane_sensenova_p${P}c.log 2>&1
    done ) &
done
wait
