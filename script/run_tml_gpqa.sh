#!/bin/bash
# TML GPQA Diamond via SGLang, sharing a GPU with HF lanes.
# SGLang KV pool = free memory after weights - (1-MEM)*total, so MEM=0.75 leaves ~36 GB
# headroom for the HF processes already on this GPU.
# Usage: srun --jobid=<JOB> --overlap --ntasks=1 --cpus-per-task=8 bash script/run_tml_gpqa.sh [GPU] [MEM]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
GPU=${1:-3}; MEM=${2:-0.75}
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_sglang
PORT=30020; MAIN=outputs/logs/tml_gpqa.log
for P in 1 2 3 4 5; do
  LOG=outputs/logs/sglang_gpqa_server_p$P.log
  bash script/sglang_tml_server.sh $GPU $P $PORT $MEM > $LOG 2>&1 &
  SPID=$!
  until grep -qE "fired up|Traceback|RuntimeError|Error" $LOG; do sleep 15; done
  if ! grep -q "fired up" $LOG; then echo "[tml-gpqa] server p$P failed" >> $MAIN; kill $SPID; sleep 20; continue; fi
  for N in 100 198; do
    .venv/bin/python src/generate_sglang.py --model tml --passes $P --dataset gpqa --n $N \
      --port $PORT --concurrency 128 --out $OUT >> $MAIN 2>&1
  done
  kill $SPID; sleep 20
  pkill -u $USER -f "sglang.launch_server.*--port $PORT" ; sleep 10
done
echo "[tml-gpqa] all done $(date)" >> $MAIN
