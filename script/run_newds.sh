#!/bin/bash
# New datasets at 32k: MMLU-Pro (1000, stratified), OlympiadBench (674), AIME 24+25 (60 x 8 seeds).
# Seed 42 for everything first, then AIME extra seeds. Output exp1/newds (seeds coexist in one file).
# Usage (inside job): bash script/run_newds.sh GPU PORT MODEL:P [MODEL:P ...]
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=${CTX:-36864}
GPU=$1; PORT=$2; shift 2
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/newds; MAIN=outputs/logs/newds.log
mkdir -p $OUT
for MP in "$@"; do
  M=${MP%:*}; P=${MP#*:}
  LOG=outputs/logs/newds_${M}_p$P.log; rm -f $LOG
  case $M in
    dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 > $LOG 2>&1 & B=vllm; READY="Application startup complete";;
    sensenova) bash script/sglang_sensenova_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & B=sglang; READY="fired up";;
    tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & B=sglang; READY="fired up";;
  esac
  until grep -qE "$READY|Traceback|RuntimeError" $LOG; do sleep 15; done
  if grep -q "$READY" $LOG; then
    for J in "mmlupro 1000 42" "olympiad 674 42" "aime 60 42" "aime 60 1042" "aime 60 2042" "aime 60 3042" \
             "aime 60 4042" "aime 60 5042" "aime 60 6042" "aime 60 7042"; do set -- $J
      .venv/bin/python src/generate_sglang.py --backend $B --model $M --passes $P --dataset $1 --n $2 --seed $3 \
        --max-new-tokens 32768 --port $PORT --concurrency 256 --out $OUT >> $MAIN 2>&1
    done
  else
    echo "[newds] $M p$P server failed" >> $MAIN
  fi
  pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"; sleep 20
  echo "[newds] $M p$P done $(date)" >> $MAIN
done
echo "[newds] lane $* all done $(date)" >> $MAIN
