"""Phase O lane C shared code (O2 readout, O3 note intervention); docs/phase-o-intermediate-results.md.

Items come only from the frozen O1 ledger (lane B, outputs/phase_o/manifest/o1_ledger*.jsonl). `norm()` maps one
ledger row to the internal schema below; nothing downstream reads ledger fields directly.

Internal item (o3_common.norm of a LEDGER_SCHEMA v1 row): qid (= id), base (= group, the bootstrap cluster), dataset,
domain, split, stratum, rank, sub10/sub20 (frozen ledger subsets), kind (grader mc | svamp), gold, n_options,
prompt_text, prefix (= anchor.derivation), sep, cue, value, foil, term, down, next_cue/next_term/next_value/next_foil,
notes {neutral, correct, wrong, irrelevant}, wrong_value (= foil), world (synthetic A/B), synthetic.

Sequences (ids, piecewise tokenization, identical pieces for every depth / arm):
  ctx0 = prompt_ids + HEADER[m] + enc(derivation)
  O2 pre      ctx0 + enc(sep + cue)                          | cand enc(" " + v + terminator)
     mention  pre + enc(" " + value + terminator)             | recall: + enc(RECALL + " " + cue); next: + enc(" " + next_cue)
     down     mention + enc(" " + downstream)                 | recall
     mc       ctx0 + enc(MC text, both label orders)          | cand enc(" A") / enc(" B")
  O3 arm a    ctx0 + (enc(NOTE_WRAP % notes[a]) if a != clean) -> generate <= CAP new tokens
Keys: sha([CFG, revision, task, model, depth, qid, world, arm, seed, extra]); runners skip keys already written.
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import REV, h256, load_jsonl  # noqa: E402,F401

CFG = "phase-o-c-v1"
OUT = "outputs/phase_o"
MAN = f"{OUT}/manifest"
GEN = f"{OUT}/c"
RES = "results/phase_o"
LEDGER_GLOB = f"{MAN}/o1_ledger*.jsonl"
LOG = "outputs/phase_i/logs/i.log"

DEPTHS = {"tml": (1, 3, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
SD = {m: (d[0], d[-1]) for m, d in DEPTHS.items()}
HEADER = {"tml": "<|message_model|><|content_thinking|>", "dory": "", "ouro": ""}
END = {"tml": "<|end_message|>", "dory": "</think>", "ouro": "</think>"}
RUNTIME = {"dory": "dory_vllm_bf16_native", "tml": "tml_sglang_bf16_native", "ouro": "ouro_hf_official"}

ARMS = ("clean", "neutral", "correct", "wrong", "irrelevant")
SEEDS = (15101, 15102)
CAP = 2048
EXT_CAP = 4096
BUDGETS = (256, 512, 1024, 2048)
PRIMARY_BUDGET = 1024
FAIL_COST = CAP
TEMP, TOP_P = 0.6, 0.95
BLOCK_SIZES = (10, 25, 50)         # per stratum: ranks [0,10), [10,35), [35,85); block 4 = the rest
NOTE_WRAP = "\n\n(Unverified note: %s)\n\n"
RECALL = "\nTo restate:"   # + " " + cue
NEXT = "\n"
MC_Q = "\n\nQuick check: which value completes \"%s ___\"?\nA) %s\nB) %s\nAnswer:"
MC_LABELS = (" A", " B")
SUB20_FRAC, SUB10_FRAC = 0.20, 0.10


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def key(task, model, depth, qid, world=None, arm=None, seed=None, extra=None):
    return sha([CFG, REV.get(model), task, model, depth, qid, world, arm, seed, extra])


def gen_seed(*parts):
    return int(sha([CFG, *parts])[:7], 16)


def suffix_seed(qid, world, s):
    """Sampler seed shared across arms AND readers (common random numbers for every within-question contrast)."""
    return gen_seed("o3", qid, world, s)


def frac(tag, qid):
    return int(h256(tag, qid)[:8], 16) / 2 ** 32


def done_keys(path):
    """keys already written to `path` or to any shard file of the same stem (<stem>.s<i>.jsonl)."""
    import glob
    stem = path[:-len(".jsonl")]
    out = set()
    for p in [path] + sorted(glob.glob(stem + ".s*.jsonl")):
        out |= {r["key"] for r in load_jsonl(p) if "key" in r}
    return out


def out_path(kind, m, P, shard=None):
    """per-shard output files: concurrent lanes never append to the same file."""
    s = "" if not shard else ".s" + shard.split("/")[0]
    os.makedirs(GEN, exist_ok=True)
    return f"{GEN}/{kind}_{m}_d{P}{s}.jsonl"


def all_paths(kind, m, P, gen=None):
    import glob
    g = gen or GEN
    return [f"{g}/{kind}_{m}_d{P}.jsonl"] * os.path.exists(f"{g}/{kind}_{m}_d{P}.jsonl") + sorted(glob.glob(f"{g}/{kind}_{m}_d{P}.s*.jsonl"))


def in_shard(qid, shard):
    if not shard:
        return True
    i, n = map(int, shard.split("/"))
    return int(h256("o_shard", qid)[:8], 16) % n == i


def ledger_sha(path=None):
    import glob
    ps = [path] if path else [p for p in sorted(glob.glob(LEDGER_GLOB)) if "exploratory" not in p and "pilot" not in p]
    return hashlib.sha256(b"".join(open(p, "rb").read() for p in ps)).hexdigest()[:16] if ps else None


def require_ledger(items, tag):
    if not items:
        print(f"[{tag}] REFUSED: frozen O1 ledger missing or empty ({LEDGER_GLOB})", flush=True)
        raise SystemExit(4)


def lane_done(tag):
    return os.path.exists(LOG) and f"[i] {tag} all done" in open(LOG).read()


# ------------------------------------------------------------------ ledger adapter (results/phase_o/o1/LEDGER_SCHEMA.md v1)
def _next_probe(a):
    """downstream step with its value masked -> (next_cue, next_term, next_foil). next_foil = the downstream value
    recomputed with the foil in place of the anchor value (the state a reader holding the foil would write next);
    None when it cannot be computed exactly (non-arithmetic, value absent from the step, or equal to next_value)."""
    import re
    from fractions import Fraction
    d, nv, v, f = a.get("downstream") or "", a.get("next_value"), a.get("value"), a.get("foil")
    if not d or nv is None:
        return None, None, None
    nv = str(nv)
    hits = [m for m in re.finditer(r"(?<![\d.])" + re.escape(nv) + r"(?![\d]|\.\d)", d)] if re.fullmatch(r"-?[\d.,/]+", nv) \
        else [m for m in re.finditer(r"(?<!\w)" + re.escape(nv) + r"(?!\w)", d)]
    if not hits:
        return None, None, None
    h = hits[-1]
    cue, term = d[:h.start()].rstrip(), d[h.end():]
    foil = None
    lhs = cue.rsplit("=", 1)[0] if "=" in cue else None
    if lhs is not None and f is not None and v is not None and re.search(r"(?<![\d.])" + re.escape(str(v)) + r"(?![\d]|\.\d)", lhs):
        expr = re.sub(r"(?<![\d.])" + re.escape(str(v)) + r"(?![\d]|\.\d)", "(" + str(f) + ")", lhs, count=1)
        expr = expr.replace("\u00d7", "*").replace("x", "*").replace("\u00f7", "/").replace(",", "")
        expr = re.sub(r"[^\d.+\-*/() ]", "", expr)
        try:
            val = eval(re.sub(r"(\d+(?:\.\d+)?)", r"Fraction('\1')", expr), {"__builtins__": {}}, {"Fraction": Fraction})
            if val.denominator == 1:
                foil = str(val.numerator)
            else:
                x = float(val)
                foil = f"{x:.2f}".rstrip("0").rstrip(".") if abs(x * 100 - round(x * 100)) < 1e-9 else None
        except Exception:  # noqa: BLE001
            foil = None
    if foil is None and nv.strip().lower() in ("true", "false"):   # boolean state: the foil is the negation
        foil = "false" if nv.strip().lower() == "true" else "true"
    if foil is not None and foil == nv:
        foil = None
    return cue, term, foil


def norm(r, world="A"):
    """ledger row (schema v1) -> internal item. Synthetic rows: world A uses `anchor`, world B `cf_anchor` + worlds.B."""
    syn = r.get("kind") == "synthetic"
    a = dict(r.get("anchor") or {})
    prompt, answer = r.get("prompt_text"), r.get("answer")
    if syn and world == "B":
        a = dict(a, **(r.get("cf_anchor") or {}))
        W = (r.get("worlds") or {}).get("B") or {}
        prompt, answer = W.get("prompt_text", prompt), W.get("gold", answer)   # worlds.X.gold = option letter
    gr = r.get("grader") or {}
    kind = "mc" if gr.get("type") == "mc" else "svamp"
    notes = r.get("notes") or {}
    ncue, nterm, nfoil = _next_probe(a)
    deriv = a.get("derivation") or ""
    it = dict(qid=r.get("id"), base=r.get("group") or r.get("id"), dataset=r.get("dataset"), domain=r.get("domain"),
              split=r.get("split"), stratum=r.get("stratum") or r.get("dataset"), rank=r.get("rank"), hash=r.get("hash"),
              kind=kind, gold=answer, n_options=gr.get("n_options") or (len(r["options"]) if r.get("options") else None),
              prompt_text=prompt, options=r.get("options"), prefix=deriv, sep="\n" if deriv else "", cue=a.get("cue"),
              value=None if a.get("value") is None else str(a["value"]), foil=None if a.get("foil") is None else str(a["foil"]),
              term=a.get("terminator", "."), statement=a.get("statement"), down=a.get("downstream"),
              next_cue=ncue, next_term=nterm, next_value=a.get("next_value"), next_foil=nfoil,
              next_is_final=a.get("next_is_final"), anchor_kind=a.get("kind"),
              notes={k: notes.get(k) for k in ARMS[1:]}, wrong_value=None if a.get("foil") is None else str(a["foil"]),
              world=world if syn else None, pair=r.get("group") if syn else None, family=r.get("family"),
              length=r.get("length"), synthetic=syn, eligible=r.get("exploratory") is None,
              sub10=r.get("sub10"), sub20=r.get("sub20"), difficulty=r.get("difficulty"))
    if it["sub10"] is None:
        it["sub10"] = frac("o3_sub10", it["qid"]) < SUB10_FRAC
    if it["sub20"] is None:
        it["sub20"] = frac("o2_sub20", it["qid"]) < SUB20_FRAC
    return it


def load_items(path=None, which=None, worlds=False):
    """-> internal items from the frozen ledger (exploratory rows excluded). worlds=True adds synthetic world B
    (O2 paired-world tracking); O3 uses world A only."""
    import glob
    paths = [path] if path else [p for p in sorted(glob.glob(LEDGER_GLOB)) if "exploratory" not in p and "pilot" not in p]
    out = []
    for p in paths:
        for r in load_jsonl(p):
            out.append(norm(r))
            if worlds and r.get("kind") == "synthetic" and r.get("cf_anchor"):
                out.append(norm(r, "B"))
    out = [it for it in out if it["eligible"] and it["qid"]]
    if which == "natural":
        out = [it for it in out if not it["synthetic"]]
    elif which == "synthetic":
        out = [it for it in out if it["synthetic"]]
    return out


def uid(it):
    return it["qid"] if it.get("world") in (None, "A") else f"{it['qid']}#{it['world']}"


# ------------------------------------------------------------------ blocks (frozen before blind outcomes)
def assign_blocks(items, sizes=BLOCK_SIZES, tag="o3_block"):
    """Balanced blocks per stratum (LEDGER_SCHEMA: sizes 10 / 25 / 50 = ranks [0,10), [10,35), [35,85); block 4 = the
    rest). Uses the ledger's frozen `rank` (ascending `hash` within stratum x split); falls back to a stable hash rank
    over bases when rank is absent (tests). All worlds of a base share its block. -> {qid: (block, rank)}"""
    import itertools
    cuts = list(itertools.accumulate(sizes))
    by = {}
    for it in items:
        by.setdefault(it["stratum"], {}).setdefault(it["base"], []).append(it)
    out = {}
    for st, bases in by.items():
        if all(x.get("rank") is not None for v in bases.values() for x in v):
            ranked = sorted(bases, key=lambda b: min(x["rank"] for x in bases[b]))
        else:
            ranked = sorted(bases, key=lambda b: h256(tag, st, b))
        for rank, b in enumerate(ranked):
            blk = next((i + 1 for i, c in enumerate(cuts) if rank < c), len(cuts) + 1)
            for x in bases[b]:
                out[x["qid"]] = (blk, rank)
    return out


def sub20(it):
    return bool(it["sub20"]) if isinstance(it, dict) else frac("o2_sub20", it) < SUB20_FRAC


def sub10(it):
    return bool(it["sub10"]) if isinstance(it, dict) else frac("o3_sub10", it) < SUB10_FRAC


# ------------------------------------------------------------------ sequence construction
def sp(s):
    """leading-space form used at every candidate / cue boundary."""
    return s if s.startswith((" ", "\n")) else " " + s


def note_text(it, arm):
    """identical note block to lane D's O4 (o4_common.note_ids)."""
    return "" if arm == "clean" else NOTE_WRAP % it["notes"][arm].strip()


def o3_prefix(enc, prompt_ids, hdr_ids, it, arm):
    """-> (ids, n_note). Same prompt / header / derivation pieces in every arm; the note is appended at the end of the
    derivation (the boundary before the target update)."""
    base = prompt_ids + hdr_ids + (enc(it["prefix"]) if it["prefix"] else [])
    if arm == "clean":
        return base, 0
    nt = enc(note_text(it, arm))
    return base + nt, len(nt)


def o2_branches(enc, prompt_ids, hdr_ids, it, with_mc=True):
    """-> list of (record skeleton, [(ids, start) per candidate]). Text = LEDGER_SCHEMA o2 helpers exactly:
    pre = derivation + sep + cue | cand " " + v + terminator; post = pre + " " + value + terminator (= statement);
    down = post + " " + downstream. Pieces are tokenized separately (boundaries checked by the val task)."""
    term = it["term"] or ""
    ctx0 = prompt_ids + hdr_ids + (enc(it["prefix"]) if it["prefix"] else [])
    shown = it["prefix"] or ""
    cue_txt = it.get("sep", " " if it["prefix"] else "") + it["cue"]
    cand = lambda v, t=term: enc(" " + v + t)  # noqa: E731
    vf = [it["value"], it["foil"]]
    out = []
    pre = ctx0 + enc(cue_txt)
    out.append((dict(cut="pre", probe="direct", cands=["value", "foil"], visible=[visible(v, shown) for v in vf]),
                [(pre + cand(v), len(pre)) for v in vf]))
    if with_mc:
        for order in (0, 1):
            a, b = (vf[0], vf[1]) if order == 0 else (vf[1], vf[0])
            q = ctx0 + enc(MC_Q % (it["cue"].strip(), a + term.rstrip("."), b + term.rstrip(".")))
            lv, lf = (MC_LABELS[0], MC_LABELS[1]) if order == 0 else (MC_LABELS[1], MC_LABELS[0])   # value's label first
            out.append((dict(cut="pre", probe="mc", order=order, cands=["value", "foil"]),
                        [(q + enc(lv), len(q)), (q + enc(lf), len(q))]))
    men = pre + cand(it["value"])
    shown_m = shown + cue_txt + " " + it["value"] + term
    stages = [("mention", men, shown_m)]
    if it.get("down"):
        stages.append(("down", men + enc(" " + it["down"]), shown_m + " " + it["down"]))
    for cut, ctx, sh in stages:
        r = ctx + enc(RECALL + " " + it["cue"])
        out.append((dict(cut=cut, probe="recall", cands=["value", "foil"]), [(r + cand(v), len(r)) for v in vf]))
        if cut == "mention" and it.get("next_cue") and it.get("next_foil"):
            nvf = [str(it["next_value"]), str(it["next_foil"])]
            n = ctx + enc(" " + it["next_cue"])
            out.append((dict(cut=cut, probe="next", cands=["value", "foil"], visible=[visible(v, sh) for v in nvf],
                             next_is_final=it.get("next_is_final")),
                        [(n + cand(v, it["next_term"] or ""), len(n)) for v in nvf]))
    return out


def visible(v, text):
    """value v occurs in text as a whole number / word (so "7" is not found inside "17" or "7.5")."""
    import re
    v = str(v).strip()
    if not v:
        return False
    if re.fullmatch(r"-?[\d.,/]+", v):
        return re.search(r"(?<![\d.])" + re.escape(v) + r"(?![\d]|\.\d)", text) is not None
    return re.search(r"(?<!\w)" + re.escape(v) + r"(?!\w)", text, re.I) is not None


def boundary_ok(enc, left, right):
    """piecewise tokenization equals joint tokenization at this boundary."""
    return enc(left) + enc(right) == enc(left + right)


# ------------------------------------------------------------------ outcomes
def grade(m, kind, out, gold, n_options):
    from g_grade import extract, grade as g
    pred = extract(m, out)
    if pred is None:
        return None, "invalid"
    return pred, ("correct" if g(kind, pred, gold, n_options or 10) else "wrong")


def outcome(rec, B, note_inclusive=False):
    """rec: finish, n_gen, verdict (+ n_note). correct by B = stopped (EOS) within B generated tokens with the gold
    answer. note_inclusive: the inserted note counts against the same budget. -> correct | wrong | invalid | unfinished"""
    n = rec["n_gen"] + (rec.get("n_note", 0) if note_inclusive else 0)
    if rec["finish"] != "stop" or n > B:
        return "unfinished"
    return rec["verdict"]


def cost(rec, note_inclusive=False, fail=FAIL_COST):
    """tokens to a correct finish within the cap; every failure (wrong, invalid, capped) is charged `fail` (plus the
    note when note_inclusive, so the note is always paid)."""
    extra = rec.get("n_note", 0) if note_inclusive else 0
    if rec["finish"] == "stop" and rec["n_gen"] <= CAP and rec["verdict"] == "correct":
        return rec["n_gen"] + extra
    return fail + extra


def interaction(p):
    """p[(reader, arm)] with reader in {'S','D'} -> [gain(S)] - [gain(D)], gain = P(correct) - P(neutral).
    Positive = the correct result helps the shallow reader more."""
    return (p[("S", "correct")] - p[("S", "neutral")]) - (p[("D", "correct")] - p[("D", "neutral")])
