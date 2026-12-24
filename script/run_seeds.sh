#!/bin/bash
# Extra samples per question (seeds 1042, 2042) at 32k for the key comparisons:
# 1 pass vs the deepest validated depth (TML 5, Dory 4). One server per lane; output per seed.
# Usage (inside job): bash script/run_seeds.sh MODEL P GPU PORT
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=36864
M=$1; P=$2; GPU=$3; PORT=$4
EXP=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1; MAIN=outputs/logs/seeds.log
LOG=outputs/logs/seeds_${M}_p$P.log; rm -f $LOG
case $M in
  dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 > $LOG 2>&1 & B=vllm; READY="Application startup complete";;
  tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & B=sglang; READY="fired up";;
esac
until grep -qE "$READY|Traceback|RuntimeError" $LOG; do sleep 15; done
grep -q "$READY" $LOG || { echo "[seeds] $M p$P server failed" >> $MAIN; exit 1; }
for S in 1042 2042; do
  for J in "math500 500" "gsm8k 1319" "gpqa 198"; do set -- $J
    .venv/bin/python src/generate_sglang.py --backend $B --model $M --passes $P --dataset $1 --n $2 \
      --seed $S --max-new-tokens 32768 --port $PORT --concurrency 256 --out $EXP/seed$S >> $MAIN 2>&1
  done
done
pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"
echo "[seeds] $M p$P all done $(date)" >> $MAIN
