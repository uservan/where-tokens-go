#!/bin/bash
# Wait until every pilot generator has exited, then launch the full-set run.
cd /home/wxy320/ondemand/program/where-tokens-go
while pgrep -u $USER -f "src/generate_hf.py .*--n 100" > /dev/null; do sleep 60; done
echo "[chain] pilot finished at $(date), starting full sets" >> outputs/logs/chain.log
bash script/run_full_hf.sh
echo "[chain] full sets finished at $(date)" >> outputs/logs/chain.log
