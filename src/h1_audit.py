"""Phase H §H1 audit of the deterministic parser with independent local LLM judges (blinded, no human labels).

--freeze (CPU): synthetic = 50 items per family from H2 *development* traces (natural CoT, seed 8101, all available
  models/depths), stratified 25 parser-present / 25 parser-not-present (absent or ambiguous) steps, hash order; logic =
  100 items from G1 LogiQA-ReClor traces (H6 traces did not exist yet at freeze time), 50 options the parser counts as considered / 50 not considered.
  Judges never see the parser output, the model name or the depth.
--name qwen|glm --port P: label every frozen item (JSON schema: yes / no / unclear + short evidence quote).
--summarize: per family / logic, precision (judge yes | parser present), negative predictive value, prevalence-weighted
  recall, inter-judge agreement and kappa, coverage (non-unclear share). An analysis stays exploratory when precision or
  recall < .90 or unverified.
  -> outputs/phase_h/h1/audit_frozen.jsonl, audit_labels_{name}.jsonl, results/phase_h/h1/audit.csv
"""
import argparse
import collections
import concurrent.futures as cf
import json
import os
import re

from h_gen import load_jsonl, sha

OUT = "outputs/phase_h/h1"
RES = "results/phase_h/h1"
DESC = {"modaff": "the value of x after step {j}", "swap": "the contents of the boxes after step {j} (at least the two boxes swapped in that step)",
        "pointer": "the key reached after following the arrow {j} times", "bool": "the truth value of {name} (the variable set by rule {j})"}
INSTR_SYN = ("You check a worked solution to a puzzle. Decide whether the solution EXPLICITLY states {what}, with the correct "
             "value {val}, in a way that is attributable to that step (an index, the step's operation, or the variable name). "
             "Restating the question, copying the input, or stating the value only for a different step does not count. "
             "Answer yes, no, or unclear. Answer with JSON only.")
INSTR_LOG = ("You read a solution to a multiple-choice logic question. Decide whether the solution explicitly considers or "
             "discusses option ({opt}) on its own (refers to it by its letter or quotes or paraphrases its content and says "
             "something about it). Merely listing all options at once does not count. Answer yes, no, or unclear. Answer with "
             "JSON only.")


def freeze():
    import h1_parse as H
    path = f"{OUT}/audit_frozen.jsonl"
    assert not os.path.exists(path), "frozen"
    man = {r["base"]: r for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl"))}
    acct = [r for r in load_jsonl(f"{OUT}/acct.jsonl") if r["task"] == "h2" and r["split"] == "dev" and r["seed"] == 8101]
    gen = {}
    import glob
    for f in glob.glob("outputs/phase_h/gen/h2_*.jsonl"):
        for r in load_jsonl(f):
            gen[r["key"]] = r
    items = []
    for fam in ("modaff", "swap", "pointer", "bool"):
        cand = {"present": [], "not_present": []}
        for a in acct:
            if a["family"] != fam or a["key"] not in gen:
                continue
            for j, st in a["step_status"].items():
                cand["present" if st == "present" else "not_present"].append((a, int(j), st))
        for k, v in cand.items():
            v.sort(key=lambda x: sha(["h1aud", x[0]["key"], x[1]]))
            seen = set()
            n = 0
            for a, j, st in v:
                if a["key"] in seen:
                    continue  # one item per trace
                seen.add(a["key"])
                r, I = gen[a["key"]], man[a["base"]]
                text, _ = H.reasoning_text(r["model"], r["out"])
                items.append(dict(uid=sha(["h1aud", a["key"], j]), kind="synthetic", family=fam, stratum=k, parser=st, step=j,
                                  key=a["key"], model=r["model"], P=r["P"], question=I["worlds"]["A"]["prompt_text"],
                                  what=DESC[fam].format(j=j, name=I["inst"].get("names", [""] * 99)[j]),
                                  val=I["worlds"]["A"]["states"][j], text=text))
                n += 1
                if n == 25:
                    break
    args = load_jsonl(f"{OUT}/args.jsonl")
    # logic items: G1 LogiQA / ReClor traces (available before H6 generation; same parser, natural logic text)
    lg, qs = {}, {}
    g1q = {q["qid"]: q for q in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl"))}
    for f in glob.glob("outputs/phase_g/g1/*_p*.s*of*.jsonl"):
        for r in load_jsonl(f):
            q = g1q.get(r["qid"])
            if q and q["dataset"] in ("logiqa", "reclor"):
                lg["g1:" + r["key"]] = dict(r, key="g1:" + r["key"], P=r["depth"], order=None)
                qs[(r["qid"], None)] = q
    cand = {"considered": [], "not_considered": []}
    for a in args:
        if a["src"] != "g1" or a["key"] not in lg:
            continue
        r = lg[a["key"]]
        K = qs[(r["qid"], r["order"])]["n_options"]
        for o in "ABCDEFGHIJ"[:K]:
            cand["considered" if o in a["tok_per_option"] else "not_considered"].append((r, o))
    for k, v in cand.items():
        v.sort(key=lambda x: sha(["h1aud_log", x[0]["key"], x[1]]))
        seen = set()
        n = 0
        for r, o in v:
            if r["key"] in seen:
                continue
            seen.add(r["key"])
            text, _ = H.reasoning_text(r["model"], r["out"])
            items.append(dict(uid=sha(["h1aud_log", r["key"], o]), kind="logic", family=r["dataset"], stratum=k, parser=k, opt=o,
                              key=r["key"], model=r["model"], P=r["P"], question=qs[(r["qid"], r["order"])]["prompt_text"], text=text))
            n += 1
            if n == 50:
                break
    with open(path, "w") as fh:
        for it in items:
            fh.write(json.dumps(it) + "\n")
    print(collections.Counter((it["kind"], it["family"], it["stratum"]) for it in items))


def freeze_swap_v2():
    """Fresh out-of-sample swap items for parser v2 (dev traces not used by the first audit sample)."""
    import glob
    import h1_parse as H
    path = f"{OUT}/audit_frozen_swapv2.jsonl"
    assert not os.path.exists(path), "frozen"
    used = {it["key"] for it in load_jsonl(f"{OUT}/audit_frozen.jsonl")}
    man = {r["base"]: r for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl"))}
    gen = {}
    for f in glob.glob("outputs/phase_h/gen/h2_*.jsonl"):
        for r in load_jsonl(f):
            gen[r["key"]] = r
    acct = [a for a in load_jsonl(f"{OUT}/acct.jsonl") if a["task"] == "h2" and a["split"] == "dev" and a["family"] == "swap"
            and a["key"] not in used and a["key"] in gen]
    cand = {"present": [], "not_present": []}
    for a in acct:
        for j, st in a["step_status"].items():
            cand["present" if st == "present" else "not_present"].append((a, int(j)))
    items = []
    for k, v in cand.items():
        v.sort(key=lambda x: sha(["h1aud_swapv2", x[0]["key"], x[1]]))
        seen = set()
        for a, j in v:
            if a["key"] in seen:
                continue
            seen.add(a["key"])
            r, I = gen[a["key"]], man[a["base"]]
            text, _ = H.reasoning_text(r["model"], r["out"])
            items.append(dict(uid=sha(["h1aud_swapv2", a["key"], j]), kind="synthetic", family="swap_v2fresh", stratum=k, parser=k,
                              step=j, key=a["key"], model=r["model"], P=r["P"], question=I["worlds"]["A"]["prompt_text"],
                              what=DESC["swap"].format(j=j), val=I["worlds"]["A"]["states"][j], text=text))
            if len(seen) == 25:
                break
    prev = collections.Counter(("present" if st == "present" else "not_present") for a in acct for st in a["step_status"].values())
    json.dump(dict(prev), open(f"{OUT}/audit_strata_prev_swapv2.json", "w"))
    with open(path, "w") as fh:
        for it in items:
            fh.write(json.dumps(it) + "\n")
    print(collections.Counter(it["stratum"] for it in items), dict(prev))


def all_items():
    import glob
    out = []
    for f in sorted(glob.glob(f"{OUT}/audit_frozen*.jsonl")):
        out += load_jsonl(f)
    return out


def annotate(port, name):
    import requests
    from episodes import ANNOTATORS
    items = all_items()
    out = f"{OUT}/audit_labels_{name}.jsonl"
    done = {r["uid"] for r in load_jsonl(out)}
    url = f"http://127.0.0.1:{port}/v1"
    served = requests.get(f"{url}/models").json()["data"][0]["id"]
    schema = {"type": "object", "properties": {"label": {"type": "string", "enum": ["yes", "no", "unclear"]},
                                               "evidence": {"type": "string"}}, "required": ["label", "evidence"]}

    def one(it):
        if it["kind"] == "synthetic":
            ins = INSTR_SYN.format(what=it["what"], val=it["val"])
        else:
            ins = INSTR_LOG.format(opt=it["opt"])
        content = f"{ins}\n\nQUESTION:\n{it['question']}\n\nSOLUTION:\n{it['text'][:60000]}\n\nReturn {{\"label\": ..., \"evidence\": <short quote or empty>}}."
        body = {"model": served, "messages": [{"role": "user", "content": content}], "temperature": 0.6, "top_p": 0.95,
                "max_tokens": 8192, "chat_template_kwargs": ANNOTATORS[name]["kwargs"],
                "response_format": {"type": "json_schema", "json_schema": {"name": "h1", "schema": schema}}}
        for _ in range(3):
            try:
                resp = requests.post(f"{url}/chat/completions", json=body, timeout=3600).json()
                o = json.loads(resp["choices"][0]["message"]["content"])
                return dict(uid=it["uid"], annotator=name, label=o["label"], evidence=o.get("evidence", "")[:300])
            except Exception:
                continue
        return None
    todo = [it for it in items if it["uid"] not in done]
    print(f"[h1aud {name}] todo={len(todo)}", flush=True)
    with cf.ThreadPoolExecutor(48) as ex, open(out, "a") as fh:
        for r in ex.map(one, todo):
            if r:
                fh.write(json.dumps(r) + "\n")
                fh.flush()


def kappa(a, b):
    labs = sorted(set(a) | set(b))
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(l) / n) * (b.count(l) / n) for l in labs)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def summarize():
    from g_baseline import wcsv
    os.makedirs(RES, exist_ok=True)
    items = {it["uid"]: it for it in all_items()}
    acct = load_jsonl(f"{OUT}/acct.jsonl")
    # prevalence of parser-present among eligible dev steps (for the recall weighting)
    prev = collections.Counter()
    for a in acct:
        if a["task"] == "h2" and a["split"] == "dev" and a["seed"] == 8101:
            for st in a["step_status"].values():
                prev[(a["family"], st == "present")] += 1
    args = load_jsonl(f"{OUT}/args.jsonl")
    for a in args:
        if a["src"] == "g1":
            K = 4
            c = len(a["tok_per_option"])
            prev[(a["dataset"], True)] += c
            prev[(a["dataset"], False)] += K - c
    if os.path.exists(f"{OUT}/audit_strata_prev_v1.json"):  # the first sample was stratified by parser v1 predictions
        for k, v in json.load(open(f"{OUT}/audit_strata_prev_v1.json")).items():
            fam, pr = k.split("|")
            prev[(fam, pr == "True")] = v
    labels = {}
    for name in ("qwen", "glm"):
        for r in load_jsonl(f"{OUT}/audit_labels_{name}.jsonl"):
            labels.setdefault(name, {})[r["uid"]] = r["label"]
    rows = []
    fams = sorted({it["family"] for it in items.values()})
    judges = list(labels) + (["consensus"] if len(labels) == 2 else [])
    for j in judges:
        for fam in fams + ["all_synthetic", "all_logic"]:
            def sel(it):
                return (it["family"] == fam) or (fam == "all_synthetic" and it["kind"] == "synthetic") or (fam == "all_logic" and it["kind"] == "logic")
            def lab(u):
                if j != "consensus":
                    return labels[j].get(u)
                a, b = labels["qwen"].get(u), labels["glm"].get(u)
                return a if a == b and a is not None else None
            us = [u for u, it in items.items() if sel(it) and lab(u) is not None]
            pos = [u for u in us if items[u]["stratum"] in ("present", "considered")]
            neg = [u for u in us if items[u]["stratum"] not in ("present", "considered")]
            posd = [u for u in pos if lab(u) != "unclear"]
            negd = [u for u in neg if lab(u) != "unclear"]
            prec = sum(lab(u) == "yes" for u in posd) / len(posd) if posd else None
            npv = sum(lab(u) == "no" for u in negd) / len(negd) if negd else None
            rec = None
            if fam == "swap_v2fresh" and os.path.exists(f"{OUT}/audit_strata_prev_swapv2.json"):
                pz = json.load(open(f"{OUT}/audit_strata_prev_swapv2.json"))
                prev[(fam, True)], prev[(fam, False)] = pz.get("present", 0), pz.get("not_present", 0)
            if prec is not None and npv is not None and fam in fams:
                pp, pn = prev[(fam, True)], prev[(fam, False)]
                tp, fn = pp * prec, pn * (1 - npv)
                rec = tp / (tp + fn) if tp + fn else None
            rows.append(dict(judge=j, family=fam, n=len(us), n_pos=len(pos), n_neg=len(neg),
                             coverage=round(len(posd + negd) / len(us), 3) if us else None,
                             precision=round(prec, 3) if prec is not None else None, npv=round(npv, 3) if npv is not None else None,
                             recall_weighted=round(rec, 3) if rec is not None else None,
                             passes_90=bool(prec is not None and rec is not None and prec >= .9 and rec >= .9)))
    if len(labels) == 2:
        us = [u for u in items if u in labels["qwen"] and u in labels["glm"]]
        a, b = [labels["qwen"][u] for u in us], [labels["glm"][u] for u in us]
        rows.append(dict(judge="qwen~glm", family="all", n=len(us), agreement=round(sum(x == y for x, y in zip(a, b)) / len(us), 3) if us else None,
                         kappa=round(kappa(a, b), 3) if us else None))
    # current-parser (v2) predictions on the same judged synthetic items, reweighted to the frozen v1 strata
    pv = os.path.join(OUT, "audit_strata_prev_v1.json")
    if os.path.exists(pv):
        prev1 = json.load(open(pv))
        cur = {a["key"]: a for a in acct if a["task"] == "h2"}
        nstrat = collections.Counter((it["family"], it["stratum"]) for it in items.values() if it["kind"] == "synthetic")
        for j in judges:
            for fam in ("modaff", "swap", "pointer", "bool"):
                tp = fp = fn = 0.0
                n = 0
                for u, it in items.items():
                    if it["kind"] != "synthetic" or it["family"] != fam:  # first (v1-stratified) sample only
                        continue
                    lb = labels[j].get(u) if j != "consensus" else (labels["qwen"].get(u) if labels["qwen"].get(u) == labels["glm"].get(u) else None)
                    if lb in (None, "unclear") or it["key"] not in cur:
                        continue
                    pred = cur[it["key"]]["step_status"].get(str(it["step"])) == "present"
                    w = prev1.get(f"{fam}|{it['stratum'] == 'present'}", 0) / nstrat[(fam, it["stratum"])]
                    n += 1
                    tp += w * (pred and lb == "yes")
                    fp += w * (pred and lb == "no")
                    fn += w * ((not pred) and lb == "yes")
                prec = tp / (tp + fp) if tp + fp else None
                rec = tp / (tp + fn) if tp + fn else None
                rows.append(dict(judge=j, family=fam + "_parser_v2", n=n, precision=round(prec, 3) if prec is not None else None,
                                 recall_weighted=round(rec, 3) if rec is not None else None,
                                 passes_90=bool(prec is not None and rec is not None and prec >= .9 and rec >= .9)))
    wcsv(f"{RES}/audit.csv", rows)
    for r in rows:
        print(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--summarize", action="store_true")
    ap.add_argument("--freeze-swap-v2", action="store_true")
    ap.add_argument("--name")
    ap.add_argument("--port", type=int)
    a = ap.parse_args()
    if a.freeze:
        freeze()
    elif a.freeze_swap_v2:
        freeze_swap_v2()
    elif a.summarize:
        summarize()
    else:
        annotate(a.port, a.name)


if __name__ == "__main__":
    main()
