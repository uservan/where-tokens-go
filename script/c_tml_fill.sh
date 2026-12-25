#!/bin/bash
# Wait for the first running Hopper job (wtg_h100x1 or wtg_h200*), check codex, fill TML closed-gold MATH scores.
cd /home/wxy320/ondemand/program/where-tokens-go
while true; do
  I=$(squeue -u $USER -h -t R -o "%i %j" | awk '$2 ~ /^wtg_h(100|200)/ {print $1; exit}'); J=$([ -n "$I" ] && scontrol show job $I | grep -oP "^JobId=\K\d+")
  [ -n "$J" ] && break; sleep 120
done
echo "using job $J $(date)"
srun --jobid=$J --overlap --ntasks=1 bash -c 'pgrep -u $USER -af codex | grep -v pgrep; pkill -u $USER -f codex; nvidia-smi --query-gpu=name --format=csv,noheader'
for P in 1 5; do srun --jobid=$J --overlap --ntasks=1 --cpus-per-task=8 bash script/run_c.sh 0 31700 tml $P; done
echo "[c] tml ansc fill done $(date)" >> outputs/logs/c.log
