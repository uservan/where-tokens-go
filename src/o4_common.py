"""Phase O lane D, O4 shared constants, items, keys, note insertion and outcome cells
(docs/phase-o-intermediate-results.md, O4).

Design (frozen before any blind outcome):
- Items: fresh natural IDs of the shared O1 ledger (lane B; outputs/phase_o/manifest/o1_ledger*.jsonl), read through
  o_ledger.natural(); one frozen correct note and one frozen neutral note per item (the same note even when a writer
  already stated the value).
- Writers S and D (native minimum / maximum depth) from the original question, no hint, seed 15100 (sampler seed keyed
  by item only, shared across depths), native template, T .6 top-p .95, cap 2048 generated tokens.
- Cut: the first 128 reasoning tokens (after the TML role header), independently of their content. A writer whose
  reasoning closed at or before the cut gets no continuation: its natural outcome is carried unchanged into every arm,
  reader and seed (closure case).
- Arms: correct note / neutral note inserted at the cut INSIDE the native reasoning block (no role reset, no new turn):
  prefix ids = prompt + writer header + writer body[:cut] + enc(NOTE_WRAP % note). sham = the same prefix with no note
  (fresh-KV replay of the writer prefix). Readers S and D, fresh prefill (fresh KV), suffix seeds 15101 / 15102 (sampler
  seed keyed by item x writer x cut x seed, shared across readers and arms: common random numbers), continuation cap
  2048 - header - cut, so the total generated budget is 2048 EXCLUDING the injected note.
- Main block: cut 128, arms correct + neutral, all blind items. sub20 (every 5th item per dataset in frozen order):
  cuts 256 and 512 with correct / neutral / sham, and the sham arm at 128.
- Outcome at budget B: correct iff finished (stop), total generated tokens (writer header + body + reader, note
  excluded) <= B and the original grader accepts the answer. Note-charged variant: total + note tokens <= B.
Keys: sha([CFG, revision, task, model, qid, writer, reader, seed, cut, arm, budget]); runners skip keys already written.
Private outputs under outputs/phase_o/o4/ ; aggregates under results/phase_o/o4/.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2_common import DEPTHS, HEADER, MID, SD, has_proposal, sha  # noqa: E402,F401
from jkl_common import REV, h256, load_jsonl  # noqa: E402,F401

CFG = "phase-o4-v1"
OUT = "outputs/phase_o/o4"
GEN = f"{OUT}/gen"
RES = "results/phase_o/o4"
WRITER_SEED = 15100
SUFFIX_SEEDS = (15101, 15102)
TOTAL = 2048                      # total generated tokens, injected note excluded
WRITER_CAP = TOTAL
MAIN_CUT = 128
SUB_CUTS = (256, 512)
MAIN_ARMS = ("correct", "neutral")
SUB_ARMS = ("correct", "neutral", "sham")
BUDGETS = (256, 512, 768, 1024, 1536, 2048)
PRIMARY_BUDGET = 1024
NOTE_WRAP = "\n\n(Unverified note: %s)\n\n"
LOG = "outputs/phase_i/logs/i.log"
RUNTIME = {"dory": "dory_vllm_bf16_native", "tml": "tml_sglang_bf16_native", "ouro": "ouro_hf_bf16_static_cache"}


_BOXED_VALUE = __import__("re").compile(r"\\boxed\{\s*(?:\(?[A-J]\)?|[^{}]*\d[^{}]*)\s*\}")


def has_answer_proposal(text):
    """Explicit candidate answer in text: N2's proposal patterns, except that a \\boxed{} is a proposal only when it
    holds a value (a digit or an option letter); empty / placeholder boxes such as \\boxed{} or \\boxed{?} that
    writers copy from the instruction are not (lane D dev finding, 2027-01-01, before blind outcomes)."""
    import n2_common as N
    if _BOXED_VALUE.search(text):
        return True
    return any(rx.search(text) for rx in N.PROPOSAL[1:])


def key(task, model, qid, writer=None, reader=None, seed=None, cut=None, arm=None, budget=None):
    return sha([CFG, REV.get(model), task, model, qid, writer, reader, seed, cut, arm, budget])


def gen_seed(*parts):
    return int(sha([CFG, *parts])[:7], 16)


def writer_seed(qid):
    return gen_seed("w", qid, WRITER_SEED)


def suffix_seed(qid, writer, cut, s):
    """Shared across readers and arms (common random numbers for every within-item contrast)."""
    return gen_seed("c", qid, writer, cut, s)


def done_keys(path):
    return {r["key"] for r in load_jsonl(path) if "key" in r}


def writer_path(m, P, which="blind"):
    return f"{GEN}/w_{which}_{m}_p{P}.jsonl"


def cont_path(m, R, which="blind"):
    return f"{GEN}/c_{which}_{m}_r{R}.jsonl"


def writers(m, P, which="blind"):
    return {r["qid"]: r for r in load_jsonl(writer_path(m, P, which)) if r.get("seed") == WRITER_SEED}


# ------------------------------------------------------------------ items
def items(which):
    import od_ledger as o_ledger
    return o_ledger.natural(which)


def block(Q, per=0, sub20=False):
    """Items in frozen balanced order (o_ledger.round_robin); first `per` per dataset (0 = all)."""
    import od_ledger as o_ledger
    Q = o_ledger.round_robin(Q, per)
    return [q for q in Q if q["sub20"]] if sub20 else Q


def plan(q, cuts, arms):
    """(cut, arm) cells scheduled for item q: the main cut 128 takes correct / neutral for every item; every other
    cut and the sham arm only on sub20."""
    out = []
    for cut in cuts:
        for arm in arms:
            if cut == MAIN_CUT and arm in MAIN_ARMS:
                out.append((cut, arm))
            elif q.get("sub20") and (cut in SUB_CUTS or cut == MAIN_CUT) and arm in SUB_ARMS:
                out.append((cut, arm))
    return out


# ------------------------------------------------------------------ note insertion
def note_text(q, arm):
    return {"correct": q["note_correct"], "neutral": q["note_neutral"]}[arm]


def note_ids(q, arm, enc):
    if arm == "sham":
        return []
    return enc(NOTE_WRAP % note_text(q, arm).strip())   # identical note block to lane C's O3 (o3_common.note_text)


def live(w, cut):
    """Reasoning still open after `cut` body tokens (strictly: the prefix never reaches the reasoning end)."""
    return w["n_reason"] - w["n_header"] > cut


def build_prefix(q, arm, w, cut, enc):
    """-> (prefix ids, info). Writer ids are reused verbatim (no re-encoding of the written prefix); the note block is
    encoded on its own and appended, so the writer tokens and the note tokens keep exact boundaries."""
    nh = w["n_header"]
    assert live(w, cut), "prefix would expose the writer's reasoning end"
    head = w["prompt_ids"] + w["ids"][:nh]
    body = w["ids"][nh:nh + cut]
    nid = note_ids(q, arm, enc)
    return head + body + nid, dict(n_body=len(body), n_note=len(nid), n_head=len(head))


def suffix_cap(w, cut):
    return TOTAL - w["n_header"] - cut


# ------------------------------------------------------------------ outcome cells (shared by stats and tests)
def cell_from_writer(w):
    """Closure case: the writer's own outcome, carried unchanged through every arm / reader / seed."""
    return dict(n_total=w["n_gen"], n_note=0, finished=w["finish"] == "stop", verdict=w["verdict"], carried=True,
                n_gen=0, out="")


def cell_from_cont(r):
    return dict(n_total=r["n_header"] + r["n_body"] + r["n_gen"], n_note=r.get("n_note", 0), finished=r["finish"] == "stop",
                verdict=r["verdict"], carried=False, n_gen=r["n_gen"], out=r.get("out") or "")


def success(c, B, charge_note=False):
    n = c["n_total"] + (c["n_note"] if charge_note else 0)
    return float(c["finished"] and n <= B and c["verdict"] == "correct")


def outcome(c, B, charge_note=False):
    n = c["n_total"] + (c["n_note"] if charge_note else 0)
    if not c["finished"] or n > B:
        return "unfinished"
    return c["verdict"]


def item_cells(q, W, C, S, D, cut, arms, seeds=SUFFIX_SEEDS):
    """W: {(qid, P): writer rec (with verdict)}; C: {(qid, writer, reader, cut, arm, seed): cont rec (with verdict)}.
    -> ({(w, R, s, arm): cell}, {w: 'live'|'closed_before_cut'}) or (None, reason) if incomplete."""
    qid = q["qid"]
    if (qid, S) not in W or (qid, D) not in W:
        return None, "missing_writer"
    cells, st = {}, {}
    for w in (S, D):
        wr = W[(qid, w)]
        lv = live(wr, cut)
        st[w] = "live" if lv else "closed_before_cut"
        for R in (S, D):
            for s in seeds:
                for arm in arms:
                    if not lv:
                        cells[(w, R, s, arm)] = cell_from_writer(wr)
                        continue
                    r = C.get((qid, w, R, cut, arm, s))
                    if r is None:
                        return None, "missing_continuation"
                    cells[(w, R, s, arm)] = cell_from_cont(r)
    return cells, st


def writer_gap(cells, S, D, arm, B, seeds=SUFFIX_SEEDS, charge_note=False):
    """G(arm) = P(success | D writer, arm) - P(success | S writer, arm), readers weighted equally (seeds averaged
    within reader)."""
    def p(w):
        return sum(success(cells[(w, R, s, arm)], B, charge_note) for R in (S, D) for s in seeds) / (2 * len(seeds))
    return p(D) - p(S)


def p_cell(cells, w, R, arm, B, seeds=SUFFIX_SEEDS, charge_note=False):
    return sum(success(cells[(w, R, s, arm)], B, charge_note) for s in seeds) / len(seeds)


def p_writer(cells, w, S, D, arm, B, seeds=SUFFIX_SEEDS, charge_note=False):
    return (p_cell(cells, w, S, arm, B, seeds, charge_note) + p_cell(cells, w, D, arm, B, seeds, charge_note)) / 2


def primary_contrast(cells, S, D, B=PRIMARY_BUDGET, charge_note=False):
    """G(neutral) - G(correct): positive = the correct note narrows the D-minus-S writer gap."""
    return writer_gap(cells, S, D, "neutral", B, charge_note=charge_note) - writer_gap(cells, S, D, "correct", B,
                                                                                         charge_note=charge_note)


def lane_done(tag):
    return os.path.exists(LOG) and f"[i] {tag} all done" in open(LOG).read()
