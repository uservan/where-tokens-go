#!/bin/bash
# SenseNova via SGLang (inkling2 image + PR #47281 overlay): one server per loop count;
# pilot (100 per dataset) then full sets. Resumable.
# Usage (inside job): bash script/run_sensenova_sglang.sh GPU PASSES PORT MEM [reuse]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
GPU=$1; P=$2; PORT=$3; MEM=$4; REUSE=$5
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_sglang
MAIN=outputs/logs/sensenova_sglang.log; LOG=outputs/logs/sglang_sensenova_p$P.log
if [ -z "$REUSE" ]; then
  bash script/sglang_sensenova_server.sh $GPU $P $PORT $MEM > $LOG 2>&1 &
  until grep -qE "fired up|Traceback|RuntimeError" $LOG; do sleep 15; done
  grep -q "fired up" $LOG || { echo "[sensenova-sglang] server p$P failed" >> $MAIN; exit 1; }
fi
grep -q "'eval_count': $P," $LOG || { echo "[sensenova-sglang] p$P: server loop count mismatch" >> $MAIN; exit 1; }
for J in "gsm8k 100" "math500 100" "gpqa 100" "gsm8k 1319" "math500 500" "gpqa 198"; do set -- $J
  .venv/bin/python src/generate_sglang.py --backend sglang --model sensenova --passes $P --dataset $1 --n $2 \
    --port $PORT --concurrency 128 --out $OUT >> $MAIN 2>&1
done
echo "[sensenova-sglang] p$P all done $(date)" >> $MAIN
pkill -u $USER -f "sglang.launch_server.*--port $PORT"
