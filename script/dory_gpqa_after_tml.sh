#!/bin/bash
# When TML GPQA 16k and 32k runs (SGLang on GPU 3) are done, run Dory GPQA pilot (100) then full (198) on GPU 3.
cd /home/wxy320/ondemand/program/where-tokens-go
until grep -q "all done" outputs/logs/tml_gpqa_32k.log 2>/dev/null; do sleep 120; done
sleep 60
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
for P in 1 2 4; do
  ( for N in 100 198; do
      CUDA_VISIBLE_DEVICES=3 .venv/bin/python src/generate_hf.py --model dory --passes $P --batch-size 16 \
        --mem-frac 0.15 --dataset gpqa --n $N --shard 0/1 --out $OUT >> outputs/logs/dory_gpqa_p$P.log 2>&1
    done ) &
done
wait
