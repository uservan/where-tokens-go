"""Phase I §I2: what is inside the residual (H1 'connective') text? (CPU + local annotator lanes)

--task spans   sample up to 30,000 H2 natural traces (15,000 S/D pairs keyed by model, base, seed; balanced over
               model x family x length, hash order), recompute the H1 segment labels and exact token partition, and split
               every connective segment by the frozen rules below (first match in priority order). Assert per trace that
               the buckets sum to the reasoning tokens. -> outputs/phase_i/i2/spans.jsonl (aggregates per trace)
--task freeze  600 audit spans stratified by rule class x model (blind split only), with the surrounding segments
--task annotate --name qwen|glm --port P   blinded labels (annotator sees the span, two segments of context on each
               side and the class definitions; never the rule label, model or depth)
--task stats   per-class precision / recall (stratum-weighted), confusion, inter-annotator agreement; signed S-D
               contributions per trace (negatives kept), sharp sensitivity (unresolved -> substantive), both-correct vs
               unconditional, cluster bootstrap by base instance within family x length cells. -> results/phase_i/i2/
Rules were written on development-split traces only and are frozen by RULES_SHA (stored with every output).
"""
import argparse
import collections
import hashlib
import json
import os
import re

from i_common import OUT, RES, h256, load_jsonl, wcsv, wjsonl

I2 = f"{OUT}/i2"
CLASSES = ("formatting", "uncertainty", "self_check", "premise", "derivation", "plan", "unresolved")
DEFS = {
    "formatting": "talks about the answer format or the final output (boxed, letter, what the prompt/user asks to output), "
                  "or states the final answer choice",
    "uncertainty": "expresses doubt, hesitation or considers an alternative (wait, hmm, maybe, actually, or, a question)",
    "self_check": "checks, verifies or confirms an earlier result (check, verify, yes, good, correct, consistent)",
    "premise": "restates or copies information given in the problem (initial value, the rules, the list of steps/options)",
    "derivation": "carries out part of the computation or state tracking (arithmetic, a state, a move, a truth value) "
                  "that is not a restatement of the question",
    "plan": "announces what to do next or how to proceed (let's, we need to, first, then, simulate, compute)",
    "unresolved": "none of the above / cannot tell",
}
RX = {
    "formatting": re.compile(r"\\boxed|\bboxed\b|\bformat\b|\bfinal (?:answer|channel|output|response)\b|\bletter\b|\boutput\b|"
                             r"\bprompt\b|\buser\b|\bthey (?:want|request|ask|say)|\bmultiple[- ]choice\b|^\s*options?\s*:|"
                             r"\bexplanation\b|\bin (?:the )?final\b|\banswer (?:is|should be|would be|=)\b|\bso answer\b", re.I),
    "uncertainty": re.compile(r"\b(?:wait|hmm+|maybe|perhaps|alternatively|not sure|unsure|actually|might|possibly|unless|however|"
                              r"or maybe|hold on|but)\b|\?", re.I),
    "self_check": re.compile(r"\b(?:check|checks|checking|verify|verified|verification|double[- ]check|re-?check|confirm|confirmed|"
                             r"sanity|make sure|consistent|yes|good|correct|indeed|ok|okay|matches|right)\b", re.I),
    "derivation": re.compile(r"\d+\s*[*x×·+\-/]\s*\d+|=|->|→|⇒|\bmod\b|\brem\b|\bremainder\b|\bswap|\bbox\s*\d|\bmoves?\b|\btrue\b|"
                             r"\bfalse\b|¬|\bnot\s+[a-z]+|\bat\s*\d|\b[a-z]{2}\d{2}\b|\bx_?\d+\b|\bS\d+\b", re.I),
    "premise": re.compile(r"\b(?:start(?:s|ing)? (?:at|with)|initial(?:ly)?|given|we have|there are|the following|holds the number|"
                          r"rules?\s*\d*\s*:|\d+\s+(?:updates|steps|swaps|rules|arrows|hops|boxes))\b", re.I),
    "plan": re.compile(r"\b(?:let'?s|let us|we need|need to|need|i need|we'll|we will|i'll|first|then|next|now|step by step|simulate|"
                       r"compute|solve|go through|follow|apply|we can|iterate|track|proceed)\b", re.I),
}
PRIORITY = ("formatting", "uncertainty", "self_check", "premise_overlap", "derivation", "premise", "plan")
RULES_SHA = hashlib.sha1(json.dumps([PRIORITY, {k: v.pattern for k, v in RX.items()}]).encode()).hexdigest()[:12]


def grams(s, n=4):
    w = re.findall(r"[a-z0-9]+", s.lower())
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def classify(seg, prompt_grams):
    for c in PRIORITY:
        if c == "premise_overlap":
            g = grams(seg)
            if g and len(g & prompt_grams) / len(g) >= .5:
                return "premise"
            continue
        if RX[c].search(seg):
            return c
    return "unresolved"


_W = {}


def _init():
    from transformers import AutoTokenizer
    from loops import MODELS
    import h1_parse as H
    for m in ("tml", "dory"):
        t = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        _W[m] = (t, t(H.END[m], add_special_tokens=False)["input_ids"][0])
    _W["man"] = {r["base"]: r for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl"))}


def seg_account(r, keep_text=False):
    """H1 labels + exact token partition per segment (same rules as h1_parse.account), connective split by RX."""
    import bisect
    import h1_parse as H
    m = r["model"]
    tok, end = _W[m]
    I = _W["man"][r["base"]]
    A, L = I["worlds"]["A"]["states"], r["length"]
    P = H.parse(m, r["family"], I["inst"], A, r["out"], L)
    text, segs, events = P["text"], P["segs"], P["events"]
    first = {}
    for si, st, k in events:
        if k == "correct" and 1 <= st < L:
            first[st] = min(first.get(st, si), si)
    firsts = set(first.values())
    final_ev = {si for si, st, k in events if st == L}
    pg = grams(I["worlds"]["A"]["prompt_text"])
    lab = []
    for si, (a, b, p) in enumerate(segs):
        kinds = {k for s2, st, k in events if s2 == si}
        if si in firsts:
            lab.append("first_update")
        elif "wrong" in kinds:
            lab.append("wrong")
        elif "correct" in kinds or si in final_ev:
            lab.append("restatement")
        elif "ambiguous" in kinds:
            lab.append("unknown")
        else:
            lab.append("c:" + classify(text[a:b], pg))
    enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
    offs = enc["offset_mapping"]
    seg_tok = [0] * len(segs)
    starts = [a for a, b, p in segs]
    pre = 0
    for (a, b) in offs:
        k = bisect.bisect_right(starts, a) - 1
        if k < 0:
            pre += 1
        else:
            if a >= segs[k][1] and k + 1 < len(segs):
                k += 1
            seg_tok[k] += 1
    bk = collections.Counter()
    bk["c:unresolved"] += pre  # leading whitespace (H1: connective)
    for si, n in enumerate(seg_tok):
        bk[lab[si]] += n
    assert sum(bk.values()) == len(offs), (sum(bk.values()), len(offs))
    rec = dict(key=r["key"], model=m, P=r["P"], base=r["base"], family=r["family"], length=L, split=r["split"], seed=r["seed"],
               n_reason_tok=len(offs), buckets=dict(bk), correct=None, cap=r["finish"] == "length" or not r["closed"],
               rules=RULES_SHA)
    from g_grade import extract, mc_pick
    p_ = extract(m, r["out"])
    rec["correct"] = p_ is not None and mc_pick(p_, 4) == r["gold"]
    if keep_text:
        rec["_segs"] = [(text[a:b], lab[i], seg_tok[i]) for i, (a, b, p) in enumerate(segs)]
        rec["_question"] = I["worlds"]["A"]["prompt_text"]
    return rec


def sample_traces(n_pairs=15000):
    SD = {"tml": (1, 5), "dory": (1, 4)}
    pairs = collections.defaultdict(dict)
    for m, (S, D) in SD.items():
        for P in (S, D):
            for r in load_jsonl(f"outputs/phase_h/gen/h2_{m}_p{P}.jsonl"):
                pairs[(m, r["base"], r["seed"])][P] = r
    cells = collections.defaultdict(list)
    for (m, b, s), v in pairs.items():
        if len(v) == 2:
            x = next(iter(v.values()))
            cells[(m, x["family"], x["length"])].append((m, b, s))
    per = n_pairs // len(cells)
    out = []
    for c in sorted(cells):
        ks = sorted(cells[c], key=lambda k: h256("i2", *k))[:per]
        for k in ks:
            out += list(pairs[k].values())
    return out


def spans():
    import multiprocessing as mp
    os.makedirs(I2, exist_ok=True)
    path = f"{I2}/spans.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    todo = [r for r in sample_traces() if r["key"] not in done]
    print(f"[i2 spans] todo={len(todo)} rules={RULES_SHA}", flush=True)
    with mp.Pool(6, initializer=_init) as pool, open(path, "a") as fh:
        for i, rec in enumerate(pool.imap_unordered(seg_account, todo, chunksize=32)):
            fh.write(json.dumps(rec) + "\n")
            if i % 5000 == 0:
                print(f"[i2 spans] {i}/{len(todo)}", flush=True)


def freeze():
    path = f"{I2}/audit_frozen.jsonl"
    assert not os.path.exists(path), "frozen"
    _init()
    keys = {r["key"] for r in load_jsonl(f"{I2}/spans.jsonl") if r["split"] != "dev"}
    tr = [r for r in sample_traces() if r["key"] in keys]
    tr.sort(key=lambda r: h256("i2aud", r["key"]))
    want = {(c, m): 600 // (len(CLASSES) * 2) for c in CLASSES for m in ("tml", "dory")}
    extra = 600 - sum(want.values())
    for c in CLASSES[:extra]:
        want[(c, "tml")] += 1
    got = collections.Counter()
    pool_n = collections.Counter()
    items = []
    for r in tr:
        if all(got[k] >= v for k, v in want.items()) and len(items) >= 600:
            break
        a = seg_account(r, keep_text=True)
        segs = a["_segs"]
        for i, (t, lab, n) in enumerate(segs):
            if not lab.startswith("c:"):
                continue
            c = lab[2:]
            pool_n[(c, r["model"])] += n
            k = (c, r["model"])
            if got[k] >= want[k] or len(t.strip()) < 2:
                continue
            if int(h256("i2pick", r["key"], i)[:4], 16) % 7:  # spread picks across traces
                continue
            got[k] += 1
            ctx_b = " ".join(s for s, _, _ in segs[max(0, i - 2):i])
            ctx_a = " ".join(s for s, _, _ in segs[i + 1:i + 3])
            items.append(dict(uid=h256("i2uid", r["key"], i)[:16], key=r["key"], model=r["model"], rule=c, text=t,
                              before=ctx_b[-600:], after=ctx_a[:600], question=a["_question"], seg_tokens=n))
    wjsonl(path, items)
    json.dump(dict(n=len(items), by_stratum={f"{c}|{m}": got[(c, m)] for c, m in want}, rules=RULES_SHA),
              open(f"{I2}/audit_meta.json", "w"), indent=1)
    print(len(items), dict(got))


def annotate(port, name):
    import concurrent.futures as cf
    import requests
    from episodes import ANNOTATORS
    items = load_jsonl(f"{I2}/audit_frozen.jsonl")
    out = f"{I2}/audit_labels_{name}.jsonl"
    done = {r["uid"] for r in load_jsonl(out)}
    url = f"http://127.0.0.1:{port}/v1"
    served = requests.get(f"{url}/models").json()["data"][0]["id"]
    schema = {"type": "object", "properties": {"label": {"type": "string", "enum": list(CLASSES)}}, "required": ["label"]}
    defs = "\n".join(f"- {k}: {v}" for k, v in DEFS.items())
    order = sorted(CLASSES, key=lambda c: h256("i2order", c))  # class list order fixed, unrelated to rule priority

    def one(it):
        content = (f"You annotate one sentence (SPAN) from a model's step-by-step reasoning about the PUZZLE below. Choose the "
                   f"single best category for the SPAN only (context is shown for reference):\n{defs}\nCategories in any order: "
                   f"{', '.join(order)}.\n\nPUZZLE:\n{it['question']}\n\nCONTEXT BEFORE:\n{it['before']}\n\nSPAN:\n{it['text']}\n\n"
                   f"CONTEXT AFTER:\n{it['after']}\n\nAnswer with JSON only: {{\"label\": <category>}}.")
        body = {"model": served, "messages": [{"role": "user", "content": content}], "temperature": 0.6, "top_p": 0.95,
                "max_tokens": 8192, "chat_template_kwargs": ANNOTATORS[name]["kwargs"],
                "response_format": {"type": "json_schema", "json_schema": {"name": "i2", "schema": schema}}}
        for _ in range(3):
            try:
                resp = requests.post(f"{url}/chat/completions", json=body, timeout=3600).json()
                return dict(uid=it["uid"], annotator=name, label=json.loads(resp["choices"][0]["message"]["content"])["label"])
            except Exception:
                continue
        return None
    todo = [it for it in items if it["uid"] not in done]
    print(f"[i2aud {name}] todo={len(todo)}", flush=True)
    with cf.ThreadPoolExecutor(48) as ex, open(out, "a") as fh:
        for r in ex.map(one, todo):
            if r:
                fh.write(json.dumps(r) + "\n")
                fh.flush()


def audit_stats():
    items = {it["uid"]: it for it in load_jsonl(f"{I2}/audit_frozen.jsonl")}
    if not items:
        return [], [], {}
    lab = {n: {r["uid"]: r["label"] for r in load_jsonl(f"{I2}/audit_labels_{n}.jsonl")} for n in ("qwen", "glm")}
    # stratum weights: total connective tokens per (class, model) in the traces / sampled tokens per stratum
    S = load_jsonl(f"{I2}/spans.jsonl")
    tot = collections.Counter()
    for r in S:
        if r["split"] != "dev":
            for k, v in r["buckets"].items():
                if k.startswith("c:"):
                    tot[(k[2:], r["model"])] += v
    samp = collections.Counter((it["rule"], it["model"]) for it in items.values())
    w = {k: tot[k] / max(1, samp[k]) for k in samp}
    rows, conf = [], []
    judges = {"qwen": lab["qwen"], "glm": lab["glm"],
              "consensus": {u: lab["qwen"][u] for u in lab["qwen"] if lab["glm"].get(u) == lab["qwen"][u]}}
    verdict = {}
    for jn, J in judges.items():
        for c in CLASSES:
            pr = [it for u, it in items.items() if it["rule"] == c and u in J]
            prec = sum(J[it["uid"]] == c for it in pr) / len(pr) if pr else None
            num = sum(w[(it["rule"], it["model"])] for u, it in items.items() if u in J and J[u] == c and it["rule"] == c)
            den = sum(w[(it["rule"], it["model"])] for u, it in items.items() if u in J and J[u] == c)
            rec = num / den if den else None
            rows.append(dict(judge=jn, cls=c, n_rule=len(pr), precision=None if prec is None else round(prec, 3),
                             recall_weighted=None if rec is None else round(rec, 3),
                             coverage=round(len(pr) / max(1, sum(it["rule"] == c for it in items.values())), 3)))
            if jn == "consensus":
                verdict[c] = "confirmatory" if prec is not None and rec is not None and prec >= .9 and rec >= .9 else "exploratory"
        for c in CLASSES:
            for d in CLASSES:
                n = sum(1 for u, it in items.items() if u in J and it["rule"] == c and J[u] == d)
                if n:
                    conf.append(dict(judge=jn, rule=c, annotator=d, n=n))
    both = [u for u in items if u in lab["qwen"] and u in lab["glm"]]
    agree = sum(lab["qwen"][u] == lab["glm"][u] for u in both) / len(both) if both else None
    rows.append(dict(judge="qwen_vs_glm", cls="_all", n_rule=len(both), precision=None if agree is None else round(agree, 3)))
    return rows, conf, verdict


def stats():
    import numpy as np
    from h_stats import boot, summarize
    os.makedirs(f"{RES}/i2", exist_ok=True)
    rows, conf, verdict = audit_stats()
    wcsv(f"{RES}/i2/audit.csv", rows)
    wcsv(f"{RES}/i2/audit_confusion.csv", conf)
    S = [r for r in load_jsonl(f"{I2}/spans.jsonl") if r["split"] != "dev"]
    SD = {"tml": (1, 5), "dory": (1, 4)}
    by = collections.defaultdict(dict)
    for r in S:
        by[(r["model"], r["base"], r["seed"])][r["P"]] = r
    cats = ["first_update", "restatement", "wrong", "unknown"] + [f"c:{c}" for c in CLASSES]
    out = []
    for m, (Sd, Dd) in SD.items():
        prs = [v for (mm, b, s), v in by.items() if mm == m and Sd in v and Dd in v]
        for sel in ("unconditional", "both_correct_uncapped"):
            pp = [v for v in prs if sel == "unconditional" or (v[Sd]["correct"] and v[Dd]["correct"] and not v[Sd]["cap"] and not v[Dd]["cap"])]
            # average seeds within base instance first
            inst = collections.defaultdict(list)
            for v in pp:
                inst[(v[Sd]["base"], v[Sd]["family"], v[Sd]["length"])].append(v)
            for cat in cats + ["_total", "_sharp_substantive", "_sharp_residual"]:
                def val(v, P):
                    b = v[P]["buckets"]
                    if cat == "_total":
                        return v[P]["n_reason_tok"]
                    if cat == "_sharp_substantive":  # unresolved tokens assigned to substantive work
                        return b.get("first_update", 0) + b.get("c:derivation", 0) + b.get("c:unresolved", 0)
                    if cat == "_sharp_residual":
                        return sum(x for k, x in b.items() if k.startswith("c:") and k not in ("c:derivation", "c:unresolved"))
                    return b.get(cat, 0)
                vals, cells = [], []
                for (base, fam, L), vs in inst.items():
                    vals.append(np.mean([val(v, Sd) - val(v, Dd) for v in vs]))
                    cells.append((fam, L))
                if len(vals) < 5:
                    continue
                pt, bs = boot(vals, cells)
                lo, hi, p = summarize(pt, bs)
                out.append(dict(model=m, selection=sel, bucket=cat, n_instances=len(vals), S_minus_D_tokens=round(pt, 2),
                                lo=round(lo, 2), hi=round(hi, 2), p=round(p, 5),
                                status=verdict.get(cat[2:], "") if cat.startswith("c:") else ""))
    from i_boot import add_bh
    wcsv(f"{RES}/i2/contributions.csv", add_bh(out))
    # descriptive shares per model x depth
    desc = []
    for (m, P), g in sorted(_group(S).items()):
        tot = sum(r["n_reason_tok"] for r in g)
        bk = collections.Counter()
        for r in g:
            bk.update(r["buckets"])
        desc.append(dict(model=m, P=P, n_traces=len(g), mean_reason_tok=round(tot / len(g), 1),
                         **{f"share_{k}": round(v / tot, 4) for k, v in sorted(bk.items())}))
    wcsv(f"{RES}/i2/shares.csv", desc)
    json.dump(dict(rules=RULES_SHA, verdict=verdict, n_traces=len(S)), open(f"{RES}/i2/meta.json", "w"), indent=1)
    print(verdict)


def _group(S):
    g = collections.defaultdict(list)
    for r in S:
        g[(r["model"], r["P"])].append(r)
    return g


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=["spans", "freeze", "annotate", "stats"])
    ap.add_argument("--name")
    ap.add_argument("--port", type=int)
    a = ap.parse_args()
    if a.task == "spans":
        spans()
    elif a.task == "freeze":
        freeze()
    elif a.task == "annotate":
        annotate(a.port, a.name)
    else:
        stats()
