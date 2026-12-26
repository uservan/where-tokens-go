#!/bin/bash
# F1 feature extraction in N parallel shards on a compute node's spare CPUs (CPU-only python, no model).
cd /home/wxy320/ondemand/program/where-tokens-go
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface HF_HUB_OFFLINE=1 PYTHONPATH=src TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1
N=${1:-12}
for i in $(seq 0 $((N-1))); do
  .venv/bin/python src/f1_decomp.py --shard $i --nshard $N --raw outputs/phase_d/d2 outputs/phase_d_v2/d2 outputs/phase_d_v2/d2_seeds \
    outputs/phase_d_v2/d2_smoke outputs/phase_f/d2_3seeds > outputs/logs/f1_shard$i.log 2>&1 &
done
wait
echo "[f1 shards] done $(date)" >> outputs/logs/f1_shards.log
