#!/bin/bash
#SBATCH --job-name=wtg_i_h100x1
#SBATCH -A xxh584
#SBATCH --partition=gpu
#SBATCH --constraint=gpu2h100
#SBATCH --gres=gpu:1
#SBATCH --ntasks=8
#SBATCH --mem=80G
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_i/logs/slurm_%j.log
#SBATCH --error=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_i/logs/slurm_%j.log
#SBATCH --time=24:00:00

# 1x H100 (array) for where-tokens-go experiments. Run experiments with
#   srun --jobid=<JOB_ID> --overlap ...
# Cancel with scancel when the experiments finish.
srun --ntasks=1 --cpus-per-task=1 bash -c 'cat /proc/sys/kernel/hostname; nvidia-smi'
sleep infinity
