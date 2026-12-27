#!/bin/bash
#SBATCH --job-name=wtgi_disp
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=1-12:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_i/logs/dispatch_job_%j.log
# Phase I dispatcher as its own Slurm job (independent of any terminal); lane steps are srun --overlap children.
cd /home/wxy320/ondemand/program/where-tokens-go
exec .venv/bin/python script/dispatch_i.py >> outputs/phase_i/logs/dispatch_i.out 2>&1
