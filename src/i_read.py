"""Phase I readouts on frozen writer prefixes (reader = this server's depth; fresh request per prefix).

--task i3   label scoring. Prefix = prompt ids + writer header ids + first `cut` reasoning ids (exact ids, never
            retokenized), then the native close + answer cue, identical for every reader. Each option label is scored as
            its entire token sequence after the part shared by all labels, including the closing brace (full sequence
            log-likelihood, chained single-token reads so prefix caching applies), normalized over the valid choices.
            Cut 0 is writer-independent (prompt + native header only): scored once per question and reader.
            cut 'end': the frozen final reasoning prefix of a trajectory that closed naturally (never its final text).
            A cut >= the writer's reasoning length is not live: a row with survived=False carries the natural answer
            (used by the full-budget policy view, never padded with future reasoning).
            10% (hash) repeats: alternate cue at every cut; a rotated option order at cut 0 (at cut > 0 the frozen
            reasoning names option letters, so a permutation would change its content - logged deviation).
--task i5   forced answer: prefix + native close (no label, no cue), greedy, 64 new tokens, parsed with the existing
            grader (invalid = incorrect). Cuts 0/128/512/1024/2048.
--task i4mc cut-0 label scoring for every Phase F/G MC question with a trajectory (I4 initial uncertainty).
Options: --source hist|i8   --cuts 0,32,...   --subset i7 (I7 MC IDs)   --writers 1 (writer depths to read)
  -> outputs/phase_i/gen/{task}_{source}_{m}_r{P}.jsonl
"""
import argparse
import collections
import json
import math
import os

from i_common import (ALT_CUE, CFG, CLOSE, CUE, GEN, HEADER, LET, MAN, SD, h256, key, load_jsonl, sha)

CUTS3 = (0, 32, 64, 128, 256, 512, 1024, 2048, 4096)
CUTS5 = (0, 128, 512, 1024, 2048)


def writers(m, source, subset=None, hdr=()):
    """-> list of writer rows (qid, writer, prompt_ids, ids, n_header, n_reason, closed, correct, ...) + question map."""
    if source == "hist":
        Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/panel.jsonl"))}
        W = load_jsonl(f"{MAN}/writers_hist_{m}.jsonl")
    else:
        from g_grade import extract, grade
        Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/i8_questions.jsonl")) if q["order"] == "canonical"}
        W = []
        for P in SD[m]:
            for r in load_jsonl(f"{GEN}/i8_{m}_p{P}.jsonl"):
                if r["seed"] != 9101:
                    continue
                q = Q[r["qid"]]
                nh = len(hdr) if hdr and r["ids"][:len(hdr)] == list(hdr) else 0
                pred = extract(m, r["out"])
                W.append(dict(qid=r["qid"], dataset=r["dataset"], writer=P, src="i8", src_key=r["key"], prompt_ids=r["prompt_ids"],
                              ids=r["ids"], n_header=nh, n_reason=r["n_reason"] - nh, closed=r["closed"], finish=r["finish"],
                              capped=r["finish"] == "length", correct=bool(grade("mc", pred, q["gold"], q["n_options"])), pred=pred))
    if subset:
        sub = set(json.load(open(f"{MAN}/subsets.json"))[subset])
        W = [w for w in W if w["qid"] in sub]
    return W, Q


def prefix_ids(w, cut):
    """Frozen prefix for a reader: prompt + writer header + first `cut` reasoning ids ('end' = all reasoning ids,
    never the final text). None if the writer's reasoning ended at or before the cut (not live)."""
    nh = w["n_header"]
    reason = w["ids"][nh:nh + w["n_reason"]]
    if cut == "end":
        return w["prompt_ids"] + w["ids"][:nh] + reason
    if cut > 0 and w["n_reason"] <= cut:
        return None
    return w["prompt_ids"] + w["ids"][:nh] + reason[:cut]


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--source", default="hist")
    ap.add_argument("--cuts", default="")
    ap.add_argument("--subset", default="")
    ap.add_argument("--writers", default="")
    ap.add_argument("--conc", type=int, default=96)
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    from g_grade import extract, mc_pick
    m, R = a.model, a.depth
    c = Client(m, a.backend, a.port)
    hdr = c.enc(HEADER[m]) if HEADER[m] else []
    cuts = [int(x) for x in a.cuts.split(",")] if a.cuts else list(CUTS3 if a.task == "i3" else CUTS5)
    tag = f"{a.task}_{a.source}{'_' + a.subset if a.subset else ''}_{m}_r{R}"
    path = f"{GEN}/{tag}.jsonl"
    if a.task in ("i5cue", "i5g256"):  # Phases J-L I-repair 3 readouts: written under outputs/phase_jkl (Phase I files untouched)
        os.makedirs("outputs/phase_jkl/gen", exist_ok=True)
        path = f"outputs/phase_jkl/gen/ir3_{tag}.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    seqs = {}

    def label_seqs(K, cue):
        if (K, cue) not in seqs:
            encs = [c.enc(CLOSE[m] + cue + L + "}") for L in LET[:K]]
            n = 0
            while all(len(e) > n for e in encs) and len({e[n] for e in encs}) == 1:
                n += 1
            seqs[(K, cue)] = (encs[0][:n], [e[n:] for e in encs])
        return seqs[(K, cue)]

    def score(base, K, cue):
        shared, rest = label_seqs(K, cue)
        ctx = base + shared
        first = c.label_lp(ctx, sorted({r[0] for r in rest}))
        f = dict(zip(sorted({r[0] for r in rest}), first))
        lps = []
        for r in rest:
            lp = f[r[0]]
            for i in range(1, len(r)):
                if lp is None:
                    break
                x = c.label_lp(ctx + r[:i], [r[i]])[0]
                lp = None if x is None else lp + x
            lps.append(lp)
        return lps

    def summarize(lps, gold):
        gi = LET.index(gold)
        ok = [x for x in lps if x is not None]
        if not ok:
            return dict(label_lp=lps, missing=len(lps))
        z = max(ok) + math.log(sum(math.exp(x - max(ok)) for x in ok))
        p = [math.exp(x - z) if x is not None else 0.0 for x in lps]
        others = [x for i, x in enumerate(lps) if i != gi and x is not None]
        srt = sorted(p, reverse=True)
        return dict(label_lp=lps, missing=sum(x is None for x in lps), gold_p=p[gi],
                    margin=(lps[gi] - max(others)) if lps[gi] is not None and others else None,
                    entropy=-sum(x * math.log(x) for x in p if x > 0), top1=LET[p.index(srt[0])],
                    top2_gap=srt[0] - srt[1] if len(srt) > 1 else None,
                    brier=sum((x - (i == gi)) ** 2 for i, x in enumerate(p)))

    jobs = []
    if a.task == "i6p":  # I6 initial probability shift: cut-0 label scoring of every arm's prompt (reader = depth)
        from i_gen import ARMS6, i6_prompt
        for q in [x for x in map(json.loads, open(f"{MAN}/panel.jsonl")) if x["i6"]]:
            for arm in ARMS6:
                k = key(lane="i6p", model=m, qid=q["qid"], reader=R, cut=0, arm=arm)
                if k not in done:
                    jobs.append(dict(kind="i6p", k=k, q=dict(q, prompt_text=i6_prompt(q, arm)), w=None, cut=0, cue=CUE,
                                     arm=arm, rep=0))
    elif a.task == "i4mc":
        import g_baseline as GB
        from data import load_questions
        g1 = {r["qid"]: r for r in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl")) if r["kind"] == "mc"}
        qs = [dict(qid=q, dataset=r["dataset"], prompt_text=r["prompt_text"], gold=r["gold"], n_options=r["n_options"]) for q, r in g1.items()]
        have = {r["qid"] for r in GB.load_g0()[0] if r["dataset"] in ("gpqa", "mmlupro")}
        for ds in ("gpqa", "mmlupro"):
            for q in load_questions(ds, 198 if ds == "gpqa" else 12100):
                if q["qid"] in have:
                    qs.append(dict(qid=q["qid"], dataset=ds, prompt_text=q["prompt_text"], gold=q["answer"],
                                   n_options=4 if ds == "gpqa" else q["meta"]["n_options"]))
        for q in qs:
            k = key(lane="i3", model=m, qid=q["qid"], reader=R, cut=0, arm="cue")  # identical key to the I3 cut-0 row
            if k not in done:
                jobs.append(dict(kind="i3", k=k, q=q, w=None, cut=0, cue=CUE, arm="cue", rep=0))
    else:
        W, Q = writers(m, a.source, a.subset or None, hdr)
        wsel = {int(x) for x in a.writers.split(",")} if a.writers else set(SD[m])
        W = [w for w in W if w["writer"] in wsel]
        seen0 = set()
        for w in sorted(W, key=lambda w: (w["qid"], w["writer"])):
            q = dict(Q[w["qid"]])
            rep = int(sha(["i3rep", w["qid"]]), 16) % 10 == 0
            arms = [("cue", CUE)] + ([("altcue", ALT_CUE)] if rep and a.task == "i3" else [])
            for cut in cuts + (["end"] if a.task == "i3" and w["closed"] else []):
                for arm, cue in arms:
                    if cut == 0:
                        k = key(lane=a.task, model=m, qid=w["qid"], reader=R, cut=0, arm=arm)
                        if (k in seen0) or k in done:
                            continue
                        seen0.add(k)
                    else:
                        k = key(lane=a.task, model=m, qid=w["qid"], writer=w["writer"], reader=R, cut=cut, arm=arm,
                                seed=w["src_key"])
                        if k in done:
                            continue
                    jobs.append(dict(kind=a.task, k=k, q=q, w=w, cut=cut, cue=cue, arm=arm, rep=int(rep)))
            if rep and a.task == "i3":
                k = key(lane="i3", model=m, qid=w["qid"], reader=R, cut=0, arm="rotated")
                if k not in seen0 and k not in done:
                    seen0.add(k)
                    jobs.append(dict(kind="i3", k=k, q=q, w=w, cut=0, cue=CUE, arm="rotated", rep=1))

    pcache = {}

    def prompt(q):
        if q["qid"] not in pcache:
            pcache[q["qid"]] = c.prompt_ids(q["prompt_text"])
        return pcache[q["qid"]]

    def one(j):
        q, w, cut = j["q"], j["w"], j["cut"]
        rec = dict(key=j["k"], cfg=CFG, task=j["kind"], model=m, reader=R, qid=q["qid"], dataset=q["dataset"], cut=cut,
                   arm=j["arm"], rep=j["rep"], gold=q["gold"], n_options=q["n_options"])
        if w is not None and cut != 0:
            rec.update(writer=w["writer"], src_key=w["src_key"], n_reason=w["n_reason"], w_closed=w["closed"],
                       w_capped=w["capped"], w_correct=w["correct"])
        gold = q["gold"]
        if cut == 0:
            if j["kind"] == "i6p":
                base = c.prompt_ids(q["prompt_text"]) + hdr
            elif j["arm"] == "rotated":  # rotate options by one place (gold label remapped)
                body, opts = q["prompt_text"].rsplit("\n\n(A) ", 1)
                opts = ("(A) " + opts).split("\n")
                texts = [o.split(") ", 1)[1] for o in opts]
                texts = texts[1:] + texts[:1]
                gold = LET[(LET.index(q["gold"]) - 1) % len(texts)]
                ptxt = body + "\n\n" + "\n".join(f"({LET[i]}) {t}" for i, t in enumerate(texts))
                base = c.prompt_ids(ptxt) + hdr
                rec["gold_rotated"] = gold
            else:
                base = prompt(q) + hdr
        else:
            base = prefix_ids(w, cut)
            if base is None:
                return dict(rec, survived=False, natural_correct=w["correct"], natural_pred=w["pred"])
            assert base[:len(w["prompt_ids"])] == prompt(q) or w["src"] != "i8", "prompt ids changed"
        rec["survived"] = True
        rec["n_base"] = len(base)
        if j["kind"] == "i5cue":  # I-repair 3: native close + answer cue, greedy 8 tokens (label read after the cue)
            fr, out, oids = c.gen(base + c.enc(CLOSE[m] + CUE), 0, 8, temperature=0.0, top_p=1.0)
            pred = extract(m, CLOSE[m] + CUE + out)
            pick = mc_pick(pred, q["n_options"]) if pred is not None else None
            return dict(rec, out=out, n_out=len(oids), finish=fr, pred=pick, valid=pick is not None, correct=pick == q["gold"],
                        cue_ids=c.enc(CLOSE[m] + CUE))
        if j["kind"] == "i5g256":  # I-repair 3: native close, greedy unconstrained 256 tokens
            fr, out, oids = c.gen(base + c.enc(CLOSE[m]), 0, 256, temperature=0.0, top_p=1.0)
            pred = extract(m, CLOSE[m] + out)
            pick = mc_pick(pred, q["n_options"]) if pred is not None else None
            return dict(rec, out=out, n_out=len(oids), finish=fr, pred=pick, valid=pick is not None, correct=pick == q["gold"],
                        capped=fr == "length")
        if j["kind"] == "i5":
            fr, out, oids = c.gen(base + c.enc(CLOSE[m]), 0, 64, temperature=0.0, top_p=1.0)
            pred = extract(m, CLOSE[m] + out)
            pick = mc_pick(pred, q["n_options"]) if pred is not None else None
            return dict(rec, out=out, n_out=len(oids), finish=fr, pred=pick, valid=pick is not None, correct=pick == q["gold"])
        return dict(rec, **summarize(score(base, q["n_options"], j["cue"]), gold))
    print(f"[{tag}] writers/jobs todo={len(jobs)}", flush=True)
    fail = run_pool(jobs, one, path, a.conc, tag, every=2000)
    raise SystemExit(3 if fail else 0)  # nonzero -> run_i.sh retries (resuming); persistent errors are quarantined


if __name__ == "__main__":
    main()
