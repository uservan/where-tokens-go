#!/bin/bash
# Phase O launcher (docs/phase-o-intermediate-results.md). GPU lanes live in script/lanes_o*.json (lanes_o.json = shared
# group caps; lanes_o<lane>.json = one lane agent each) and run under the ONE shared dispatcher (script/dispatch_i.py,
# Slurm job wtgi_disp, global cap 8 GPUs shared with Phases I-N). This script NEVER starts a dispatcher and never
# cancels jobs; holders (wtg_i_*) are kept and replenished by the dispatcher (user decision 2027-01-01 ~12:00).
#
#   bash script/phase_o.sh inventory              # git / squeue / sacct / holders / dispatcher / caches / disk / manifests
#   bash script/phase_o.sh dry-run [--lanes a,b]  # validate + print every Phase O lane, dependencies and commands
#   bash script/phase_o.sh pilot                  # CPU tests of every Phase O module (tests/test_o*.py) + O0 forecast
#   bash script/phase_o.sh submit [--lanes a,b]   # validate lane files, release the named held lanes, check that the
#                                                 #   dispatcher is queued (report only) and the reporter (wtgo_report)
#   bash script/phase_o.sh status                 # results/phase_o/STATUS.md + costs.csv + coverage.csv
#   bash script/phase_o.sh resume                 # submit without releasing holds (idempotent)
#   bash script/phase_o.sh analyze                # O0 CPU statistics + every lane's src/o[1-6]*_stats*.py + status
#   bash script/phase_o.sh report                 # analyze + REPORT.md / primary.csv / validation.csv / deviations.md
# Every runner resumes by key; a lane is complete only when '[i] TAG all done' is logged (all tasks exit 0).
# Commands actually run are appended to results/phase_o/COMMANDS.md.
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
PY=.venv/bin/python
PYO=/scratch/pioneer/jobs/wxy320/envs/ouro/bin/python
CMD=${1:-status}; shift || true
LANES=""
while [ $# -gt 0 ]; do
  case $1 in
    --lanes) LANES=$2; shift 2;; *) echo "unknown arg $1"; exit 2;;
  esac
done
mkdir -p results/phase_o outputs/phase_o/logs
log_cmd() {
  [ -f results/phase_o/COMMANDS.md ] || printf '# Phase O commands actually run\n\nAppended by script/phase_o.sh (one line per invocation).\n\n' > results/phase_o/COMMANDS.md
  echo "- $(date '+%F %T %Z') \`bash script/phase_o.sh $CMD${LANES:+ --lanes $LANES}\` on $(hostname -s)${SLURM_JOB_ID:+ (Slurm job $SLURM_JOB_ID)}" >> results/phase_o/COMMANDS.md
}
validate_lanes() {
  $PY - "$LANES" <<'EOF'
import glob, json, sys
sel = set(filter(None, sys.argv[1].split(",")))
caps = json.load(open("script/lanes_o.json")).get("group_caps", {})
tags, bad, allf = {}, 0, sorted(glob.glob("script/lanes_o*.json"))
for f in allf:
    try:
        c = json.load(open(f))
    except ValueError as e:
        print(f"INVALID {f}: {e}"); bad += 1; continue
    if f not in ("script/lanes_o.json", "script/lanes_op.json", "script/lanes_oq.json") and any(k in c for k in ("cap", "holders", "group_caps")):
        print(f"INVALID {f}: lane files must not set cap/holders/group_caps"); bad += 1
    for L in c.get("lanes", []):
        t = L.get("tag")
        for k in ("tag", "ngpu", "cmd"):
            if k not in L:
                print(f"INVALID {f}: lane {t} lacks {k}"); bad += 1
        if t in tags:
            print(f"INVALID {f}: duplicate tag {t} (also in {tags[t]})"); bad += 1
        tags[t] = f
        if L.get("group") and L["group"] not in caps:
            print(f"WARN {f}: {t} group {L['group']} has no group cap in lanes_o.json")
        if not str(t).startswith("o"):
            print(f"WARN {f}: tag {t} does not start with 'o'")
for f in allf:
    for L in json.load(open(f)).get("lanes", []):
        for a in L.get("after", []):
            if a not in tags and not a.startswith(("i", "j", "k", "l", "m", "n")):
                print(f"WARN {f}: {L['tag']} after unknown tag {a}")
        if sel and L["tag"] not in sel:
            continue
        print(f"{f}: {L['tag']:22s} ngpu={L['ngpu']} group={L.get('group')} types={L.get('types', ['h200'])} "
              f"after={L.get('after', [])} prio={L.get('prio', 5)} hold={L.get('hold')}\n    {L['cmd']}")
print(f"[lanes] {len(tags)} lanes in {len(allf)} files; caps {caps}; invalid {bad}")
sys.exit(1 if bad else 0)
EOF
}
check_dispatcher() {
  if squeue -u $USER -h -o "%j %T" | grep -q "^wtgi_disp RUNNING\|^wtgi_disp PENDING"; then echo "dispatcher wtgi_disp queued/running";
  else echo "WARNING: no wtgi_disp dispatcher queued; Phase O lanes will not launch (not starting one: coordinator-owned)"; fi
}
ensure_reporter() {
  if squeue -u $USER -h -o "%j" | grep -qx wtgo_report; then echo "wtgo_report queued/running"; else sbatch script/o_reporter_job.sh; fi
}
case $CMD in
  inventory)
    log_cmd
    echo "== git"; git status --short | grep -v prob_v3 | head -30; git log --oneline -5; git fetch -q && git log --oneline -1 origin/master
    echo "== queue"; squeue -u $USER -o "%i %j %T %Q %S %N %L %b"
    echo "== holders (wtg_i_*)"; squeue -u $USER -h -o "%j %T" | grep wtg_i_ | sort | uniq -c
    echo "== job memory"; squeue -u $USER -h -o "%i %j %m %T" | grep wtg_i_ | head -20
    echo "== sacct since Phase O start"; sacct -u $USER -S "$(cut -c1-19 outputs/phase_o/manifest/phase_o_start.txt)" -X -o JobID,JobName%20,State,Elapsed,AllocTRES%40 | tail -40
    echo "== dispatcher"; tail -8 outputs/phase_i/logs/dispatch_i.out
    echo "== model caches"; ls /scratch/pioneer/jobs/wxy320/huggingface/hub | grep '^models--'
    echo "== dataset caches"; ls /scratch/pioneer/jobs/wxy320/huggingface/hub | grep '^datasets--'
    echo "== disk"; du -sh outputs/phase_n outputs/phase_o 2>/dev/null; df -h /scratch /home | tail -2; quota -s 2>/dev/null | tail -3
    echo "== private N manifests"; ls -la outputs/phase_n/manifest outputs/phase_o/manifest outputs/phase_o/o0 2>/dev/null | head -40
    $PY src/o_status.py ;;
  dry-run)
    log_cmd; validate_lanes ;;
  pilot)
    log_cmd
    for t in tests/test_o*.py; do
      [ -f "$t" ] || continue; echo "[pilot] $t"
      case $t in *test_o_o0.py) $PYO $t | tail -1 || echo "[pilot] $t FAILED";; *) $PY $t | tail -1 || echo "[pilot] $t FAILED";; esac
    done
    $PY src/o0_forecast.py | grep TOTAL ;;
  submit|resume)
    log_cmd
    validate_lanes > /dev/null || { echo "lane files invalid: fix before submit (bash script/phase_o.sh dry-run)"; exit 1; }
    if [ $CMD = submit ] && [ -n "$LANES" ]; then
      $PY - "$LANES" <<'EOF'
import glob, json, os, sys
sel = set(filter(None, sys.argv[1].split(",")))
for f in sorted(glob.glob("script/lanes_o*.json")):
    c = json.load(open(f))
    ch = False
    for L in c.get("lanes", []):
        if L.get("hold") and L["tag"] in sel:
            print(f"release {L['tag']} (was held: {L.pop('hold')})")
            ch = True
    if ch:
        json.dump(c, open(f + ".tmp", "w"), indent=1)
        os.replace(f + ".tmp", f)
EOF
    fi
    check_dispatcher
    ensure_reporter
    $PY src/o_status.py ;;
  status)
    $PY src/o_status.py && head -30 results/phase_o/STATUS.md ;;
  analyze)
    log_cmd
    $PY src/o_status.py || echo "[analyze] o_status FAILED"
    $PY src/o0_forecast.py > /dev/null || echo "[analyze] o0_forecast FAILED"
    $PY src/o0_n5.py || echo "[analyze] o0_n5 FAILED"
    $PY src/o0_n2.py --task keys > /dev/null && $PY src/o0_n2.py --task stats < /dev/null || echo "[analyze] o0_n2 FAILED"
    $PY src/o0_verdict.py > /dev/null || echo "[analyze] o0_verdict FAILED"
    for s in $(ls src/o[1-6]*_stats*.py src/o[1-6]*_fig*.py 2>/dev/null | sort -u); do
      echo "[analyze] $s"; timeout 3h $PY $s || echo "[analyze] $s FAILED"
    done ;;
  report)
    bash $0 analyze; $PY src/o_report.py ;;
  *) echo "unknown command $CMD"; exit 2;;
esac
