#!/bin/bash
# Phase R lane RB (R3-R6): analyze | dryrun | release | status | test
# Lane RA's script/phase_r.sh owns the phase-wide inventory/pilot/submit/report; this wrapper covers lane RB only.
set -e
cd "$(dirname "$0")/.."
export PYTHONPATH=src
PY=.venv/bin/python
case "${1:-status}" in
  analyze) $PY src/rb_report.py "${@:2}" ;;                       # R3-R6 tables + results/phase_r/*_parts/rb.*
  dryrun)  $PY src/r5_run.py --task dryrun ;;                      # R5 extension anti-join (no GPU)
  release) $PY src/rb_release.py "${@:2}" ;;                      # drop RB validity holds whose gate passed
  test)    for t in tests/test_r3.py tests/test_r4.py tests/test_r5.py tests/test_r6.py; do $PY $t; done ;;
  status)
    $PY src/rb_release.py --dry
    for t in phaser_b_r5_ouro_dev phaser_b_r5_ouro_blind; do
      if grep -q "\[i\] $t all done" outputs/phase_i/logs/i.log 2>/dev/null; then echo "$t done"; else echo "$t not done"; fi
    done
    wc -l outputs/phase_r/rb/r5_spans_*.jsonl 2>/dev/null || echo "no R5 extension rows yet"
    ;;
  *) echo "usage: $0 analyze|dryrun|release|status|test"; exit 2 ;;
esac
