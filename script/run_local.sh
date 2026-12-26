#!/bin/bash
# Phase G local (HF, no server) lane on GPU(s): runs each task sequentially, writes the dispatcher markers.
# Usage: bash script/run_local.sh GPUS TAG "task1 args" ["task2 args" ...]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 PYTHONPATH=src CUDA_VISIBLE_DEVICES=$1
TAG=$2; shift 2
MAIN=outputs/logs/v3.log
echo "[v3] $TAG local start $(hostname) gpu$CUDA_VISIBLE_DEVICES $(date)" >> $MAIN
for T in "$@"; do
  set -- $T; S=$1; shift
  .venv/bin/python src/$S "$@" >> outputs/logs/v3_$TAG.log 2>&1
  echo "[v3] $TAG task '$S $*' exit=$? $(date)" >> $MAIN
done
echo "[v3] $TAG all done $(date)" >> $MAIN
