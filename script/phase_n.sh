#!/bin/bash
# Phase N launcher (docs/phase-n-cross-model-evidence.md). GPU lanes live in script/lanes_n*.json (lanes_n.json = shared
# group caps n1:2 n2:4 n3:1 n4:1 n5:3; lanes_n<lane>.json = one lane agent each) and run under the ONE shared
# dispatcher (script/dispatch_i.py, Slurm job wtgi_disp, global cap 8 GPUs shared with Phase I / J-L / M lanes).
# This script NEVER starts a dispatcher and never cancels jobs; holders (wtg_i_*) are kept even when idle.
#
#   bash script/phase_n.sh inventory              # git / squeue / sacct / holders / model caches / disk / raw IDs+traces
#   bash script/phase_n.sh dry-run [--lanes a,b]  # print + validate Phase N lanes, dependencies and commands
#   bash script/phase_n.sh pilot                  # CPU tests of every Phase N module (tests/test_n*.py)
#   bash script/phase_n.sh submit [--lanes a,b]   # validate lane files, release the named held lanes, check the
#                                                 #   dispatcher is queued (report only) and the reporter (wtgn_report)
#   bash script/phase_n.sh status                 # results/phase_n/STATUS.md + costs.csv
#   bash script/phase_n.sh resume                 # same as submit without releasing holds (idempotent)
#   bash script/phase_n.sh analyze                # every lane's CPU statistics (src/n[0-6]*_stats*.py ...) + status
#   bash script/phase_n.sh report                 # analyze + REPORT.md / primary.csv / validation.csv / coverage.csv
# Every runner resumes by key; a lane is complete only when '[i] TAG all done' is logged (all tasks exit 0).
# Commands actually run are appended to results/phase_n/COMMANDS.md.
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
mkdir -p results/phase_n outputs/phase_n/logs
log_cmd() {  # record the command actually run (host, job, time)
  [ -f results/phase_n/COMMANDS.md ] || printf '# Phase N commands actually run\n\nAppended by script/phase_n.sh (one line per invocation).\n\n' > results/phase_n/COMMANDS.md
  echo "- $(date '+%F %T %Z') \`bash script/phase_n.sh $CMD${LANES:+ --lanes $LANES}\` on $(hostname -s)${SLURM_JOB_ID:+ (Slurm job $SLURM_JOB_ID)}" >> results/phase_n/COMMANDS.md
}
validate_lanes() {  # schema check of every lanes_n*.json; exits non-zero on an invalid file
  $PY - "$LANES" <<'EOF'
import glob, json, sys
sel = set(filter(None, sys.argv[1].split(",")))
caps = json.load(open("script/lanes_n.json")).get("group_caps", {})
tags, bad, allf = {}, 0, sorted(glob.glob("script/lanes_n*.json"))
for f in allf:
    try:
        c = json.load(open(f))
    except ValueError as e:
        print(f"INVALID {f}: {e}"); bad += 1; continue
    if f != "script/lanes_n.json" and any(k in c for k in ("cap", "holders", "max_launch")):
        print(f"INVALID {f}: lane files must not set cap/holders/max_launch"); bad += 1
    for L in c.get("lanes", []):
        t = L.get("tag")
        for k in ("tag", "ngpu", "cmd"):
            if k not in L:
                print(f"INVALID {f}: lane {t} lacks {k}"); bad += 1
        if t in tags:
            print(f"INVALID {f}: duplicate tag {t} (also in {tags[t]})"); bad += 1
        tags[t] = f
        if L.get("group") and L["group"] not in caps:
            print(f"WARN {f}: {t} group {L['group']} has no group cap in lanes_n.json")
        if not str(t).startswith("n"):
            print(f"WARN {f}: tag {t} does not start with 'n'")
for t, f in tags.items():
    for L in json.load(open(f)).get("lanes", []):
        if L.get("tag") == t:
            for a in L.get("after", []):
                if a not in tags and not a.startswith(("m", "i", "j", "k", "l")):
                    print(f"WARN {f}: {t} after unknown tag {a}")
for f in allf:
    for L in json.load(open(f)).get("lanes", []):
        if sel and L["tag"] not in sel:
            continue
        print(f"{f}: {L['tag']:26s} ngpu={L['ngpu']} group={L.get('group')} types={L.get('types', ['h200'])} "
              f"after={L.get('after', [])} prio={L.get('prio', 5)} hold={L.get('hold')}\n    {L['cmd']}")
print(f"[lanes] {len(tags)} lanes in {len(allf)} files; caps {caps}; invalid {bad}")
sys.exit(1 if bad else 0)
EOF
}
check_dispatcher() {  # report only: Phase N never starts a dispatcher (the coordinator owns wtgi_disp)
  if squeue -u $USER -h -o "%j %T" | grep -q "^wtgi_disp RUNNING\|^wtgi_disp PENDING"; then echo "dispatcher wtgi_disp queued/running";
  else echo "WARNING: no wtgi_disp dispatcher queued; Phase N lanes will not launch (not starting one: coordinator-owned)"; fi
}
ensure_reporter() {
  if squeue -u $USER -h -o "%j" | grep -qx wtgn_report; then echo "wtgn_report queued/running"; else sbatch script/n_reporter_job.sh; fi
}
case $CMD in
  inventory)
    log_cmd
    echo "== git"; git status --short | grep -v prob_v3 | head -30; git log --oneline -5
    echo "== queue"; squeue -u $USER -o "%i %j %T %Q %S %N %L %b"
    echo "== holders (wtg_i_*)"; squeue -u $USER -h -o "%i %j %T %b %N" | grep wtg_i_ | sort -k3 | awk '{print $3}' | uniq -c
    echo "== sacct since Phase N start"; sacct -u $USER -S "$(cut -c1-19 outputs/phase_n/manifest/phase_n_start.txt)" -X -o JobID,JobName%20,State,Elapsed,AllocTRES%40 | tail -40
    echo "== dispatcher"; tail -5 outputs/phase_i/logs/dispatch_i.out
    echo "== model caches"; ls /scratch/pioneer/jobs/wxy320/huggingface/hub | grep '^models--'
    echo "== dataset caches"; ls /scratch/pioneer/jobs/wxy320/huggingface/hub | grep '^datasets--'; ls /scratch/pioneer/jobs/wxy320/huggingface/datasets 2>/dev/null | head -40
    echo "== disk"; du -sh outputs/phase_i outputs/phase_jkl outputs/phase_m outputs/phase_n 2>/dev/null; df -h /scratch /home | tail -2
    quota -s 2>/dev/null | tail -3
    echo "== raw ids / traces per model x set (outputs/phase_*; counts only)"
    $PY src/n0_availability.py --print || echo "[inventory] availability FAILED"
    $PY src/n_status.py ;;
  dry-run)
    log_cmd; validate_lanes ;;
  pilot)
    log_cmd
    for t in tests/test_n*.py; do [ -f "$t" ] || continue; echo "[pilot] $t"; $PY $t | tail -1 || echo "[pilot] $t FAILED"; done ;;
  submit|resume)
    log_cmd
    validate_lanes > /dev/null || { echo "lane files invalid: fix before submit (bash script/phase_n.sh dry-run)"; exit 1; }
    if [ $CMD = submit ] && [ -n "$LANES" ]; then
      $PY - "$LANES" <<'EOF'
import glob, json, os, sys
sel = set(filter(None, sys.argv[1].split(",")))
for f in sorted(glob.glob("script/lanes_n*.json")):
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
    $PY src/n_status.py ;;
  status)
    $PY src/n_status.py && head -40 results/phase_n/STATUS.md ;;
  analyze)
    log_cmd
    $PY src/n_status.py || echo "[analyze] n_status FAILED"
    # N0 first (CPU, existing outputs), then every lane's own statistics scripts (owned by the lane authors)
    for s in $(ls src/n[0-6]*_stats*.py src/n[0-6]*_fig*.py 2>/dev/null | sort -u); do
      [ -f "$s" ] || continue
      case $s in *_lib.py|*_common.py) continue;; esac
      echo "[analyze] $s"; timeout 3h $PY $s || echo "[analyze] $s FAILED"
    done ;;
  report)
    bash $0 analyze; $PY src/n_report.py ;;
  *) echo "unknown command $CMD"; exit 2;;
esac
