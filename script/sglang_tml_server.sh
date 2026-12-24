#!/bin/bash
# Launch SGLang (singularity) for TML on one GPU. Args: GPU PASSES PORT MEMFRAC
GPU=${1:-2}; PASSES=${2:-3}; PORT=${3:-30000}; MEM=${4:-0.3}
module load singularity/4.3.4
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface
export SINGULARITYENV_CUDA_VISIBLE_DEVICES=$GPU SINGULARITYENV_HF_HOME=$HF_HOME
# Node driver is CUDA 12.8; the image is CUDA 13.0 -> prepend the image's forward-compat libcuda
# (must be expanded inside the container, after singularity adds its driver libs).
exec singularity exec --nv -B /scratch /scratch/pioneer/jobs/wxy320/containers/sglang_inkling2.sif \
  bash -c 'export LD_LIBRARY_PATH=/usr/local/cuda/compat:$LD_LIBRARY_PATH; exec python3 -m sglang.launch_server "$@"' _ \
  --model-path thinkingmachines/TML-d24-varloop-research \
  --inkling2-loop-num-passes $PASSES --reasoning-parser inkling --host 127.0.0.1 --port $PORT \
  --mem-fraction-static $MEM --random-seed 42
