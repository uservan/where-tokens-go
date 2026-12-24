#!/bin/bash
# Launch official vLLM (0.35.0, native Dory support) in singularity for Dory on one GPU.
# Args: GPU PASSES PORT MEMFRAC [extra vllm args...]
GPU=${1:-0}; PASSES=${2:-1}; PORT=${3:-30100}; MEM=${4:-0.3}; shift 4
module load singularity/4.3.4
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface
export SINGULARITYENV_CUDA_VISIBLE_DEVICES=$GPU SINGULARITYENV_HF_HOME=$HF_HOME
# Node driver is CUDA 12.8; prepend the image's forward-compat libcuda (inside the container).
exec singularity exec --nv -B /scratch /scratch/pioneer/jobs/wxy320/containers/vllm_v0350.sif \
  bash -c 'export LD_LIBRARY_PATH=/usr/local/cuda/compat:$LD_LIBRARY_PATH; exec vllm serve "$@"' _ \
  nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16 \
  --hf-overrides "{\"n_recurrent_loops\": $PASSES, \"recurrent_kv_cache_mode\": \"per_loop\"}" \
  --max-model-len ${CTX:-20480} --max-num-seqs 256 --gpu-memory-utilization $MEM \
  --host 127.0.0.1 --port $PORT --seed 42 --dtype bfloat16 "$@"
