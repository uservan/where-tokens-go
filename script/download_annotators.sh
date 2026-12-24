#!/bin/bash
# Download the three LLM annotators into the HF cache on scratch (run inside a Slurm job).
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_ENABLE_HF_TRANSFER=0
cd /home/wxy320/ondemand/program/where-tokens-go
for M in Qwen/Qwen3.6-35B-A3B zai-org/GLM-5.3-Flash deepseek-ai/DeepSeek-V4.1-Flash; do
  ( .venv/bin/hf download $M --max-workers 16 > outputs/logs/dl_$(basename $M).log 2>&1; echo "[dl] $M exit=$? $(date)" >> outputs/logs/dl_annotators.log ) &
done
wait
