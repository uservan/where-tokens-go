"""Phase P lane PC, P5: does the history intervention change the remaining CoT? (docs/phase-p-kv-information-flow.md)

Items: lane PA's frozen sub25 subset (outputs/phase_p/manifest/p_ids.jsonl, `sub25`), replication set, blind, world A
(natural: the item), every eligible family / dataset. Prefix (canonical, kept separate from natural writer prefixes):
the same pieces as P3 WITHOUT the answer cue: prompt ids (O2 convention) + enc(derivation) + enc(sep) (prompt only
when the derivation is empty). The last prefix token is fed first by the decoder; ids[:-1] is the cached history.
Four D-reader arms (native depth D, HF fp32, B = 1: batched edit rows are not P0-validated):
  native       no edit
  global_k1    every historical position's stored K/V of passes 2..D <- native pass 1 (core layers; p0 rollback_ops)
  dep          the same rollback at the exact token spans of the direct parents of the next update (P3 graph)
  ctl          the same rollback at the first matched P3 control set (frozen calipers); units without one: no ctl arm
Edits are applied once to a deep copy of the native prefix cache and kept for the whole incremental decode (never
plain-text replay); every generated token's own K/V is computed natively by the D current passes reading the edited
history. Persistence is checked at the end of every edited row (edited slots still equal native pass 1, full layers).
Sampling: seeds 16101 / 16102 (generator seed keyed by (qid, seed) only: common random numbers across arms), T .6,
top-p .95, 2048 suffix tokens. Frozen sub10 items: cap 4096 (outcomes at 2048 are the first 2048 tokens of the same
stream) and fixed-first-token arms dep_ff / ctl_ff / global_k1_ff (first suffix token forced to the native row's
token of the same seed). Logged: immediate next-token JS vs native at step 0, correct completion at 512 / 1024 / 2048
(4096), wrong exit, cap, explicit recalculation (frozen lexical marker), tokens to correct finish (failures 2048).
  PYTHONPATH=src .venv/bin/python src/p5_run.py --model dory [--shard 0/4] [--limit N]
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p3_graph as G  # noqa: E402
import p3_run as R3  # noqa: E402

CFG = "phase-p5-v1"
OUT = "outputs/phase_p/p5"
PIDS = "outputs/phase_p/manifest/p_ids.jsonl"
SEEDS = (16101, 16102)
CAP, CAP_LONG = 2048, 4096
BUDGETS = (512, 1024, 2048)
T, TOP_P = 0.6, 0.95
RECALC = re.compile(r"(recalculat|recompute|re-?check|double[- ]check|let me verify|let me re-?do|re-?evaluat|"
                    r"wait,|hold on|let me check again)", re.I)


def gseed(qid, seed):
    return int(hashlib.sha1(json.dumps([CFG, qid, seed]).encode()).hexdigest()[:8], 16)


def sub25_ids(split):
    return {(r["id"], r["world"]) for r in R3.load_jsonl(PIDS) if r.get("sub25") and r["set"] == "replication"
            and r["split"] == split and r["world"] in ("A", "nat")}


def prefix_of(K, it, B):
    """canonical pre-mention prefix without the cue: P + H + D + enc(sep)."""
    ids = list(B["P"]) + list(B["H"]) + list(B["D"]) + (K.enc(it["sep"]) if it["sep"] else [])
    return ids


def decode(K, pre, cache, gen, cap, eos, force_first=None, q0=None):
    """B = 1 incremental decode on `cache` (mutated). -> dict(seq, fin, js0, ent0)."""
    import torch
    from n5_engine import top_p_sample
    seq, tok, js0 = [], pre.last, None
    for t in range(cap):
        H, cache = K.be.forward_feed(pre, [tok], cache)
        lp = K.R.logp(H[-1:].float())
        if t == 0 and q0 is not None:
            js0 = R3.js(lp[0], q0)
        nxt = top_p_sample(lp, [gen], T=T, p=TOP_P)[0]
        if t == 0 and force_first is not None:
            nxt = force_first
        seq.append(nxt)
        if nxt in eos:
            return dict(seq=seq, fin=True, js0=js0), cache, (lp[0] if t == 0 else None)
        tok = nxt
        del H, lp
    return dict(seq=seq, fin=False, js0=js0), cache, None


def outcome(K, it, seq, fin, cap=CAP):
    from o3_common import grade
    text = K.tok.decode(seq, skip_special_tokens=False)
    o = dict(n=len(seq), fin=fin, recalc=bool(RECALC.search(text)))
    if fin:
        pred, lab = grade(K.m, it["kind"], text, it["gold"], it.get("n_options"))
        o.update(pred=pred, label=lab)
    else:
        o.update(pred=None, label="capped")
    for b in BUDGETS + ((CAP_LONG,) if cap >= CAP_LONG else ()):
        o[f"correct_{b}"] = bool(fin and o["label"] == "correct" and len(seq) <= b)
    o["correct_2048"] = bool(fin and o["label"] == "correct" and len(seq) <= CAP)
    o["wrong_exit_2048"] = bool(fin and len(seq) <= CAP and o["label"] != "correct")
    o["capped_2048"] = not (fin and len(seq) <= CAP)
    o["cost_2048"] = len(seq) if o["correct_2048"] else CAP
    return o


def persist_check(K, cache, pre_native, ops, ntot):
    """edited slots of full-attention layers (no window eviction) still equal the immutable donor values."""
    import p0_backend as PB
    import jkl_arch as A
    mx = 0.0
    for op in ops[: min(len(ops), 400)]:
        Kd, _ = PB.kv_at(cache, K.m, A.cache_index(K.m, op.layer, op.pass_))
        Ks, _ = PB.kv_at(pre_native.cache, K.m, A.cache_index(K.m, op.layer, op.donor_pass))
        if Kd.shape[-2] != ntot or Ks.shape[-2] != pre_native.n:   # sliding layers with evicted slots: skip
            continue
        sl = list(op.positions)
        mx = max(mx, float((Kd[..., sl, :] - Ks[..., sl, :]).abs().max())) if sl else mx
    return mx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=["dory", "ouro", "tml"])
    ap.add_argument("--set", default="blind", choices=["blind", "dev", "pilot"])
    ap.add_argument("--shard", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--cap", type=int, default=0, help="pilot only: shorter cap")
    a = ap.parse_args()
    if a.model == "tml":
        print("[p5] TML: no validated intervention path; P5-tml not run")
        return 0
    import torch
    from p3_kv import KV, gate, ops_rollback
    K = KV(a.model)
    D = K.D
    ok, why = gate(a.model, D)
    if not ok:
        print(f"[p5 {a.model}] refusing: {why}", flush=True)
        return 3
    cal = json.load(open(R3.calipers_path(a.model)))["calipers"]
    eos = {K.tok.eos_token_id}
    if a.model == "ouro":
        eos.add(K.tok.convert_tokens_to_ids("<|im_end|>"))
    eos.discard(None)
    path = f"{OUT}/run_{a.model}{('_' + a.shard.replace('/', 'of')) if a.shard else ''}{'_' + a.set if a.set != 'blind' else ''}.jsonl"
    have = R3.done(path)
    want = sub25_ids(a.set) if a.set != "pilot" else None
    t0, nu = time.time(), 0
    for base, r, its in R3.units(R3.ledger_rows(a.set)):
        it = its[0]
        if want is not None and (it["qid"], "A" if it["synthetic"] else "nat") not in want:
            continue
        if not R3.in_shard(base, a.shard):
            continue
        gb, why2 = R3.prep(K, it)
        base_rec = dict(uid=it["uid"], qid=it["qid"], base=base, split=it["split"], stratum=it["stratum"],
                        kind="synthetic" if it["synthetic"] else "natural", model=a.model, D=D, runtime=K.runtime,
                        pa_gate=why, cfg=CFG, prefix="canonical", sub10=bool(r.get("sub10")))
        if gb is None:
            k = R3.sha([CFG, a.model, it["uid"], "ineligible"])
            if k not in have:
                R3.append(path, dict(base_rec, key=k, eligible=False, reason=why2))
            continue
        g, B = gb
        ids = prefix_of(K, it, B)
        pre = K.prefill(ids, D)
        R3.salience_all(K, g, pre, D)
        for x in g["spans"]:   # recency relative to this (cue-free) prefix
            x["rec"] = pre.n - max(x["tok"])
        par = [x for x in g["spans"] if x["role"] == "parent"]
        sets, _ = G.match(g, cal, it["uid"])
        arms = dict(native=None, global_k1=ops_rollback(a.model, D, list(range(pre.n))), dep=ops_rollback(a.model, D, R3.toks(par)))
        if sets:
            arms["ctl"] = ops_rollback(a.model, D, R3.toks(sets[0]))
        long = bool(r.get("sub10"))
        cap = a.cap or (CAP_LONG if long else CAP)
        q0 = K.be.next_dist(pre)
        first = {}
        for seed in SEEDS:
            order = list(arms) + ([f"{x}_ff" for x in arms if x != "native"] if long else [])
            for arm in order:
                k = R3.sha([CFG, a.model, it["uid"], arm, seed, cap])
                if k in have:
                    continue
                ops = arms[arm.replace("_ff", "")]
                ff = None
                if arm.endswith("_ff"):
                    ff = first.get(seed)
                    if ff is None:   # native of this seed already on disk: recover its first token
                        for rr in R3.load_jsonl(path):
                            if rr.get("uid") == it["uid"] and rr.get("arm") == "native" and rr.get("seed") == seed:
                                ff = rr["first_tok"]
                    if ff is None:
                        continue
                cache = K.edited(pre, ops)
                gen = torch.Generator().manual_seed(gseed(it["qid"], seed))
                with torch.no_grad():
                    res, cache, _ = decode(K, pre, cache, gen, cap, eos, force_first=ff, q0=q0)
                pc = persist_check(K, cache, pre, ops, pre.n + len(res["seq"])) if ops else None
                del cache
                if arm == "native":
                    first[seed] = res["seq"][0]
                oc = outcome(K, it, res["seq"], res["fin"], cap)
                R3.append(path, dict(base_rec, key=k, eligible=True, arm=arm, seed=seed, cap=cap, n_prefix=len(ids),
                                     n_edit_pos=(len(ops[0].positions) if ops else 0), n_sets=len(sets),
                                     js0=res["js0"], first_tok=res["seq"][0], persist_maxabs=pc, **oc))
                torch.cuda.empty_cache()
        del pre
        nu += 1
        print(f"[p5 {a.model}] {nu} items {(time.time() - t0) / nu:.0f}s/item", flush=True)
        if a.limit and nu >= a.limit:
            break
    print(f"[p5 {a.model} {a.set}] done {nu} items {(time.time() - t0) / 3600:.2f} h", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
