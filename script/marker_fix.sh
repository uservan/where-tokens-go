#!/bin/bash
# For lanes launched with the old run_v3.sh (marker written after pkill, which could kill the wrapper):
# single-task lanes whose task logged exit=0 but no "all done" marker get the marker appended.
cd /home/wxy320/ondemand/program/where-tokens-go
while true; do
  for t in $(grep -oE "^\[v3\] (fe2|fd2|f2|f3)[a-z0-9_]+ task .* exit=0" outputs/logs/v3.log | awk '{print $2}' | sort -u); do
    grep -q "\[v3\] $t all done" outputs/logs/v3.log || echo "[v3] $t all done $(date) (marker added by marker_fix.sh: task exit=0)" >> outputs/logs/v3.log
  done
  sleep 120
done
