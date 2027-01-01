"""Phase O / O1 shared ledger: paths, hashing, split rules, loaders (lane B).

Schema: results/phase_o/o1/LEDGER_SCHEMA.md. Consumers (lanes C, D):
    from o1_common import load_ledger
    rows = load_ledger(split="blind", kind="natural")
"""
import hashlib
import json
import os

SCHEMA_VERSION = 1
OUT = "outputs/phase_o"
MAN = f"{OUT}/manifest"
REVIEW = f"{OUT}/review"
RES = "results/phase_o"
RESMAN = f"{RES}/manifest"
RES1 = f"{RES}/o1"
P_LEDGER = f"{MAN}/o1_ledger.jsonl"
P_PILOT = f"{MAN}/o1_pilot.jsonl"
P_EXPL = f"{MAN}/o1_ledger_exploratory.jsonl"
P_FUNNEL = f"{MAN}/o1_funnel.jsonl"
P_REVIEW = f"{REVIEW}/o1_review_queue.jsonl"
P_MANIFEST = f"{RESMAN}/o1_manifest.json"
HF = "/scratch/pioneer/jobs/wxy320/huggingface/hub"
INSTR_NUM = "Solve the following problem. Put your final answer as a number in \\boxed{}."
INSTR_MC = "Answer the following multiple-choice question. Put the letter of your final answer in \\boxed{}."
LET = "ABCDEFGHIJ"
NPILOT = 8
NAT_TARGET = 200
SYN_PER_CELL = 75


def h256(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def item_hash(iid):
    return h256("o1", iid)[:16]


def split_of(group):
    """20% dev / 80% blind by group hash (problem, passage or counterfactual pair)."""
    return "dev" if int(h256("o1_split", group)[:8], 16) % 5 == 0 else "blind"


def subsets(iid):
    u = int(h256("o1_sub", iid)[:8], 16) / 2 ** 32
    return dict(sub10=u < .10, sub20=u < .20, sub25=u < .25)


def load_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path) as fh:
        return [json.loads(l) for l in fh if l.strip()]


def load_ledger(split=None, kind=None, dataset=None, exploratory=False, path=None):
    rows = load_jsonl(path or (P_EXPL if exploratory else P_LEDGER))
    return [r for r in rows if (split is None or r["split"] == split or (isinstance(split, (list, tuple, set)) and r["split"] in split))
            and (kind is None or r["kind"] == kind) and (dataset is None or r["dataset"] == dataset)]


def write_frozen(path, rows, force=False):
    if os.path.exists(path) and not force:
        raise SystemExit(f"{path} is frozen")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(path + ".tmp", path)
    return h256(open(path).read())[:16]


def o2_block(derivation, cue, statement, downstream):
    sep = "\n" if derivation else ""
    post = derivation + sep + statement
    return dict(sep=sep, pre=derivation + sep + cue, post=post, down=post + " " + downstream)
