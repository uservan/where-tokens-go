#!/bin/bash
#SBATCH --job-name=wtgo_report
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=1-12:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_o/logs/reporter_%j.log
# Periodic CPU reporting for Phase O (modelled on script/n_reporter_job.sh). Every 30 min: status (STATUS.md,
# costs.csv, coverage.csv); every 4th round (2 h): the full `phase_o.sh report` (every lane's statistics + REPORT.md).
# Then commit ONLY lane A's aggregate files (results/phase_o top level + results/phase_o/o0; never ids, text, vectors or
# other lanes' parts) under the shared git lock, rebase and push (never force).
# Chaining: at start, if no wtgo_report is PENDING, queue exactly one successor --dependency=afterany:$SLURM_JOB_ID.
# Stop: touch outputs/phase_o/reporter_stop
cd /home/wxy320/ondemand/program/where-tokens-go
mkdir -p outputs/phase_o/logs
export PYTHONPATH=src HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1
if [ -n "$SLURM_JOB_ID" ] && [ ! -f outputs/phase_o/reporter_stop ] && \
   [ "$(squeue -u $USER -h -t PD -n wtgo_report | wc -l)" -eq 0 ]; then
  sbatch --dependency=afterany:$SLURM_JOB_ID script/o_reporter_job.sh
fi
i=0
while [ ! -f outputs/phase_o/reporter_stop ]; do
  {
    echo "== $(date)"
    if [ $((i % 4)) -eq 0 ]; then bash script/phase_o.sh report; else .venv/bin/python src/o_status.py; fi
    (
      flock -w 600 9 || exit 0
      git add results/phase_o/STATUS.md results/phase_o/costs.csv results/phase_o/coverage.csv results/phase_o/COMMANDS.md \
              results/phase_o/o0 results/phase_o/o2 results/phase_o/o3 results/phase_o/o4 results/phase_o/o5 \
              results/phase_o/primary_parts results/phase_o/verdict_parts results/phase_o/evidence_parts \
              results/phase_o/budget_parts results/phase_o/validation_parts results/phase_o/deviations_parts $(ls results/phase_o/{REPORT.md,primary.csv,validation.csv,deviations.md,evidence_matrix.csv,holm.csv,*.png} 2>/dev/null)
      if ! git diff --cached --quiet; then
        git commit -q -m "Phase O: periodic status and aggregates ($(date +%F' '%H:%M))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HcKTsqk82MKp4qnBXhcUsr" && { git pull -q --rebase --autostash origin master || { [ -d .git/rebase-merge ] && git rebase --abort; false; }; } && git push -q origin master && echo pushed
      fi
    ) 9> outputs/phase_jkl/git.lock
  } >> outputs/phase_o/reporter.log 2>&1
  i=$((i + 1))
  sleep 1800
done
