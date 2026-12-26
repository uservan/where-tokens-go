"""Phase G §G3 blinded step-alignment audit with two independent local LLM annotators (no data leaves the cluster).

--freeze: stratified sample of 200 main pairs (model x source g0/g1 x dataset, round-robin in hash order) among pairs
  with a G3 pick; per pair the picked omitted step and (if any) the picked retained step -> up to 400 items. The step is
  shown as coming from "Solution X" and the other trace as "Solution Y"; which depth is X is NOT revealed and the
  presentation order of the two items of a pair is randomized; heuristic labels are hidden.
--port/--name: annotate (qwen / glm), JSON schema answer: label in {omitted, retained, paraphrased, merged, reordered,
  uncertain} for "does the intermediate result of this step appear in Solution Y?".
--summarize: precision of the heuristic labels (collapsed: omitted vs present{retained,paraphrased,merged,reordered}),
  agreement between annotators (raw and Cohen's kappa on the collapsed 3-way label incl. uncertain).
"""
import argparse
import collections
import concurrent.futures as cf
import csv
import json
import os
import random

import requests

from c_run import sha
from episodes import ANNOTATORS
from g3_score import pick_steps

OUT = "outputs/phase_g/g3"
RES = "results/phase_g/g3"
LABELS = ["omitted", "retained", "paraphrased", "merged", "reordered", "uncertain"]
INSTR = ("You compare two solutions to the same problem. Solution X contains the marked STEP. Decide whether the "
         "intermediate result established in that STEP (its value, fact or conclusion) also appears in Solution Y, in any "
         "wording. Labels: omitted = the result never appears in Solution Y; retained = it appears essentially as is; "
         "paraphrased = it appears in different wording or notation; merged = it is folded into a larger step of Y together "
         "with other results; reordered = it appears in Y but in a clearly different order relative to the surrounding "
         "steps; uncertain = you cannot tell. Answer with JSON only.")


def collapse(l):
    return "omitted" if l in ("omitted", "omitted_verbal") else "uncertain" if l == "uncertain" else "present"


def freeze():
    path = f"{OUT}/audit_frozen.jsonl"
    assert not os.path.exists(path), "frozen"
    pairs = []
    for which in ("g0", "g1"):
        fn = f"{OUT}/pairs_{which}.jsonl"
        if os.path.exists(fn):
            pairs += [r for r in map(json.loads, open(fn)) if r["kind"] == "main"]
    strata = collections.defaultdict(list)
    for r in sorted(pairs, key=lambda r: sha(["g3aud", r["model"], r["qid"]])):
        o, t = pick_steps(r)
        if o is not None:
            strata[(r["model"], r["which"], r["dataset"])].append((r, o, t))
    keys = sorted(strata)
    pick, i = [], 0
    while len(pick) < 200 and any(strata.values()):
        k = keys[i % len(keys)]
        if strata[k]:
            pick.append(strata[k].pop(0))
        i += 1
    rng = random.Random(417)
    with open(path, "w") as fh:
        for r, o, t in pick:
            items = [("omitted", o)] + ([("retained", t)] if t else [])
            rng.shuffle(items)
            for kind, st in items:
                fh.write(json.dumps(dict(uid=sha([r["model"], r["qid"], st["k"]]), model=r["model"], which=r["which"],
                                         dataset=r["dataset"], qid=r["qid"], heuristic=st["label"], pick=kind,
                                         step=r["s_reason"][st["a"]:st["b"]], before=r["s_reason"][max(0, st["a"] - 1500):st["a"]],
                                         other=r["d_reason"][:60000])) + "\n")
    print(f"[g3 audit] froze {len(pick)} pairs")


def annotate(port, name):
    samp = [json.loads(l) for l in open(f"{OUT}/audit_frozen.jsonl")]
    out = f"{OUT}/audit_labels_{name}.jsonl"
    done = {json.loads(l)["uid"] for l in open(out)} if os.path.exists(out) else set()
    url = f"http://127.0.0.1:{port}/v1"
    served = requests.get(f"{url}/models").json()["data"][0]["id"]
    schema = {"type": "object", "properties": {"label": {"type": "string", "enum": LABELS}, "evidence": {"type": "string"}},
              "required": ["label", "evidence"]}

    def one(s):
        content = (INSTR + f"\n\n[Solution X, context before the STEP]\n...{s['before']}\n[STEP]\n{s['step']}\n[End of STEP]"
                   f"\n\n[Solution Y]\n{s['other']}\n[End of Solution Y]")
        body = {"model": served, "messages": [{"role": "user", "content": content}], "temperature": 0.6, "top_p": 0.95,
                "max_tokens": 8192, "chat_template_kwargs": ANNOTATORS[name]["kwargs"],
                "response_format": {"type": "json_schema", "json_schema": {"name": "g3", "schema": schema}}}
        for attempt in range(3):
            body["seed"] = attempt
            try:
                resp = requests.post(f"{url}/chat/completions", json=body, timeout=3600).json()
                o = json.loads(resp["choices"][0]["message"]["content"])
                return dict(uid=s["uid"], annotator=name, label=o["label"], attempt=attempt)
            except Exception:
                continue
        return None
    todo = [s for s in samp if s["uid"] not in done]
    with cf.ThreadPoolExecutor(32) as ex, open(out, "a") as fh:
        for r in ex.map(one, todo):
            if r:
                fh.write(json.dumps(r) + "\n")
    print(f"[g3 audit {name}] labeled {len(todo)}")


def kappa(a, b):
    cats = sorted(set(a) | set(b))
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def summarize():
    samp = {s["uid"]: s for s in map(json.loads, open(f"{OUT}/audit_frozen.jsonl"))}
    lab = collections.defaultdict(dict)
    for name in ("qwen", "glm", "deepseek"):
        fn = f"{OUT}/audit_labels_{name}.jsonl"
        if os.path.exists(fn):
            for r in map(json.loads, open(fn)):
                lab[name][r["uid"]] = r["label"]
    rows = []
    for name, d in lab.items():
        for h in ("omitted", "present"):
            for model in ("tml", "dory", "all"):
                us = [u for u in d if collapse(samp[u]["heuristic"]) == h and (model == "all" or samp[u]["model"] == model)]
                if us:
                    c = collections.Counter(collapse(d[u]) for u in us)
                    rows.append(dict(annotator=name, heuristic=h, model=model, n=len(us),
                                     agree=round(c[h] / len(us), 4), uncertain=round(c["uncertain"] / len(us), 4),
                                     fine_labels=json.dumps(collections.Counter(d[u] for u in us))))
    names = sorted(lab)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            us = sorted(set(lab[names[i]]) & set(lab[names[j]]))
            a = [collapse(lab[names[i]][u]) for u in us]
            b = [collapse(lab[names[j]][u]) for u in us]
            rows.append(dict(annotator=f"{names[i]}~{names[j]}", heuristic="inter-annotator", model="all", n=len(us),
                             agree=round(sum(x == y for x, y in zip(a, b)) / max(1, len(us)), 4), kappa=round(kappa(a, b), 4) if us else None))
            both = [u for u in us if collapse(lab[names[i]][u]) == collapse(lab[names[j]][u]) != "uncertain"]
            for h in ("omitted", "present"):
                uh = [u for u in both if collapse(samp[u]["heuristic"]) == h]
                if uh:
                    rows.append(dict(annotator=f"consensus({names[i]},{names[j]})", heuristic=h, model="all", n=len(uh),
                                     agree=round(sum(collapse(lab[names[i]][u]) == h for u in uh) / len(uh), 4)))
    os.makedirs(RES, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(f"{RES}/audit.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(open(f"{RES}/audit.csv").read())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--summarize", action="store_true")
    ap.add_argument("--port", type=int)
    ap.add_argument("--name")
    a = ap.parse_args()
    freeze() if a.freeze else summarize() if a.summarize else annotate(a.port, a.name)
