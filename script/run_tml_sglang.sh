#!/bin/bash
# TML via SGLang on one GPU: one server per loop setting; pilot (n=100) then full sets.
# Usage (inside job): srun --jobid=<JOB> --overlap --ntasks=1 --cpus-per-task=8 bash script/run_tml_sglang.sh [GPU] [PASSES...]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
GPU=${1:-2}; shift; PASSES=${@:-1 2 3 4 5}
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_sglang
PORT=30010
for P in $PASSES; do
  LOG=outputs/logs/sglang_server_p$P.log
  bash script/sglang_tml_server.sh $GPU $P $PORT 0.85 > $LOG 2>&1 &
  SPID=$!
  until grep -qE "fired up|Traceback|RuntimeError" $LOG; do sleep 15; done
  if ! grep -q "fired up" $LOG; then echo "[tml-sglang] server p$P failed" >> outputs/logs/tml_sglang.log; kill $SPID; continue; fi
  for N in 100 1319; do
    .venv/bin/python src/generate_sglang.py --model tml --passes $P --dataset gsm8k math500 --n $N \
      --port $PORT --concurrency 192 --out $OUT >> outputs/logs/tml_sglang.log 2>&1
  done
  kill $SPID; sleep 20
  pkill -u $USER -f "sglang.launch_server.*--port $PORT" ; sleep 10
done
echo "[tml-sglang] all done $(date)" >> outputs/logs/tml_sglang.log
