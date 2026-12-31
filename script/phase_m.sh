#!/bin/bash
# Phase M launcher (docs/phase-m-representation-dynamics.md). GPU lanes live in script/lanes_m*.json and run under the
# ONE shared dispatcher (script/dispatch_i.py, Slurm job wtgi_disp, shared GPU cap with Phase I / J-L lanes); never
# start a second dispatcher. Lane files: lanes_m.json (M1-M6 hooks), lanes_m7.json (M7), lanes_m_tml.json (TML
# validation diagnosis). CPU work runs as Slurm jobs (wtgm_*), never on the login node for full runs.
#
#   bash script/phase_m.sh inventory            # git / squeue / sacct / dispatcher / weights / storage / coverage
#   bash script/phase_m.sh dry-run [--lanes a,b] # print Phase M lanes, dependencies and commands; launch nothing
#   bash script/phase_m.sh pilot                # CPU tests of every Phase M module + M0 on 40 traces per model
#   bash script/phase_m.sh submit [--lanes a,b] # release held lanes (all if none given), ensure dispatcher, M0 job,
#                                               #   CPU reporter
#   bash script/phase_m.sh status               # results/phase_m/STATUS.md
#   bash script/phase_m.sh resume               # same as submit without releasing holds (idempotent)
#   bash script/phase_m.sh analyze              # CPU statistics on whatever is complete (partial allowed)
#   bash script/phase_m.sh report               # analyze + REPORT.md / primary.csv / validation.csv / deviations.md
# Every runner resumes by key; a lane is complete only when '[i] TAG all done' is logged (all tasks exit 0).
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
PY=.venv/bin/python
CMD=${1:-status}; shift || true
LANES=""
while [ $# -gt 0 ]; do
  case $1 in
    --lanes) LANES=$2; shift 2;; *) echo "unknown arg $1"; exit 2;;
  esac
done
ensure_dispatcher() {
  if squeue -u $USER -h -o "%j %T" | grep -q "^wtgi_disp RUNNING\|^wtgi_disp PENDING"; then echo "dispatcher queued/running";
  else sbatch script/dispatch_i_job.sh; fi
}
ensure_job() {  # name script: submit only if no job of that name is queued or running
  if squeue -u $USER -h -o "%j" | grep -qx "$1"; then echo "$1 queued/running"; else sbatch "$2"; fi
}
m0_stale() {  # true if M0 aggregates are missing or older than the J1 inputs
  [ ! -f results/phase_m/m0/spearman.csv ] && return 0
  for f in outputs/phase_jkl/j1/*/index.jsonl; do [ "$f" -nt results/phase_m/m0/spearman.csv ] && return 0; done
  return 1
}
case $CMD in
  inventory)
    git status --short | grep -v prob_v3 | head -30; git log --oneline -3
    squeue -u $USER -o "%i %j %T %Q %S %N %L"
    sacct -u $USER -S $(date -d '-1 days' +%F) -X -o JobID,JobName%20,State,Elapsed,AllocTRES%40 | tail -30
    tail -5 outputs/phase_i/logs/dispatch_i.out
    ls /scratch/pioneer/jobs/wxy320/huggingface/hub | grep '^models--'
    du -sh outputs/phase_jkl outputs/phase_m 2>/dev/null; df -h /scratch | tail -1
    ls /scratch/pioneer/jobs/wxy320/envs/
    $PY src/m_status.py ;;
  dry-run)
    $PY - "$LANES" <<'EOF'
import glob, json, sys
sel = set(filter(None, sys.argv[1].split(",")))
for f in sorted(glob.glob("script/lanes_m*.json")):
    for L in json.load(open(f)).get("lanes", []):
        if sel and L["tag"] not in sel:
            continue
        print(f"{f}: {L['tag']:24s} ngpu={L['ngpu']} group={L.get('group')} types={L.get('types', ['h200'])} "
              f"after={L.get('after', [])} prio={L.get('prio', 5)} hold={L.get('hold')}\n    {L['cmd']}")
EOF
    ;;
  pilot)
    for t in tests/test_m*.py; do echo "[pilot] $t"; $PY $t | tail -1 || echo "[pilot] $t FAILED"; done
    $PY src/m0_stats.py --limit 40 --workers 4 | tail -3 ;;
  submit|resume)
    if [ $CMD = submit ]; then
      $PY - "$LANES" <<'EOF'
import glob, json, os, sys
sel = set(filter(None, sys.argv[1].split(",")))
for f in sorted(glob.glob("script/lanes_m*.json")):
    c = json.load(open(f))
    ch = False
    for L in c.get("lanes", []):
        if L.get("hold") and (not sel or L["tag"] in sel):
            print(f"release {L['tag']} (was held: {L.pop('hold')})")
            ch = True
    if ch:
        json.dump(c, open(f + ".tmp", "w"), indent=1)
        os.replace(f + ".tmp", f)
EOF
    fi
    ensure_dispatcher
    m0_stale && ensure_job wtgm_m0 script/m0_job.sh
    ensure_job wtgm_report script/m_reporter_job.sh ;;
  status)
    $PY src/m_status.py && head -40 results/phase_m/STATUS.md ;;
  analyze)
    $PY src/m_status.py || echo "[analyze] m_status FAILED"
    if m0_stale; then timeout 6h $PY src/m0_stats.py --workers ${SLURM_CPUS_PER_TASK:-4} || echo "[analyze] m0 FAILED"; fi
    $PY -c "import jkl_stats_j45 as J; J.RES='results/phase_m/m0/j45_v2'; J.main()" || echo "[analyze] j45_v2 FAILED"
    for s in src/m_stats_c.py src/m[1-7]*_stats*.py src/m7_fig.py; do  # per-lane CPU statistics owned by the lane authors
      [ -f "$s" ] && { echo "[analyze] $s"; timeout 3h $PY $s || echo "[analyze] $s FAILED"; }
    done ;;
  report)
    bash $0 analyze; $PY src/m_report.py ;;
  *) echo "unknown command $CMD"; exit 2;;
esac
