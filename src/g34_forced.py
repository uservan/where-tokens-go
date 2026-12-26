"""Phase G §G3/§G4 immediate forced answers on the serving backend (one reader depth per server).

At a reasoning cut the reasoning block is closed and the answer opener appended (force_answer.prefix_text). Multiple
choice: next-token log-probs of every option label from their canonical encodings (shared ids + one token per label;
TML exact gather, Dory top-4096 with missing labels recorded); margin = log p(gold) - max over other labels, and the
gold probability renormalized over the options. Free answers: gold sequence log-likelihood of the canonical encoding
of opener + gold + "}" (reported separately).
Cuts: G3 - start and end of the scored omitted and retained steps on the S reasoning (pairs with a G3 pick);
      G4 - the end of every arm's prefix (g4_run.variants).
  bash script/run_v3.sh G PORT tml 5 g34f_tml5 'g34_forced.py'  -> outputs/phase_g/g4/forced_{m}_r{P}.jsonl
"""
import argparse
import json
import os

from c_run import sha
from force_answer import prefix_text
from g3_score import pick_steps
from g4_run import candidates, qtexts, variants
from g_gen_util import Client, run_pool

OUT = "outputs/phase_g/g4"
LET = "ABCDEFGHIJ"


def n_options(r, qt):
    if r["qkind"] != "mc":
        return 0
    return sum(1 for l in qt[r["qid"]].split("\n") if len(l) > 3 and l[0] == "(" and l[2] == ")" and l[1] in LET)


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    c = Client(a.model, a.backend, a.port)
    m = a.model
    rows = []
    for which in ("g0", "g1"):
        fn = f"outputs/phase_g/g3/pairs_{which}.jsonl"
        if os.path.exists(fn):
            rows += [r for r in map(json.loads, open(fn)) if r["model"] == m and r["kind"] == "main"]
    qt = qtexts(rows)
    jobs = []
    for r in rows:
        o, t = pick_steps(r)
        for nm, st in (("omitted", o), ("retained", t)):
            if st is None:
                continue
            for cut_name, cut in (("start", st["a"]), ("end", st["b"])):
                jobs.append((r, "g3", f"{nm}_{cut_name}", r["s_reason"][:cut]))
        if r["g4"]:
            for arm, text in variants(r).items():
                jobs.append((r, "g4", arm, text))
    path = f"{OUT}/forced_{m}_r{a.depth}.jsonl"
    done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
    jobs = [j for j in jobs if sha([j[0]["qid"], j[1], j[2], a.depth]) not in done]
    pids = {}

    def one(j):
        r, lane, arm, text = j
        if r["qid"] not in pids:
            pids[r["qid"]] = c.prompt_ids(qt[r["qid"]])
        p = pids[r["qid"]]
        pt = prefix_text(m, text)
        rec = dict(key=sha([r["qid"], lane, arm, a.depth]), model=m, reader=a.depth, which=r["which"], dataset=r["dataset"],
                   qid=r["qid"], split=r["split"], lane=lane, arm=arm, qkind=r["qkind"])
        k = n_options(r, qt)
        if k:
            encs = [p + c.enc(pt + L) for L in LET[:k]]
            n = 0
            while all(len(e) > n for e in encs) and len({e[n] for e in encs}) == 1:
                n += 1
            if all(len(e) == n + 1 for e in encs):
                lps = c.label_lp(encs[0][:n], [e[n] for e in encs])
                gi = LET.index(r["gold"])
                ok = [x for x in lps if x is not None]
                if lps[gi] is not None:
                    others = [x for i, x in enumerate(lps) if i != gi and x is not None]
                    import math
                    z = math.log(sum(math.exp(x) for x in ok))
                    rec.update(margin=lps[gi] - max(others) if others else None, gold_norm_lp=lps[gi] - z)
                rec.update(label_lp=lps, missing=sum(x is None for x in lps))
                return rec
            rec["note"] = "labels_split"
        base = p + c.enc(pt)
        full = p + c.enc(pt + str(r["gold"]) + "}")
        n = 0
        while n < min(len(base), len(full)) and base[n] == full[n]:
            n += 1
        lps = c.seq_lp(full, n)
        rec.update(gold_seq_lp=sum(lps), gold_tokens=len(lps))
        return rec
    print(f"[g34f {m} r{a.depth}] todo={len(jobs)}", flush=True)
    run_pool(jobs, one, path, 64, f"g34f {m} r{a.depth}")


if __name__ == "__main__":
    main()
