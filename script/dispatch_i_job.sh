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
# loop (not exec): the dispatcher process can be restarted with new code without ending this job, whose srun children
# carry the lane steps
while true; do
  .venv/bin/python script/dispatch_i.py >> outputs/phase_i/logs/dispatch_i.out 2>&1
  [ -f outputs/phase_i/logs/dispatch_stop ] && break
  grep -q "all lanes done" <(tail -n 1 outputs/phase_i/logs/dispatch_i.out) && break
  sleep 30
done
