#!/bin/bash
# Regenerate only the items that hit the 16k cap, now with a 32k cap, reusing each item's original
# sampling_seed (generate_sglang.py --retry-from). Merge later: 16k records that finished + these.
# Usage (inside job): bash script/run_retry32k.sh LANE GPU
#   LANE: dory (P 1 2 4) | sn1 | sn2 (SenseNova p1/p2) | tml (P 1-5, gsm8k+math500; GPQA has a full 32k run)
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src CTX=${CTX:-34816}
LANE=$1; GPU=$2
EXP=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1
OUT=$EXP/retry32k; MAIN=outputs/logs/retry32k.log
mkdir -p $OUT

run() {  # MODEL BACKEND P PORT SRC_DIR DATASETS...
  local M=$1 B=$2 P=$3 PORT=$4 SRC=$5; shift 5
  local LOG=outputs/logs/retry32k_${M}_p$P.log; rm -f $LOG
  case $M in
    dory) bash script/vllm_dory_server.sh $GPU $P $PORT 0.85 > $LOG 2>&1 & READY="Application startup complete";;
    sensenova) bash script/sglang_sensenova_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & READY="fired up";;
    tml) bash script/sglang_tml_server.sh $GPU $P $PORT 0.8 > $LOG 2>&1 & READY="fired up";;
  esac
  until grep -qE "$READY|Traceback|RuntimeError" $LOG; do sleep 15; done
  if grep -q "$READY" $LOG; then
    for DS in "$@"; do
      local N=$(case $DS in gsm8k) echo 1319;; math500) echo 500;; gpqa) echo 198;; esac)
      .venv/bin/python src/generate_sglang.py --backend $B --model $M --passes $P --dataset $DS --n $N \
        --max-new-tokens 32768 --retry-from $SRC --port $PORT --concurrency 128 --out $OUT >> $MAIN 2>&1
    done
  else
    echo "[retry32k] $M p$P server failed" >> $MAIN
  fi
  pkill -u $USER -f "(vllm serve|sglang.launch_server).*--port $PORT( |$)"; sleep 20
  echo "[retry32k] $M p$P done $(date)" >> $MAIN
}

case $LANE in
  dory) for P in 1 2 4; do run dory vllm $P 30300 $EXP/pilot_vllm gsm8k math500 gpqa; done;;
  sn1)  run sensenova sglang 1 30311 $EXP/pilot_sglang gsm8k math500 gpqa;;
  sn2)  run sensenova sglang 2 30312 $EXP/pilot_sglang gsm8k math500 gpqa;;
  tml)  for P in 1 2 3 4 5; do run tml sglang $P 30313 $EXP/pilot_sglang gsm8k math500; done;;
esac
echo "[retry32k] lane $LANE all done $(date)" >> $MAIN
