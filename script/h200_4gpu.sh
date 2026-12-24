#!/bin/bash
#SBATCH --job-name=wtg_h200x4
#SBATCH -A aiscii
#SBATCH --partition=aiscii
#SBATCH --gres=gpu:4
#SBATCH --ntasks=48
#SBATCH --mem=256G
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/script/logs/h200_%j.log
#SBATCH --error=/home/wxy320/ondemand/program/where-tokens-go/script/logs/h200_%j.log
#SBATCH --time=2-00:00:00

# 4x H200 for where-tokens-go experiments. Run experiments with
#   srun --jobid=<JOB_ID> --overlap ...
# Cancel with scancel when the experiments finish.
srun --ntasks=1 --cpus-per-task=1 bash -c 'hostname; nvidia-smi'
sleep infinity
