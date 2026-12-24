#!/bin/bash
# Top up missing Dory vLLM traces for one loop count / dataset. Usage: GPU PASSES DATASET N [MEM]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src
GPU=$1; P=$2; DS=$3; N=$4; MEM=${5:-0.12}; PORT=30110; LOG=outputs/logs/vllm_dory_p${P}_topup.log
bash script/vllm_dory_server.sh $GPU $P $PORT $MEM > $LOG 2>&1 &
until grep -qE "Application startup complete|Traceback|Error:" $LOG; do sleep 10; done
grep -q "Application startup complete" $LOG || { echo server-failed; tail -n 5 $LOG; exit 1; }
.venv/bin/python src/generate_sglang.py --backend vllm --model dory --passes $P --dataset $DS --n $N --port $PORT \
  --concurrency 16 --out /scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_vllm 2>&1 | grep -v Warn | tail -n 2
pkill -u $USER -f "vllm serve.*--port $PORT"
