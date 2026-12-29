"""Phase M7 shared constants, keys and paths (docs/phase-m-representation-dynamics.md, M7 + statistical lock).

Private data (prompts, ids, traces, vectors) under outputs/phase_m/; aggregates under results/phase_m/.
Keys: sha([CFG, model revision, lane, ...]) - runners skip keys already written (restart = resume).
"""
import hashlib
import json
import os

from jkl_common import REV, SD, append_jsonl, done_keys, h256, load_jsonl, locked, wcsv, wjsonl  # noqa: F401

CFG = "phase-m7-v1"
OUT = "outputs/phase_m"
RES = "results/phase_m"
MAN = f"{OUT}/manifest"
GEN = f"{OUT}/gen"
M7 = f"{OUT}/m7"
RES7 = f"{RES}/m7"
RESMAN = f"{RES}/manifest"
WRITER_SEED = 13100
ROW_SEEDS = (13101, 13102)
CAP = 2048
CAP_LONG = 4096
SYN_WRITER_CAP = 8192
NAT_WRITER_CAP = 1024          # natural sites sit at 256 reasoning tokens; the writer only needs to pass that point
NAT_CUT = 256
SYN_PER_CELL = 50
SYN_SEED0 = 800000             # Phase H ~1..400, JKL 500001.., M7 800001..
NAT_TARGET = {"logiqa2": 100, "reclor": 100, "arlsat": 100, "bbh_ld": 100}
RANDOM_DIR_SEEDS = (417001, 417002)   # fixed random-direction seeds (independent of outcomes)
ALPHAS_DOSE = (0.25, 0.5, 0.75)
ALPHAS_REVERSE = (0.5, 1.0)
LOG = "outputs/phase_i/logs/i.log"


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def key(**kw):
    return sha([CFG, REV.get(kw.get("model"))] + [kw.get(k) for k in sorted(kw)])


def gen_seed(*parts):
    return int(sha([CFG, *parts])[:7], 16)


def sub_frac(qid, salt, mod):
    """frozen hash subset: True for ~1/mod of items (independent of outcomes)."""
    return int(h256(salt, qid)[:8], 16) % mod == 0


def sub25(qid):
    return sub_frac(qid, "m7_sub25", 4)


def sub10(qid):
    return sub_frac(qid, "m7_sub10", 10)


def mid_core_layer(m):
    """middle physical core block (round down) -> absolute layer index."""
    import jkl_arch as A
    s, e = A.ARCH[m]["core"]
    return s + (e - s - 1) // 2


def panel_synth():
    return load_jsonl(f"{MAN}/m7_synth.jsonl")


def panel_natural():
    return load_jsonl(f"{MAN}/m7_natural.jsonl")


def lane_done(tag):
    return os.path.exists(LOG) and f"[i] {tag} all done" in open(LOG).read()
