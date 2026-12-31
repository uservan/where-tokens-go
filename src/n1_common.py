"""Phase N lane B (N1): shared constants, keys and loaders for backend repair and validation.

Private data (prompts, traces, token ids, hidden vectors) lives under outputs/phase_n/n1 and outputs/phase_n/manifest;
aggregates under results/phase_n/. Every runner appends JSON lines keyed by sha(CFG, lane, model, depth, ...) and skips
keys already written, so a relaunched lane resumes where it stopped (partial lines from a walltime kill are ignored).
"""
import hashlib
import json
import os

CFG = "phase-n1-v1"
OUT = "outputs/phase_n/n1"
MAN = "outputs/phase_n/manifest"
RES = "results/phase_n/n1"
VAL = "results/phase_n/validation_parts/n1.csv"
BACKENDS = f"{MAN}/n1_backends.json"
DEPTHS = {"tml": (1, 3, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
SD = {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 4)}
WRITER_SEED = 14191           # N1 only (N2 uses 14101-14103); per-item sampler seed derived from it
GEN_CAP = 8192
N_POOL = 160                  # generated items per model x depth; 100 prefixes are cut from them
N_PREFIX = 100
# prefix length bins in generated tokens (cut point after the prompt); 20 prefixes each
BINS = ((32, 256), (256, 1024), (1024, 2048), (2048, 4096), (4096, 8192))
PER_BIN = N_PREFIX // len(BINS)
GATE_GREEDY = 0.99
GATE_LP_MEDIAN = 0.02


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def h256(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def key(**kw):
    return sha([CFG] + [[k, kw[k]] for k in sorted(kw)])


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


def done_keys(path):
    return {r["key"] for r in load_jsonl(path) if "key" in r}


def append_jsonl(path, rows):
    import fcntl
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".lock", "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        with open(path, "a") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        fcntl.flock(lk, fcntl.LOCK_UN)


def wjson(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=1)
    os.replace(tmp, path)


def panel():
    return load_jsonl(f"{MAN}/n1_items.jsonl")


def gen_path(m, P):
    return f"{OUT}/gen/{m}_p{P}.jsonl"


def prefix_path(m, P):
    return f"{OUT}/prefixes/{m}_p{P}.jsonl"


def select_prefixes(m, P, rows):
    """Deterministic, outcome-free prefix selection from the writer traces of one model x depth: 20 per length bin.
    Bins are filled from the longest down; within a bin, items in hash order whose trace reaches the bin's lower edge;
    the cut is a hash-uniform point inside [lo, min(hi, n_gen)). One prefix per item. A bin's shortfall (too few traces
    that long) is recorded and carried to the next shorter bin, so the total stays 100 whenever the pool allows."""
    rows = sorted(rows, key=lambda r: h256("n1_pref_order", m, P, r["qid"]))
    used, out, short, carry = set(), [], {}, 0
    for lo, hi in reversed(BINS):
        got, need = 0, PER_BIN + carry
        for r in rows:
            if got >= need:
                break
            if r["qid"] in used or r["n_gen"] <= lo:
                continue
            top = min(hi, r["n_gen"])
            u = int(h256("n1_cut", m, P, r["qid"])[:8], 16) / 16 ** 8
            cut = lo + int(u * (top - lo))
            used.add(r["qid"])
            out.append(dict(qid=r["qid"], task=r.get("task"), bin=f"{lo}-{hi}", cut=cut, n_gen=r["n_gen"],
                            n_prompt=len(r["prompt_ids"]), writer_key=r["key"]))
            got += 1
        if got < PER_BIN:
            short[f"{lo}-{hi}"] = PER_BIN - got
        carry = need - got
    if carry:
        short["total"] = carry
    return out, short


def prefix_ids(gen_row, pref):
    return gen_row["prompt_ids"] + gen_row["ids"][:pref["cut"]]
