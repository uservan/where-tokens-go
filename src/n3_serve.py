"""Phase N lane D, N3 canonical-prefix state readout through the native serving runtime (run via script/run_i.sh).

Same items, pieces, cuts, probes and candidates as src/n3_run.py (identical piece-wise tokenization), but every branch
is scored as one teacher-forced request (prefix + probe + candidate) on the native server (SGLang for TML, vLLM for
Dory): raw T = 1 log-probs of the candidate tokens (g_gen_util.Client.seq_lp). Readout-only (no hooks), so it is
available for TML, whose HF port fails the reference gate; the server is the native runtime that wrote the N2 traces.
For Dory it is a cross-check of the HF fp32 cache path. Records match n3_run.text_rows.
  bash script/run_i.sh GPU PORT tml 5 TAG 'n3_serve.py --limit 4' 'n3_serve.py'
  -> outputs/phase_n/n3/canon/{model}_d{P}_serve.jsonl
"""
import argparse
import os
import sys
import time

from jkl_common import HEADER
from n3_run import ANS_PROBE, INTRO, OUT, answers, items, pieces, probe, state_cands
from n4_common import CFGN, append, load_jsonl, sha


def build(c, r, world):
    """-> list of (record skeleton, full ids, start) for every branch of one text."""
    W = r["worlds"][world]
    head = c.prompt_ids(W["prompt_text"]) + (c.enc(HEADER[c.m]) if HEADER.get(c.m) else [])
    main = head + c.enc(INTRO)
    shown = INTRO
    pcs = pieces(r, world)
    L = r["length"]
    ans = answers(r)
    gold_ans, other = " " + W["answer"], " " + r["worlds"]["B" if world == "A" else "A"]["answer"]
    out = []

    def st(i, cut, probe_text):
        cd = state_cands(r, world, i)
        names = list(cd)
        pr = c.enc(probe_text) if probe_text else []
        rec = dict(i=i, cut=cut, cands=names, visible=[cd[k].strip() in shown for k in names],
                   tie={"prev": cd["prev"] == cd["next"], "wrong": cd["wrong"] == cd["next"]})
        out.append((rec, [(main + pr + c.enc(cd[k]), len(main) + len(pr)) for k in names]))

    def an(b):
        pr = c.enc(ANS_PROBE)
        rec = dict(i=b, cut="answer", cands=[a.strip() for a in ans], gold=ans.index(gold_ans), other=ans.index(other),
                   visible=[a.strip() in shown for a in ans])
        out.append((rec, [(main + pr + c.enc(a), len(main) + len(pr)) for a in ans]))

    for b in range(0, L + 1):
        if b >= 1:
            st(b, "post", probe(r, b))
        if b < L:
            st(b + 1, "pre", probe(r, b + 1))
        an(b)
        if b == L:
            break
        mp, v, tl = pcs[b]
        main = main + c.enc(mp)
        shown += mp
        st(b + 1, "mention", None)
        main = main + c.enc(v) + c.enc(tl)
        shown += v + tl
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--conc", type=int, default=64)
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    c = Client(a.model, a.backend, a.port)
    rows = items()
    if a.limit:
        rows = rows[:a.limit]
    os.makedirs(f"{OUT}/canon", exist_ok=True)
    path = f"{OUT}/canon/{a.model}_d{a.depth}_serve.jsonl"
    done = {x["key"] for x in load_jsonl(path)}
    jobs = []
    for r in rows:
        for world in ("A", "B"):
            k = sha([CFGN, "n3canon_serve", a.model, a.depth, r["qid"], world])
            if k not in done:
                jobs.append(dict(k=k, r=r, world=world))

    def one(j):
        t1 = time.time()
        r = j["r"]
        recs = []
        for rec, seqs in build(c, r, j["world"]):
            lps, nt = [], []
            for ids, start in seqs:
                lp = c.seq_lp(ids, start)
                lps.append(float(sum(lp)))
                nt.append(len(ids) - start)
            recs.append(dict(rec, lp=lps, ntok=nt))
        return dict(key=j["k"], model=a.model, depth=a.depth, backend=a.backend, qid=r["qid"], base=r["base"],
                    family=r["family"], length=r["length"], split=r["split"], world=j["world"],
                    mid_step=r["counterfactual"]["mid_step"], recs=recs, sec=round(time.time() - t1, 2))
    print(f"[n3 serve {a.model} d{a.depth}] todo={len(jobs)}", flush=True)
    fail = run_pool(jobs, one, path, a.conc, f"n3 serve {a.model} d{a.depth}", every=50)
    return 3 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
