"""Phase O lane D, O5 necessity, deletion and transfer (docs/phase-o-intermediate-results.md, O5). Shared design:

Items: lane B's frozen 25% subset (`sub25`) of fresh natural and synthetic ledger items (dev for validation, pilot for
throughput). Readers S and D (native min / max depth), fresh prefill, suffix seeds 15101 / 15102 (sampler seed keyed by
item x set x seed, shared across readers and arms), T .6 top-p .95, 2048 new tokens.

1. Canonical worked prefix (sets `nat`, `syn`; text from the ledger anchor block, identical across models and depths):
     reasoning = derivation + sep + <anchor slot> + BRIDGE          (sep = "\\n" if derivation else "")
   arms (anchor slot / derivation edit):
     intact       statement (cue + " " + value + terminator)
     deleted      (slot removed: derivation + BRIDGE)
     placeholder  masked statement (cue + " [MASK]" + terminator)
     incorrect    cue + " " + foil + terminator           natural: ledger foil; synthetic: locked.alternative (neither world)
     swap         synthetic only: cue + " " + B midpoint + terminator (paired-world donated midpoint, same rules and
                  options; its consequence is world B's answer)
     superseded   intact statement kept, one earlier derivation line of closest character length to the statement
                  (ratio within [0.5, 2]) deleted: the length-matched deletion control
   The prompt is the original question (native chat template) and the reasoning text is placed inside the native
   reasoning block (TML role header / Dory and Ouro <think>), so the model continues its own reasoning.
2. Natural trace edits (set `trace`): the O4 writer traces (seed 15100) of sub25 natural items. Eligible only when the
   solver-verified anchor value is localized: its first occurrence in the reasoning lies on a line that also shows an
   operand of the anchor expression (that line or the one before), the value does not occur in the question, the
   prefix up to that line contains no explicit answer proposal and ends before the reasoning end. The writer's final
   correctness is never used. arms: intact (through the anchor line), deleted (the anchor line removed), incorrect (the
   value replaced by the foil on that line). Text-level edits, re-encoded for every arm (intact too).
Outputs: outputs/phase_o/o5/gen/{model}_r{R}_{set}_{which}.jsonl ; aggregates results/phase_o/o5/.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2_common import HEADER, SD, has_proposal, sha  # noqa: E402,F401
from jkl_common import REV, load_jsonl  # noqa: E402,F401
from o4_common import has_answer_proposal  # noqa: E402

CFG = "phase-o5-v1"
OUT = "outputs/phase_o/o5"
GEN = f"{OUT}/gen"
RES = "results/phase_o/o5"
SEEDS = (15101, 15102)
CAP = 2048
BUDGETS = (256, 512, 1024, 2048)
PRIMARY_BUDGET = 1024
BRIDGE = "\nLet me continue.\n"
NAT_ARMS = ("intact", "deleted", "placeholder", "incorrect", "superseded")
SYN_ARMS = ("intact", "deleted", "placeholder", "incorrect", "swap", "superseded")
TRACE_ARMS = ("intact", "deleted", "incorrect")
RUNTIME = {"dory": "dory_vllm_bf16_native", "tml": "tml_sglang_bf16_native", "ouro": "ouro_hf_bf16_static_cache"}
LOG = "outputs/phase_i/logs/i.log"


def key(model, qid, set_, arm, reader, seed, writer=None):
    return sha([CFG, REV.get(model), "o5", model, qid, set_, arm, reader, seed, writer])


def gen_seed(*parts):
    return int(sha([CFG, *parts])[:7], 16)


def suffix_seed(qid, set_, s, writer=None):
    return gen_seed("o5", qid, set_, writer, s)


def out_path(m, R, set_, which):
    return f"{GEN}/{m}_r{R}_{set_}_{which}.jsonl"


def done_keys(path):
    return {r["key"] for r in load_jsonl(path) if "key" in r}


# ------------------------------------------------------------------ canonical prefixes
def _stmt(a, v):
    return f"{a['cue']} {v}{a.get('terminator') or ''}"


def superseded_edit(derivation, statement):
    """-> (edited derivation, deleted line) or (None, reason). Deletes the earlier derivation line whose character
    length is closest to the statement's (ratio within [0.5, 2]; ties -> earliest)."""
    if not derivation:
        return None, "no_derivation"
    lines = derivation.split("\n")
    L = len(statement)
    cands = [(abs(len(l) - L), i) for i, l in enumerate(lines) if l.strip() and .5 <= len(l) / max(1, L) <= 2]
    if not cands:
        return None, "no_length_matched_line"
    _, i = min(cands)
    return "\n".join(lines[:i] + lines[i + 1:]), lines[i]


def canon_text(q, arm):
    """-> (reasoning text, info) or (None, ineligibility reason)."""
    a = q["anchor"]
    if not a or a.get("cue") is None or a.get("value") is None:
        return None, "no_anchor"
    d = a.get("derivation") or ""
    sep = "\n" if d else ""
    stmt = a.get("statement") or _stmt(a, a["value"])
    info = dict(slot_value=None)
    if arm == "intact":
        t, info["slot_value"] = d + sep + stmt, a["value"]
    elif arm == "deleted":
        t = d
    elif arm == "placeholder":
        t = d + sep + (a.get("masked") or f"{a['cue']} [MASK]{a.get('terminator') or ''}")
    elif arm == "incorrect":
        v = (q.get("locked") or {}).get("alternative") if q["synthetic"] else a.get("foil")
        if v is None or str(v) == str(a["value"]):
            return None, "no_incorrect_value"
        t, info["slot_value"] = d + sep + _stmt(a, v), str(v)
    elif arm == "swap":
        if not q["synthetic"]:
            return None, "swap_synthetic_only"
        v = (q.get("cf_anchor") or {}).get("value") or (q.get("locked") or {}).get("distractor")
        if v is None or str(v) == str(a["value"]):
            return None, "no_counterfactual_midpoint"
        t, info["slot_value"] = d + sep + _stmt(a, v), str(v)
        info["consequence_gold"] = (q.get("worlds") or {}).get("B", {}).get("gold")
    elif arm == "superseded":
        d2, dl = superseded_edit(d, stmt)
        if d2 is None:
            return None, dl
        t, info["slot_value"], info["deleted_chars"] = d2 + ("\n" if d2 else "") + stmt, a["value"], len(dl)
        info["statement_chars"] = len(stmt)
    else:
        raise ValueError(arm)
    return t + BRIDGE, info


# ------------------------------------------------------------------ natural trace localization and edits
_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?![\d])")


def _nums(s):
    out = []
    for t in _NUM.findall(s or ""):
        try:
            out.append(float(t.replace(",", "")))
        except ValueError:
            pass
    return out


def _has_num(s, v):
    return any(abs(x - v) < 1e-9 for x in _nums(s))


def localize(q, reasoning):
    """-> (dict(start, end, line), None) or (None, reason). Character span of the anchor line in the writer reasoning."""
    a = q["anchor"]
    try:
        v = float(str(a.get("value")).replace(",", ""))
    except (TypeError, ValueError):
        return None, "non_numeric_anchor"
    if _has_num(q["raw"].get("question") or q["prompt_text"], v):
        return None, "value_in_question"
    ops = [x for x in _nums(a.get("expr") or "") if abs(x - v) > 1e-9]
    pos = 0
    lines = reasoning.split("\n")
    prev = ""
    for ln in lines:
        if _has_num(ln, v):
            if not ops or not any(_has_num(ln, o) or _has_num(prev, o) for o in ops):
                return None, "first_mention_without_operands"
            end = pos + len(ln)
            if has_answer_proposal(reasoning[:end]):
                return None, "answer_proposal_before_anchor"
            if end >= len(reasoning.rstrip()):
                return None, "anchor_at_reasoning_end"
            return dict(start=pos, end=end, line=ln), None
        pos += len(ln) + 1
        prev = ln
    return None, "value_not_in_trace"


def trace_text(q, reasoning, loc, arm):
    """-> edited reasoning prefix text (ends with a newline)."""
    pre, ln = reasoning[:loc["start"]], loc["line"]
    if arm == "intact":
        return pre + ln + "\n"
    if arm == "deleted":
        return pre
    if arm == "incorrect":
        v = float(str(q["anchor"]["value"]).replace(",", ""))
        foil = str(q["anchor"]["foil"])
        new = _NUM.sub(lambda m: foil if abs(float(m.group(0).replace(",", "")) - v) < 1e-9 else m.group(0), ln)
        return pre + new + "\n"
    raise ValueError(arm)


def lane_done(tag):
    return os.path.exists(LOG) and f"[i] {tag} all done" in open(LOG).read()
