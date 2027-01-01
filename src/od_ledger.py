"""Phase O lane D: read-only adapter from lane B's frozen O1 ledger (schema results/phase_o/o1/LEDGER_SCHEMA.md,
schema_version 1) to the item dicts used by O4 / O5. Never writes the ledger.

Normalized item:
  qid (= id), dataset, domain, stratum, group (bootstrap cluster = split unit), split (pilot | dev | blind), rank
  (lane B's frozen order within stratum x split; balanced blocks = ranks [0,10), [10,35), [35,85), ...), sub20 / sub25
  (lane B's frozen outcome-free subsets), kind (grader: svamp | mc), gold, n_options, prompt_text, options,
  note_correct / note_neutral / note_wrong / note_irrelevant (notes.*), anchor (dict: cue, value, foil, terminator,
  statement, masked, derivation, expr, kind, ...), anchor_value, anchor_foil, synthetic, family, length, worlds,
  locked, cf_anchor, raw (the ledger row).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import h256, load_jsonl  # noqa: E402

MAN = "outputs/phase_o/manifest"
LEDGER = f"{MAN}/o1_ledger.jsonl"


def norm(r):
    a = r.get("anchor") or {}
    notes = r.get("notes") or {}
    gr = r.get("grader") or {}
    kind = {"numeric": "svamp", "mc": "mc"}.get(gr.get("type"), r.get("grader_kind", "svamp"))
    q = dict(qid=r.get("id") or r.get("qid"), dataset=r["dataset"], domain=r.get("domain"), stratum=r.get("stratum", r["dataset"]),
             group=r.get("group") or r.get("id"), split=r["split"], rank=r.get("rank"), hash=r.get("hash"),
             sub20=bool(r.get("sub20")), sub25=bool(r.get("sub25")), kind=kind, gold=r.get("answer"),
             n_options=gr.get("n_options") if kind == "mc" else None, prompt_text=r["prompt_text"], options=r.get("options"),
             note_correct=notes.get("correct"), note_neutral=notes.get("neutral"), note_wrong=notes.get("wrong"),
             note_irrelevant=notes.get("irrelevant"), anchor=a, anchor_value=a.get("value"), anchor_foil=a.get("foil"),
             synthetic=r.get("kind") == "synthetic", family=r.get("family"), length=r.get("length"), worlds=r.get("worlds"),
             locked=r.get("locked"), cf_anchor=r.get("cf_anchor"), eligible=r.get("eligible", True), raw=r)
    if q["rank"] is None:
        q["rank"] = None
    return q


def load(paths=None):
    paths = paths or ([LEDGER] if os.path.exists(LEDGER) else [])
    if not paths:
        raise FileNotFoundError(f"O1 ledger not frozen yet: {LEDGER}")
    out = []
    for p in paths:
        if "exploratory" in p:
            continue
        out += [norm(r) for r in load_jsonl(p)]
    return out


def assign_ranks(Q):
    """Keep lane B's rank; only rows without one get a stable sha256 order within (stratum, split)."""
    by = {}
    for q in Q:
        by.setdefault((q["stratum"], q["split"]), []).append(q)
    for L in by.values():
        if all(isinstance(q["rank"], int) for q in L):
            continue
        for i, q in enumerate(sorted(L, key=lambda q: h256("o_order", q["qid"]))):
            q["rank"] = i
    return Q


def round_robin(Q, per=0):
    """Interleave strata in frozen rank order; keep ranks < `per` (0 = all). Any prefix is a balanced block."""
    by = {}
    for q in sorted(Q, key=lambda q: (q["rank"], q["stratum"])):
        by.setdefault(q["stratum"], []).append(q)
    out = []
    for i in range(max(map(len, by.values())) if by else 0):
        if per and i >= per:
            break
        for st in sorted(by):
            if i < len(by[st]):
                out.append(by[st][i])
    return out


def _ok(q):
    return q["eligible"] and q["qid"] and q["prompt_text"]


def natural(which="blind", paths=None):
    """Eligible natural items of one split (pilot | dev | blind) with both O3/O4 notes."""
    return assign_ranks([q for q in load(paths) if _ok(q) and not q["synthetic"] and q["split"] == which
                         and q["note_correct"] and q["note_neutral"]])


def synthetic(which="blind", paths=None):
    """Eligible synthetic base items (world A evaluated; worlds / cf_anchor / locked carried)."""
    return assign_ranks([q for q in load(paths) if _ok(q) and q["synthetic"] and q["split"] == which])
