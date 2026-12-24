#!/bin/bash
# Experiment 1 full sets (HF): GSM8K 1319 + MATH-500 500. Same files as pilot; already-done items are skipped.
# Run inside the 4xH200 job:
#   srun --jobid=<JOB> --overlap --ntasks=1 --cpus-per-task=12 bash script/run_pilot_hf.sh
# Resumable: rerunning skips (qid, passes, seed) already written.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
mkdir -p $OUT outputs/logs
DS="gsm8k math500"
run() { # gpu env model passes batch
  CUDA_VISIBLE_DEVICES=$1 $2/bin/python src/generate_hf.py --model $3 --passes $4 --batch-size $5 \
    --dataset $DS --n 1319 --out $OUT > outputs/logs/full_$3_p$4.log 2>&1 &
}
run 0 .venv dory 1 32
run 0 .venv dory 2 32
run 0 .venv dory 4 24
run 1 envs/sensenova/.venv sensenova 1 48
run 1 envs/sensenova/.venv sensenova 2 48
run 3 envs/sensenova/.venv sensenova 3 48
run 3 envs/sensenova/.venv sensenova 4 48
# TML: one process walks all depths (53 GB weights in HF/BF16); may be replaced by SGLang.
# TML launched separately (see run_tml_*.sh)
# CUDA_VISIBLE_DEVICES=2 .venv/bin/python src/generate_hf.py --model tml --batch-size 50 \
#   (tml line disabled)
wait
