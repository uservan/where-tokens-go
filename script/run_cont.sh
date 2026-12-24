#!/bin/bash
# Shared-prefix continuation; server loop count = continuation depth.
# Usage (inside job): bash script/run_cont.sh GPU PORT MODEL PASSES [WAIT_PATTERN_IN_force.log]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=${CTX:-36864}
GPU=$1; PORT=$2; M=$3; P=$4
[ -n "$5" ] && until grep -q "$5" outputs/logs/force.log; do sleep 60; done
EXP=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1; MAIN=outputs/logs/cont.log
LOG=outputs/logs/cont_${M}_p$P.log; rm -f $LOG
case $M in
  dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 > $LOG 2>&1 & B=vllm; READY="Application startup complete";;
  tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & B=sglang; READY="fired up";;
esac
until grep -qE "$READY|Traceback|RuntimeError" $LOG; do sleep 15; done
grep -q "$READY" $LOG || { echo "[cont] $M p$P server failed" >> $MAIN; exit 1; }
.venv/bin/python src/continue_from.py --model $M --backend $B --port $PORT --passes $P \
  --graded outputs/summary_32k/graded.jsonl outputs/summary_newds/graded.jsonl \
  --raw-dirs $EXP/merged_32k $EXP/newds --out $EXP/cont >> $MAIN 2>&1
pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"
echo "[cont] $M p$P all done $(date)" >> $MAIN
