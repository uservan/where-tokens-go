"""Phase P lane PC, P3 (CPU): solver dependency graph of the next update, exact token spans, matched controls.

docs/phase-p-kv-information-flow.md, P3. Items are the frozen O1 ledger rows (outputs/phase_o/manifest/o1_ledger.jsonl,
results/phase_o/o1/LEDGER_SCHEMA.md), read through o3_common.norm so that the prefix, value and foil are exactly the ones
O2 / lane PA / PB use:

    ids = prompt_ids(prompt_text) + HEADER + enc(derivation) + enc(sep + cue)      (pieces tokenized separately)
    candidates " " + value + terminator  vs  " " + foil + terminator                (never part of the edited history)

The next update is "state s+1" (anchor.value). Its solver dependency graph (synthetic worlds, one per family):

    family   operator parent (prompt)                            state parent (prompt or derivation)
    bool     the line "Rule s+1: if X is true then Y ..."        truth value of X (initial fact or derivation line s)
    modaff   the expression of "Step s+1: replace x by (...)"    value of x after step s (initial or line s)
    pointer  the table line "<state s> -> <state s+1>"           key after s arrows (initial or line s)
    swap     the operands of "Step s+1: swap ... box p and box q" box contents after step s (initial or line s)

Span roles: `parent` (direct parent of the next update), `earlier_result` (an earlier verified state that is not a
parent), `same_type` (an operator of another step: irrelevant same-type span), `alternative` (a span that contains the
value or foil string outside the parents, e.g. the pointer line whose left side is the foil; never a control),
`irrelevant_input` (the fixed instruction sentence: outside the graph; negative only).
Natural arithmetic (asdiv / svamp / mawps, anchor.kind arith_equation): parents are the unique grounded mentions of each
operand of anchor.expr in the question or the derivation (an earlier verified result); controls are the other number
mentions (same type). Operands that are not grounded exactly once make the item ineligible (verified dependencies
only). BBH logic anchors have no token-level dependency annotation -> ineligible (reason recorded).

Matching (frozen, outcome free): for every parent component, candidates of the same type, disjoint from every parent
token, within the same prefix; covariates visible token count, recency (tokens from the span's last token to the query
position) and baseline salience (native rollback perturbation of the span's stored K/V, p3_run --task sal). Calipers
are frozen from dev (calibrate()) and written to results/phase_p/p3/calipers.json before any blind outcome. Up to
N_CTRL control sets per unit: control set j takes the j-th nearest admissible candidate of every component.
"""
import hashlib
import json
import math
import re

N_CTRL = 5
CAL_KEYS = ("ntok", "rec", "sal")
INSTR_RE = re.compile(r"^(Solve the following problem\.|Answer the following multiple-choice question\.)[^\n]*")


def h(*x):
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ span finding
def _word(v):
    v = str(v)
    if re.fullmatch(r"-?[\d.,/]+", v):
        return re.compile(r"(?<![\d.])" + re.escape(v) + r"(?![\d]|\.\d)")
    return re.compile(r"(?<![\w])" + re.escape(v) + r"(?![\w])")


def _lines(text):
    """-> list of (start, end, line) char ranges (newline excluded)."""
    out, p = [], 0
    for ln in text.split("\n"):
        out.append((p, p + len(ln), ln))
        p += len(ln) + 1
    return out


def S(seg, a, b, text, role, typ, name=None):
    return dict(seg=seg, a=a, b=b, text=text, role=role, type=typ, name=name)


def _find_in(seg, base, text, v, lo=0, hi=None, last=False):
    hi = len(text) if hi is None else hi
    ms = [m for m in _word(v).finditer(text, lo, hi)]
    if not ms:
        return None
    m = ms[-1] if last else ms[0]
    return base + m.start(), base + m.end()


def synthetic_graph(it):
    """it: o3_common.norm item of a synthetic row (world A or B) + raw row fields `states`, `inst`.
    -> dict(components, candidates, negatives, eligible, reason)."""
    fam, s = it["family"], it["step"]
    st = [str(x) for x in it["states"]]
    prompt, deriv = it["prompt_text"], it["prefix"] or ""
    q0 = prompt.find(it["question"])
    if q0 < 0:
        return dict(eligible=False, reason="question_not_in_prompt")
    q = it["question"]
    qlines = [(a + q0, b + q0, ln) for a, b, ln in _lines(q)]
    dlines = _lines(deriv) if deriv else []
    if len(dlines) != s:
        return dict(eligible=False, reason=f"derivation_lines_{len(dlines)}_ne_step_{s}")
    if st[s + 1] != it["value"]:
        return dict(eligible=False, reason="value_ne_state")
    spans = []

    # operator lines of every step k = 1..L (1-based)
    def op_line(k):
        if fam == "bool":
            pat = re.compile(rf"^Rule {k}:\s*(.*)$")
        elif fam in ("modaff", "swap"):
            pat = re.compile(rf"^Step {k}:\s*(.*)$")
        else:
            return None
        for a, b, ln in qlines:
            mm = pat.match(ln)
            if mm:
                return a + mm.start(1), b, ln[mm.start(1):]
        return None

    ops = {}
    if fam == "pointer":
        for a, b, ln in qlines:
            mm = re.fullmatch(r"(\S+) -> (\S+)", ln)
            if mm:
                ops[mm.group(1)] = (a, b, ln)
        par_op = ops.get(st[s])
        if par_op is None or not par_op[2].endswith(" " + st[s + 1]):
            return dict(eligible=False, reason="pointer_parent_line_missing")
        for lhs, (a, b, ln) in ops.items():
            role = "parent" if lhs == st[s] else "same_type"
            spans.append(S("prompt", a, b, ln, role, "operator", "op" if role == "parent" else f"op:{lhs}"))
    else:
        for k in range(1, it["length"] + 1):
            r = op_line(k)
            if r is None:
                return dict(eligible=False, reason=f"operator_line_{k}_missing")
            a, b, txt = r
            if fam == "modaff":  # the expression "(a * x + b) mod 97" (drop "replace x by " and the period)
                mm = re.search(r"\(.*mod \d+", txt)
                if not mm:
                    return dict(eligible=False, reason="modaff_expr_missing")
                a, b, txt = a + mm.start(), a + mm.end(), mm.group(0)
            elif fam == "swap":  # the operands "box p and box q"
                mm = re.search(r"box \d+ and box \d+", txt)
                if not mm:
                    return dict(eligible=False, reason="swap_operands_missing")
                a, b, txt = a + mm.start(), a + mm.end(), mm.group(0)
            elif fam == "bool":
                txt = txt.rstrip(".")
                b = a + len(txt)
            role = "parent" if k == s + 1 else "same_type"
            spans.append(S("prompt", a, b, txt, role, "operator", "op" if role == "parent" else f"op:{k}"))

    # states: initial (in the question, before the first operator line) and derivation lines 1..s
    if fam == "swap":
        mm = re.search(r"box 1 holds the [\w ]+?(?:, box \d+ holds the [\w ]+?)*(?=\.)", q)
        if not mm:
            return dict(eligible=False, reason="swap_initial_missing")
        # initial state text is "box 1 holds the brick, box 2 holds ..." (different wording from the state string)
        init = (q0 + mm.start(), q0 + mm.end(), mm.group(0))
    else:
        opr = [(x["a"], x["b"]) for x in spans if x["type"] == "operator"]
        init = None
        for a, b, ln in qlines:  # first mention outside every operator line (pointer: after the table)
            if any(oa < b and ob > a for oa, ob in opr):
                continue
            init = _find_in("prompt", 0, prompt, st[0], a, b)
            if init:
                break
        if init is None:
            return dict(eligible=False, reason="initial_state_missing")
        init = (init[0], init[1], prompt[init[0]:init[1]])
    states = [("prompt", init[0], init[1], init[2], 0)]
    for k, (a, b, ln) in enumerate(dlines, start=1):
        r = _find_in("deriv", 0, deriv, st[k], a, b, last=True)
        if r is None:
            return dict(eligible=False, reason=f"derivation_state_{k}_missing")
        states.append(("deriv", r[0], r[1], deriv[r[0]:r[1]], k))
    for seg, a, b, txt, k in states:
        role = "parent" if k == s else "earlier_result"
        spans.append(S(seg, a, b, txt, role, "state", "state" if role == "parent" else f"state:{k}"))

    # alternatives: value / foil / locked alternative strings outside the parents (never controls)
    alts = [x for x in (it["value"], it["foil"], it.get("alternative")) if x]
    par = [x for x in spans if x["role"] == "parent"]
    for x in spans:
        if x["role"] == "parent":
            continue
        if any(_word(v).search(x["text"]) for v in alts) and fam != "bool":
            x["role"] = "alternative"
    neg = _instr(prompt)
    return dict(eligible=True, reason=None, spans=spans, negatives=neg, n_parents=len(par))


def _instr(prompt):
    mm = INSTR_RE.search(prompt)
    return [S("prompt", mm.start(), mm.end(), mm.group(0), "irrelevant_input", "instruction", "instruction")] if mm else []


NUM_RE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\d])")


def _num(x):
    try:
        return float(str(x).replace(",", ""))
    except ValueError:
        return None


def natural_graph(it):
    """natural arithmetic anchors: operands of anchor.expr grounded uniquely in question / derivation."""
    if it.get("anchor_kind") != "arith_equation" or not it.get("expr"):
        return dict(eligible=False, reason=f"no_token_dependency_annotation_{it.get('anchor_kind')}")
    prompt, deriv = it["prompt_text"], it["prefix"] or ""
    q0 = prompt.find(it["question"])
    if q0 < 0:
        return dict(eligible=False, reason="question_not_in_prompt")
    operands = [_num(x) for x in NUM_RE.findall(it["expr"])]
    if not operands or any(v is None for v in operands):
        return dict(eligible=False, reason="expr_operands_unparsed")
    mentions = []   # (seg, a, b, text, value)
    for mm in NUM_RE.finditer(it["question"]):
        mentions.append(("prompt", q0 + mm.start(), q0 + mm.end(), mm.group(0), _num(mm.group(0))))
    for a, b, ln in (_lines(deriv) if deriv else []):  # derivation results: the number after the last '='
        e = ln.rfind("=")
        if e < 0:
            continue
        mm = NUM_RE.search(ln, e)
        if mm:
            mentions.append(("deriv", a + mm.start(), a + mm.end(), mm.group(0), _num(mm.group(0))))
    spans, used = [], set()
    for j, v in enumerate(operands):
        hits = [i for i, x in enumerate(mentions) if x[4] is not None and abs(x[4] - v) < 1e-9]
        if len(hits) != 1 or hits[0] in used:
            return dict(eligible=False, reason="operand_not_uniquely_grounded")
        used.add(hits[0])
        seg, a, b, txt, _ = mentions[hits[0]]
        spans.append(S(seg, a, b, txt, "parent", "number", f"operand:{j}"))
    vals = {_num(it["value"]), _num(it["foil"])}
    for i, (seg, a, b, txt, v) in enumerate(mentions):
        if i in used:
            continue
        role = "alternative" if v in vals else ("earlier_result" if seg == "deriv" else "same_type")
        spans.append(S(seg, a, b, txt, role, "number", f"num:{i}"))
    return dict(eligible=True, reason=None, spans=spans, negatives=_instr(prompt), n_parents=len(operands))


def item_from_row(row, world="A"):
    """ledger row -> o3_common.norm item + the raw fields the graph needs."""
    from o3_common import norm
    it = norm(row, world)
    it["uid"] = it["qid"] if world in (None, "A") else f"{it['qid']}#{world}"
    a = row.get("anchor") or {}
    if world == "B" and row.get("cf_anchor"):
        a = dict(a, **row["cf_anchor"])
    it["step"] = a.get("step_index")
    it["expr"] = a.get("expr")
    it["question"] = row.get("question") if world in (None, "A") else _question_of(row, world)
    if row.get("kind") == "synthetic":
        W = (row.get("worlds") or {}).get(world or "A") or {}
        it["states"] = W.get("states")
        it["inst"] = row.get("inst")
        lk = row.get("locked") or {}
        it["alternative"] = lk.get("alternative")
    return it


def _question_of(row, world):
    """world-B question text: the world prompt minus the instruction line(s) and the options block."""
    W = (row.get("worlds") or {}).get(world) or {}
    p = W.get("prompt_text") or ""
    qa = row.get("question") or ""
    # the instruction prefix is identical across worlds; the option block too
    pa = row.get("prompt_text") or ""
    i = pa.find(qa)
    pre, post = pa[:i], pa[i + len(qa):]
    if p.startswith(pre) and p.endswith(post):
        return p[len(pre):len(p) - len(post)] if post else p[len(pre):]
    return qa


def graph(it):
    g = synthetic_graph(it) if it.get("synthetic") else natural_graph(it)
    g["uid"] = it["uid"]
    return g


# ------------------------------------------------------------------------------------------------ tokens
def char_ends(tok, ids):
    """char end offset of every token in decode(ids) and the decoded text (incremental; verified at the end)."""
    ends, text = [], ""
    for i in range(len(ids)):
        text = text + tok.decode([ids[i]], skip_special_tokens=False)
        ends.append(len(text))
    full = tok.decode(ids, skip_special_tokens=False)
    if full != text:  # multi-token characters: fall back to exact prefix decodes
        ends = [len(tok.decode(ids[:i + 1], skip_special_tokens=False)) for i in range(len(ids))]
        text = full
    return ends, text


def tok_range(ends, a, b, off=0):
    """token indices whose char range overlaps [a, b) (all subword pieces of the span)."""
    out, prev = [], 0
    for t, e in enumerate(ends):
        if prev < b and e > a:
            out.append(t + off)
        prev = e
    return out


def build(m, tok, it, hdr_ids, prompt_ids_fn, enc):
    """-> dict(ids, n_prompt, n_deriv, n_cue, seg_off, cand_ids) with the O2 piecewise tokenization."""
    P = prompt_ids_fn(it["prompt_text"])
    D = enc(it["prefix"]) if it["prefix"] else []
    C = enc(it["sep"] + it["cue"])
    term = it["term"] or ""
    return dict(P=P, H=list(hdr_ids), D=D, C=C, ids=P + list(hdr_ids) + D + C,
                cand=[enc(" " + it["value"] + term), enc(" " + it["foil"] + term)])


def map_tokens(tok, it, g, B):
    """attach token index lists (absolute positions in B['ids']) to every span; verify decoded text."""
    Pe, Ptext = char_ends(tok, B["P"])
    i0 = Ptext.find(it["prompt_text"])
    if i0 < 0 or Ptext.count(it["prompt_text"]) != 1:
        return "prompt_text_not_in_template"
    De, Dtext = char_ends(tok, B["D"]) if B["D"] else ([], "")
    if B["D"] and Dtext != it["prefix"]:
        return "derivation_decode_mismatch"
    offD = len(B["P"]) + len(B["H"])
    n = len(B["ids"])
    for x in g["spans"] + g["negatives"]:
        if x["seg"] == "prompt":
            tk = tok_range(Pe, x["a"] + i0, x["b"] + i0, 0)
            dec = Ptext[(Pe[tk[0] - 1] if tk[0] else 0):Pe[tk[-1]]] if tk else ""
        else:
            tk = tok_range(De, x["a"], x["b"], offD)
            dec = Dtext[(De[tk[0] - offD - 1] if tk[0] > offD else 0):De[tk[-1] - offD]] if tk else ""
        if not tk or x["text"] not in dec:
            return f"span_token_mismatch:{x['name']}"
        x["tok"] = tk
        x["ntok"] = len(tk)
        x["rec"] = n - 1 - tk[-1]   # distance (tokens) from the span's last token to the query position (last id)
    # parents must be pairwise disjoint and strictly historical (< n - 1); drop candidates that overlap a parent
    par = [x for x in g["spans"] if x["role"] == "parent"]
    ptok = set()
    for x in par:
        if ptok & set(x["tok"]) or max(x["tok"]) >= n - 1:
            return "parent_overlap_or_not_historical"
        ptok |= set(x["tok"])
    for x in g["spans"]:
        if x["role"] != "parent" and set(x["tok"]) & ptok:
            x["role"] = "overlap"
    return None


# ------------------------------------------------------------------------------------------------ matching
def _d(t, c, k):
    if k == "ntok":
        return abs(c["ntok"] - t["ntok"])
    if k == "rec":
        return abs(math.log((c["rec"] + 1) / (t["rec"] + 1)))
    return abs(math.log(max(c["sal"], 1e-12) / max(t["sal"], 1e-12)))


CONTROL_ROLES = ("earlier_result", "same_type")


def candidates(g, comp):
    return [x for x in g["spans"] if x["role"] in CONTROL_ROLES and x["type"] == comp["type"]]


def match(g, cal, uid, n_ctrl=N_CTRL):
    """-> list of control sets (each a list of spans aligned with the parent components) and per-component diagnostics.
    cal: {type: {ntok, rec, sal}} caliper maxima (None = no caliper for that covariate)."""
    comps = [x for x in g["spans"] if x["role"] == "parent"]
    per, diag = [], []
    for c in comps:
        cl = cal.get(c["type"], {})
        ok = []
        for x in candidates(g, c):
            ds = {k: _d(c, x, k) for k in CAL_KEYS if k != "sal" or ("sal" in x and "sal" in c)}
            if all(cl.get(k) is None or ds.get(k, 0) <= cl[k] for k in CAL_KEYS):
                sc = sum(ds[k] / max(cl.get(k) or 1.0, 1e-9) for k in ds)
                ok.append((sc, h("p3_tie", uid, x["name"]), x))
        ok.sort(key=lambda z: (z[0], z[1]))
        per.append([z[2] for z in ok])
        diag.append(dict(comp=c["name"], type=c["type"], n_cand=len(candidates(g, c)), n_ok=len(ok)))
    n = min([len(p) for p in per] + [n_ctrl]) if per else 0
    sets = [[p[j] for p in per] for j in range(n)]
    return sets, diag


def calibrate(graphs, q=0.9):
    """dev-frozen calipers per span type: for each covariate the q-quantile (over dev parent components) of the
    absolute difference to the component's nearest same-type candidate on that covariate alone (ntok rounded up to
    an integer). Outcome free."""
    import numpy as np
    by = {}
    for g in graphs:
        for c in [x for x in g["spans"] if x["role"] == "parent"]:
            cs = candidates(g, c)
            if not cs:
                continue
            for k in CAL_KEYS:
                if k == "sal" and ("sal" not in c or any("sal" not in x for x in cs)):
                    continue
                by.setdefault(c["type"], {}).setdefault(k, []).append(min(_d(c, x, k) for x in cs))
    out = {}
    for t, d in by.items():
        out[t] = {}
        for k, v in d.items():
            x = float(np.quantile(v, q))
            out[t][k] = float(math.ceil(x)) if k == "ntok" else round(x, 4)
        out[t]["n_dev_components"] = len(d.get("ntok", []))
    return out


def balance(units):
    """standardized mean differences (parent - control) of the covariates over matched pairs."""
    import numpy as np
    out = {}
    for k in CAL_KEYS:
        t, c = [], []
        for u in units:
            for cs in u["controls"]:
                for par, ctl in zip(u["parents"], cs):
                    if k in par and k in ctl:
                        f = (lambda v: math.log(v + 1)) if k == "rec" else ((lambda v: math.log(max(v, 1e-12))) if k == "sal" else float)
                        t.append(f(par[k]))
                        c.append(f(ctl[k]))
        if t:
            t, c = np.array(t), np.array(c)
            sd = np.sqrt((t.var() + c.var()) / 2) or 1.0
            out[k] = dict(smd=round(float((t.mean() - c.mean()) / sd), 4), n=len(t))
    return out
