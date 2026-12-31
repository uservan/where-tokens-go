"""Phase N lane D, N3 GPU engine: intermediate-state readout on the synthetic counterfactual pairs (canonical prefixes).

Items: lane C frozen synthetic panel (outputs/phase_n/manifest/n_synth.jsonl), the same 25 bases per family x length
cell as N4 (frozen hash order), both worlds (A and its counterfactual B; B changes the start, the midpoint state and the
answer while every rule and every option stays identical).

Canonical prefix (solver-defined, identical across models and depths): native wrapper, then
  "Let me work through the steps one at a time.\\n" and for every update i = 1..L three pieces
  mention-prefix(i) (e.g. "Step i: x = (a * prev + b) mod 97 ="), value(i) (" 46"), tail(i) (".\\n"),
each piece tokenized on its own (identical piece boundaries in both worlds).
Cuts per update i (solver-defined):
  pre_i      after tail(i-1): probe "After step i, <state> is" (family wording) + candidate   (state not yet written)
  mention_i  after mention-prefix(i): candidate in its natural slot (first mention)
  post_i     after tail(i): the same probe for step i                                       (state already visible)
  answer_b   after tail(b), b = 0..L: probe "So the final answer is" + each option's answer string
State candidates: next required value s_i, preceding value s_{i-1}, matched wrong value = the other world's s_i
(the counterfactual state at the same step; same type, similar length). Bool: the wrong value equals the negation,
so prev or wrong may coincide with next; coincident candidates are flagged and dropped from the comparisons they tie.
Scores: full token-sequence log-likelihood of each candidate (sum and token count), native depth readout with a correct
whole-prefix cache (Phase M fp32 Runner path: chunked prefill + deep-copied cache branches; the main cache is never
extended by a probe). Visible flags: the candidate string occurs in the reasoning prefix before the cut.
--task gate  first n dev texts: branch scores vs one-shot uncached forward of the full branched sequence (|lp| error),
             repeated branch from the same cache (cache not mutated by a branch), chunked main stream vs one-shot.
--task run   -> outputs/phase_n/n3/canon/{model}_d{P}.jsonl (resume by key)
  JKL_DTYPE=fp32 PYTHONPATH=src python src/n3_run.py --model dory --depths 1,4 --task gate
"""
import argparse
import copy
import json
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

from n4_common import CFGN, MODELS, OUTN, append, hrank, load_jsonl, sha

OUT = f"{OUTN}/n3"
N_PER_CELL = 25
INTRO = "Let me work through the steps one at a time.\n"
ANS_PROBE = "So the final answer is"


def items(n=N_PER_CELL):
    import collections
    cells = collections.defaultdict(list)
    for r in load_jsonl(f"{OUTN}/manifest/n_synth.jsonl"):
        cells[(r["family"], r["length"])].append(r)
    out = []
    for k, rs in sorted(cells.items()):
        out += sorted(rs, key=lambda r: hrank("n4_order", r["base"]))[:n]
    return out


def pieces(r, world):
    """-> list of (mention_prefix, value, tail) for i = 1..L of world `world` (canonical solver trace)."""
    fam, inst = r["family"], r["inst"]
    st = r["worlds"][world]["states"]
    out = []
    for i in range(1, r["length"] + 1):
        prev, v = st[i - 1], st[i]
        if fam == "modaff":
            a, b = inst["ops"][i - 1]
            mp = f"Step {i}: x = ({a} * {prev} + {b}) mod 97 ="
        elif fam == "swap":
            p, q = inst["ops"][i - 1]
            mp = f"Step {i}: swap box {p + 1} and box {q + 1}; now"
        elif fam == "pointer":
            mp = f"Step {i}: {prev} ->"
        else:
            n = inst["names"]
            mp = f"Rule {i}: {n[i - 1]} is {prev}, so {n[i]} is"
        out.append((mp, " " + v, ".\n"))
    return out


def probe(r, i):
    fam = r["family"]
    if fam == "modaff":
        return f"After step {i}, x ="
    if fam == "swap":
        return f"After step {i}, the boxes hold"
    if fam == "pointer":
        return f"After step {i}, the key is"
    return f"So {r['inst']['names'][i]} is"


def answers(r):
    """answer strings of the four options (both worlds' answers are among them)."""
    return [" " + o for o in r["options"]]


def state_cands(r, world, i):
    o = "B" if world == "A" else "A"
    S, T = r["worlds"][world]["states"], r["worlds"][o]["states"]
    return {"next": " " + S[i], "prev": " " + S[i - 1], "wrong": " " + T[i]}


class Scorer:
    def __init__(self, m):
        from jkl_hf import Runner
        self.m = m
        self.R = Runner(m, dtype=torch.float32)
        self.tok = self.R.tok

    def enc(self, s):
        return self.tok(s, add_special_tokens=False)["input_ids"]

    def lp_of(self, H_prev_last, H, ids):
        """log p of ids given the state before them: positions [H_prev_last, H[:-1]]."""
        X = torch.cat([H_prev_last[None], H[:-1]]) if len(ids) > 1 else H_prev_last[None]
        lp = self.R.logp(X.float())
        return lp.gather(1, torch.as_tensor(ids, device=lp.device)[:, None])[:, 0]

    @torch.no_grad()
    def branch(self, P, cache, h_last, probe_ids, cands):
        """score candidate id lists after an optional probe from a deep copy of the cache. -> list of (sum lp, n)."""
        out = []
        if probe_ids:
            c1 = copy.deepcopy(cache)
            Hp, c1, _ = self.R.forward(probe_ids, P, cache=c1)
            base, hb = c1, Hp[-1]
        else:
            base, hb = cache, h_last
        for ids in cands:
            c2 = copy.deepcopy(base)
            Hc, _, _ = self.R.forward(ids, P, cache=c2)
            out.append(float(self.lp_of(hb, Hc, ids).sum()))
            del c2
        return out


def text_rows(S, r, world, P):
    """main stream for one (item, world, depth) with every cut scored. -> list of cut records."""
    W = r["worlds"][world]
    head = S.enc(S.tok.apply_chat_template([{"role": "user", "content": W["prompt_text"]}], tokenize=False,
                                           add_generation_prompt=True) + MODELS[S.m]["think"])
    pcs = pieces(r, world)
    ans = answers(r)
    ans_ids = [S.enc(a) for a in ans]
    ans_probe = S.enc(ANS_PROBE)
    gold_ans = " " + W["answer"]
    other = " " + r["worlds"]["B" if world == "A" else "A"]["answer"]
    H, cache, _ = S.R.forward(head + S.enc(INTRO), P)
    h_last = H[-1]
    shown = INTRO
    recs = []
    L = r["length"]

    def state_branch(i, cut, probe_text):
        c = state_cands(r, world, i)
        names = list(c)
        ids = [S.enc(c[k]) for k in names]
        lp = S.branch(P, cache, h_last, S.enc(probe_text) if probe_text else None, ids)
        recs.append(dict(i=i, cut=cut, cands=names, lp=lp, ntok=[len(x) for x in ids],
                         visible=[c[k].strip() in shown for k in names],
                         tie={"prev": c["prev"] == c["next"], "wrong": c["wrong"] == c["next"]}))

    def answer_branch(b):
        lp = S.branch(P, cache, h_last, ans_probe, ans_ids)
        recs.append(dict(i=b, cut="answer", cands=[a.strip() for a in ans], lp=lp, ntok=[len(x) for x in ans_ids],
                         gold=ans.index(gold_ans), other=ans.index(other),
                         visible=[a.strip() in shown for a in ans]))

    for b in range(0, L + 1):
        # boundary after tail(b): post_b, pre_{b+1}, answer_b
        if b >= 1:
            state_branch(b, "post", probe(r, b))
        if b < L:
            state_branch(b + 1, "pre", probe(r, b + 1))
        answer_branch(b)
        if b == L:
            break
        mp, v, tl = pcs[b]
        Hm, cache, _ = S.R.forward(S.enc(mp), P, cache=cache)
        h_last = Hm[-1]
        shown += mp
        state_branch(b + 1, "mention", None)
        Hv, cache, _ = S.R.forward(S.enc(v) + S.enc(tl), P, cache=cache)
        h_last = Hv[-1]
        shown += v + tl
    return recs


@torch.no_grad()
def run_gate(S, a, depths):
    rows = [r for r in items() if r["split"] == "dev"][:a.n_gate]
    errs, rep, main = [], [], []
    t0 = time.time()
    for r in rows:
        for P in depths:
            W = r["worlds"]["A"]
            head = S.enc(S.tok.apply_chat_template([{"role": "user", "content": W["prompt_text"]}], tokenize=False,
                                                   add_generation_prompt=True) + MODELS[S.m]["think"])
            pcs = pieces(r, "A")
            pre = head + S.enc(INTRO)
            for mp, v, tl in pcs[:max(1, r["length"] // 2)]:
                pre += S.enc(mp) + S.enc(v) + S.enc(tl)
            pr = S.enc(probe(r, r["length"] // 2 + 1))
            cands = [S.enc(c) for c in state_cands(r, "A", r["length"] // 2 + 1).values()]
            H, cache, _ = S.R.forward(pre, P, chunk=64)  # chunked main stream
            Ho, _, _ = S.R.forward(pre, P, chunk=len(pre) + 1)
            main.append(float((S.R.logp(H[-8:].float()) - S.R.logp(Ho[-8:].float())).abs().max()))
            b1 = S.branch(P, cache, H[-1], pr, cands)
            b2 = S.branch(P, cache, H[-1], pr, cands)
            rep.append(max(abs(x - y) for x, y in zip(b1, b2)))
            for c, s in zip(cands, b1):
                full = pre + pr + c
                Hf, _, _ = S.R.forward(full, P, chunk=len(full) + 1)
                ref = float(S.lp_of(Hf[len(pre) + len(pr) - 1], Hf[len(pre) + len(pr):], c).sum())
                errs.append(abs(ref - s))
    o = dict(model=S.m, depths=depths, n_texts=len(rows), minutes=(time.time() - t0) / 60,
             branch_vs_oneshot_max=float(np.max(errs)), branch_vs_oneshot_median=float(np.median(errs)),
             branch_repeat_max=float(np.max(rep)), chunked_vs_oneshot_lp_max=float(np.max(main)))
    o["gate_pass"] = bool(o["branch_repeat_max"] == 0 and o["branch_vs_oneshot_median"] <= .02 and o["branch_vs_oneshot_max"] <= .1)
    os.makedirs(OUT, exist_ok=True)
    json.dump(o, open(f"{OUT}/gate_{S.m}.json", "w"), indent=1)
    print(json.dumps(o, indent=1))
    return 0


@torch.no_grad()
def run(S, a, depths):
    rows = items()
    if a.split:
        rows = [r for r in rows if r["split"] == a.split]
    if a.limit:
        rows = rows[:a.limit]
    os.makedirs(f"{OUT}/canon", exist_ok=True)
    t0, nd = time.time(), 0
    for P in depths:
        path = f"{OUT}/canon/{S.m}_d{P}.jsonl"
        done = {x["key"] for x in load_jsonl(path)}
        for r in rows:
            for world in ("A", "B"):
                key = sha([CFGN, "n3canon", S.m, P, r["qid"], world])
                if key in done:
                    continue
                t1 = time.time()
                recs = text_rows(S, r, world, P)
                append(path, dict(key=key, model=S.m, depth=P, qid=r["qid"], base=r["base"], family=r["family"],
                                  length=r["length"], split=r["split"], world=world, mid_step=r["counterfactual"]["mid_step"],
                                  recs=recs, sec=round(time.time() - t1, 2)))
                nd += 1
                if nd % 20 == 0:
                    print(f"[n3 {S.m}] {nd} texts {(time.time() - t0) / 60:.1f} min", flush=True)
    print(f"[n3 {S.m}] done {nd} new texts in {(time.time() - t0) / 60:.1f} min", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=("dory", "ouro"))
    ap.add_argument("--task", default="run", choices=("gate", "run"))
    ap.add_argument("--depths", default="1,4")
    ap.add_argument("--split", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n_gate", type=int, default=4)
    a = ap.parse_args()
    S = Scorer(a.model)
    depths = [int(x) for x in a.depths.split(",")]
    return run_gate(S, a, depths) if a.task == "gate" else run(S, a, depths)


if __name__ == "__main__":
    raise SystemExit(main())
