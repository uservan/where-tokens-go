#!/bin/bash
# Run one GPU python task inside an allocation: bash script/py_lane.sh TAG GPU "src/x.py args"...
# Each task logs to outputs/logs/v3_TAG.log; exit codes and times are recorded when each task ends.
cd /home/wxy320/ondemand/program/where-tokens-go
TAG=$1; GPU=$2; shift 2
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CUDA_VISIBLE_DEVICES=$GPU
for T in "$@"; do
  .venv/bin/python $T >> outputs/logs/v3_$TAG.log 2>&1
  echo "[v3] $TAG task '$T' exit=$? $(date)" >> outputs/logs/v3.log
done
echo "[v3] $TAG all done $(date)" >> outputs/logs/v3.log
