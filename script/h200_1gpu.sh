#!/bin/bash
#SBATCH --job-name=wtg_h200x1
#SBATCH -A aiscii
#SBATCH --partition=aiscii
#SBATCH --gres=gpu:1
#SBATCH --ntasks=12
#SBATCH --mem=96G
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/script/logs/h200x1_%A_%a.log
#SBATCH --error=/home/wxy320/ondemand/program/where-tokens-go/script/logs/h200x1_%A_%a.log
#SBATCH --time=12:00:00

# 1x H200 (array) for where-tokens-go experiments. Run experiments with
#   srun --jobid=<JOB_ID> --overlap ...
# Cancel with scancel when the experiments finish.
srun --ntasks=1 --cpus-per-task=1 bash -c 'hostname; nvidia-smi'
sleep infinity
