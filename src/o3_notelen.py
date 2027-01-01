"""Per-tokenizer note token lengths for every ledger item (CPU; lane B matched notes in characters only).
-> results/phase_o/o3/note_tokens_c.csv: model x kind x stratum: mean tokens per arm (with NOTE_WRAP), share of items
whose arm / correct token ratio is outside [0.8, 1.25], and max/min ratio. PYTHONPATH=src .venv/bin/python src/o3_notelen.py
"""
import collections
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import ARMS, RES, load_items, note_text  # noqa: E402
from jkl_common import wcsv  # noqa: E402


def tokenizers():
    from transformers import AutoTokenizer
    from loops import MODELS
    t = {m: AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True) for m in ("dory", "tml")}
    t["ouro"] = AutoTokenizer.from_pretrained("ByteDance/Ouro-2.6B-Thinking", revision="f1edd81e7ac41355db670500ceaf204e0f73af68")
    return t


def main():
    items = load_items()
    rows = []
    for m, tok in tokenizers().items():
        g = collections.defaultdict(list)
        for it in items:
            L = {a: len(tok(note_text(it, a), add_special_tokens=False)["input_ids"]) for a in ARMS[1:]}
            g[("synthetic" if it["synthetic"] else "natural", it["stratum"])].append(L)
            g[("synthetic" if it["synthetic"] else "natural", "ALL")].append(L)
        for (kind, st), Ls in sorted(g.items()):
            r = dict(model=m, kind=kind, stratum=st, n=len(Ls))
            for a in ARMS[1:]:
                r[f"mean_{a}"] = round(float(np.mean([x[a] for x in Ls])), 2)
                if a != "correct":
                    ratio = [x[a] / x["correct"] for x in Ls]
                    r[f"share_{a}_off_0.8-1.25"] = round(float(np.mean([not (.8 <= v <= 1.25) for v in ratio])), 3)
            r["maxmin_ratio_max"] = round(max(max(x.values()) / max(1, min(x.values())) for x in Ls), 2)
            rows.append(r)
    os.makedirs(f"{RES}/o3", exist_ok=True)
    wcsv(f"{RES}/o3/note_tokens_c.csv", rows)
    for r in rows:
        if r["stratum"] == "ALL":
            print(r)


if __name__ == "__main__":
    main()
