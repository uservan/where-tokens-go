#!/bin/bash
#SBATCH --job-name=wtgp_report
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=1-12:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_p/logs/reporter_%j.log
# Periodic CPU reporting for Phase P (modelled on script/o_reporter_job.sh). Every 30 min: status (STATUS.md,
# costs.csv, coverage.csv); every 4th round (2 h): the full `phase_p.sh report` (P0 verdict, lane statistics, REPORT.md).
# Then commit ONLY lane PA's aggregate files (results/phase_p top level, validation_parts/pa.csv, p0 verdict; never ids,
# text, vectors or other lanes' parts) under the shared git lock, rebase and push (never force).
# Chaining: at start, if no wtgp_report is PENDING, queue exactly one successor --dependency=afterany:$SLURM_JOB_ID.
# A failed rebase (e.g. another agent writing a file mid-autostash) is aborted, which restores HEAD and re-applies the
# autostash, so other lanes' uncommitted work is never left stashed. Stop: touch outputs/phase_p/reporter_stop
cd /home/wxy320/ondemand/program/where-tokens-go
mkdir -p outputs/phase_p/logs
export PYTHONPATH=src HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1
if [ -n "$SLURM_JOB_ID" ] && [ ! -f outputs/phase_p/reporter_stop ] && \
   [ "$(squeue -u $USER -h -t PD -n wtgp_report | wc -l)" -eq 0 ]; then
  sbatch --dependency=afterany:$SLURM_JOB_ID script/p_reporter_job.sh
fi
i=0
while [ ! -f outputs/phase_p/reporter_stop ]; do
  {
    echo "== $(date)"
    if [ $((i % 4)) -eq 0 ]; then bash script/phase_p.sh report; else .venv/bin/python src/p_status.py; fi
    (
      flock -w 600 9 || exit 0
      git add results/phase_p/STATUS.md results/phase_p/costs.csv results/phase_p/coverage.csv results/phase_p/COMMANDS.md \
              $(ls results/phase_p/{REPORT.md,primary.csv,validation.csv,deviations.md,forest.png,validation_parts/pa.csv,p0/backend_verdict.json} 2>/dev/null)
      if ! git diff --cached --quiet; then
        git commit -q -m "Phase P: periodic status and aggregates ($(date +%F' '%H:%M))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HcKTsqk82MKp4qnBXhcUsr" && { git pull -q --rebase --autostash origin master || { [ -d .git/rebase-merge ] && git rebase --abort; false; }; } && git push -q origin master && echo pushed
      fi
    ) 9> outputs/phase_jkl/git.lock
  } >> outputs/phase_p/reporter.log 2>&1
  i=$((i + 1))
  sleep 1800
done
