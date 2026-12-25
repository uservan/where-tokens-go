#!/bin/bash
# After C3 annotation finishes on the L40S job: stop the annotator, then fill in the closed-gold MATH scores for Dory.
cd /home/wxy320/ondemand/program/where-tokens-go
J=$1
until grep -q "2880/2880" outputs/logs/c3_annot_qwen.log; do sleep 60; done
srun --jobid=$J --overlap --ntasks=1 bash -c 'pkill -u $USER -f "vllm serve.*--port 32100"; sleep 20; nvidia-smi --query-gpu=memory.used --format=csv,noheader'
for P in 1 4; do srun --jobid=$J --overlap --ntasks=1 --cpus-per-task=8 bash script/run_c.sh 0 31600 dory $P; done
echo "[c] dory ansc fill done $(date)" >> outputs/logs/c.log
