#!/bin/bash
# Phase C-expansion / D lane on one GPU: start a server at DEPTH, run each task (python args after src/),
# sequentially, with $B (backend), $PORT, $M, $P exported; stop only this server at the end.
# Usage (inside job): bash script/run_v3.sh GPU PORT MODEL DEPTH TAG "task1 args" ["task2 args" ...]
#   e.g. bash script/run_v3.sh 0 31800 tml 5 tml5a "d2_run.py --datasets math500 --nq 20 --out outputs/phase_d/d2"
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=${CTX:-36864}
GPU=$1; PORT=$2; M=$3; P=$4; TAG=$5; shift 5
MAIN=outputs/logs/v3.log; LOG=outputs/logs/v3srv_$TAG.log; rm -f $LOG
# the dispatcher's port can be taken by another process on a shared node: move to the next free one
while ! python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1])))" $PORT 2>/dev/null; do PORT=$((PORT+7)); done
case $M in
  dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 $VEXTRA > $LOG 2>&1 & B=vllm; READY="Application startup complete";;
  tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & B=sglang; READY="fired up";;
esac
until grep -qE "$READY|Traceback|RuntimeError" $LOG; do sleep 15; done
grep -q "$READY" $LOG || { echo "[v3] $TAG server failed $(hostname)" >> $MAIN; exit 1; }
echo "[v3] $TAG server up $(hostname) gpu$GPU $(date)" >> $MAIN
for T in "$@"; do
  set -- $T; S=$1; shift
  .venv/bin/python src/$S --model $M --backend $B --port $PORT --depth $P "$@" >> outputs/logs/v3_$TAG.log 2>&1
  echo "[v3] $TAG task '$S $*' exit=$? $(date)" >> $MAIN
done
echo "[v3] $TAG all done $(date)" >> $MAIN
pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"
