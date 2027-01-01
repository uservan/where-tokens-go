#!/bin/bash
#SBATCH --job-name=wtgr_report
#SBATCH --partition=batch
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=1-12:00:00
#SBATCH --output=/home/wxy320/ondemand/program/where-tokens-go/outputs/phase_r/logs/reporter_%j.log
# Periodic CPU reporting for Phase R (modelled on script/o_reporter_job.sh). Every 30 min: RB analyze + release, RA pilot
# release, status (STATUS.md, costs.csv); every 4th round (2 h): the full `phase_r.sh report` (RA + RB statistics, then
# r_report -> REPORT.md). RB's analyze/release always run BEFORE r_report so its parts re-bind as Q/P rows land.
# Then commit ONLY Phase R aggregates (results/phase_r; never ids, text, vectors) and the two Phase R lane files (holds
# dropped by ra_release / rb_release) under the shared git lock, rebase and push (never force).
# Chaining: at start, if no wtgr_report is PENDING, queue exactly one successor --dependency=afterany:$SLURM_JOB_ID.
# Stop: touch outputs/phase_r/reporter_stop
cd /home/wxy320/ondemand/program/where-tokens-go
mkdir -p outputs/phase_r/logs
export PYTHONPATH=src HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1
if [ -n "$SLURM_JOB_ID" ] && [ ! -f outputs/phase_r/reporter_stop ] && \
   [ "$(squeue -u $USER -h -t PD -n wtgr_report | wc -l)" -eq 0 ]; then
  sbatch --dependency=afterany:$SLURM_JOB_ID script/r_reporter_job.sh
fi
i=0
while [ ! -f outputs/phase_r/reporter_stop ]; do
  {
    echo "== $(date)"
    if [ $((i % 4)) -eq 0 ]; then
      bash script/phase_r.sh report
    else
      bash script/phase_r_rb.sh analyze; bash script/phase_r_rb.sh release
      .venv/bin/python src/ra_release.py
      .venv/bin/python src/r_status.py
    fi
    (
      flock -w 600 9 || exit 0
      git add results/phase_r script/lanes_ora.json script/lanes_orb.json
      if ! git diff --cached --quiet; then
        git commit -q -m "Phase R: periodic status and aggregates ($(date +%F' '%H:%M))

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HcKTsqk82MKp4qnBXhcUsr" && { git pull -q --rebase --autostash origin master || { [ -d .git/rebase-merge ] && git rebase --abort; false; }; } && git push -q origin master && echo pushed
      fi
    ) 9> outputs/phase_jkl/git.lock
  } >> outputs/phase_r/reporter.log 2>&1
  i=$((i + 1))
  sleep 1800
done
