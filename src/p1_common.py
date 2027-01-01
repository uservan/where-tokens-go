"""Phase P lane PB shared code (P1 current computation vs historical KV; P2 key / value / query crossing).

CPU-safe (no torch at import). docs/phase-p-kv-information-flow.md sections P0, P1, P2, Analysis.

Item sets (identical prefix text and exact IDs across arms; never pooled):
  n3   discovery: Phase N3's 400 synthetic bases (n3_run.items(): 16 family x length cells x 25, hash order) and both
       paired worlds A/B. Canonical solver prefix exactly as N3 (n3_run.pieces): native wrapper + INTRO + for each
       update (mention-prefix, value, tail), each piece tokenized on its own. Pre-mention cut i (i = 1..L): history =
       everything through tail(i-1); probe = n3_run.probe(r, i) (state not yet written); candidates " " + state + DELIM.
       next = s_i (correct), wrong = the other world's s_i (length-matched foil), prev = s_{i-1} (recorded).
  o1   replication: the frozen Phase O1 ledger (outputs/phase_o/manifest/o1_ledger.jsonl, o3_common.norm) with the
       O2 pre cut exactly: ctx0 = prompt_ids + header + enc(derivation); probe = enc(sep + cue); candidates
       enc(" " + value + terminator) (correct) vs enc(" " + foil + terminator) (foil). Synthetic rows: both worlds
       (world B = cf_anchor). split pilot = excluded pilot (8 per stratum), dev, blind.

Query convention (results/phase_p/primary_parts/CONTRACT.md): the scored prefix is ids = ctx + probe (N3: canonical
history + "After step i, x ="; O1: ctx0 + sep + cue). The history ids[:-1] is prefilled natively; the query is the last
probe / cue token, fed first by every branch and computed by the D current passes from the (possibly edited) history;
candidates are scored on independent copies (p0_backend.Backend.branch). Edits touch only history slots [0, n) with
n = len(ids) - 1, on core layers; prelude / coda / self K/V are never edited. Candidates never enter an edited history.
Actual next-token JS is recorded separately on the text prefix ctx (history ctx[:-1], query ctx[-1], next token = the
real continuation: N3 first token of mention-prefix(i), O1 first token of the cue) with the same arm edits.

Arms are data (dicts) interpreted by p1_engine:
  kv  dict(kind="kv", src={pass: source pass or ("alt", pass)}, pos="all"|"question"|"reasoning", k=bool, v=bool,
           layers=None (all shared/core layers) | [layer])      K and/or V of (layer, pass) <- immutable native donor
  q   dict(kind="q", layer=l, dst=pass, src=pass)                 query of the branch at one call <- same-position query
                                                                  of pass src (post positional encoding, same layer)
Keys: sha([CFG, task, model, depth, set, qid, world, cut]).
"""
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CFG = "phase-p-pb-v1"
OUT = "outputs/phase_p/pb"
RES = "results/phase_p"
LOG = "outputs/phase_i/logs/i.log"
DELIM = "."                  # common delimiter after N3-style candidates (O1 candidates carry the ledger terminator)
SD = {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 4)}
SECONDARY_D = {"ouro": 3}    # plan: secondary Ouro 3/4 (D = 3 sweep), run after the primary grid
THINK = {"dory": "", "ouro": "<think>\n", "tml": ""}
O1_LEDGER = "outputs/phase_o/manifest/o1_ledger.jsonl"
P2_CUT = "mid"               # P2 on N3: the counterfactual mid step cut only (O1: the anchor cut)


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def h256(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def key(task, m, D, st, qid, world, cut):
    return sha([CFG, task, m, D, st, qid, world, cut])


def load_jsonl(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path) as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                try:
                    out.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass  # torn last line of a killed writer; the key is redone
    return out


def append(path, row):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")
        f.flush()
        os.fsync(f.fileno())


def done_keys(path):
    return {r["key"] for r in load_jsonl(path) if "key" in r}


def in_shard(x, shard):
    if not shard:
        return True
    i, n = map(int, shard.split("/"))
    return int(h256("pb_shard", x)[:8], 16) % n == i


def out_path(task, m, D, st, shard=None):
    s = "" if not shard else "_s" + shard.replace("/", "of")
    return f"{OUT}/{task}/{m}_d{D}_{st}{s}.jsonl"


# ------------------------------------------------------------------ geometry (from the loaded config, not constants)
def core_layers(m, n_layers, core):
    return list(range(*core))


def frozen_layers(core):
    """P2 single-call sites: first / middle / last shared (core) layer (frozen before any outcome)."""
    s, e = core
    return {"first": s, "mid": (s + e - 1) // 2, "last": e - 1}


# ------------------------------------------------------------------ arms
def p1_arms(D):
    """P1 arm table for depth D (ordered; 'native' first = the unedited D reader)."""
    A = {"native": None}
    for k in range(1, D + 1):  # k = D is the identity copy (pass p <- itself): exactness check every cut
        A[f"k{k}"] = dict(kind="kv", src={p: min(p, k) for p in range(2, D + 1)}, pos="all", k=True, v=True)
    A["prev"] = dict(kind="kv", src={p: p - 1 for p in range(2, D + 1)}, pos="all", k=True, v=True)
    A["q_only"] = dict(kind="kv", src={p: 1 for p in range(2, D + 1)}, pos="question", k=True, v=True)
    A["r_only"] = dict(kind="kv", src={p: 1 for p in range(2, D + 1)}, pos="reasoning", k=True, v=True)
    return A


def p2_arms(D, core, alt=True):
    """P2 arm table. Global crossing over every core layer at passes 2..D (history slots): K only / V only / both vs
    native (neither), donor pass 1; adjacent donor (p <- p-1); matched alternate world (same pass, other world's
    history; only when the two worlds' histories align token-for-token in length). Local single call at (layer in
    first/mid/last core, pass D): K / V / KV / Q <- pass 1, identity controls, adjacent donor (pass D-1)."""
    A = {"native": None}
    late = list(range(2, D + 1))
    for nm, kk, vv in (("K", True, False), ("V", False, True), ("KV", True, True)):
        A[f"g_{nm}1"] = dict(kind="kv", src={p: 1 for p in late}, pos="all", k=kk, v=vv)
        A[f"g_{nm}adj"] = dict(kind="kv", src={p: p - 1 for p in late}, pos="all", k=kk, v=vv)
        if alt:
            A[f"g_{nm}alt"] = dict(kind="kv", src={p: ("alt", p) for p in range(1, D + 1)}, pos="all", k=kk, v=vv)
    for site, lay in frozen_layers(core).items():
        one = lambda s: {D: s}  # noqa: E731
        for nm, kk, vv in (("K", True, False), ("V", False, True), ("KV", True, True)):
            A[f"l{site}_{nm}1"] = dict(kind="kv", src=one(1), pos="all", k=kk, v=vv, layers=[lay])
        A[f"l{site}_KVid"] = dict(kind="kv", src=one(D), pos="all", k=True, v=True, layers=[lay])
        A[f"l{site}_KVadj"] = dict(kind="kv", src=one(D - 1), pos="all", k=True, v=True, layers=[lay])
        A[f"l{site}_Q1"] = dict(kind="q", layer=lay, dst=D, src=1)
        A[f"l{site}_Qid"] = dict(kind="q", layer=lay, dst=D, src=D)
        A[f"l{site}_Qadj"] = dict(kind="q", layer=lay, dst=D, src=D - 1)
        A[f"l{site}_QK1"] = dict(kind="qk", layer=lay, dst=D, src=1)   # Q and K both from pass 1 at the same call
    return A


IDENTITY_ARMS = lambda D: [f"k{D}"]  # noqa: E731
P2_IDENTITY = ("lfirst_KVid", "lmid_KVid", "llast_KVid", "lfirst_Qid", "lmid_Qid", "llast_Qid")


# ------------------------------------------------------------------ items
def n3_items():
    from n3_run import items
    return items()


def o1_items(split=None, kind=None, path=O1_LEDGER):
    """normalized O1 items (o3_common.norm), synthetic with both worlds. split in pilot/dev/blind or None (all)."""
    from o3_common import norm
    out = []
    for r in load_jsonl(path):
        if r.get("exploratory") is not None:
            continue
        if split and r.get("split") != split:
            continue
        if kind and r.get("kind") != kind:
            continue
        it = norm(r)
        it["_row"] = r
        out.append(it)
        if r.get("kind") == "synthetic" and r.get("cf_anchor"):
            b = norm(r, "B")
            b["_row"] = r
            out.append(b)
    return out


def rule_span(question, family, step, prev):
    """char span (lo, hi) of the question line that defines update `step` (1-based); None if not found."""
    if family in ("modaff", "swap"):
        pat = rf"(?m)^Step {step}:[^\n]*"
    elif family == "bool":
        pat = rf"(?m)^Rule {step}:[^\n]*"
    elif family == "pointer":
        pat = rf"(?m)^{re.escape(str(prev))} ->[^\n]*"
    else:
        return None
    mt = re.search(pat, question)
    return (mt.start(), mt.end()) if mt else None


def tok_span(offsets, lo, hi, base=0):
    """token indices (+ base) whose char span overlaps [lo, hi)."""
    return [base + t for t, (a, b) in enumerate(offsets) if b > lo and a < hi and b > a]


class Builder:
    """Builds cut specs (ids, spans, candidates, dependency positions) with one tokenizer."""

    def __init__(self, m, tok):
        self.m, self.tok = m, tok

    def enc(self, s):
        return self.tok(s, add_special_tokens=False)["input_ids"]

    def enc_off(self, s):
        e = self.tok(s, add_special_tokens=False, return_offsets_mapping=True)
        return e["input_ids"], e["offset_mapping"]

    def template(self, prompt):
        return self.tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                            add_generation_prompt=True)

    # ---- N3 canonical (exactly n3_run.text_rows' pieces)
    def n3_text(self, r, world):
        """-> dict(head, n_prompt, pieces=[(mp_ids, v_ids, tl_ids)], states, other_states, rule spans per step)."""
        from n3_run import INTRO, pieces
        W = r["worlds"][world]
        tstr = self.template(W["prompt_text"]) + THINK[self.m]
        head, off = self.enc_off(tstr)
        assert head == self.enc(tstr)
        q0 = tstr.index(W["prompt_text"])
        intro = self.enc(INTRO)
        pcs = [(self.enc(mp), self.enc(v), self.enc(tl)) for mp, v, tl in pieces(r, world)]
        o = "B" if world == "A" else "A"
        st, ot = W["states"], r["worlds"][o]["states"]
        rules = {}
        for i in range(1, r["length"] + 1):
            sp = rule_span(W["prompt_text"], r["family"], i, st[i - 1])
            rules[i] = None if sp is None else tok_span(off, q0 + sp[0], q0 + sp[1])
        return dict(head=head, intro=intro, pcs=pcs, states=st, other=ot, rules=rules, n_prompt=len(head),
                    mp_text=[p[0] for p in pieces(r, world)])

    def n3_cut(self, r, world, i, T=None):
        """pre-mention cut of update i (1-based)."""
        from n3_run import probe
        T = T or self.n3_text(r, world)
        ctx = T["head"] + T["intro"]
        prev_pos = None
        for t in range(i - 1):
            mp, v, tl = T["pcs"][t]
            if t == i - 2:
                prev_pos = list(range(len(ctx) + len(mp), len(ctx) + len(mp) + len(v)))
            ctx = ctx + mp + v + tl
        S, O = T["states"], T["other"]
        cands = {"next": " " + S[i], "wrong": " " + O[i], "prev": " " + S[i - 1]}
        cid = {k: self.enc(v + DELIM) for k, v in cands.items()}
        core = {k: len(self.enc(v)) for k, v in cands.items()}
        dep = (T["rules"].get(i) or []) + (prev_pos or [])
        pr = self.enc(probe(r, i))
        return dict(ids=ctx + pr, ctx=ctx, n_prompt=T["n_prompt"], probe=pr, cands=cid, core_len=core,
                    boundary_ok={k: self.enc(probe(r, i) + v + DELIM)[-len(cid[k]):] == cid[k] for k, v in cands.items()},
                    correct="next", foil="wrong", tie={k: cands[k] == cands["next"] for k in ("wrong", "prev")},
                    next_actual=T["pcs"][i - 1][0][0], dep=dep if T["rules"].get(i) else None,
                    dep_rule=T["rules"].get(i), dep_prev=prev_pos)

    # ---- O1 (exactly o3_common.o2_branches 'pre' / 'direct')
    def o1_prompt(self, prompt):
        tstr = self.template(prompt)
        ids, off = self.enc_off(tstr)
        assert ids == self.enc(tstr)
        return ids + (self.enc(THINK[self.m]) if THINK[self.m] else []), off, tstr

    def o1_cut(self, it):
        pid, off, tstr = self.o1_prompt(it["prompt_text"])
        deriv = it["prefix"] or ""
        dids, doff = self.enc_off(deriv) if deriv else ([], [])
        ctx = pid + dids
        term = it["term"] or ""
        cue_txt = it.get("sep", " " if deriv else "") + it["cue"]
        cands = {"value": self.enc(" " + it["value"] + term), "foil": self.enc(" " + it["foil"] + term)}
        core = {"value": len(self.enc(" " + it["value"])), "foil": len(self.enc(" " + it["foil"]))}
        dep = dep_rule = dep_prev = None
        if it.get("synthetic"):
            r = it["_row"]
            W = r["worlds"][it["world"]]
            a = r["anchor"] if it["world"] == "A" else {**r["anchor"], **(r.get("cf_anchor") or {})}
            step = int(a.get("step_index", 0)) + 1
            st = W["states"]
            q0 = tstr.index(it["prompt_text"])
            sp = rule_span(it["prompt_text"], it["family"], step, st[step - 1])
            dep_rule = None if sp is None else tok_span(off, q0 + sp[0], q0 + sp[1])
            if step >= 2 and deriv:
                j = deriv.rfind(str(st[step - 1]))
                if j >= 0:
                    dep_prev = tok_span(doff, j, j + len(str(st[step - 1])), base=len(pid))
            if dep_rule:
                dep = dep_rule + (dep_prev or [])
        cue = self.enc(cue_txt)
        bnd = {k: self.enc(cue_txt + " " + it[k] + term)[-len(cands[k]):] == cands[k] for k in ("value", "foil")}
        return dict(ids=ctx + cue, ctx=ctx, n_prompt=len(pid), probe=cue, cands=cands, core_len=core, boundary_ok=bnd,
                    correct="value", foil="foil",
                    tie={"foil": it["value"] == it["foil"]}, next_actual=cue[0], dep=dep, dep_rule=dep_rule,
                    dep_prev=dep_prev)


def first_div(a, b):
    """index of the first token where id lists a and b differ (min length if one is a prefix of the other)."""
    for t in range(min(len(a), len(b))):
        if a[t] != b[t]:
            return t
    return min(len(a), len(b))


def pa_validated(m, D, path=f"{RES}/validation_parts/pa.csv"):
    """lane PA's backend validation passes for (model, depth): at least one gate row for this model/depth and no
    failing gate row. Returns (ok, reason)."""
    import csv
    if not os.path.exists(path):
        return False, "validation_parts/pa.csv missing"
    rows = list(csv.DictReader(open(path)))
    mine = [r for r in rows if r.get("model") == m and str(r.get("depth")) == str(D)
            and "gate" in (r.get("metric") or "")]
    if not mine:
        return False, f"no PA gate rows for {m} depth {D}"
    bad = [r["metric"] for r in mine if str(r.get("passes")).lower() not in ("true", "1")]
    return (not bad), ("ok" if not bad else "PA gate failing: " + ",".join(bad))
