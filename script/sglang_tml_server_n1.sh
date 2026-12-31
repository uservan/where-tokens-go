#!/bin/bash
# Phase N1: SGLang TML server WITH the N1 native hook plugin (src/n1_sgl_plugin.py, loaded through --forward-hooks).
# Eager decode (hooks never run under CUDA-graph replay) and no radix cache (edited KV must never be shared).
# Args: GPU PASSES PORT MEMFRAC DIR
GPU=${1:-0}; PASSES=${2:-3}; PORT=${3:-30000}; MEM=${4:-0.3}; DIR=${5:-/tmp/n1_sgl}
module load singularity/4.3.4
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface
mkdir -p $DIR/pyplugin && cp src/n1_sgl_plugin.py $DIR/pyplugin/
export SINGULARITYENV_CUDA_VISIBLE_DEVICES=$GPU SINGULARITYENV_HF_HOME=$HF_HOME SINGULARITYENV_N1_SGL_DIR=$DIR
export SINGULARITYENV_PYTHONPATH=$DIR/pyplugin
HOOKS='[{"name":"n1","target_modules":[""],"hook_factory":"n1_sgl_plugin:factory"}]'
exec singularity exec --nv -B /scratch -B /home/wxy320 /scratch/pioneer/jobs/wxy320/containers/sglang_inkling2.sif \
  bash -c 'export LD_LIBRARY_PATH=/usr/local/cuda/compat:$LD_LIBRARY_PATH; exec python3 -m sglang.launch_server "$@"' _ \
  --model-path thinkingmachines/TML-d24-varloop-research \
  --inkling2-loop-num-passes $PASSES --reasoning-parser inkling --host 127.0.0.1 --port $PORT \
  --mem-fraction-static $MEM --random-seed 42 --disable-decode-cuda-graph --disable-prefill-cuda-graph --disable-radix-cache --forward-hooks "$HOOKS"
