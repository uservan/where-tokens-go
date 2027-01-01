#!/bin/bash
# Phase Q launcher (docs/phase-q-loop-accumulation.md; lane QA). GPU lanes live in script/lanes_oq*.json
# (lanes_oq.json = shared Q group caps q0..q4; lanes_oq<lane>.json = one lane agent each, tags phaseq_*) and run under
# the ONE shared dispatcher (script/dispatch_i.py, Slurm job wtgi_disp, global cap 8 GPUs shared with Phases I-P; it
# globs script/lanes_o*.json). This script NEVER starts a dispatcher, never cancels jobs and never edits other phases'
# lane files. No GPU-hour limits: costs are telemetry; holds are validity holds only.
#
#   bash script/phase_q.sh inventory          # git / squeue / holders / dispatcher / lane discovery / manifests
#   bash script/phase_q.sh pilot              # CPU tests (tests/test_q*.py) + Q0 ledger verification
#   bash script/phase_q.sh submit [--lanes a,b]  # validate Q lane files, release the named validity holds, check the
#                                             #   dispatcher and the reporter (wtgq_report)
#   bash script/phase_q.sh status             # results/phase_q/STATUS.md + coverage.csv + costs.csv
#   bash script/phase_q.sh resume             # validate + auto-release validity holds whose gate passed + reporter
#   bash script/phase_q.sh analyze            # join, every src/q[0-4]*_stats.py, validation, status
#   bash script/phase_q.sh report             # analyze + REPORT.md / primary.csv (Holm over six) / deviations.md
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
PY=.venv/bin/python
CMD=${1:-status}; shift || true
LANES=""
while [ $# -gt 0 ]; do
  case $1 in --lanes) LANES=$2; shift 2;; *) echo "unknown arg $1"; exit 2;; esac
done
mkdir -p results/phase_q outputs/phase_q/logs
log_cmd() {
  [ -f results/phase_q/COMMANDS.md ] || printf '# Phase Q commands actually run\n\nAppended by script/phase_q.sh.\n\n' > results/phase_q/COMMANDS.md
  echo "- $(date '+%F %T %Z') \`bash script/phase_q.sh $CMD${LANES:+ --lanes $LANES}\` on $(hostname -s)${SLURM_JOB_ID:+ (Slurm job $SLURM_JOB_ID)}" >> results/phase_q/COMMANDS.md
}
validate_lanes() {
  $PY - <<'EOF'
import glob, json, sys
bad, tags, caps = 0, {}, {}
for f in sorted(glob.glob("script/lanes_o*.json")) + sorted(glob.glob("script/lanes_[imnj]*.json")):
    try:
        c = json.load(open(f))
    except ValueError as e:
        print(f"INVALID {f}: {e}"); bad += 1; continue
    for L in c.get("lanes", []):
        if L.get("tag") in tags and f.startswith("script/lanes_oq"):
            print(f"INVALID {f}: duplicate tag {L['tag']} (also in {tags[L['tag']]})"); bad += 1
        tags.setdefault(L.get("tag"), f)
    if f.startswith("script/lanes_oq"):
        if any(k in c for k in ("cap", "holders", "max_launch")):
            print(f"INVALID {f}: Phase Q lane files must not set cap/holders/max_launch"); bad += 1
        if "group_caps" in c and f != "script/lanes_oq.json":
            print(f"INVALID {f}: group caps only in script/lanes_oq.json"); bad += 1
        caps.update(c.get("group_caps", {}))
qs = [(t, f) for t, f in tags.items() if f.startswith("script/lanes_oq")]
for f in sorted(glob.glob("script/lanes_oq*.json")):
    for L in json.load(open(f)).get("lanes", []):
        for k in ("tag", "ngpu", "cmd"):
            if k not in L:
                print(f"INVALID {f}: lane {L.get('tag')} lacks {k}"); bad += 1
        if not str(L.get("tag", "")).startswith("phaseq_"):
            print(f"INVALID {f}: tag {L.get('tag')} must start with phaseq_"); bad += 1
        if L.get("group") and L["group"] not in caps:
            print(f"WARN {f}: {L['tag']} group {L['group']} has no Q group cap")
        for a in L.get("after", []):
            if a not in tags:
                print(f"WARN {f}: {L['tag']} after unknown tag {a}")
print(f"[lanes] {len(qs)} Phase Q lanes; Q caps {caps}; invalid {bad}")
sys.exit(1 if bad else 0)
EOF
}
check_dispatcher() {
  if squeue -u $USER -h -o "%j %T" | grep -q "^wtgi_disp RUNNING\|^wtgi_disp PENDING"; then echo "dispatcher wtgi_disp queued/running";
  else echo "WARNING: no wtgi_disp dispatcher queued; Phase Q lanes will not launch (not starting one: coordinator-owned)"; fi
  grep -c "unreadable lane file script/lanes_oq" outputs/phase_i/logs/dispatch_i.out | sed 's/^/unreadable Q lane-file events in dispatch_i.out: /'
  grep "launch phaseq_" outputs/phase_i/logs/dispatch_i.out | tail -3
}
ensure_reporter() {
  if squeue -u $USER -h -o "%j" | grep -qx wtgq_report; then echo "wtgq_report queued/running"; else sbatch script/q_reporter_job.sh; fi
}
case $CMD in
  inventory)
    log_cmd
    echo "== git"; git status --short | grep -v prob_v3 | head -30; git log --oneline -5
    echo "== queue"; squeue -u $USER -o "%i %j %T %Q %S %N %L %b"
    echo "== holders (wtg_i_*)"; squeue -u $USER -h -o "%j %T" | grep wtg_i_ | sort | uniq -c
    echo "== dispatcher"; tail -8 outputs/phase_i/logs/dispatch_i.out
    echo "== lane discovery"; validate_lanes
    echo "== manifests"; ls -la outputs/phase_q/manifest results/phase_q/manifest 2>/dev/null
    $PY src/q0_freeze.py verify | tail -3
    $PY src/q_status.py ;;
  pilot)
    log_cmd
    for t in tests/test_q*.py; do
      echo "[pilot] $t"; $PY $t | tail -1 || echo "[pilot] $t FAILED"
    done
    $PY src/q0_freeze.py verify | tail -2 ;;
  submit|resume)
    log_cmd
    validate_lanes > /dev/null || { validate_lanes; echo "lane files invalid: fix before submit"; exit 1; }
    if [ $CMD = submit ] && [ -n "$LANES" ]; then
      $PY - "$LANES" <<'EOF'
import glob, json, os, sys
sel = set(filter(None, sys.argv[1].split(",")))
for f in sorted(glob.glob("script/lanes_oqa.json")):
    c = json.load(open(f)); ch = False
    for L in c.get("lanes", []):
        if L.get("hold") and L["tag"] in sel:
            print(f"release {L['tag']} (was held: {L.pop('hold')})"); ch = True
    if ch:
        json.dump(c, open(f + ".tmp", "w"), indent=1); os.replace(f + ".tmp", f)
EOF
    fi
    check_dispatcher
    ensure_reporter
    $PY src/q_status.py --release ;;
  status)
    $PY src/q_status.py && head -12 results/phase_q/STATUS.md ;;
  analyze)
    log_cmd
    $PY src/q_status.py --release || echo "[analyze] q_status FAILED"
    for s in src/q1_stats.py src/q2_stats.py $(ls src/q[3-9]*_stats*.py 2>/dev/null); do
      echo "[analyze] $s"; timeout 3h $PY $s || echo "[analyze] $s FAILED"
    done
    $PY src/q0_join.py || echo "[analyze] q0_join FAILED"
    $PY src/q_verdict.py 2>/dev/null || true ;;
  report)
    bash $0 analyze; $PY src/q_report.py ;;
  *) echo "unknown command $CMD"; exit 2;;
esac
