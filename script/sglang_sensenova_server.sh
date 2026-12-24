#!/bin/bash
# SenseNova-Loop-9B on SGLang: inkling2 image + PR #47281 (sensenova_loop) overlaid via PYTHONPATH.
# Args: GPU PASSES PORT MEMFRAC
GPU=${1:-3}; PASSES=${2:-2}; PORT=${3:-30200}; MEM=${4:-0.8}
module load singularity/4.3.4
export HF_HOME=/scratch/pioneer/jobs/wxy320/huggingface
OVR=/scratch/pioneer/jobs/wxy320/containers/sglang_sensenova
SNAP=$(ls -d $HF_HOME/hub/models--sensenova--SenseNova-Loop-9B/snapshots/*/ | head -n1)
# SGLang applies --json-model-override-args via config.update() AFTER the config is built, but
# SenseNovaLoopConfig derives its execution plan in __init__, so an override does not change the
# loop count. Instead build a per-loop-count model dir: symlinked weights + edited config.json.
MDIR=/scratch/pioneer/jobs/wxy320/models/sensenova_loop_p$PASSES
mkdir -p $MDIR
for f in ${SNAP}*; do b=$(basename $f); [ "$b" = config.json ] || ln -sfn $(readlink -f $f) $MDIR/$b; done
python3 - "$SNAP" "$MDIR" "$PASSES" <<'PY'
import json, sys
snap, mdir, p = sys.argv[1], sys.argv[2], int(sys.argv[3])
c = json.load(open(snap + "config.json"))
c["loop_settings"]["eval_count"] = p
c["loop_settings"]["counts"] = [p]
json.dump(c, open(mdir + "/config.json", "w"), indent=2)
print("loop_settings", c["loop_settings"])
PY
export SINGULARITYENV_CUDA_VISIBLE_DEVICES=$GPU SINGULARITYENV_HF_HOME=$HF_HOME SINGULARITYENV_PYTHONPATH=$OVR
exec singularity exec --nv -B /scratch /scratch/pioneer/jobs/wxy320/containers/sglang_inkling2.sif \
  bash -c 'export LD_LIBRARY_PATH=/usr/local/cuda/compat:$LD_LIBRARY_PATH; exec python3 -m sglang.launch_server "$@"' _ \
  --model-path $MDIR --served-model-name sensenova_loop_p$PASSES \
  --host 127.0.0.1 --port $PORT --mem-fraction-static $MEM --random-seed 42 --context-length ${CTX:-20480}
