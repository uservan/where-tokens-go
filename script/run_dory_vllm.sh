#!/bin/bash
# Dory via official vLLM 0.35 (native Dory): one server per loop count; pilot (100 per dataset)
# then full sets (GSM8K 1319, MATH-500 500, GPQA 198). Resumable.
# Usage (inside job): bash script/run_dory_vllm.sh GPU PASSES PORT MEM [reuse]
#   reuse = a server for PASSES is already listening on PORT (do not start one).
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
GPU=$1; P=$2; PORT=$3; MEM=$4; REUSE=$5
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_vllm
MAIN=outputs/logs/dory_vllm.log; LOG=outputs/logs/vllm_dory_p$P.log
if [ -z "$REUSE" ]; then
  bash script/vllm_dory_server.sh $GPU $P $PORT $MEM > $LOG 2>&1 &
  until grep -qE "Application startup complete|Traceback|Error:" $LOG; do sleep 10; done
  grep -q "Application startup complete" $LOG || { echo "[dory-vllm] server p$P failed" >> $MAIN; exit 1; }
fi
grep -q "'n_recurrent_loops': $P," $LOG || { echo "[dory-vllm] p$P: server loop count mismatch" >> $MAIN; exit 1; }
for J in "gsm8k 100" "math500 100" "gpqa 100" "gsm8k 1319" "math500 500" "gpqa 198"; do set -- $J
  .venv/bin/python src/generate_sglang.py --backend vllm --model dory --passes $P --dataset $1 --n $2 \
    --port $PORT --concurrency 256 --out $OUT >> $MAIN 2>&1
done
echo "[dory-vllm] p$P all done $(date)" >> $MAIN
pkill -u $USER -f "vllm serve.*--port $PORT"
