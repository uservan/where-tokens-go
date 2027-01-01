#!/bin/bash
#SBATCH --job-name=wtgn_report
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=1-12:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_n/logs/reporter_%j.log
# Periodic CPU reporting for Phase N (copied from script/m_reporter_job.sh): every 4 h `phase_n.sh report` (status +
# every lane's statistics + REPORT.md), then commit ONLY results/phase_n (aggregates; no ids, text or vectors) under the
# shared git lock, rebase and push (never force). Chaining: at start, if no wtgn_report is PENDING, queue exactly one
# successor with --dependency=afterany:$SLURM_JOB_ID (so reporting survives the walltime and never duplicates).
# Stop: touch outputs/phase_n/reporter_stop
cd /home/wxy320/ondemand/program/where-tokens-go
mkdir -p outputs/phase_n/logs
if [ -n "$SLURM_JOB_ID" ] && [ ! -f outputs/phase_n/reporter_stop ] && \
   [ "$(squeue -u $USER -h -t PD -n wtgn_report | wc -l)" -eq 0 ]; then
  sbatch --dependency=afterany:$SLURM_JOB_ID script/n_reporter_job.sh
fi
while [ ! -f outputs/phase_n/reporter_stop ]; do
  {
    echo "== $(date)"
    bash script/phase_n.sh report
    (
      flock -w 600 9 || exit 0
      git add results/phase_n
      if ! git diff --cached --quiet; then
        git commit -q -m "Phase N: periodic status and aggregates ($(date +%F' '%H:%M))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HcKTsqk82MKp4qnBXhcUsr" && { git pull -q --rebase --autostash origin master || { [ -d .git/rebase-merge ] && git rebase --abort; false; }; } && git push -q origin master && echo pushed
      fi
    ) 9> outputs/phase_jkl/git.lock
  } >> outputs/phase_n/reporter.log 2>&1
  sleep 14400
done
