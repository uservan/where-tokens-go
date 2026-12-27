#!/bin/bash
# every 15 min: refresh Phase H status locally; every hour: commit + push only the status files (path-limited commit)
cd /home/wxy320/ondemand/program/where-tokens-go
export PYTHONPATH=src HF_HUB_OFFLINE=1
i=0
while true; do
  .venv/bin/python src/h_status.py >> outputs/logs/h_status.log 2>&1
  i=$((i+1))
  if [ $((i % 4)) -eq 0 ]; then
    git add results/phase_h/STATUS.md results/phase_h/coverage.csv results/phase_h/costs.csv 2>/dev/null
    git commit -q -m "Phase H: periodic run status

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HcKTspHimJ8Kt9LhsTy4Dp" -- results/phase_h/STATUS.md results/phase_h/coverage.csv results/phase_h/costs.csv >> outputs/logs/h_status.log 2>&1 \
      && (git push -q origin HEAD:master >> outputs/logs/h_status.log 2>&1 || echo "push failed $(date)" >> outputs/logs/h_status.log)
  fi
  sleep 900
done
