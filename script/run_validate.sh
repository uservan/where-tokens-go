#!/bin/bash
# Experiment 1 step 1: 5 GSM8K questions x all loop settings, HF backend.
# Run inside job 4451213:  srun --jobid=4451213 --overlap --ntasks=1 --cpus-per-task=12 bash script/run_validate.sh
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/validate
CUDA_VISIBLE_DEVICES=0 .venv/bin/python src/generate_hf.py --model dory --n 5 --out $OUT > outputs/logs/validate_dory.log 2>&1 &
CUDA_VISIBLE_DEVICES=1 envs/sensenova/.venv/bin/python src/generate_hf.py --model sensenova --n 5 --out $OUT > outputs/logs/validate_sensenova.log 2>&1 &
CUDA_VISIBLE_DEVICES=2 .venv/bin/python src/generate_hf.py --model tml --n 5 --out $OUT > outputs/logs/validate_tml.log 2>&1 &
wait
