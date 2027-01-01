"""Phase Q shared code (docs/phase-q-loop-accumulation.md). Lane QA: integration, Q0, Q1, Q2.

Units come only from the frozen O1 ledger (f9093b4250e423cf, commit a0cc498) through Phase O lane C's adapter
(o3_common.load_items, read-only) so that Q1 prefixes, candidates and terminators are byte-identical to O2.
Private outputs: outputs/phase_q/<lane>/..., aggregates: results/phase_q/.

Keys: sha([CFG, revision, task, model, depth, qid, world, extra]) (same recipe as Phase O, different CFG), so every
runner resumes by key through any number of allocations.
"""
import glob
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import REV, h256, load_jsonl  # noqa: E402,F401

CFG = "phase-q-v1"
OUT = "outputs/phase_q"
RES = "results/phase_q"
MAN = f"{OUT}/manifest"
LOG = "outputs/phase_i/logs/i.log"
O1_LEDGER = "outputs/phase_o/manifest/o1_ledger.jsonl"
O1_SHA = "f9093b4250e423cf"
O1_COMMIT = "a0cc498"

# native depths scored in Q1 (plan Q0: TML 1..5 where supported natively, Dory 1/2/4, Ouro 1/2/3/4; no Dory 3)
DEPTHS = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
# depths whose native scoring/generation already passed a Phase N reference gate; the rest need the Q1 gate first
N_VALIDATED = {"tml": (1, 3, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
MODELS = tuple(DEPTHS)
TOPK_STORE = 256     # next-token distribution stored at the query position (JS / entropy; tail mass kept)
TOPK_RANK = 1024     # ranks of candidate tokens at the first diverging position (beyond -> None, censored)
GATE = dict(repeat_lp_median=.02, cache_vs_uncached_median=.02, greedy_top1_agreement=.99, roundtrip_ok=1.0)


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def key(task, model, depth, qid, world=None, extra=None):
    return sha([CFG, REV.get(model), task, model, depth, qid, world, extra])


def ids_hash(ids):
    return hashlib.sha1(json.dumps(list(map(int, ids))).encode()).hexdigest()[:16]


def lane_done(tag):
    return os.path.exists(LOG) and f"[i] {tag} all done" in open(LOG).read()


def done_keys(path):
    stem = path[:-len(".jsonl")]
    out = set()
    for p in [path] + sorted(glob.glob(stem + ".s*.jsonl")):
        if os.path.exists(p):
            out |= {r["key"] for r in load_jsonl(p) if "key" in r}
    return out


def out_path(lane, kind, m, P, shard=None):
    s = "" if not shard else ".s" + shard.split("/")[0]
    d = f"{OUT}/{lane}"
    os.makedirs(d, exist_ok=True)
    return f"{d}/{kind}_{m}_d{P}{s}.jsonl"


def all_paths(lane, kind, m, P):
    base = f"{OUT}/{lane}/{kind}_{m}_d{P}.jsonl"
    return [base] * os.path.exists(base) + sorted(glob.glob(f"{OUT}/{lane}/{kind}_{m}_d{P}.s*.jsonl"))


def load_rows(lane, kind, m, P):
    """all rows of (lane, kind, model, depth), deduplicated by key (first write wins)."""
    seen, out = set(), []
    for p in all_paths(lane, kind, m, P):
        for r in load_jsonl(p):
            if r.get("key") in seen:
                continue
            seen.add(r.get("key"))
            out.append(r)
    return out


def in_shard(qid, shard):
    if not shard:
        return True
    i, n = map(int, shard.split("/"))
    return int(h256("q_shard", qid)[:8], 16) % n == i


def file_sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def unit_id(qid, world):
    return qid if world in (None, "A") else f"{qid}#{world}"


def final_interval(m, validated=None):
    """predeclared final native interval (CONTRACT.md): the last two native depths that passed their scoring gate."""
    ds = [d for d in DEPTHS[m] if validated is None or d in validated]
    return (ds[-2], ds[-1]) if len(ds) >= 2 else None


def gate_path(m, P):
    return f"{OUT}/q1/gate_{m}_d{P}.json"


def gate_ok(m, P):
    p = gate_path(m, P)
    if not os.path.exists(p):
        return None
    return bool(json.load(open(p)).get("pass"))


def p0_gate(m, P):
    """Phase P0 intervention/hook gate for backend m at depth P (results/phase_p/validation_parts/pa.csv, read-only).
    -> True / False / None (not yet published). A row counts when metric is a gate summary for this model/depth."""
    import csv
    p = "results/phase_p/validation_parts/pa.csv"
    if not os.path.exists(p):
        return None
    ok = None
    for r in csv.DictReader(open(p)):
        if r.get("model") != m or str(r.get("depth")) != str(P):
            continue
        if r.get("metric") in ("gate_all", "p0_gate", "gate"):
            v = str(r.get("passes")).lower() == "true"
            ok = v if ok is None else (ok and v)
    return ok
