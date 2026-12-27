#!/bin/bash
# Phase I launcher.
#   bash script/phase_i.sh dry-run   offline checks: unit tests (clustering, remapping, prefix equality, leakage, cut-0
#                                    invariance, early stops, malformed outputs, idempotent resume) + manifest hashes
#   bash script/phase_i.sh submit    submit the dispatcher as a Slurm job (lanes in script/lanes_i.json, cap 4 GPUs)
#   bash script/phase_i.sh status    write results/phase_i/STATUS.md, coverage.csv, costs.csv
#   bash script/phase_i.sh resume    = submit (the dispatcher relaunches unfinished lanes; runners skip written keys)
#   bash script/phase_i.sh analyze   all lane statistics on whatever is complete (partial results allowed)
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
mkdir -p outputs/phase_i/logs
case $1 in
  dry-run) .venv/bin/python tests/test_phase_i.py;;
  submit|resume)
    if squeue -u $USER -h -o '%j' | grep -qx wtgi_disp; then echo "dispatcher job already queued/running"; else sbatch script/dispatch_i_job.sh; fi;;
  status) .venv/bin/python src/i_status.py;;
  analyze) .venv/bin/python src/i0_cluster.py || echo "[analyze] i0 failed"
           .venv/bin/python src/i2_residual.py --task stats || echo "[analyze] i2 failed"
           for s in i_stats_read i4_uncertainty i6_stats i7_stats i8_stats i_status i_report; do
             .venv/bin/python src/$s.py || echo "[analyze] $s failed"; done
           .venv/bin/python src/i1_stats.py || echo "[analyze] i1 failed"
           .venv/bin/python src/i_report.py;;
  *) sed -n 2,8p $0;;
esac
