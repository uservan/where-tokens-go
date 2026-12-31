"""Phase N lane D shared helpers for N4 (and N3): model registry, native heads, text-offset site alignment, keys.

Model registry. Recurrent models run through the Phase M validated fp32 path (jkl_hf.Runner, Ouro in envs/ouro);
dense models are plain HF causal LMs (no recurrence) loaded in fp32. Dense checkpoints are public and ungated and were
downloaded into the shared HF cache on 2026-12-31 (see results/phase_n/deviations_parts/n4.md):
  qwen3  Qwen/Qwen3-4B                    (Apache-2.0)   36 blocks, tied head
  olmo2  allenai/OLMo-2-1124-7B-Instruct  (Apache-2.0)   32 blocks, untied head
  phi4m  microsoft/Phi-4-mini-instruct    (MIT)          32 blocks, tied head (third family, sensitivity only)

Identical text content: every model reads the same prompt text and the same reasoning string. Only the native wrapper
differs (its own chat template + its native thinking opener). The reasoning string is tokenized on its own and appended
after the wrapper ids, so a reasoning token never merges with the template.

Sites are character offsets b in the reasoning string at word / line boundaries (a space that precedes a word, or the
first character of a line). A model has the site iff one of its reasoning tokens starts exactly at b; the state at the
position of the token before it predicts the token at b (index convention of Phases J-M). The frozen site set of a text
is the intersection over all models, hash-sampled; exclusions are counted per model.
"""
import hashlib
import json
import os
import re

OUTN = "outputs/phase_n"
RESN = "results/phase_n"
CFGN = "phase-n-v1"

MODELS = {
    "dory": dict(kind="recurrent", repo="nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16", think="", env="main"),
    "ouro": dict(kind="recurrent", repo="ByteDance/Ouro-2.6B-Thinking", rev="f1edd81e7ac41355db670500ceaf204e0f73af68",
                 think="<think>\n", env="ouro"),
    "qwen3": dict(kind="dense", repo="Qwen/Qwen3-4B", rev="1cfa9a7208912126459214e8b04321603b3df60c", think="<think>\n",
                  env="main"),
    "olmo2": dict(kind="dense", repo="allenai/OLMo-2-1124-7B-Instruct", rev="470b1fba1ae01581f270116362ee4aa1b97f4c84",
                  think="", env="main"),
    "phi4m": dict(kind="dense", repo="microsoft/Phi-4-mini-instruct", rev="cfbefacb99257ffa30c83adab238a50856ac3083",
                  think="", env="main"),
}
RECURRENT = ("dory", "ouro")
DENSE = ("qwen3", "olmo2", "phi4m")
DENSE_FRACS = (0.5, 0.75, 0.9)
N_SITES = 32
MAXC = 6000          # reasoning characters kept per text (cut at the last whitespace before)
KS = (5, 20, 100)

_LOGIC = ("however", "but", "therefore", "thus", "so", "because", "if", "unless", "not", "since", "hence")
_CHECK = ("wait", "check", "verify", "recheck", "double", "actually", "hmm", "mistake", "correct", "recalculate")
WCLASSES = ("ordinary", "step_start", "digit_op", "logical", "check_revision")


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def hrank(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def load_jsonl(path):
    rows = []
    if os.path.exists(path):
        for l in open(path):
            try:
                rows.append(json.loads(l))
            except json.JSONDecodeError:
                pass
    return rows


def append(path, row):
    with open(path, "a") as fh:
        fh.write(json.dumps(row) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def tokenizer(m):
    from transformers import AutoTokenizer
    c = MODELS[m]
    kw = dict(revision=c["rev"]) if "rev" in c else {}
    return AutoTokenizer.from_pretrained(c["repo"], trust_remote_code=False, **kw)


def wrapper_ids(tok, m, prompt_text):
    s = tok.apply_chat_template([{"role": "user", "content": prompt_text}], tokenize=False, add_generation_prompt=True)
    s += MODELS[m]["think"]
    return tok(s, add_special_tokens=False)["input_ids"]


def truncate(text, maxc=MAXC):
    text = text.strip("\n")
    if len(text) <= maxc:
        return text
    cut = text.rfind(" ", 0, maxc)
    return text[:cut if cut > 0 else maxc]


def candidates(R):
    """word/line boundary offsets b (see module doc), excluding b = 0."""
    out = []
    for b in range(1, len(R)):
        if R[b] == " " and b + 1 < len(R) and not R[b + 1].isspace() and not R[b - 1].isspace():
            out.append(b)
        elif R[b - 1] == "\n" and not R[b].isspace():
            out.append(b)
    return out


def word_class(R, b):
    """class of the word that starts at boundary b (model independent)."""
    if R[b - 1] == "\n":
        return "step_start"
    w = R[b:].lstrip().split(None, 1)[0] if R[b:].strip() else ""
    low = w.lower().strip(".,:;!?()")
    if any(ch.isdigit() for ch in w) or low in ("+", "-", "*", "/", "=", "<", ">", "^", "%", "×", "->"):
        return "digit_op"
    if low in _CHECK:
        return "check_revision"
    if low in _LOGIC:
        return "logical"
    return "ordinary"


def reason_tokens(tok, R):
    """-> (ids, starts) of the reasoning string tokenized alone; starts = char start offset of each token."""
    e = tok(R, add_special_tokens=False, return_offsets_mapping=True)
    return list(e["input_ids"]), [int(o[0]) for o in e["offset_mapping"]]


def site_map(starts, n_head, cands):
    """b -> absolute position j of the state that predicts the token starting at b (j = n_head + i - 1), for candidates
    where a token starts exactly at b and the previous position is also inside the reasoning (i >= 2)."""
    first = {}
    for i, s in enumerate(starts):
        if s not in first:
            first[s] = i
    out = {}
    for b in cands:
        i = first.get(b)
        if i is not None and i >= 2 and (i == 0 or starts[i - 1] < b):
            out[b] = n_head + i - 1
    return out


def select_sites(common, pid, k=N_SITES):
    return sorted(sorted(common, key=lambda b: hrank("n4_sites", pid, b))[:k])


__all__ = [n for n in dir() if not n.startswith("_")]
