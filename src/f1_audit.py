"""Phase F §3 (F1): blinded LLM audit of capped D2 continuations (20 flagged rep8 >= .25 + 20 unflagged per model).

The annotator sees three excerpts of the continuation (around 40% and 70% of its length, and the end), never the rep8
value or the flag. Labels: degenerate_loop (verbatim / near-verbatim cycling without progress), legitimate_verification
(re-checking with progress), equations_or_boilerplate (repetitive formulas, tables, enumeration that still progresses),
productive_long (extended non-repetitive reasoning that did not finish), other; plus making_progress (bool).
--freeze copies the current audit samples to audit_frozen_{m}.jsonl once (never overwritten).
  python src/f1_audit.py --freeze
  bash script/f1_audit_lane.sh GPUS PORT   (Qwen3.6-35B annotator) -> outputs/phase_f/decomposition/audit_labels.jsonl
  python src/f1_audit.py --summarize -> results/phase_f/decomposition/audit.csv
"""
import argparse
import collections
import concurrent.futures as cf
import csv
import json
import os
import shutil

import requests

from episodes import ANNOTATORS

D = "outputs/phase_f/decomposition"
LABELS = ["degenerate_loop", "legitimate_verification", "equations_or_boilerplate", "productive_long", "other"]
INSTR = """You are auditing a long chain-of-thought written by a language model that ran out of its token budget before
finishing. You see three excerpts (from around 40% and 70% of the text, and its final part). Decide what the model was
doing in the later part of the text:
- degenerate_loop: it cycles verbatim or near-verbatim through the same sentences/steps without making progress
- legitimate_verification: it re-checks earlier work, possibly repeating, but the checks add information
- equations_or_boilerplate: repetitive-looking formulas, tables, case enumeration or calculations that still progress
- productive_long: extended, mostly non-repetitive reasoning that simply had not finished
- other
Also say whether the final excerpt is still making progress toward an answer. Reply in JSON."""


def schema():
    return {"type": "object", "properties": {"label": {"type": "string", "enum": LABELS},
                                             "making_progress": {"type": "boolean"}},
            "required": ["label", "making_progress"]}


def excerpt(t, n=3000):
    L = len(t)
    return [t[max(0, int(.4 * L) - n // 2):int(.4 * L) + n // 2], t[max(0, int(.7 * L) - n // 2):int(.7 * L) + n // 2], t[-n:]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--summarize", action="store_true")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--name", default="qwen")
    a = ap.parse_args()
    if a.freeze:
        for m in ("tml", "dory"):
            dst = f"{D}/audit_frozen_{m}.jsonl"
            if not os.path.exists(dst):
                shutil.copy(f"{D}/audit_sample_{m}.jsonl", dst)
        return
    out = f"{D}/audit_labels.jsonl"
    samp = [json.loads(l) | {"model": m} for m in ("tml", "dory") for l in open(f"{D}/audit_frozen_{m}.jsonl")]
    if a.summarize:
        lab = {r["uid"]: r for r in map(json.loads, open(out))}
        rows = []
        for m in ("tml", "dory"):
            for fl in (True, False):
                v = [lab[s["uid"]] for s in samp if s["model"] == m and s["flagged"] == fl and s["uid"] in lab]
                c = collections.Counter(x["label"] for x in v)
                rows.append(dict(model=m, flagged=fl, n=len(v), making_progress=sum(x["making_progress"] for x in v),
                                 **{k: c.get(k, 0) for k in LABELS}))
        os.makedirs("results/phase_f/decomposition", exist_ok=True)
        with open("results/phase_f/decomposition/audit.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(rows)
        return
    text = {}
    for s in samp:
        for l in open(s["src_file"]):
            r = json.loads(l)
            if (r.get("key2") or r.get("key")) == s["uid"]:
                text[s["uid"]] = r["out"]
                break
    done = {json.loads(l)["uid"] for l in open(out)} if os.path.exists(out) else set()
    url = f"http://127.0.0.1:{a.port}/v1"
    served = requests.get(f"{url}/models").json()["data"][0]["id"]

    def one(s):
        ex = excerpt(text[s["uid"]])
        content = INSTR + "".join(f"\n\n[Excerpt {i + 1}]\n...{e}...\n[End of excerpt {i + 1}]" for i, e in enumerate(ex))
        body = {"model": served, "messages": [{"role": "user", "content": content}], "temperature": 0.6, "top_p": 0.95,
                "max_tokens": 8192, "chat_template_kwargs": ANNOTATORS[a.name]["kwargs"],
                "response_format": {"type": "json_schema", "json_schema": {"name": "f1", "schema": schema()}}}
        for attempt in range(3):
            body["seed"] = attempt
            try:
                resp = requests.post(f"{url}/chat/completions", json=body, timeout=3600).json()
                o = json.loads(resp["choices"][0]["message"]["content"])
                return dict(uid=s["uid"], model=s["model"], annotator=a.name, label=o["label"],
                            making_progress=o["making_progress"], attempt=attempt)
            except Exception:
                continue
        return None

    todo = [s for s in samp if s["uid"] not in done and s["uid"] in text]
    with cf.ThreadPoolExecutor(32) as ex, open(out, "a") as fh:
        for r in ex.map(one, todo):
            if r:
                fh.write(json.dumps(r) + "\n")
    print(f"[f1 audit] labeled {len(todo)} (missing text {len(samp) - len(text)})")


if __name__ == "__main__":
    main()
