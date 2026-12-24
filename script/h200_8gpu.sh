#!/bin/bash
#SBATCH --job-name=wtg_h200x8
#SBATCH -A aiscii
#SBATCH --partition=aiscii
#SBATCH --gres=gpu:8
#SBATCH --ntasks=96
#SBATCH --mem=512G
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/script/logs/h200_%j.log
#SBATCH --error=/home/wxy320/ondemand/program/where-tokens-go/script/logs/h200_%j.log
#SBATCH --time=2-00:00:00

# 8x H200 for where-tokens-go experiments. Run experiments with
#   srun --jobid=<JOB_ID> --overlap ...
# Cancel with scancel when the experiments finish.
srun --ntasks=1 --cpus-per-task=1 bash -c 'hostname; nvidia-smi'
sleep infinity
