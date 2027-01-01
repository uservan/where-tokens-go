#!/bin/bash
# Phase P launcher (docs/phase-p-kv-information-flow.md). GPU lanes live in script/lanes_op*.json (lanes_op.json = Phase P
# group caps p0..p5; lanes_op<lane>.json = one lane agent each; tags phasep_*) and run under the ONE shared dispatcher
# (script/dispatch_i.py, Slurm job wtgi_disp, global cap 8 shared with Phases I-O and Q; it globs script/lanes_o*.json
# every loop, so new lane files are picked up without a restart). This script never starts a dispatcher, never
# cancels jobs and sets no hour limits (telemetry only).
#
#   bash script/phase_p.sh inventory              # git / squeue / holders / dispatcher / earlier-phase inventory summary
#   bash script/phase_p.sh dry-run [--lanes a,b]  # validate + print every Phase P lane, dependencies and commands
#   bash script/phase_p.sh pilot                  # CPU tests (tests/test_p*.py) + ID-set manifest check
#   bash script/phase_p.sh submit [--lanes a,b]   # validate, release the named held lanes (validity gates only),
#                                                 #   check dispatcher, ensure the Phase P reporter (wtgp_report)
#   bash script/phase_p.sh status                 # results/phase_p/STATUS.md + costs.csv + coverage.csv
#   bash script/phase_p.sh resume                 # submit without releasing holds (idempotent)
#   bash script/phase_p.sh analyze                # P0 verdict + every lane's src/p[0-5]*_stats*.py + status
#   bash script/phase_p.sh report                 # analyze + REPORT.md / primary.csv / validation.csv / deviations.md
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
PY=.venv/bin/python
CMD=${1:-status}; shift || true
LANES=""
while [ $# -gt 0 ]; do
  case $1 in --lanes) LANES=$2; shift 2;; *) echo "unknown arg $1"; exit 2;; esac
done
mkdir -p results/phase_p outputs/phase_p/logs
log_cmd() {
  [ -f results/phase_p/COMMANDS.md ] || printf '# Phase P commands actually run\n\nAppended by script/phase_p.sh.\n\n' > results/phase_p/COMMANDS.md
  echo "- $(date '+%F %T %Z') \`bash script/phase_p.sh $CMD${LANES:+ --lanes $LANES}\` on $(hostname -s)${SLURM_JOB_ID:+ (Slurm job $SLURM_JOB_ID)}" >> results/phase_p/COMMANDS.md
}
validate_lanes() {
  $PY - "$LANES" <<'EOF'
import glob, json, sys
sel = set(filter(None, sys.argv[1].split(",")))
caps = json.load(open("script/lanes_op.json")).get("group_caps", {})
alltags = {}
for f in sorted(glob.glob("script/lanes_*.json")):
    try:
        c = json.load(open(f))
        for L in (c.get("lanes", []) if isinstance(c, dict) else []):
            alltags.setdefault(L.get("tag"), []).append(f)
    except ValueError:
        pass
bad, pf = 0, sorted(glob.glob("script/lanes_op*.json"))
for f in pf:
    try:
        c = json.load(open(f))
    except ValueError as e:
        print(f"INVALID {f}: {e}"); bad += 1; continue
    if any(k in c for k in ("cap", "holders", "max_launch")) or (f != "script/lanes_op.json" and "group_caps" in c):
        print(f"INVALID {f}: Phase P lane files must not set cap/holders/max_launch (group caps only in lanes_op.json)"); bad += 1
    for L in c.get("lanes", []):
        t = L.get("tag", "")
        for k in ("tag", "ngpu", "cmd", "group"):
            if k not in L:
                print(f"INVALID {f}: lane {t} lacks {k}"); bad += 1
        if not t.startswith("phasep_"):
            print(f"INVALID {f}: tag {t} must start with phasep_"); bad += 1
        if len(alltags.get(t, [])) > 1:
            print(f"INVALID {f}: duplicate tag {t} in {alltags[t]}"); bad += 1
        if L.get("group") not in caps:
            print(f"WARN {f}: {t} group {L.get('group')} has no cap in lanes_op.json")
        for a in L.get("after", []):
            if a not in alltags:
                print(f"WARN {f}: {t} after unknown tag {a}")
        if sel and t not in sel:
            continue
        print(f"{f}: {t:28s} ngpu={L['ngpu']} group={L.get('group')} types={L.get('types', ['h200'])} after={L.get('after', [])} "
              f"prio={L.get('prio', 5)} hold={L.get('hold')}\n    {L['cmd']}")
print(f"[lanes] {sum(len(json.load(open(f)).get('lanes', [])) for f in pf)} Phase P lanes in {len(pf)} files; caps {caps}; invalid {bad}")
sys.exit(1 if bad else 0)
EOF
}
check_dispatcher() {
  if squeue -u $USER -h -o "%j %T" | grep -q "^wtgi_disp RUNNING\|^wtgi_disp PENDING"; then echo "dispatcher wtgi_disp queued/running";
  else echo "WARNING: no wtgi_disp dispatcher queued (not starting one: coordinator-owned)"; fi
  if grep -q 'lanes_o\*\.json' script/dispatch_i.py; then echo "dispatcher globs script/lanes_o*.json (covers lanes_op*.json)";
  else echo "WARNING: dispatcher no longer globs lanes_o*.json: Phase P lanes would not be seen"; fi
}
ensure_reporter() {
  if squeue -u $USER -h -o "%j" | grep -qx wtgp_report; then echo "wtgp_report queued/running"; else sbatch script/p_reporter_job.sh; fi
}
case $CMD in
  inventory)
    log_cmd
    echo "== git"; git status --short | grep -v prob_v3 | head -30; git log --oneline -5
    echo "== queue"; squeue -u $USER -o "%i %j %T %Q %S %N %L %b"
    echo "== holders"; squeue -u $USER -h -o "%j %T" | grep wtg_i_ | sort | uniq -c
    echo "== dispatcher"; tail -8 outputs/phase_i/logs/dispatch_i.out
    echo "== earlier-phase lanes not done"
    $PY - <<'EOF'
import glob, json
log = open("outputs/phase_i/logs/i.log", errors="replace").read()
for f in ["script/lanes_i.json", "script/lanes_jkl.json"] + sorted(glob.glob("script/lanes_m*.json")) + sorted(glob.glob("script/lanes_n*.json")):
    c = json.load(open(f))
    for L in (c.get("lanes", []) if isinstance(c, dict) else []):
        if f"[i] {L['tag']} all done" not in log:
            print(f"  {f}: {L['tag']} hold={L.get('hold')}")
EOF
    echo "== classification: results/phase_p/inventory.md"
    $PY src/p_status.py ;;
  dry-run)
    log_cmd; validate_lanes ;;
  pilot)
    log_cmd
    for t in tests/test_p*.py; do [ -f "$t" ] || continue; echo "[pilot] $t"; $PY $t | tail -1 || echo "[pilot] $t FAILED"; done
    $PY src/p0_ids.py > /dev/null && echo "[pilot] p0_ids manifest reproduces (frozen)" ;;
  submit|resume)
    log_cmd
    validate_lanes > /dev/null || { echo "lane files invalid: fix before submit (bash script/phase_p.sh dry-run)"; exit 1; }
    if [ $CMD = submit ] && [ -n "$LANES" ]; then
      $PY - "$LANES" <<'EOF'
import glob, json, os, sys
sel = set(filter(None, sys.argv[1].split(",")))
for f in sorted(glob.glob("script/lanes_op*.json")):
    c = json.load(open(f)); ch = False
    for L in c.get("lanes", []):
        if L.get("hold") and L["tag"] in sel:
            print(f"release {L['tag']} (was held: {L.pop('hold')})"); ch = True
    if ch:
        json.dump(c, open(f + ".tmp", "w"), indent=1); os.replace(f + ".tmp", f)
EOF
    fi
    check_dispatcher; ensure_reporter; $PY src/p_status.py ;;
  status)
    $PY src/p_status.py && head -30 results/phase_p/STATUS.md ;;
  analyze)
    log_cmd
    $PY src/p_status.py || echo "[analyze] p_status FAILED"
    $PY src/p0_validate.py --task verdict > /dev/null || echo "[analyze] p0 verdict FAILED"
    for s in $(ls src/p[0-5]*_stats*.py src/p[0-5]*_fig*.py 2>/dev/null | sort -u); do
      echo "[analyze] $s"; timeout 3h $PY $s || echo "[analyze] $s FAILED"
    done ;;
  report)
    bash $0 analyze; $PY src/p_report.py ;;
  *) echo "unknown command $CMD"; exit 2;;
esac
