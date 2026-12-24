#!/bin/bash
# Teacher-forced token logprobs; server loop count = scoring depth.
# Usage (inside job): bash script/run_tf.sh GPU PORT MODEL SCORE_PASSES
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=${CTX:-36864}
GPU=$1; PORT=$2; M=$3; P=$4; REV=$5
EXP=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1; MAIN=outputs/logs/tf.log
LOG=outputs/logs/tf_${M}_$P$REV.log; rm -f $LOG
case $M in
  dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 > $LOG 2>&1 & B=vllm; READY="Application startup complete";;
  tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & B=sglang; READY="fired up";;
esac
until grep -qE "$READY|Traceback|RuntimeError" $LOG; do sleep 15; done
grep -q "$READY" $LOG || { echo "[tf] $M ans$P server failed" >> $MAIN; exit 1; }
.venv/bin/python src/teacher_force.py --model $M --backend $B --port $PORT --score-passes $P $REV \
  --graded outputs/summary_32k/graded.jsonl outputs/summary_newds/graded.jsonl \
  --raw-dirs $EXP/merged_32k $EXP/newds --out $EXP/${TFDIR:-tf} >> $MAIN 2>&1
pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"
echo "[tf] $M ans$P all done $(date)" >> $MAIN
