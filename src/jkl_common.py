"""Phases J-L shared constants, keys, ledger and loaders (see docs/phase-jkl-experiments.md).

Private outputs (token ids, trajectories, activations, raw prompts) under outputs/phase_jkl/; committed aggregates under
results/phase_jkl/. Keys: sha([CFG, lane, model, revision, dataset, qid, order, writer, reader, seed, cut, site, arm,
config]) - runners skip keys already written; partial lines (walltime kill) are ignored, so restarts are idempotent.
The shard ledger (outputs/phase_jkl/ledger.jsonl) records every attempt (start / done / error / quarantine) under an
flock, so concurrent workers never interleave lines.
"""
import contextlib
import fcntl
import hashlib
import json
import os
import socket
import time

CFG = "phase-jkl-v1"
OUT = "outputs/phase_jkl"
RES = "results/phase_jkl"
GEN = f"{OUT}/gen"
MAN = f"{OUT}/manifest"
LEDGER = f"{OUT}/ledger.jsonl"
LET = "ABCDEFGHIJ"
SEEDS = (12101, 12102, 12103)           # writer seed 12101; suffix seeds 12102 / 12103
SD = {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 4)}
DEPTHS_ALL = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
REV = {"tml": "thinkingmachines/TML-d24-varloop-research", "dory": "nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16",
       "ouro": "ByteDance/Ouro-2.6B-Thinking@f1edd81e7ac41355db670500ceaf204e0f73af68"}
HEADER = {"tml": "<|message_model|><|content_thinking|>", "dory": "", "ouro": ""}
CLOSE = {"tml": "<|end_message|><|message_model|><|content_text|>", "dory": "</think>", "ouro": "</think>"}
END = {"tml": "<|end_message|>", "dory": "</think>", "ouro": "</think>"}
CUE = "\\boxed{"
# J0 file of the runtime the J1-HF / K / L2 lanes actually use (Dory fp32: bf16 failed narrowly; TML bf16: fake-quant
# did not help; Ouro fp32: exploratory replication, never pooled, never in the Holm family)
J0_RUNTIME = {"tml": "tml", "dory": "dory_fp32", "ouro": "ouro_fp32"}
EXPLORATORY = {"ouro"}
L1_CUTS = (128, 512, 2048)
L1_MAIN_CUT = 512
L1_SUFFIX = 4096
L1_BUDGETS = (640, 768, 1024, 1536, 2560, 4608)
L1_PRIMARY_BUDGET = 1024
WRITER_CAP = 16384
L2_CAP = 2048


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def h256(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def key(**kw):
    f = ("lane", "model", "dataset", "qid", "order", "writer", "reader", "seed", "cut", "site", "arm", "config")
    return sha([CFG, REV.get(kw.get("model"))] + [kw.get(k) for k in f])


def gen_seed(*parts):
    return int(sha([CFG, *parts])[:7], 16)


def load_jsonl(path):
    rows = []
    if os.path.exists(path):
        for l in open(path):
            try:
                rows.append(json.loads(l))
            except json.JSONDecodeError:
                pass
    return rows


def wjsonl(path, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def wcsv(path, rows):
    import csv
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as fh:
        if rows:
            w = csv.DictWriter(fh, cols)
            w.writeheader()
            w.writerows(rows)
    os.replace(tmp, path)


@contextlib.contextmanager
def locked(path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def append_jsonl(path, rows):
    """Append rows atomically w.r.t. other writers of the same file (flock); flush + fsync."""
    if not rows:
        return
    with locked(path):
        with open(path, "a") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())


def ledger(event, lane, **kw):
    """Shard ledger entry. event: start | done | error | retry | quarantine | oom_halve."""
    rec = dict(t=time.strftime("%Y-%m-%dT%H:%M:%S"), event=event, lane=lane, host=socket.gethostname(),
               job=os.environ.get("SLURM_JOB_ID"), cfg=CFG, **kw)
    append_jsonl(LEDGER, [rec])


def done_keys(path):
    return {r["key"] for r in load_jsonl(path) if "key" in r}
