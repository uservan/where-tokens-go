#!/bin/bash
# every 30 min: incremental H1 accounting + all Phase H statistics on whatever is complete (CPU, inside the Slurm job)
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
while true; do
  echo "== $(date)" >> outputs/logs/h_analysis.log
  .venv/bin/python src/h1_account.py >> outputs/logs/h_analysis.log 2>&1
  .venv/bin/python src/h_stats.py >> outputs/logs/h_analysis.log 2>&1
  [ -f outputs/phase_h/h1/audit_labels_qwen.jsonl ] && .venv/bin/python src/h1_audit.py --summarize >> outputs/logs/h_analysis.log 2>&1
  .venv/bin/python src/h_report.py >> outputs/logs/h_analysis.log 2>&1
  sleep 1800
done
