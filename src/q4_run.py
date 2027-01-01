"""Phase Q lane QB, Q4 runner: the measures P5 does not record, on P5's identical items, arms and seeds.

P5 (lane PC, src/p5_run.py) logs success at 512/1024/2048, failure-charged cost, recalculation and immediate JS, but
neither the pre-mention margin under each arm nor whether the first produced step is correct. Q4 adds both, reusing
PC's code by import (items p5_run.sub25_ids / p3_run.units, prefix p5_run.prefix_of, arms = the same p3_kv.ops_rollback
construction as P5 main(): native, global_k1, dep (P3 parents), ctl (first matched P3 control set), sampler
p5_run.decode with the same generator seed p5_run.gseed(qid, seed)):
  margin      on a SEPARATE copy of the arm's edited cache: branch cont = enc(cue) + candidate, log p summed over the
              candidate tokens only (value vs foil, same terminator); the candidate never enters generation.
  first_step  sampled continuation of the cue-free prefix (first FIRST_CAP tokens of the same stream P5 samples for
              that arm and seed): first non-empty line; 1 if it contains the solver value (anchor.value, whole word)
              and not the foil, 0 if it contains a value but not that one, None if the line has no value of the type.
  head_tokens the FIRST_CAP token ids are not stored (private text stays in outputs only as the extracted line hash).
-> outputs/phase_q/q4/q4_{model}[_shard].jsonl, one row per (uid, arm, seed) (resume by key); q4_stats merges with P5.
  PYTHONPATH=src .venv/bin/python src/q4_run.py --model dory --set blind [--shard 0/2]
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q3_core as C  # noqa: E402

FIRST_CAP = 96
SEEDS = (16101, 16102)


def first_line(text):
    for ln in text.split("\n"):
        if ln.strip():
            return ln.strip()
    return ""


def step_label(line, value, foil):
    """1 / 0 / None (see module doc). Whole-word matching of o3_common.visible."""
    from o3_common import visible
    line = re.sub(r"(?i)\b(step|rule|after following the arrow)\s*\d+", " ", line)   # step labels are not values
    hv, hf = visible(value, line), visible(foil, line)
    if hv and not hf:
        return 1
    if hv or hf:
        return 0
    has_num = re.search(r"\d", line) is not None
    return 0 if (has_num and re.fullmatch(r"-?[\d.,/]+", str(value).strip())) else None


def cand_margin(K, pre, cache, cue_ids, cands):
    lps = []
    for c in cands:
        r = K.be.branch(pre, list(cue_ids) + list(c), cache=cache)
        lps.append(float(sum(r["lp"][len(cue_ids):])))
    return lps[0] - lps[1], lps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=["dory", "ouro", "tml"])
    ap.add_argument("--set", default="blind", choices=["blind", "dev"])
    ap.add_argument("--shard", default="")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    if a.model == "tml":
        print("[q4] TML: no validated intervention path; Q4-tml not run", flush=True)
        return 0
    import torch
    import p3_graph as G
    import p3_run as R3
    import p5_run as P5
    from p3_kv import KV, gate, ops_rollback
    K = KV(a.model)
    D = K.D
    ok, why = gate(a.model, D)
    if not ok:
        print(f"[q4 {a.model}] refusing: {why}", flush=True)
        return 3
    cal = json.load(open(R3.calipers_path(a.model)))["calipers"]
    eos = {K.tok.eos_token_id}
    if a.model == "ouro":
        eos.add(K.tok.convert_tokens_to_ids("<|im_end|>"))
    eos.discard(None)
    path = f"{C.OUT4}/q4_{a.model}{('_' + a.shard.replace('/', 'of')) if a.shard else ''}_{a.set}.jsonl"
    have = C.done_keys(path)
    want = P5.sub25_ids(a.set)
    t0, nu = time.time(), 0
    for base, r, its in R3.units(R3.ledger_rows(a.set)):
        it = its[0]
        if (it["qid"], "A" if it["synthetic"] else "nat") not in want or not R3.in_shard(base, a.shard):
            continue
        keys = {(arm, s): C.key("q4", a.model, it["uid"], arm, s, FIRST_CAP) for arm in ("native", "global_k1", "dep", "ctl")
                for s in SEEDS}
        if all(k in have for k in keys.values()):
            continue
        gb, why2 = R3.prep(K, it)
        if gb is None:
            continue
        g, B = gb
        ids = P5.prefix_of(K, it, B)
        pre = K.prefill(ids, D)
        R3.salience_all(K, g, pre, D)
        for x in g["spans"]:
            x["rec"] = pre.n - max(x["tok"])
        par = [x for x in g["spans"] if x["role"] == "parent"]
        sets, _ = G.match(g, cal, it["uid"])
        arms = dict(native=None, global_k1=ops_rollback(a.model, D, list(range(pre.n))),
                    dep=ops_rollback(a.model, D, R3.toks(par)))
        if sets:
            arms["ctl"] = ops_rollback(a.model, D, R3.toks(sets[0]))
        cue_ids = K.enc(it["cue"])   # the sep is already the last piece of P5's cue-free prefix
        fp0 = __import__("p0_backend").storage_fingerprint(pre.cache, a.model, D)
        for arm, ops in arms.items():
            if all(keys[(arm, s)] in have for s in SEEDS):
                continue
            c = K.edited(pre, ops)
            mg, lps = cand_margin(K, pre, c, cue_ids, B["cand"])
            for s in SEEDS:
                k = keys[(arm, s)]
                if k in have:
                    continue
                cc = __import__("p0_backend").clone(c)
                gen = torch.Generator().manual_seed(P5.gseed(it["qid"], s))
                with torch.no_grad():
                    res, cc, _ = P5.decode(K, pre, cc, gen, FIRST_CAP, eos)
                del cc
                line = first_line(K.tok.decode(res["seq"], skip_special_tokens=True))
                C.append(path, dict(key=k, uid=it["uid"], unit=it["uid"], qid=it["qid"], base=base, split=it["split"],
                                    stratum=it["stratum"], kind="synthetic" if it["synthetic"] else "natural",
                                    model=a.model, D=D, arm=arm, seed=s, margin=round(mg, 6),
                                    lp=[round(x, 6) for x in lps], first_step=step_label(line, it["value"], it["foil"]),
                                    line_hash=hashlib.sha1(line.encode()).hexdigest()[:12], n_head=len(res["seq"]),
                                    n_edit_pos=len(ops[0].positions) if ops else 0, cfg=C.CFG))
            del c
        assert __import__("p0_backend").storage_fingerprint(pre.cache, a.model, D) == fp0, "donor mutated"
        del pre
        torch.cuda.empty_cache()
        nu += 1
        if nu % 10 == 0:
            print(f"[q4 {a.model}] {nu} items {(time.time() - t0) / nu:.1f}s/item", flush=True)
        if a.limit and nu >= a.limit:
            break
    print(f"[q4 {a.model} {a.set}] done {nu} items in {(time.time() - t0) / 60:.1f} min", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
