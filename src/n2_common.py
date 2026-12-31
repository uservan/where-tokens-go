"""Phase N2 shared constants, keys, item lists and prefix arms (docs/phase-n-cross-model-evidence.md, N2).

Models / depths: TML 1/3/5, Dory 1/2/4, Ouro 1/2/3/4; S/D = native extremes; mid = the remaining depths.
Writers: seed 14101 (sampler seed keyed by instance, shared across depths), cap 8192, native template, T .6 top-p .95.
Readers: seeds 14102 / 14103 (sampler seed keyed by instance x writer x cut x arm x seed, shared across readers =
common random numbers per arm pair). Cut 512 on every natural item; 128 / 2048 and the control arms on the frozen
sub20 subset (n_panel.sub20). Continuations get 4096 additional tokens after a fresh prefill of prompt + writer header +
the first `cut` reasoning tokens (exact token ids; never past the writer's reasoning end, so no final text is exposed).
A writer whose reasoning closed at or before the cut gets no continuation: its natural answer is carried at its cost.
Private outputs under outputs/phase_n/n2/ ; aggregates under results/phase_n/n2/.
Keys: sha([CFG, revision, task, model, qid, writer, reader, seed, cut, arm, budget]); runners skip keys already written.
"""
import hashlib
import json
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import REV, h256, load_jsonl  # noqa: E402,F401

CFG = "phase-n2-v1"
OUT = "outputs/phase_n/n2"
GEN = f"{OUT}/gen"
RES = "results/phase_n/n2"
WRITER_SEED = 14101
READER_SEEDS = (14102, 14103)
WRITER_CAP = 8192
MAIN_CUT = 512
SUB_CUTS = (128, 2048)
SUFFIX = 4096
BUDGETS = (640, 768, 1024, 1536, 2560, 4608)
PRIMARY_BUDGET = 1024
FAIL_COST = 4608
ARMS = ("clean", "mask", "shuffle", "replay")
DEPTHS = {"tml": (1, 3, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
SD = {m: (d[0], d[-1]) for m, d in DEPTHS.items()}
MID = {m: tuple(d[1:-1]) for m, d in DEPTHS.items()}
HEADER = {"tml": "<|message_model|><|content_thinking|>", "dory": "", "ouro": ""}
END = {"tml": "<|end_message|>", "dory": "</think>", "ouro": "</think>"}
MASK = "[masked]"
LOG = "outputs/phase_i/logs/i.log"


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def key(task, model, qid, writer=None, reader=None, seed=None, cut=None, arm=None, budget=None):
    return sha([CFG, REV.get(model), task, model, qid, writer, reader, seed, cut, arm, budget])


def gen_seed(*parts):
    return int(sha([CFG, *parts])[:7], 16)


def done_keys(path):
    return {r["key"] for r in load_jsonl(path) if "key" in r}


# ------------------------------------------------------------------ items
def order_key(q):
    return h256("n2_order", q["qid"])


def round_robin(Q, per=0):
    """Interleave datasets in frozen hash order (rank within dataset first), keep the first `per` per dataset (0 = all):
    any prefix of the returned list is a balanced block across datasets."""
    by = {}
    for q in sorted(Q, key=order_key):
        by.setdefault(q["dataset"], []).append(q)
    out = []
    for i in range(max(map(len, by.values())) if by else 0):
        if per and i >= per:
            break
        for ds in sorted(by):
            if i < len(by[ds]):
                out.append(dict(by[ds][i], rank=i))
    return out


def natural_items(stress=False):
    from n_panel import domain_of, panel_natural
    return [dict(qid=r["qid"], kind=r["kind"], dataset=r["dataset"], domain=domain_of(r["dataset"]), group=r["group"],
                 split=r["split"], sub20=r["sub20"], prompt_text=r["prompt_text"], gold=r["gold"], n_options=r["n_options"],
                 set="stress" if stress else "nat") for r in panel_natural(stress)]


def synth_items():
    from n_panel import panel_synth
    return [dict(qid=r["qid"], kind="mc", dataset=r["dataset"], domain="synthetic", family=r["family"], length=r["length"],
                 group=r["group"], split=r["split"], sub20=r["sub20"], prompt_text=r["worlds"]["A"]["prompt_text"],
                 gold=r["worlds"]["A"]["gold"], n_options=4, set="syn") for r in panel_synth()]


def pilot_items():
    """8 excluded prompts per length bin: synthetic lengths 4/8/12/16 (2 per family, seeds 950001.., never in any panel)
    and natural training-split items per domain (logiqa2 train, ARC-Challenge train, gsm8k train beyond the stress
    set, MMLU-Pro validation). Throughput / memory only; never analysed."""
    import g2_tasks as G
    import h_tasks as H
    from n_panel import panel_natural, pool
    out = []
    for L in H.LENGTHS:
        for fam in G.FAMILIES:
            seed, made = 950000, 0
            while made < 2:
                seed += 1
                r, _ = H.make(fam, L, seed, made % 4)
                if r is None:
                    continue
                out.append(dict(qid=f"n2pilot-{fam}-{L}-{seed}", kind="mc", dataset=f"pilot_syn_{L}", domain="pilot",
                                prompt_text=r["worlds"]["A"]["prompt_text"], gold=r["worlds"]["A"]["gold"], n_options=4,
                                split="pilot", sub20=False, set="pilot", group=f"p{seed}"))
                made += 1
    used = {r["native_id"] for r in panel_natural(True)}
    from i_common import INSTR_MC, LET, mc_body
    from n_panel import INSTR_NUM, pq
    import n_panel as NP
    srcs = []
    f = f"{NP.LQ2}/train.txt"
    for l in list(open(f))[:8]:
        ex = json.loads(l)
        srcs.append(("pilot_logic", f"lq2train-{ex['id']}", ex["text"].strip() + "\n\n" + ex["question"].strip(), ex["options"], int(ex["answer"])))
    d, _ = pq("allenai/ai2_arc", "ARC-Challenge/train-*.parquet")
    for _, ex in d.head(8).iterrows():
        labs = list(ex["choices"]["label"])
        srcs.append(("pilot_science", ex["id"], ex["question"], list(ex["choices"]["text"]), labs.index(ex["answerKey"])))
    d, _ = pq("TIGER-Lab/MMLU-Pro", "data/validation-*.parquet")
    for _, ex in d.head(8).iterrows():
        srcs.append(("pilot_general", f"mmlupro-val-{ex['question_id']}", ex["question"], list(ex["options"]), int(ex["answer_index"])))
    for ds, nid, stem, opts, gi in srcs:
        out.append(dict(qid=f"n2pilot-{nid}", kind="mc", dataset=ds, domain="pilot", prompt_text=f"{INSTR_MC}\n\n{mc_body(stem, opts)}",
                        gold=LET[gi], n_options=len(opts), split="pilot", sub20=False, set="pilot", group=nid))
    g = [it for it in pool("gsm8k_train")[0] if it["native_id"] not in used][-8:]
    for it in g:
        out.append(dict(qid=f"n2pilot-{it['native_id']}", kind="svamp", dataset="pilot_arith", domain="pilot",
                        prompt_text=f"{INSTR_NUM}\n\n{it['stem']}", gold=it["gold"], n_options=None, split="pilot", sub20=False,
                        set="pilot", group=it["native_id"]))
    return out


def items(which):
    if which == "nat":
        return natural_items()
    if which == "stress":
        return natural_items(True)
    if which == "syn":
        return synth_items()
    if which == "pilot":
        f = f"{OUT}/pilot_items.jsonl"   # frozen once from the main env (envs/ouro has no pandas)
        if not os.path.exists(f):
            os.makedirs(OUT, exist_ok=True)
            with open(f + ".tmp", "w") as fh:
                for r in pilot_items():
                    fh.write(json.dumps(r) + "\n")
            os.replace(f + ".tmp", f)
        return load_jsonl(f)
    raise KeyError(which)


# ------------------------------------------------------------------ control arms (text level, then re-encoded)
# explicit answer proposals (any value, correct or not): boxed content, answer statements, option endorsements
_V = r"(?:\(?[A-J]\)?(?![a-z])|-?\$?\d[\d,]*(?:\.\d+)?(?:/\d+)?)"
PROPOSAL = [
    re.compile(r"\\boxed\{(?:[^{}]|\{[^{}]*\})*\}"),
    re.compile(r"(\b(?:the\s+)?(?:final\s+|correct\s+)?answer\s*(?:is|:|=|would be|should be|must be|might be|could be|seems to be|appears to be)\s*(?:option\s*|choice\s*)?)(" + _V + ")", re.I),
    re.compile(r"(\b(?:option|choice)\s*)(\(?[A-J]\)?)(\s*(?:is|seems|appears|must be|should be)\s*(?:the\s*)?(?:correct|right|answer|best))", re.I),
    re.compile(r"(?<![A-Za-z])(\(?[A-J]\)?)(\s*is\s*(?:the\s*)?(?:correct|right)\s*(?:answer|option|choice))", re.I),
    re.compile(r"(\bI(?:'ll| will)?\s*(?:choose|pick|go with|select)\s*(?:option\s*)?)(\(?[A-J]\b\)?)", re.I),
    re.compile(r"(\bso\s+(?:the\s+)?(?:answer|option|choice)\s*(?:is|:)?\s*)(" + _V + ")", re.I),
]


def mask_proposals(text):
    """-> (masked text, number of masked proposals). Every explicit proposal is masked regardless of correctness."""
    n = 0

    def sub_boxed(m):
        nonlocal n
        n += 1
        return "\\boxed{" + MASK + "}"
    text = PROPOSAL[0].sub(sub_boxed, text)
    for i, rx in enumerate(PROPOSAL[1:], 1):
        def sub(m, i=i):
            nonlocal n
            n += 1
            g = list(m.groups())
            vi = 0 if i == 3 else 1   # index of the value group
            g[vi] = MASK
            return "".join(g)
        text = rx.sub(sub, text)
    return text, n


def has_proposal(text):
    return any(rx.search(text) for rx in PROPOSAL)


def shuffle_steps(text, salt):
    """Shuffle complete steps (blank-line separated); the trailing partial step stays last."""
    steps = text.split("\n\n")
    tail = steps.pop() if len(steps) > 1 else ""
    rng = random.Random(int(h256("n2_shuffle", salt)[:8], 16))
    order = list(range(len(steps)))
    rng.shuffle(order)
    out = "\n\n".join([steps[i] for i in order] + ([tail] if tail else []))
    return out, len(steps) + bool(tail), order


def lane_done(tag):
    return os.path.exists(LOG) and f"[i] {tag} all done" in open(LOG).read()
