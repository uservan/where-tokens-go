#!/bin/bash
#SBATCH --job-name=wtg_i_h200x4
#SBATCH -A aiscii
#SBATCH --partition=aiscii
#SBATCH --gres=gpu:4
#SBATCH --ntasks=48
#SBATCH --mem=384G
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_i/logs/slurm_%j.log
#SBATCH --error=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_i/logs/slurm_%j.log
#SBATCH --time=24:00:00

# 4x H200 (for the 4-GPU GLM audit lane) for where-tokens-go experiments. Run experiments with
#   srun --jobid=<JOB_ID> --overlap ...
# Cancel with scancel when the experiments finish.
srun --ntasks=1 --cpus-per-task=1 bash -c 'cat /proc/sys/kernel/hostname; nvidia-smi'
sleep infinity
