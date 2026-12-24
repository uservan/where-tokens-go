#!/bin/bash
# HF lanes for Dory and SenseNova (FA3 attention). Each lane runs the 100-question pilot
# (GSM8K, MATH-500) first, then continues to the full sets (GSM8K 1319, MATH-500 500).
# Resumable across files. Run inside the 4xH200 job:
#   srun --jobid=<JOB> --overlap --ntasks=1 --cpus-per-task=16 bash script/run_lanes_hf.sh
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface PYTHONPATH=src OMP_NUM_THREADS=1
OUT=/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot
mkdir -p $OUT outputs/logs
lane() { # gpu env model passes batch
  ( for N in 100 1319; do
      CUDA_VISIBLE_DEVICES=$1 $2/bin/python src/generate_hf.py --model $3 --passes $4 --batch-size $5 \
        --dataset gsm8k math500 --n $N --out $OUT >> outputs/logs/lane_$3_p$4.log 2>&1
    done ) &
}
lane 0 .venv dory 1 32
lane 0 .venv dory 2 32
lane 0 .venv dory 4 24
lane 1 envs/sensenova/.venv sensenova 1 48
lane 1 envs/sensenova/.venv sensenova 2 48
lane 3 envs/sensenova/.venv sensenova 3 48
lane 3 envs/sensenova/.venv sensenova 4 48
wait
echo "[lanes] all done $(date)" >> outputs/logs/lanes.log
