"""Phase O lane D: read-only adapter from lane B's frozen O1 ledger to the item dicts used by O4 / O5.

Lane B owns the ledger (outputs/phase_o/manifest/o1_ledger*.jsonl, schema results/phase_o/o1/LEDGER_SCHEMA.md). This
module never writes it. It normalizes one record to
  qid, dataset, domain, group (cluster: passage / base problem), split (dev | blind | pilot), kind (grader), gold,
  n_options, prompt_text, note_correct, note_neutral, note_wrong, note_irrelevant, anchor_value, anchor_foil,
  eligible, rank (frozen within-dataset order), sub20 (O4 repeats), sub25 (O5 frozen 25%), source record (raw).
Field names are resolved through FIELD (first present wins) so a schema rename only touches this table.
Frozen orders (stable hash, independent of any outcome):
  rank  = lane B's order field if present, else sha256("o_order", qid) order within dataset
  sub20 = rank % 5 == 0   (20% of every dataset in every balanced block)
  sub25 = rank % 4 == 1   (25% of every dataset in every balanced block)
"""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import h256, load_jsonl  # noqa: E402

MAN = "outputs/phase_o/manifest"
LEDGER_GLOB = f"{MAN}/o1_ledger*.jsonl"
FIELD = {
    "qid": ("qid", "id", "item_id"),
    "dataset": ("dataset", "pool", "source"),
    "domain": ("domain",),
    "group": ("group", "cluster", "passage_id", "base_id"),
    "split": ("split",),
    "kind": ("kind", "grader", "answer_kind"),
    "gold": ("gold", "answer", "gold_answer"),
    "n_options": ("n_options",),
    "prompt_text": ("prompt_text", "prompt", "question_prompt"),
    "note_correct": ("note_correct", "notes.correct", "hint_correct"),
    "note_neutral": ("note_neutral", "notes.neutral", "hint_neutral"),
    "note_wrong": ("note_wrong", "notes.wrong", "hint_wrong"),
    "note_irrelevant": ("note_irrelevant", "notes.irrelevant", "hint_irrelevant"),
    "anchor_value": ("anchor_value", "anchor.value", "value"),
    "anchor_foil": ("anchor_foil", "anchor.foil", "foil"),
    "eligible": ("eligible", "primary_eligible"),
    "set": ("set", "kind_set", "family_type"),
    "order": ("rank", "order", "hash_rank"),
}
DOMAIN = {"gsm8k": "arithmetic", "asdiv": "arithmetic", "svamp": "arithmetic", "math500": "arithmetic",
          "mawps": "arithmetic", "multiarith": "arithmetic", "olympiadbench": "arithmetic", "minerva": "arithmetic",
          "logiqa": "logic", "logiqa2": "logic", "reclor": "logic", "arlsat": "logic", "bbh_logical": "logic"}


def _get(r, names):
    for n in names:
        cur, ok = r, True
        for p in n.split("."):
            if isinstance(cur, dict) and p in cur:
                cur = cur[p]
            else:
                ok = False
                break
        if ok:
            return cur
    return None


def norm(r):
    q = {k: _get(r, v) for k, v in FIELD.items()}
    q["domain"] = q["domain"] or DOMAIN.get(str(q["dataset"]).lower().split("_")[0], "other")
    q["group"] = q["group"] or q["qid"]
    q["eligible"] = True if q["eligible"] is None else bool(q["eligible"])
    q["raw"] = r
    return q


def load(paths=None):
    paths = paths or sorted(glob.glob(LEDGER_GLOB))
    out = []
    for p in paths:
        out += [norm(r) for r in load_jsonl(p)]
    return out


def order_key(q):
    o = q.get("order")
    return (0, o) if isinstance(o, (int, float)) else (1, h256("o_order", q["qid"]))


def assign_ranks(Q):
    by = {}
    for q in sorted(Q, key=order_key):
        by.setdefault(q["dataset"], []).append(q)
    for ds, L in by.items():
        for i, q in enumerate(L):
            q["rank"] = i
            q["sub20"] = i % 5 == 0
            q["sub25"] = i % 4 == 1
    return Q


def round_robin(Q, per=0):
    """Interleave datasets in frozen order; keep the first `per` per dataset (0 = all). Any prefix is balanced."""
    by = {}
    for q in sorted(Q, key=lambda q: (q["rank"], q["dataset"])):
        by.setdefault(q["dataset"], []).append(q)
    out = []
    for i in range(max(map(len, by.values())) if by else 0):
        if per and i >= per:
            break
        for ds in sorted(by):
            if i < len(by[ds]):
                out.append(by[ds][i])
    return out


def natural(which="blind", paths=None):
    """Eligible natural items of one split, with frozen ranks (ranks assigned within split and dataset)."""
    Q = [q for q in load(paths) if q["eligible"] and (q.get("set") in (None, "natural", "nat"))
         and q["split"] == which and q["note_correct"] and q["note_neutral"]]
    return assign_ranks(Q)
