#!/bin/bash
# F1 blinded audit lane: Qwen3.6-35B annotator on GPUS, label the frozen audit sample, stop only this server.
cd /home/wxy320/ondemand/program/where-tokens-go
GPUS=$1; PORT=$2; TAG=f1audit; MAIN=outputs/logs/v3.log; LOG=outputs/logs/v3srv_$TAG.log; rm -f $LOG
while ! python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1])))" $PORT 2>/dev/null; do PORT=$((PORT+7)); done
bash script/vllm_annotator_server.sh qwen $GPUS $PORT > $LOG 2>&1 &
until grep -qE "ready to accept|Application startup complete|Traceback|Error:" $LOG; do sleep 20; done
grep -qE "ready to accept|Application startup complete" $LOG || { echo "[v3] $TAG server failed $(hostname)" >> $MAIN; exit 1; }
echo "[v3] $TAG server up $(date)" >> $MAIN
HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src .venv/bin/python src/f1_audit.py --port $PORT --name qwen >> outputs/logs/v3_$TAG.log 2>&1
echo "[v3] $TAG task annotate exit=$? $(date)" >> $MAIN
echo "[v3] $TAG all done $(date)" >> $MAIN
pkill -u $USER -f "vllm serve.*--port $PORT( |$)"
