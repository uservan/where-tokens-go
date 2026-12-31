#!/bin/bash
# Phase N1 copy of run_i.sh (adds model "tmlhook": the SGLang TML server with the N1 native hook plugin). Phase I lane on one GPU: start a server at DEPTH, run each task (python args after src/) sequentially with
# --model/--backend/--port/--depth; each task is retried twice on a nonzero exit (runners resume by key);
# GPU memory is sampled every 60 s; stop only this lane's server at the end.
# Usage (inside a Slurm allocation): bash script/run_i.sh GPU PORT MODEL DEPTH TAG "task1 args" ["task2 args" ...]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=${CTX:-36864} HF_HUB_OFFLINE=1 HF_DATASETS_OFFLINE=1
GPU=$1; PORT=$2; M=$3; P=$4; TAG=$5; shift 5
L=outputs/phase_i/logs; mkdir -p $L
MAIN=$L/i.log; SLOG=$L/srv_$TAG.log; rm -f $SLOG
H=$(cat /proc/sys/kernel/hostname)
while ! python3 -c "import socket,sys; s=socket.socket(); s.bind(('127.0.0.1', int(sys.argv[1])))" $PORT 2>/dev/null; do PORT=$((PORT+7)); done
(while true; do nvidia-smi -i $GPU --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader >> $L/gpu_$TAG.csv 2>/dev/null; sleep 60; done) &
MON=$!
case $M in
  dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 --max-logprobs 4096 $VEXTRA > $SLOG 2>&1 & B=vllm; READY="Application startup complete";;
  tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $SLOG 2>&1 & B=sglang; READY="fired up";;
  tmlhook) bash script/sglang_tml_server_n1.sh $GPU $P $PORT 0.8 $PWD/outputs/phase_n/n1/sgl/$TAG > $SLOG 2>&1 & B=sglang; READY="fired up"; M=tml;;
esac
SPID=$!
until grep -qE "$READY|Traceback|RuntimeError|error:" $SLOG || ! kill -0 $SPID 2>/dev/null; do sleep 15; done
grep -q "$READY" $SLOG || { echo "[i] $TAG server failed $H $(date)" >> $MAIN; kill $MON; exit 1; }
echo "[i] $TAG server up $H gpu$GPU port $PORT $(date)" >> $MAIN
NFAIL=0
for T in "$@"; do
  set -- $T; S=$1; shift
  for att in 1 2 3; do
    .venv/bin/python src/$S --model $M --backend $B --port $PORT --depth $P "$@" >> $L/run_$TAG.log 2>&1
    rc=$?
    echo "[i] $TAG task '$S $*' attempt $att exit=$rc $(date)" >> $MAIN
    [ $rc -eq 0 ] && break
    sleep 30
  done
  [ $rc -ne 0 ] && NFAIL=$((NFAIL+1))
done
# "all done" only when every task exited 0 (never mark failed work complete; the dispatcher relaunches, resume by key)
if [ $NFAIL -eq 0 ]; then echo "[i] $TAG all done $(date)" >> $MAIN; else echo "[i] $TAG incomplete: $NFAIL task(s) failed $(date)" >> $MAIN; fi
kill $MON
pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"
