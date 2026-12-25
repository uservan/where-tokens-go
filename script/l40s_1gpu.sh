#!/bin/bash
#SBATCH --job-name=wtg_l40sx1
#SBATCH -A xxh584
#SBATCH --partition=gpu
#SBATCH --constraint=gpul40s
#SBATCH --gres=gpu:1
#SBATCH --ntasks=12
#SBATCH --mem=96G
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/script/logs/l40sx1_%A_%a.log
#SBATCH --error=/home/wxy320/ondemand/program/where-tokens-go/script/logs/l40sx1_%A_%a.log
#SBATCH --time=12:00:00

# 1x A100 (array) for where-tokens-go experiments. Run experiments with
#   srun --jobid=<JOB_ID> --overlap ...
# Cancel with scancel when the experiments finish.
srun --ntasks=1 --cpus-per-task=1 bash -c 'hostname; nvidia-smi'
sleep infinity
