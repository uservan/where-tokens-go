#!/bin/bash
#SBATCH --job-name=wtg_a100x2
#SBATCH -A aisc
#SBATCH --partition=aisc
#SBATCH --gres=gpu:2
#SBATCH --ntasks=24
#SBATCH --mem=192G
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/script/logs/a100x2_%A_%a.log
#SBATCH --error=/home/wxy320/ondemand/program/where-tokens-go/script/logs/a100x2_%A_%a.log
#SBATCH --time=12:00:00

# 2x A100 (array) for where-tokens-go experiments. Run experiments with
#   srun --jobid=<JOB_ID> --overlap ...
# Cancel with scancel when the experiments finish.
srun --ntasks=1 --cpus-per-task=1 bash -c 'hostname; nvidia-smi'
sleep infinity
