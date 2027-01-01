#!/bin/bash
# Phase R launcher (docs/phase-r-diminishing-returns.md; lane RA owns this phase-wide script, lane RB has
# script/phase_r_rb.sh). GPU lanes: script/lanes_ora.json (RA), script/lanes_orb.json (RB), tags phaser_*, group r,
# no group caps, run ONLY by the shared dispatcher (wtgi_disp; it globs script/lanes_o*.json). This script never starts a
# dispatcher, never cancels jobs, never edits other phases' lane files. No GPU-hour limits (telemetry only).
#
#   bash script/phase_r.sh inventory   # git / queue / dispatcher discovery + results/phase_r/coverage.csv (reusable cohorts)
#   bash script/phase_r.sh pilot       # CPU tests (tests/test_r*.py) + anti-join dry run + RA pilot go decision
#   bash script/phase_r.sh submit      # validate Phase R lane files and check the dispatcher sees them
#   bash script/phase_r.sh status      # results/phase_r/STATUS.md + costs.csv
#   bash script/phase_r.sh resume      # validate + RA pilot release + RB analyze/release + status
#   bash script/phase_r.sh analyze     # manifest snapshot, inventory, RA R1/R2/R7/R8, RB analyze + release, status
#   bash script/phase_r.sh report      # analyze + REPORT.md / evidence.csv / validation.csv / deviations.md
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1 PYTHONPATH=src
PY=.venv/bin/python
CMD=${1:-status}; shift || true
mkdir -p results/phase_r outputs/phase_r/logs
log_cmd() {
  [ -f results/phase_r/COMMANDS.md ] || printf '# Phase R commands actually run\n\nAppended by script/phase_r.sh.\n\n' > results/phase_r/COMMANDS.md
  echo "- $(date '+%F %T %Z') \`bash script/phase_r.sh $CMD\` on $(hostname -s)${SLURM_JOB_ID:+ (Slurm job $SLURM_JOB_ID)}" >> results/phase_r/COMMANDS.md
}
validate_lanes() {
  $PY - <<'PYEOF'
import glob, json, sys
sys.path.insert(0, "src")
from r_common import shard_conflicts
bad, tags = 0, {}
for f in sorted(glob.glob("script/lanes_*.json")):
    try:
        c = json.load(open(f))
    except ValueError as e:
        print(f"INVALID {f}: {e}"); bad += f.startswith("script/lanes_or"); continue
    if isinstance(c, list):
        c = {"lanes": c}
    for L in c.get("lanes", []):
        if L.get("tag") in tags and f.startswith("script/lanes_or"):
            print(f"INVALID {f}: duplicate tag {L['tag']} (also in {tags[L['tag']]})"); bad += 1
        tags.setdefault(L.get("tag"), f)
rl = []
for f in sorted(glob.glob("script/lanes_or*.json")):
    c = json.load(open(f))
    if any(k in c for k in ("cap", "holders", "max_launch", "group_caps")):
        print(f"INVALID {f}: Phase R lane files must not set cap/holders/max_launch/group_caps"); bad += 1
    for L in c.get("lanes", []):
        for k in ("tag", "ngpu", "cmd"):
            if k not in L:
                print(f"INVALID {f}: lane {L.get('tag')} lacks {k}"); bad += 1
        if not str(L.get("tag", "")).startswith("phaser_"):
            print(f"INVALID {f}: tag {L.get('tag')} must start with phaser_"); bad += 1
        if L.get("prio", 5) < 3:
            print(f"INVALID {f}: {L['tag']} prio < 3 (O/P/Q validation lanes go first)"); bad += 1
        for a in L.get("after", []):
            if a not in tags:
                print(f"WARN {f}: {L['tag']} after unknown tag {a}")
        rl.append(L)
for a, b in shard_conflicts(rl):
    print(f"INVALID duplicate shard {a} / {b}"); bad += 1
print(f"[lanes] {len(rl)} Phase R lanes; invalid {bad}")
sys.exit(1 if bad else 0)
PYEOF
}
check_dispatcher() {
  if squeue -u $USER -h -o "%j %T" | grep -q "^wtgi_disp RUNNING\|^wtgi_disp PENDING"; then echo "dispatcher wtgi_disp queued/running";
  else echo "WARNING: no wtgi_disp dispatcher queued; Phase R lanes will not launch (not starting one: coordinator-owned)"; fi
  grep -c "unreadable lane file script/lanes_or" outputs/phase_i/logs/dispatch_i.out | sed 's/^/unreadable R lane-file events in dispatch_i.out: /'
  grep "launch phaser_" outputs/phase_i/logs/dispatch_i.out | tail -5
  $PY - <<'PYEOF'
import json, os
p = "outputs/phase_i/logs/dispatch_i.json"
st = json.load(open(p)) if os.path.exists(p) else {}
r = {k: v for k, v in st.items() if k.startswith("phaser_")}
print(f"dispatcher state entries for phaser_* lanes: {len(r)} {sorted(r)[:8]}")
PYEOF
}
rb() { [ -x script/phase_r_rb.sh ] || [ -f script/phase_r_rb.sh ] && bash script/phase_r_rb.sh "$@" || echo "phase_r_rb.sh $1 failed (continuing)"; }
case $CMD in
  inventory)
    log_cmd
    echo "== git"; git status --short | grep -v prob_v3 | grep "phase_r\|r_\|lanes_or" | head -30; git log --oneline -5
    echo "== queue"; squeue -u $USER -o "%i %j %T %S %N %L %b" | head -40
    echo "== dispatcher"; tail -5 outputs/phase_i/logs/dispatch_i.out; check_dispatcher
    $PY src/r_inventory.py
    ;;
  pilot)
    log_cmd
    for t in tests/test_r_common.py tests/test_r_stats.py; do $PY $t || exit 1; done
    rb test
    $PY src/r_ouro_seed.py --task dryrun
    $PY src/ra_release.py --dry
    ;;
  submit)
    log_cmd
    validate_lanes || exit 1
    check_dispatcher
    ;;
  status)
    $PY src/r_status.py
    ;;
  resume)
    log_cmd
    validate_lanes || exit 1
    $PY src/ra_release.py
    rb analyze; rb release
    check_dispatcher
    $PY src/r_status.py
    ;;
  analyze)
    log_cmd
    $PY src/r_manifest.py
    $PY src/r_inventory.py
    $PY src/r12_stats.py
    $PY src/r78_stats.py
    $PY src/ra_release.py
    rb analyze; rb release
    $PY src/r_status.py
    ;;
  report)
    bash script/phase_r.sh analyze
    log_cmd
    $PY src/r_report.py
    ;;
  *) echo "usage: $0 inventory|pilot|submit|status|resume|analyze|report"; exit 2;;
esac
