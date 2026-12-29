#!/bin/bash
# Phases J-L local HF lane for Ouro (envs/ouro, no server): run each "ouro_hf.py args" task on GPU $1 with retries; same markers as run_i.sh.
# Usage: bash script/run_hf_ouro.sh GPU TAG "jkl_hf.py --model dory --task j0" [...]
cd /home/wxy320/ondemand/program/where-tokens-go
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src CUDA_VISIBLE_DEVICES=$1
PY=/scratch/pioneer/jobs/wxy320/envs/ouro/bin/python  # Ouro J/K lanes: separate env (transformers 4.56.2, official remote code)
G=$1; TAG=$2; shift 2
L=outputs/phase_i/logs; MAIN=$L/i.log
(while true; do nvidia-smi -i $CUDA_VISIBLE_DEVICES --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader >> $L/gpu_$TAG.csv 2>/dev/null; sleep 60; done) &
MON=$!
echo "[i] $TAG server up $(cat /proc/sys/kernel/hostname) gpu$G port 0 $(date)" >> $MAIN
NFAIL=0
for T in "$@"; do
  for att in 1 2 3; do
    $PY src/$T >> $L/run_$TAG.log 2>&1
    rc=$?
    echo "[i] $TAG task '$T' attempt $att exit=$rc $(date)" >> $MAIN
    [ $rc -eq 0 ] && break
    sleep 30
  done
  [ $rc -ne 0 ] && NFAIL=$((NFAIL+1))
done
# "all done" only when every task exited 0 (never mark failed work complete; the dispatcher relaunches, resume by key)
if [ $NFAIL -eq 0 ]; then echo "[i] $TAG all done $(date)" >> $MAIN; else echo "[i] $TAG incomplete: $NFAIL task(s) failed $(date)" >> $MAIN; fi
kill $MON
