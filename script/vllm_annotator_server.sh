#!/bin/bash
# Launch an episode annotator (official vLLM 0.35 image) on given GPUs.
# Args: NAME(qwen|glm|deepseek) GPUS(e.g. 0,1,2,3) PORT
# Flags follow the model cards / recipes.vllm.ai; --language-model-only skips vision encoders (text-only use).
NAME=$1; GPUS=$2; PORT=$3
NG=$(echo $GPUS | tr ',' '\n' | wc -l)
module load singularity/4.3.4
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface
export SINGULARITYENV_NOCOMPAT=$NOCOMPAT SINGULARITYENV_CUDA_VISIBLE_DEVICES=$GPUS SINGULARITYENV_HF_HOME=$HF_HOME
export SINGULARITYENV_VLLM_ENGINE_READY_TIMEOUT_S=3600 SINGULARITYENV_VLLM_USE_RUST_FRONTEND=1
COMMON="--host 127.0.0.1 --port $PORT --tensor-parallel-size $NG --max-model-len 65536 --seed 0 --language-model-only --enable-prefix-caching ${EXTRA}"
case $NAME in
  qwen) ARGS="Qwen/Qwen3.6-35B-A3B --reasoning-parser qwen3 --gpu-memory-utilization 0.85";;
  glm) ARGS="zai-org/GLM-5.3-Flash --tokenizer-mode glm5_next --reasoning-parser glm47 --disable-flashinfer-autotune --gpu-memory-utilization 0.9";;
  deepseek) ARGS="deepseek-ai/DeepSeek-V4.1-Flash --tokenizer-mode deepseek_v41 --reasoning-parser deepseek_v41 \
    --kv-cache-dtype fp8 --max-num-seqs 128 --engram-config {\"cpu_offload\":true} --gpu-memory-utilization 0.9";;
esac
exec singularity exec --nv -B /scratch /scratch/pioneer/jobs/wxy320/containers/vllm_v0350.sif \
  bash -c '[ -z "$NOCOMPAT" ] && export LD_LIBRARY_PATH=/usr/local/cuda/compat:$LD_LIBRARY_PATH; exec vllm serve "$@"' _ $ARGS $COMMON
