"""Phase F §4 (F2): freeze repeat-opportunity sites before any scoring (CPU).

Items (visible reasoning prefixes R, token ids), per model:
  e2_legacy / e2_new   every E2 case/control prefix (outputs/phase_d_v2/e2 and outputs/phase_f/e2_expand selections):
                       prompt + opener + source[:k] + first half of the shallow continuation (identical to e2_run.py)
  unselected           100 GPQA + OlympiadBench qids (seed 42) not used by any E2 selection; both source traces
                       (depth 1 and depth D, seed-42 originals), whole reasoning block
  math_ok              50 MATH-500 qids whose source trace at that depth ended naturally and was correct (short-output
                       control), both depths where available
Repeat opportunity at position t of R (predicting R[t]): the current 7-token suffix R[t-7:t] occurred earlier with an
observed following token strictly before t; candidates = unique following ids. Same for 4-grams (3-token suffix) and
16-grams (15-token suffix), recorded at the same sites. Per item: opportunity frequency over all positions.
Sites: up to 16 per item, one random 8-gram opportunity per progress bin (16 equal bins over R, fixed seed per item).
Recent repetition at a site: repeated token 8-gram fraction over the previous 512 positions (high >= .25, low < .10).
  python src/f2_sites.py --model tml -> outputs/phase_f/repeat_probability/{items,sites}_{m}.jsonl + manifest
"""
import argparse
import collections
import json
import os
import random

from transformers import AutoTokenizer

from c_run import sha
from force_answer import DEEP, prefix_text
from loops import MODELS
from v3_frame import RAW_DIRS, reasoning_of

OUT = "outputs/phase_f/repeat_probability"
SEL = {"e2_legacy": "outputs/phase_d_v2/e2", "e2_new": "outputs/phase_f/e2_expand"}


def opportunities(R, ns=(4, 8, 16)):
    """-> per position t (1..len(R)-1): {n: sorted candidate ids} for t where an n-gram opportunity exists, and the
    per-position flag 'repeated 8-gram' (R[t-7:t+1] seen before) used for recent repetition."""
    seen = {n: collections.defaultdict(set) for n in ns}
    opp, rep = {}, [0] * len(R)
    for t in range(1, len(R)):
        for n in ns:
            s = n - 1
            if t - 1 - s >= 0:  # add the n-gram ending at t-1: suffix R[t-1-s:t-1] followed by R[t-1]
                seen[n][tuple(R[t - 1 - s:t - 1])].add(R[t - 1])
        o = {}
        for n in ns:
            s = n - 1
            if t - s >= 0:
                c = seen[n].get(tuple(R[t - s:t]))
                if c:
                    o[n] = sorted(c)
        if o:
            opp[t] = o
        rep[t] = int(8 in o and R[t] in o[8])
    return opp, rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--n_unsel", type=int, default=100)
    ap.add_argument("--n_math", type=int, default=50)
    ap.add_argument("--per_item", type=int, default=16)
    a = ap.parse_args()
    m, D = a.model, DEEP[a.model]
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    from data import load_questions
    pre = enc(prefix_text(m, "\x00").split("\x00")[0])
    sel = {}
    for name, d in SEL.items():
        sel[name] = [json.loads(l) for l in open(f"{d}/selection_{m}.jsonl")]
    e2q = {(s["dataset"], s["qid"]) for v in sel.values() for s in v}
    frame = [json.loads(l) for l in open("outputs/phase_d_v2/frame/frame_questions.jsonl")]
    rng = random.Random(42)
    pool = sorted((r["dataset"], r["qid"]) for r in frame if r["dataset"] in ("gpqa", "olympiad") and (r["dataset"], r["qid"]) not in e2q)
    unsel = rng.sample(pool, min(a.n_unsel, len(pool)))
    v3 = {(r["dataset"], r["qid"]): r for r in map(json.loads, open(f"outputs/prob_v3/frame_{m}_questions.jsonl"))}
    mpool = sorted(k for k, r in v3.items() if k[0] == "math500" and r.get("eos_1") and r.get("correct_1")
                   and r.get("eos_D") and r.get("correct_D"))
    mathq = rng.sample(mpool, min(a.n_math, len(mpool)))
    need = e2q | set(unsel) | set(mathq)
    prompts = {}
    for ds in {d for d, _ in need}:
        for q in load_questions(ds, 1000 if ds == "mmlupro" else 10 ** 6):
            if (ds, q["qid"]) in need:
                prompts[(ds, q["qid"])] = enc(tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                                                      tokenize=False, add_generation_prompt=True))
    src = {}
    for d in RAW_DIRS:
        for fn in sorted(os.listdir(d)):
            if fn.startswith(f"{m}_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    k = (r["dataset"], r["qid"], int(r["passes"]))
                    if int(r["seed"]) == 42 and (r["dataset"], r["qid"]) in need and k not in src:
                        src[k] = enc(reasoning_of(m, r["raw"])[0])
    items = []
    for name, v in sel.items():
        for s in v:
            base = prompts[(s["dataset"], s["qid"])] + pre + src[(s["dataset"], s["qid"], s["src_passes"])][:s["k"]]
            assert sha(base) == s["orig_prefix_hash"], s["qid"]
            cont = enc(s["orig_out"])
            c = len(cont) // 2
            items.append(dict(group=name, role=s["role"], cohort=s.get("cohort", "legacy"), pair=s["pair"], dataset=s["dataset"],
                              qid=s["qid"], src_passes=s["src_passes"], n_head=len(prompts[(s["dataset"], s["qid"])] + pre),
                              R=src[(s["dataset"], s["qid"], s["src_passes"])][:s["k"]] + cont[:c]))
    for name, qs in (("unselected", unsel), ("math_ok", mathq)):
        for ds, q in qs:
            for P in (1, D):
                if (ds, q, P) in src:
                    items.append(dict(group=name, role="none", cohort="none", pair="", dataset=ds, qid=q, src_passes=P,
                                      n_head=len(prompts[(ds, q)] + pre), R=src[(ds, q, P)]))
    os.makedirs(OUT, exist_ok=True)
    ipath, spath = f"{OUT}/items_{m}.jsonl", f"{OUT}/sites_{m}.jsonl"
    assert not os.path.exists(spath), f"{spath} frozen"
    nsites = 0
    with open(ipath, "w") as fi, open(spath, "w") as fs:
        for it in items:
            iid = sha([m, it["group"], it["role"], it["pair"], it["dataset"], it["qid"], it["src_passes"]])
            R = it["R"]
            opp, rep = opportunities(R)
            head = prompts[(it["dataset"], it["qid"])] + pre
            fi.write(json.dumps(dict({k: v for k, v in it.items() if k != "R"}, iid=iid, model=m, n_reason=len(R),
                                     opp_rate8=round(sum(8 in o for o in opp.values()) / max(1, len(R) - 1), 4),
                                     opp_rate4=round(sum(4 in o for o in opp.values()) / max(1, len(R) - 1), 4),
                                     opp_rate16=round(sum(16 in o for o in opp.values()) / max(1, len(R) - 1), 4),
                                     ids=head + R)) + "\n")
            r2 = random.Random(int(iid[:8], 16))
            L = len(R)
            for b in range(a.per_item):
                lo, hi = max(8, b * L // a.per_item), (b + 1) * L // a.per_item
                ts = [t for t in range(lo, hi) if t in opp and 8 in opp[t]]
                if not ts:
                    continue
                t = r2.choice(ts)
                w = rep[max(1, t - 512):t]
                fs.write(json.dumps(dict(iid=iid, model=m, group=it["group"], role=it["role"], cohort=it["cohort"],
                                         dataset=it["dataset"], qid=it["qid"], src_passes=it["src_passes"], bin=b, t=t,
                                         pos=len(head) + t, progress=round(t / L, 4), n_prefix=len(head) + t,
                                         observed=R[t], cand4=opp[t].get(4, []), cand8=opp[t][8], cand16=opp[t].get(16, []),
                                         recent_rep8=round(sum(w) / max(1, len(w)), 4))) + "\n")
                nsites += 1
    man = dict(model=m, items=collections.Counter(i["group"] for i in items), sites=nsites,
               sites_sha=sha(open(spath).read()), unselected_pool=len(pool), math_pool=len(mpool))
    json.dump(man, open(f"{OUT}/manifest_{m}.json", "w"), indent=1)
    print(json.dumps(man))


if __name__ == "__main__":
    main()
