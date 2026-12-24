#!/bin/bash
# Extra SenseNova SGLang server working through an explicit job list (to parallelize with
# run_sensenova_sglang.sh, which goes gsm8k -> math500 -> gpqa; give this one the reverse order).
# Usage: bash script/run_sensenova_sglang_jobs.sh GPU PASSES PORT MEM "gpqa 198" "math500 500" ...
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
GPU=$1; P=$2; PORT=$3; MEM=$4; shift 4
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_sglang
MAIN=outputs/logs/sensenova_sglang.log; LOG=outputs/logs/sglang_sensenova_p${P}_port$PORT.log
bash script/sglang_sensenova_server.sh $GPU $P $PORT $MEM > $LOG 2>&1 &
until grep -qE "fired up|Traceback|RuntimeError" $LOG; do sleep 15; done
grep -q "fired up" $LOG || { echo "[sensenova-sglang] server p$P port $PORT failed" >> $MAIN; exit 1; }
grep -q "'eval_count': $P," $LOG || { echo "[sensenova-sglang] p$P port $PORT: loop count mismatch" >> $MAIN; exit 1; }
for J in "$@"; do set -- $J
  .venv/bin/python src/generate_sglang.py --backend sglang --model sensenova --passes $P --dataset $1 --n $2 \
    --port $PORT --concurrency 128 --out $OUT >> $MAIN 2>&1
done
echo "[sensenova-sglang] p$P port $PORT all done $(date)" >> $MAIN
pkill -u $USER -f "sglang.launch_server.*--port $PORT"
