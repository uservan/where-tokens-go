"""O1 tokenizer checks on the frozen ledger (CPU; tokenizers only, no model weights) (lane B).

  HF_HUB_OFFLINE=1 .venv/bin/python src/o1_tokcheck.py -> results/phase_o/o1/note_tokens.csv, boundary.csv

note_tokens: per model x kind x dataset, token lengths of the four O3 notes (median, max/min ratio stats, share of rows
whose max/min note-length ratio <= 1.5) - the O3 'matched length' check that lanes C/D must still apply to their own
rendered prompts.
boundary: share of rows where tokens(o2.pre) is an exact prefix of tokens(o2.pre + ' ' + candidate + terminator) for the
value and for the foil (a clean scoring boundary), and where value/foil tokenizations differ in length.
"""
import collections
import csv
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o1_common import RES1, load_ledger  # noqa: E402

TOK = {"tml": ("thinkingmachines/TML-d24-varloop-research", None), "dory": ("nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16", None),
       "ouro": ("ByteDance/Ouro-2.6B-Thinking", "f1edd81e7ac41355db670500ceaf204e0f73af68")}
ARMS = ("correct", "wrong", "neutral", "irrelevant")


def main():
    from transformers import AutoTokenizer
    rows = [r for r in load_ledger() if r["split"] != "pilot"]
    nt, bd = [], []
    for m, (repo, rev) in TOK.items():
        tok = AutoTokenizer.from_pretrained(repo, revision=rev, trust_remote_code=True)
        enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]  # noqa: E731
        by = collections.defaultdict(list)
        bb = collections.defaultdict(lambda: collections.Counter())
        for r in rows:
            L = {a: len(enc(r["notes"][a])) for a in ARMS}
            key = (r["kind"], r["dataset"] if r["kind"] == "natural" else r["family"])
            by[key].append(L)
            a = r["anchor"]
            pre = enc(r["o2"]["pre"])
            c = bb[key]
            c["n"] += 1
            for name, cand in (("value", a["value"]), ("foil", a["foil"])):
                full = enc(r["o2"]["pre"] + " " + cand + a["terminator"])
                c[f"{name}_prefix_ok"] += full[:len(pre)] == pre
            lv = len(enc(" " + a["value"] + a["terminator"]))
            lf = len(enc(" " + a["foil"] + a["terminator"]))
            c["len_differs"] += lv != lf
        for (kind, ds), Ls in sorted(by.items()):
            ratios = [max(L.values()) / max(1, min(L.values())) for L in Ls]
            cw = [abs(L["correct"] - L["wrong"]) for L in Ls]
            nt.append(dict(model=m, kind=kind, stratum=ds, n=len(Ls),
                           **{f"med_{a}": statistics.median(L[a] for L in Ls) for a in ARMS},
                           med_ratio=round(statistics.median(ratios), 3), share_ratio_le_1_5=round(sum(x <= 1.5 for x in ratios) / len(Ls), 3),
                           max_abs_correct_minus_wrong=max(cw)))
            c = bb[(kind, ds)]
            bd.append(dict(model=m, kind=kind, stratum=ds, n=c["n"], value_prefix_ok=round(c["value_prefix_ok"] / c["n"], 4),
                           foil_prefix_ok=round(c["foil_prefix_ok"] / c["n"], 4),
                           value_foil_token_len_differs=round(c["len_differs"] / c["n"], 4)))
        print(m, "done", flush=True)
    for name, data in (("note_tokens", nt), ("boundary", bd)):
        with open(f"{RES1}/{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)


if __name__ == "__main__":
    main()
