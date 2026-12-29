#!/bin/bash
#SBATCH --job-name=wtgm_m0
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=34G
#SBATCH --time=08:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_m/logs/m0_%j.log
# Phase M0 (CPU): measurement fixes on stored J1 arrays; idempotent, rewrites results/phase_m/m0/*.csv
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 PYTHONPATH=src
.venv/bin/python src/m0_stats.py --workers 6
echo "[m0] exit=$? $(date)"
