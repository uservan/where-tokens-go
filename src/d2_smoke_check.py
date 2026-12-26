"""Smoke validation for new D2 datasets (docs/phase-d-expansion.md §3.2): grader, prompt hash, delimiters,
option mapping and missing answers on the 5-question smoke runs.  -> {out}/smoke_check.json"""
import collections
import glob
import json
import sys

from transformers import AutoTokenizer

from d2_reanalysis import outcome
from loops import MODELS

raw, out = sys.argv[1], sys.argv[2]
frame = {(r["dataset"], r["qid"]): r for r in map(json.loads, open("outputs/phase_d_v2/frame/frame_questions.jsonl"))}
toks, rep = {}, collections.defaultdict(lambda: collections.Counter())
examples = collections.defaultdict(list)
for f in sorted(glob.glob(f"{raw}/*.jsonl")):
    for l in open(f):
        r = json.loads(l)
        m = r["model"]
        toks.setdefault(m, AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True))
        t = toks[m]
        o = outcome(m, r["dataset"], r["gold"], r["out"], r["n_cont"], r["finish"],
                    lambda s: len(t(s, add_special_tokens=False)["input_ids"]))
        c = rep[(m, r["dataset"], r["cont_passes"])]
        c["n"] += 1
        c[o["cat"]] += 1
        c["ended"] += o["ended"]
        c["prompt_hash_ok"] += r["revision"] == frame[(r["dataset"], r["qid"])]["revision"]
        fr = frame[(r["dataset"], r["qid"])]
        if r["dataset"] == "mmlupro":
            c["gold_in_options"] += "ABCDEFGHIJ".index(r["gold"]) < fr["n_options"]
        if len(examples[(m, r["dataset"])]) < 3 and o["ended"]:
            from analyze import last_boxed
            tail = r["out"].split({"tml": "<|end_message|>", "dory": "</think>"}[m], 1)[1][-200:]
            examples[(m, r["dataset"])].append(dict(gold=r["gold"], tail=tail, cat=o["cat"]))
res = {f"{m}|{ds}|p{p}": dict(c) for (m, ds, p), c in sorted(rep.items())}
res["examples"] = {f"{m}|{ds}": v for (m, ds), v in examples.items()}
json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in res.items() if k != "examples"}, indent=1))
