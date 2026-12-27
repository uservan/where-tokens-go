#!/bin/bash
# Phase G annotator lane: start annotator NAME on GPUS, run g3_audit.py, stop only this server.
# Usage (inside job): bash script/g_annot_lane.sh NAME GPUS PORT TAG
cd /home/wxy320/ondemand/program/where-tokens-go
NAME=$1; GPUS=$2; PORT=$3; TAG=$4
MAIN=outputs/logs/v3.log; LOG=outputs/logs/v3srv_$TAG.log; rm -f $LOG
while ! python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1])))" $PORT 2>/dev/null; do PORT=$((PORT+7)); done
[ $NAME = glm ] && export EXTRA=--no-enable-extensible-kv-cache
bash script/vllm_annotator_server.sh $NAME $GPUS $PORT > $LOG 2>&1 &
until grep -qE "ready to accept|Application startup complete|Traceback|Error:" $LOG; do sleep 20; done
grep -qE "ready to accept|Application startup complete" $LOG || { echo "[v3] $TAG server failed $(hostname)" >> $MAIN; exit 1; }
echo "[v3] $TAG server up $(date)" >> $MAIN
HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src .venv/bin/python src/${SCRIPT:-g3_audit.py} --port $PORT --name $NAME >> outputs/logs/v3_$TAG.log 2>&1
echo "[v3] $TAG task annotate exit=$? $(date)" >> $MAIN
echo "[v3] $TAG all done $(date)" >> $MAIN
pkill -u $USER -f "vllm serve.*--port $PORT( |$)"
