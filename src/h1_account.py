"""Phase H §H1 runner: per-trace accounting rows for every synthetic generation (H2, H3, H4 continuations, pilots
excluded) and argument metrics for logic traces (H6 and G1 LogiQA/ReClor). Incremental: keys already processed are
skipped, so it can run repeatedly while shards arrive. No text is written, only aggregates per trace.
  python src/h1_account.py  -> outputs/phase_h/h1/acct.jsonl, outputs/phase_h/h1/args.jsonl
"""
import glob
import json
import multiprocessing as mp
import os
import re

from h_gen import load_jsonl

GEN = "outputs/phase_h/gen"
OUT = "outputs/phase_h/h1"
MAN = "outputs/phase_h/manifest/h2_instances.jsonl"
_W = {}


def _init():
    from transformers import AutoTokenizer
    from loops import MODELS
    import h1_parse as H
    for m in ("tml", "dory"):
        t = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        _W[m] = (t, t(H.END[m], add_special_tokens=False)["input_ids"][0])
    _W["man"] = {r["base"]: r for r in map(json.loads, open(MAN))}


def grade_mc(model, out, gold, n=4):
    from g_grade import extract, mc_pick
    p = extract(model, out)
    return p is not None and mc_pick(p, n) == gold


COMPACT_RX = {"modaff": r"^\s*x_?\{?(\d+)\}?\s*=\s*(\d+)\s*$", "pointer": r"^\s*k_?\{?(\d+)\}?\s*=\s*([a-z]{2}\d{2})\s*$",
              "swap": r"^\s*S_?\{?(\d+)\}?\s*=\s*\[([^\]]*)\]\s*$", "bool": r"^\s*([a-z]+)\s*=\s*(true|false)\s*$"}


def compact_compliance(fam, inst, A, text, L):
    """Lines in the requested compact format: indices covered, exact sequence correctness, free tokens before."""
    got, first = {}, None
    for m in re.finditer(COMPACT_RX[fam], text, re.M | re.I):
        if fam == "bool":
            if m.group(1) not in inst["names"]:
                continue
            i, v = inst["names"].index(m.group(1)), m.group(2).lower()
        elif fam == "swap":
            i = int(m.group(1))
            objs = [o.strip().replace("the ", "") for o in m.group(2).split(",")]
            v = ", ".join(f"box {k + 1}: {o}" for k, o in enumerate(objs))
        else:
            i, v = int(m.group(1)), m.group(2)
        if 1 <= i <= L:
            got.setdefault(i, v)
            first = m.start() if first is None else first
    idx = set(got)
    return dict(fmt_steps=len(idx), fmt_complete=idx >= set(range(1, L + 1)),
                fmt_exact=idx >= set(range(1, L + 1)) and all(got[i] == A[i] for i in range(1, L + 1)),
                fmt_first_char=first)


def one(r):
    import h1_parse as H
    m = r["model"]
    tok, end = _W[m]
    I = _W["man"][r["base"]]
    A = I["worlds"]["A"]["states"]
    L = r["length"]
    out = r["out"]
    prefix = ""
    if r["task"] == "h4":
        prefix = r["h4"]["prefix"]
        out = H.HEADER[m] + prefix + (out[len(H.HEADER[m]):] if out.startswith(H.HEADER[m]) else out)
    a = H.account(m, tok, r["family"], I["inst"], A, out, r["ids"], end, L)
    row = dict(key=r["key"], task=r["task"], model=m, P=r["P"], base=r["base"], family=r["family"], length=L, split=r["split"],
               seed=r["seed"], arm=r["arm"], budget=r.get("budget"), h2_idx=I.get("h2_idx"), h3_idx=I.get("h3_idx"),
               h4_idx=I.get("h4_idx"), correct=grade_mc(m, r["out"], r["gold"]), cap=r["finish"] == "length" or not r["closed"],
               n_gen=r["n_gen"], n_reason_ids=r["n_reason"], **{k: a[k] for k in ("n_reason_tok", "buckets", "eligible", "present",
                                                                                    "ambiguous", "cov_lo", "cov_hi", "n_wrong",
                                                                                    "n_repeats", "n_corrected")},
               step_status={j: s["status"] for j, s in a["steps"].items()}, fu_tok=a["fu_tok"], first_tok_pos=a["first_tok_pos"],
               step_wrong={j: s["n_wrong"] for j, s in a["steps"].items() if s["n_wrong"]})
    if r["task"] == "h3":
        text, _ = H.reasoning_text(m, r["out"])
        cc = compact_compliance(r["family"], I["inst"], A, text, L)
        if cc["fmt_first_char"] is not None:
            enc = tok(text[:cc["fmt_first_char"]], add_special_tokens=False)["input_ids"]
            cc["free_tokens_before_format"] = len(enc)
        row.update(cc)
    if r["task"] == "h4":
        k = r["h4"]["k"]
        # the continuation alone: midpoint regeneration and wrong-state propagation
        cont_only = r["out"]
        c2 = H.account(m, tok, r["family"], I["inst"], A, cont_only if cont_only.startswith(H.HEADER[m]) else H.HEADER[m] + cont_only,
                       r["ids"], end, L)
        row.update(mid_regenerated=c2["steps"].get(k, {}).get("status") == "present" if k < L else None,
                   wrong_answer=grade_mc(m, r["out"], {v: kk for kk, v in zip("ABCD", I["options"])}.get(r["h4"]["wrong_answer"], "?")),
                   n_prefix_tok=len(tok(prefix, add_special_tokens=False)["input_ids"]), leak=r["h4"]["leak"])
    return row


def one_arg(x):
    import h1_parse as H
    r, src = x
    m = r["model"]
    tok, _ = _W[m]
    a = H.argument_metrics(m, tok, r["out"])
    return dict(key=r["key"], src=src, model=m, P=r["P"], qid=r["qid"], dataset=r["dataset"], order=r.get("order"), seed=r["seed"],
                correct=grade_mc(m, r["out"], r["gold"], r.get("n_options", 4)), cap=r["finish"] == "length", n_gen=r["n_gen"], **a)


def main():
    os.makedirs(OUT, exist_ok=True)
    path, apath = f"{OUT}/acct.jsonl", f"{OUT}/args.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    adone = {r["key"] for r in load_jsonl(apath)}
    todo = []
    for f in sorted(glob.glob(f"{GEN}/h[234]_*.jsonl")):
        for r in load_jsonl(f):
            if r["key"] not in done:
                done.add(r["key"])
                todo.append(r)
    atodo = []
    for f in sorted(glob.glob(f"{GEN}/h6_*.jsonl")):
        for r in load_jsonl(f):
            if r["key"] not in adone:
                adone.add(r["key"])
                atodo.append((r, "h6"))
    # G1 LogiQA / ReClor traces (natural logic corpus, H0/H1 exploratory)
    man = {q["qid"]: q for q in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl"))}
    for f in sorted(glob.glob("outputs/phase_g/g1/*.jsonl")):
        for r in load_jsonl(f):
            q = man.get(r.get("qid"))
            if not q or q["dataset"] not in ("logiqa", "reclor"):
                continue
            k = "g1:" + r["key"]
            if k in adone:
                continue
            adone.add(k)
            atodo.append((dict(r, key=k, dataset=q["dataset"], gold=q["gold"], n_options=q["n_options"], P=r.get("depth"),
                               n_gen=r["n_gen"], finish=r["finish"]), "g1"))
    print(f"[h1] synthetic todo={len(todo)} logic todo={len(atodo)}", flush=True)
    with mp.Pool(3, initializer=_init) as pool:
        with open(path, "a") as fh:
            for i, row in enumerate(pool.imap_unordered(one, todo, chunksize=16)):
                fh.write(json.dumps(row) + "\n")
                if i % 5000 == 0:
                    print(f"[h1] {i}/{len(todo)}", flush=True)
        with open(apath, "a") as fh:
            for row in pool.imap_unordered(one_arg, atodo, chunksize=16):
                fh.write(json.dumps(row) + "\n")
    print("[h1] done", flush=True)


if __name__ == "__main__":
    main()
