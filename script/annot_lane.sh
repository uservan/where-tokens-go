#!/bin/bash
# Blind C3 annotation lane: start annotator NAME on GPUS, run c_annotate over SAMPLES, stop only this server.
# Usage (inside job): bash script/annot_lane.sh NAME GPUS PORT TAG OUT "c_annotate extra args" SAMPLE...
cd /home/wxy320/ondemand/program/where-tokens-go
NAME=$1; GPUS=$2; PORT=$3; TAG=$4; OUT=$5; XA=$6; shift 6
MAIN=outputs/logs/v3.log; LOG=outputs/logs/v3srv_$TAG.log; rm -f $LOG
[ $NAME = glm ] && export EXTRA=--no-enable-extensible-kv-cache
bash script/vllm_annotator_server.sh $NAME $GPUS $PORT > $LOG 2>&1 &
until grep -qE "ready to accept|Traceback|Error:" $LOG; do sleep 20; done
grep -q "ready to accept" $LOG || { echo "[v3] $TAG server failed $(hostname)" >> $MAIN; exit 1; }
echo "[v3] $TAG server up $(date)" >> $MAIN
PYTHONPATH=src .venv/bin/python src/c_annotate.py --samples "$@" --port $PORT --name $NAME --out $OUT $XA >> outputs/logs/v3_$TAG.log 2>&1
echo "[v3] $TAG task annotate exit=$? $(date)" >> $MAIN
pkill -u $USER -f "vllm serve.*--port $PORT( |$)"
echo "[v3] $TAG all done $(date)" >> $MAIN
