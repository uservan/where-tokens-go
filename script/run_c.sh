#!/bin/bash
# Phase C lane on one GPU: start the server at DEPTH, run c_run.py (score + sample), stop the server.
# Usage (inside job): bash script/run_c.sh GPU PORT MODEL DEPTH
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=${CTX:-36864}
GPU=$1; PORT=$2; M=$3; P=$4
MAIN=outputs/logs/c.log; LOG=outputs/logs/c_${M}_$P.log; rm -f $LOG
case $M in
  dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 > $LOG 2>&1 & B=vllm; READY="Application startup complete";;
  tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & B=sglang; READY="fired up";;
esac
until grep -qE "$READY|Traceback|RuntimeError" $LOG; do sleep 15; done
grep -q "$READY" $LOG || { echo "[c] $M d$P server failed $(hostname)" >> $MAIN; exit 1; }
.venv/bin/python src/c_run.py --model $M --backend $B --port $PORT --depth $P \
  --manifest ${CDIR:-outputs/prob_v2}/manifest_$M.jsonl --out ${CDIR:-outputs/prob_v2}/raw >> $MAIN 2>&1
pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"
echo "[c] $M d$P all done $(date)" >> $MAIN
