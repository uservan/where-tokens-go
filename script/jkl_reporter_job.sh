#!/bin/bash
#SBATCH --job-name=wtgjkl_report
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=1-12:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_jkl/reporter_%j.log
# Periodic CPU reporting for Phases J-L (plan: "schedule afterany CPU reporting; push status after checkpoints").
# Every 4 h: status + analyses + report, then commit ONLY results/phase_jkl and results/phase_i (aggregates, no raw
# text) and push (rebase on the remote first; never force). Stops when outputs/phase_jkl/reporter_stop exists.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
PY=.venv/bin/python
while [ ! -f outputs/phase_jkl/reporter_stop ]; do
  {
    echo "== $(date)"
    $PY src/jkl_status.py
    for s in jkl_stats_l1 jkl_stats_j1 jkl_stats_j45 jkl_stats_k; do timeout 3h $PY src/$s.py || echo "$s failed"; done
    $PY src/i_status.py > /dev/null 2>&1
    $PY src/jkl_report.py
    (
      flock -w 600 9 || exit 0
      git add results/phase_jkl results/phase_i/STATUS.md results/phase_i/coverage.csv results/phase_i/costs.csv
      if ! git diff --cached --quiet; then
        git commit -q -m "Phases J-L: periodic status and aggregates ($(date +%F' '%H:%M))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HcKTsqk82MKp4qnBXhcUsr" && git pull -q --rebase origin master && git push -q origin master && echo pushed
      fi
    ) 9> outputs/phase_jkl/git.lock
  } >> outputs/phase_jkl/reporter.log 2>&1
  sleep 14400
done
