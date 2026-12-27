#!/bin/bash
# Phase H launcher (run inside a Slurm job, never on a login node).
#   bash script/phase_h.sh dry-run   offline checks: manifests, H4 variant builder, H1 parser unit tests
#   bash script/phase_h.sh submit    start the GPU dispatcher (lanes with "pool": "h" in script/lanes_v3.json, cap 4 GPUs)
#   bash script/phase_h.sh status    write results/phase_h/STATUS.md, coverage.csv, costs.csv
#   bash script/phase_h.sh resume    restart the dispatcher; every runner skips keys already written
#   bash script/phase_h.sh analyze   H0/H1 + per-lane statistics on whatever is complete (partial results allowed)
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
case $1 in
  dry-run) .venv/bin/python tests/test_phase_h.py;;
  submit|resume)
    for p in $(ps -u $USER -o pid,args | grep "script/dispatch_v3.py" | grep -v -E "grep|bash -c" | awk '{print $1}'); do kill $p; done
    nohup .venv/bin/python script/dispatch_v3.py >> outputs/logs/dispatch_v3.out 2>&1 &
    echo "dispatcher pid $!";;
  status) .venv/bin/python src/h_status.py;;
  analyze) .venv/bin/python src/h0_reanalysis.py && .venv/bin/python src/h1_account.py && .venv/bin/python src/h_stats.py;;
  *) sed -n 2,8p $0;;
esac
