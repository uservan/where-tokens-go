"""Phase O2 (lane C): readout before / during / after an intermediate result on frozen canonical prefixes.

One record per (item, world, depth): every branch of o3_common.o2_branches scored by teacher-forced T = 1 log-probs on
the validated runtime (o3_backend), candidate = value / foil + fixed terminator. Cuts: pre (direct, cue + candidate;
plus the counterbalanced two-order multiple-choice readout), mention (recall, next), down (recall, next). On the
frozen sub20 items also a free short answer at the pre cut (greedy and T .6 seed 15101, 16 tokens).

Tasks:
  score  --set dev|pilot|blind [--block N] [--limit N]   -> outputs/phase_o/c/o2_{model}_d{P}.jsonl
  val    100 excluded sites (dev/pilot items, never blind): prompt ids vs an independent template call, decode round
         trip, piecewise vs joint tokenization at every cue/candidate boundary, repeat noise, cache vs uncached
         (server: next-token decode log-probs vs one-shot prompt log-probs; Ouro: static cache vs uncached official),
         teacher-forced greedy agreement.       -> outputs/phase_o/c/val_{model}_d{P}.jsonl
  bash script/run_i.sh GPU PORT dory 4 o2_dory4 'o2_run.py --task val' 'o2_run.py --task score --set dev'
  bash script/run_hf_ouro.sh GPU o2_ouro3 'o2_run.py --model ouro --depth 3 --task val'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import (CFG, GEN, SEEDS, assign_blocks, boundary_ok, done_keys, gen_seed, h256, in_shard, key,  # noqa: E402
                       ledger_sha, load_items, o2_branches, out_path, require_ledger, sub20)

SHORT = 16
N_VAL = 100


def path(kind, m, P, shard=None):
    return out_path(kind, m, P, shard)


def select(a, items):
    if a.set == "blind":
        Q = [it for it in items if it["split"] == "blind"]
        if a.block:
            blk = assign_blocks(Q)
            Q = [it for it in Q if blk[it["qid"]][0] <= a.block]
    else:
        Q = [it for it in items if it["split"] == a.set]
    Q.sort(key=lambda it: h256("o2_order", it["qid"], it.get("world")))
    Q = [it for it in Q if in_shard(it["qid"], a.shard)]
    return Q[:a.limit] if a.limit else Q


def score_item(E, it, m, P, short=False):
    pid = E.prompt_ids(it["prompt_text"])
    recs = []
    for rec, seqs in o2_branches(E.enc, pid, E.hdr, it):
        lps, nt = [], []
        for ids, start in seqs:
            lp = E.seq_lp(ids, start)
            lps.append(float(sum(lp)))
            nt.append(len(ids) - start)
        recs.append(dict(rec, lp=lps, ntok=nt))
    free = []
    if short:
        ctx = pid + E.hdr + (E.enc(it["prefix"]) if it["prefix"] else []) + E.enc(it["sep"] + it["cue"])
        for mode, s in (("greedy", None), ("sample", SEEDS[0])):
            fr, txt, oids = E.gen(ctx, gen_seed("o2free", it["qid"], it.get("world"), s) if s else 0, SHORT,
                                  temperature=0 if mode == "greedy" else 0.6)
            free.append(dict(mode=mode, seed=s, finish=fr, text=txt, n=len(oids)))
    return recs, free, len(pid)


def val_site(E, it):
    """-> dict of validation measurements for one excluded site (pre cut, direct probe)."""
    tok = E.tok
    msgs = [{"role": "user", "content": it["prompt_text"]}]
    ref = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True)
    if hasattr(ref, "keys"):   # BatchEncoding (transformers >= 4.5x) is not a dict subclass
        ref = ref["input_ids"]
    ref = list(ref) + (E.think if E.m == "ouro" else [])
    pid = E.prompt_ids(it["prompt_text"])
    o = dict(prompt_ids_equal=pid == ref)
    pre_text = it["prefix"] or ""
    o["roundtrip_ok"] = E.dec(E.enc(pre_text)) == pre_text
    cue = it["sep"] + it["cue"]
    bds = [(pre_text, cue)] + [(cue, " " + v + (it["term"] or "")) for v in (it["value"], it["foil"])]
    o["boundary_ok"] = [boundary_ok(E.enc, l, r) for l, r in bds if l]
    rec, seqs = o2_branches(E.enc, pid, E.hdr, it, with_mc=False)[0]
    rep, cache, lps = [], [], []
    for ids, start in seqs:
        a1 = E.seq_lp(ids, start)
        a2 = E.seq_lp(ids, start)
        rep.append(max(abs(x - y) for x, y in zip(a1, a2)))
        lps.append(sum(a1))
        if E.m == "ouro":
            cache.append(abs(E.cached_lp(ids, start) - sum(a1)))
        else:   # decode-position next-token log-probs (incremental, prefix-cached) vs one-shot prompt log-probs
            inc = [E.c.label_lp(ids[:start + i], [ids[start + i]])[0] for i in range(len(ids) - start)]
            cache.append(None if any(x is None for x in inc) else abs(sum(inc) - sum(a1)))
    o.update(repeat_lp_max=max(rep), cache_vs_uncached=cache, lp=lps, ntok=[len(i) - s for i, s in seqs])
    ctx = seqs[0][0][:seqs[0][1]]
    fr, _, g = E.gen(ctx, 0, 8, temperature=0)
    if g:
        lp, top = E.seq_lp_top(ctx + g, len(ctx), 2)
        o["greedy_n"] = len(g)
        o["greedy_agree_pos"] = [int(bool(t) and t[0][0] == x) for t, x in zip(top, g)]
        o["greedy_top1_agree"] = sum(o["greedy_agree_pos"])
        o["greedy_margins"] = [round(t[0][1] - t[1][1], 4) if len(t) > 1 else None for t in top]
        o["greedy_lp"] = [round(x, 5) for x in lp]
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", default="hf")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--task", default="score", choices=("score", "val"))
    ap.add_argument("--set", default="dev")
    ap.add_argument("--block", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--conc", type=int, default=32)
    ap.add_argument("--dtype", default="fp32")
    ap.add_argument("--ledger", default=None)
    ap.add_argument("--shard", default=None)
    a = ap.parse_args()
    from o3_backend import engine
    os.makedirs(GEN, exist_ok=True)
    m, P = a.model, a.depth
    items = load_items(a.ledger, worlds=True)
    tag = f"o2 {a.task} {a.set} {m} d{P}" + (f" shard {a.shard}" if a.shard else "")
    require_ledger(items, tag)
    lsha = ledger_sha(a.ledger)
    E = engine(a)
    if a.task == "val":
        out = path("val2", m, P, a.shard)   # v2: BatchEncoding-safe prompt check, per-position agreement
        # 100 excluded sites (never blind; scoring mechanics only): all pilot natural, then dev natural up to 50, then
        # pilot synthetic (worlds A/B) to 100; stable hash order within each group
        ok = [it for it in items if it.get("foil") and it.get("cue")]
        hs = lambda it: h256("o2_val", it["qid"], it.get("world"))  # noqa: E731
        g1 = sorted([it for it in ok if it["split"] == "pilot" and not it["synthetic"]], key=hs)
        g2 = sorted([it for it in ok if it["split"] == "dev" and not it["synthetic"]], key=hs)[:max(0, 50 - len(g1))]
        g3 = sorted([it for it in ok if it["split"] == "pilot" and it["synthetic"]], key=hs)
        exc = (g1 + g2 + g3)[:a.limit or N_VAL]
        jobs = [dict(k=key("val", m, P, it["qid"], it.get("world")), it=it) for it in exc]
        fn = lambda j: dict(key=j["k"], cfg=CFG, task="val", model=m, depth=P, runtime=E.runtime, qid=j["it"]["qid"],  # noqa: E731
                            world=j["it"].get("world"), dataset=j["it"]["dataset"], **val_site(E, j["it"]))
    else:
        out = path("o2", m, P, a.shard)
        Q = [it for it in select(a, items) if it.get("foil") and it.get("cue")]
        jobs = [dict(k=key("o2", m, P, it["qid"], it.get("world")), it=it) for it in Q]

        def fn(j):
            it, t0 = j["it"], time.time()
            recs, free, npr = score_item(E, it, m, P, short=sub20(it))
            return dict(key=j["k"], cfg=CFG, task="o2", set=a.set, model=m, depth=P, runtime=E.runtime, qid=it["qid"],
                        base=it["base"], dataset=it["dataset"], domain=it["domain"], stratum=it["stratum"],
                        split=it["split"], world=it.get("world"), pair=it.get("pair"), synthetic=it["synthetic"],
                        difficulty=it.get("difficulty"), sub20=sub20(it), value=it["value"], foil=it["foil"],
                        n_prompt=npr, recs=recs, free=free, sec=round(time.time() - t0, 2), ledger_sha=lsha)
    done = done_keys(path("val2" if a.task == "val" else "o2", m, P))
    jobs = [j for j in jobs if j["k"] not in done]
    print(f"[{tag}] todo={len(jobs)} runtime={E.runtime}", flush=True)
    t0 = time.time()
    if m == "ouro":
        fail = 0
        for j in jobs:
            try:
                rec = fn(j)
                with open(out, "a") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except Exception as e:  # noqa: BLE001
                fail += 1
                print(f"[{tag}] FAILED {j['it']['qid']} {e!r}", flush=True)
    else:
        from g_gen_util import run_pool
        fail = run_pool(jobs, fn, out, a.conc, tag, every=50)
    print(f"[{tag}] done wall_hours={(time.time() - t0) / 3600:.3f} jobs={len(jobs)} failed={fail}", flush=True)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
