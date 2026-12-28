#!/bin/bash
# Phases J-L launcher (docs/phase-jkl-experiments.md). One shared dispatcher (script/dispatch_i.py, Slurm job wtgi_disp)
# serves Phase I and J-L lanes under one GPU cap (script/lanes_jkl.json "cap"); never start a second dispatcher.
#
#   bash script/phase_jkl.sh inventory                 # git / squeue / sacct / dispatcher / holders / storage / envs
#   bash script/phase_jkl.sh dry-run [--lanes a,b]     # print lanes, dependencies and commands, launch nothing
#   bash script/phase_jkl.sh pilot                     # CPU fixtures + data/panel freeze checks (GPU pilots are the
#                                                      #   '--limit' first task of every lane)
#   bash script/phase_jkl.sh submit [--max-gpus N] [--gpu-hours H] [--lanes a,b] [--model m] [--wave w]
#                                                      # enable lanes (append to lanes_jkl.json) + ensure dispatcher
#   bash script/phase_jkl.sh status                    # results/phase_jkl/STATUS.md
#   bash script/phase_jkl.sh resume                    # same as submit with the current lane file (idempotent)
#   bash script/phase_jkl.sh analyze                   # CPU statistics (run as afterany CPU job by 'report')
#   bash script/phase_jkl.sh report                    # analyze + REPORT.md
# Every runner resumes by key; a lane is complete only when '[i] TAG all done' is logged (all tasks exit 0).
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
PY=.venv/bin/python
CMD=${1:-status}; shift || true
LANES=""; MODEL=""; WAVE=""; MAXG=""; GH=""
while [ $# -gt 0 ]; do
  case $1 in
    --lanes) LANES=$2; shift 2;; --model) MODEL=$2; shift 2;; --wave) WAVE=$2; shift 2;;
    --max-gpus) MAXG=$2; shift 2;; --gpu-hours) GH=$2; shift 2;; *) echo "unknown arg $1"; exit 2;;
  esac
done
ensure_dispatcher() {
  if squeue -u $USER -h -o "%j %T" | grep -q "^wtgi_disp RUNNING\|^wtgi_disp PENDING"; then echo "dispatcher running";
  else sbatch script/dispatch_i_job.sh; fi
}
case $CMD in
  inventory)
    git status --short | head -30; git log --oneline -3
    squeue -u $USER -o "%i %j %T %Q %S %N %L"
    sacct -u $USER -S $(date -d '-2 days' +%F) -o JobID,JobName%20,State,Elapsed,AllocTRES%40 | grep -v "\.\(ba\|ex\|[0-9]\)" | tail -30
    tail -5 outputs/phase_i/logs/dispatch_i.out
    du -sh outputs/phase_i outputs/phase_jkl 2>/dev/null; df -h /scratch | tail -1
    ls /scratch/pioneer/jobs/wxy320/envs/ ;;
  dry-run)
    $PY - "$LANES" "$MODEL" <<'EOF'
import json, sys
sel = set(filter(None, sys.argv[1].split(","))); m = sys.argv[2]
for f in ("script/lanes_i.json", "script/lanes_jkl.json"):
    c = json.load(open(f))
    for L in c["lanes"]:
        if (sel and L["tag"] not in sel) or (m and m not in L["tag"]):
            continue
        print(f"{L['tag']:22s} ngpu={L['ngpu']} group={L.get('group')} types={L.get('types', ['h200'])} after={L.get('after', [])}\n    {L['cmd']}")
EOF
    ;;
  pilot)
    $PY tests/test_jkl.py && $PY src/jkl_data.py 2>/dev/null | tail -3; $PY src/jkl_panel.py | tail -3 ;;
  submit|resume)
    [ -n "$MAXG" ] && $PY -c "import json,sys; p='script/lanes_jkl.json'; c=json.load(open(p)); c['cap']=int(sys.argv[1]); json.dump(c,open(p,'w'),indent=1)" $MAXG
    [ -n "$GH" ] && $PY -c "import json,sys; p='script/lanes_jkl.json'; c=json.load(open(p)); c['gpu_hours_budget']=float(sys.argv[1]); json.dump(c,open(p,'w'),indent=1)" $GH
    ensure_dispatcher ;;
  status)
    $PY src/jkl_status.py && cat results/phase_jkl/STATUS.md | head -60 ;;
  analyze)
    for s in jkl_status jkl_stats_l1 jkl_stats_j1 jkl_stats_j45 jkl_stats_k jkl_irepair; do
      [ -f src/$s.py ] && { echo "[analyze] $s"; $PY src/$s.py || echo "[analyze] $s FAILED"; }
    done ;;
  report)
    bash $0 analyze; $PY src/jkl_report.py ;;
  *) echo "unknown command $CMD"; exit 2;;
esac
