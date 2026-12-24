#!/bin/bash
# After the 16k TML GPQA run: rerun all of TML GPQA (5 pass counts x 198) with a 32k cap,
# so truncation at 16k does not confound the depth comparison. Separate output dir.
cd /home/wxy320/ondemand/program/where-tokens-go
until grep -q "all done" outputs/logs/tml_gpqa.log 2>/dev/null; do sleep 60; done
sleep 30
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
GPU=${1:-3}; MEM=${2:-0.75}
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_sglang_32k
PORT=30020; MAIN=outputs/logs/tml_gpqa_32k.log
for P in 1 2 3 4 5; do
  LOG=outputs/logs/sglang_gpqa32k_server_p$P.log
  bash script/sglang_tml_server.sh $GPU $P $PORT $MEM > $LOG 2>&1 &
  SPID=$!
  until grep -qE "fired up|Traceback|RuntimeError|Error" $LOG; do sleep 15; done
  if ! grep -q "fired up" $LOG; then echo "[tml-gpqa32k] server p$P failed" >> $MAIN; kill $SPID; sleep 20; continue; fi
  .venv/bin/python src/generate_sglang.py --model tml --passes $P --dataset gpqa --n 198 \
    --max-new-tokens 32768 --port $PORT --concurrency 198 --out $OUT >> $MAIN 2>&1
  kill $SPID; sleep 20
  pkill -u $USER -f "sglang.launch_server.*--port $PORT" ; sleep 10
done
echo "[tml-gpqa32k] all done $(date)" >> $MAIN
