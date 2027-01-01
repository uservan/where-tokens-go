#!/bin/bash
#SBATCH --job-name=wtgq_report
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=1-12:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_q/logs/reporter_%j.log
# Periodic CPU reporting for Phase Q (modelled on script/o_reporter_job.sh). Every 30 min: status + validity-hold
# release (`phase_q.sh resume` logic via q_status --release); every 4th round (2 h): the full `phase_q.sh report`.
# Then commit ONLY lane QA's aggregate files (results/phase_q top level, q0/q1/q2 aggregates, QA parts, lanes_oqa.json
# hold releases; never ids, text, vectors or other lanes' parts) under the shared git lock, rebase and push (never force).
# Chaining: at start, if no wtgq_report is PENDING, queue exactly one successor --dependency=afterany:$SLURM_JOB_ID.
# Stop: touch outputs/phase_q/reporter_stop
cd /home/wxy320/ondemand/program/where-tokens-go
mkdir -p outputs/phase_q/logs
export PYTHONPATH=src HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1
if [ -n "$SLURM_JOB_ID" ] && [ ! -f outputs/phase_q/reporter_stop ] && \
   [ "$(squeue -u $USER -h -t PD -n wtgq_report | wc -l)" -eq 0 ]; then
  sbatch --dependency=afterany:$SLURM_JOB_ID script/q_reporter_job.sh
fi
i=0
while [ ! -f outputs/phase_q/reporter_stop ]; do
  {
    echo "== $(date)"
    if [ $((i % 4)) -eq 0 ]; then bash script/phase_q.sh report; else .venv/bin/python src/q_status.py --release; fi
    (
      flock -w 600 9 || exit 0
      git add results/phase_q/STATUS.md results/phase_q/costs.csv results/phase_q/coverage.csv script/lanes_oqa.json \
              $(ls results/phase_q/{REPORT.md,primary.csv,validation.csv,deviations.md,intervals.csv,COMMANDS.md} 2>/dev/null) \
              $(ls results/phase_q/q0/*.csv results/phase_q/q1/*.csv results/phase_q/q1/*.png results/phase_q/q2/*.csv \
                   results/phase_q/q2/*.json results/phase_q/validation_parts/qa.csv results/phase_q/verdict_parts/q[012].md results/phase_q/deviations_parts/qa.md 2>/dev/null)
      if ! git diff --cached --quiet; then
        git commit -q -m "Phase Q: periodic status and aggregates ($(date +%F' '%H:%M))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HcKTsqk82MKp4qnBXhcUsr" && { git pull -q --rebase --autostash origin master || { [ -d .git/rebase-merge ] && git rebase --abort; false; }; } && git push -q origin master && echo pushed
      fi
    ) 9> outputs/phase_jkl/git.lock
  } >> outputs/phase_q/reporter.log 2>&1
  i=$((i + 1))
  sleep 1800
done
