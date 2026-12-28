#!/bin/bash
# Phase I annotator lane: start local annotator NAME on GPUS, run "$SCRIPT --port P --name NAME", stop only this server.
# Usage (inside an allocation): SCRIPT='i2_residual.py --task annotate' bash script/i_annot_lane.sh NAME GPUS PORT TAG
cd /home/wxy320/ondemand/program/where-tokens-go
NAME=$1; GPUS=$2; PORT=$3; TAG=$4
L=outputs/phase_i/logs; MAIN=$L/i.log; SLOG=$L/srv_$TAG.log; rm -f $SLOG
while ! python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1])))" $PORT 2>/dev/null; do PORT=$((PORT+7)); done
[ $NAME = glm ] && export EXTRA=--no-enable-extensible-kv-cache
bash script/vllm_annotator_server.sh $NAME $GPUS $PORT > $SLOG 2>&1 &
until grep -qE "ready to accept|Application startup complete|Traceback|Error:" $SLOG; do sleep 20; done
grep -qE "ready to accept|Application startup complete" $SLOG || { echo "[i] $TAG server failed $(cat /proc/sys/kernel/hostname) $(date)" >> $MAIN; exit 1; }
echo "[i] $TAG server up $(cat /proc/sys/kernel/hostname) gpu$GPUS port $PORT $(date)" >> $MAIN
for att in 1 2 3; do
  HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src .venv/bin/python src/$SCRIPT --port $PORT --name $NAME >> $L/run_$TAG.log 2>&1
  rc=$?; echo "[i] $TAG task annotate attempt $att exit=$rc $(date)" >> $MAIN; [ $rc -eq 0 ] && break; sleep 30
done
if [ $rc -eq 0 ]; then echo "[i] $TAG all done $(date)" >> $MAIN; else echo "[i] $TAG incomplete: annotate failed $(date)" >> $MAIN; fi
pkill -u $USER -f "vllm serve.*--port $PORT( |$)"
