"""K1 and L2 cache interventions on the local HF engine (jkl_hf.Runner; per-pass caches, jkl_arch slot maps).

Edits are applied to a deep copy of the native cache (no aliasing across arms or batch rows) and only to HISTORICAL
slots: the current position's own entry and query are recomputed by the forward that follows the edit. Core (shared)
layers only; prelude / coda / output layers have no pass-1 counterpart and are never touched. Sliding layers hold only
their last 1023 slots (absolute position a -> slot a - (n_cached - K.shape[-2]); older positions are invisible anyway).
TML: KV-only is the primary arm; '+conv' arms also overwrite the 4 per-pass conv states (they carry tokens t-3..t-1
outside the KV cache). A shallow model reading deep KV would be artificial and is never run.

--task k1   400 discovery prefixes per model (200 natural logic + 200 synthetic, D writer, prefix end at a hash-fixed
            25-75% point of the reasoning, total <= 4096 tokens). Native S and D; at D, for passes p >= 2 replace
            historical K/V at selected positions with the pass-1 K/V of the same physical layer: all_past,
            question_only, reasoning_only, last32; controls: random32 (32 random past positions outside the last 32),
            adjacent (pass p <- pass p-1, all past), norm_matched (Gaussian perturbation with the same per-slot norm as
            pass1 - pass p), identity (pass p <- itself); single-pass replacement at each later pass (all past).
            Outcomes at the current position (next token y_t): JS vs D baseline, top-1 flip, NLL of the emitted y_t;
            and at the answer cue (prefix + close + \\boxed{): gold-label log-prob, gold margin, label JS.
--task l2   fresh synthetic blind (and dev) items, D-writer traces (l2w). Anchor: first solver-verified non-terminal
            update (H1 parser) of step j <= L/2 with >= 2 remaining updates, first eligible under this frozen rule (no
            conditioning on outcome). Control: a non-update ('connective') segment in the same prefix, token length
            within [0.5, 2] x anchor, same digit/no-digit type, nearest in position (<= 512 tokens), frozen calipers.
            Prefix ends just after the later of anchor / control and before the first mention of step j + 1.
            Arms identity / anchor / control x suffix seeds 12102 / 12103 decoded as one batch (common random numbers
            per seed): the prefix is prefilled at D, the first suffix token is drawn from the unedited distribution
            (printed prefix and current prediction identical), then the late-pass (p >= 2) K/V of the anchor or
            control tokens is replaced by the pass-1 K/V and kept for the whole decode (T .6, top-p .95, cap 2048).
            Logged: max |logit diff| at the second step (a later query sees the edit). Outcomes: correctness,
            failure-penalized suffix tokens (correct = actual tokens through completion, else 2048), next verified
            update (step j + 1) status, wrong steps, finish.
  python src/jkl_kv.py --model dory --task k1 [--limit N] [--shard i/n]
"""
import argparse
import copy
import json
import os
import random
import time

import numpy as np
import torch
import torch.nn.functional as F

import jkl_arch as A
from jkl_common import CFG, CLOSE, CUE, GEN, HEADER, L2_CAP, LET, MAN, OUT, SD, SEEDS, done_keys, gen_seed, h256, key, ledger, load_jsonl
from jkl_hf import Runner, j0_subset

NAT_LOGIC = ("logiqa", "reclor", "logiqa2", "arlsat", "bbh_ld")


def slots_for(Kp, n_cached, positions):
    off = n_cached - Kp.shape[-2]
    return [a - off for a in positions if 0 <= a - off < Kp.shape[-2]]


def edit(cache, m, P, positions, n_cached, mode="pass1", passes=None, conv=False, gen=None):
    """In-place edit of a (copied) cache: core layers, passes `passes` (default 2..P)."""
    s, e = A.ARCH[m]["core"]
    passes = passes or list(range(2, P + 1))
    # in-place edits: for 'adjacent' the source (p-1) must still be original -> process passes from deep to shallow
    passes = sorted(passes, reverse=(mode == "adjacent"))
    for lay in range(s, e):
        for p in passes:
            Kp, Vp = A.pass_kv(cache, m, lay, p)
            src = 1 if mode in ("pass1", "norm_matched") else (p - 1 if mode == "adjacent" else p)
            Ks, Vs = A.pass_kv(cache, m, lay, src)
            sl = slots_for(Kp, n_cached, positions)
            if not sl:
                continue
            ix = torch.as_tensor(sl, device=Kp.device)
            if mode == "norm_matched":
                for T, Ts in ((Kp, Ks), (Vp, Vs)):
                    d = (Ts[..., ix, :] - T[..., ix, :]).float()
                    z = torch.randn(d.shape, generator=gen, device="cpu").to(d.device)
                    z = z / z.norm(dim=-1, keepdim=True).clamp_min(1e-12) * d.norm(dim=-1, keepdim=True)
                    T[..., ix, :] = (T[..., ix, :].float() + z).to(T.dtype)
            else:
                Kp[..., ix, :] = Ks[..., ix, :].clone()
                Vp[..., ix, :] = Vs[..., ix, :].clone()
            if conv and m == "tml" and mode == "pass1":
                cs, c1 = A.conv_states(cache, m, lay, p), A.conv_states(cache, m, lay, 1)
                for k_ in cs:
                    if cs[k_] is not None and c1.get(k_) is not None:
                        cs[k_].copy_(c1[k_])


def label_ids(tok, m):
    """first diverging token of close + cue + X for each label; None if labels diverge at different offsets."""
    base = tok(CLOSE[m] + CUE, add_special_tokens=False)["input_ids"]
    out = {}
    for X in LET[:10]:
        e = tok(CLOSE[m] + CUE + X + "}", add_special_tokens=False)["input_ids"]
        i = next((k for k in range(min(len(e), len(base))) if e[k] != base[k]), len(base))
        out[X] = (i, e[i], e[:i])
    offs = {v[0] for v in out.values()}
    if len(offs) != 1:
        return None
    i = offs.pop()
    return dict(prefix=out["A"][2], ids={X: v[1] for X, v in out.items()})


@torch.no_grad()
def run_k1(R, a):
    m = R.m
    S, D = SD[m]
    tok = R.tok
    L = label_ids(tok, m)
    path = f"{OUT}/k1/{m}.jsonl"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = done_keys(path)
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main" and t["writer"] == D
         and not j0_subset(t["qid"]) and t["n_reason"] >= 64]
    nat = sorted([t for t in T if t["dataset"] in NAT_LOGIC], key=lambda t: h256("jkl_k1", t["qid"]))[:200]
    syn = sorted([t for t in T if t["dataset"].startswith("h2_")], key=lambda t: h256("jkl_k1", t["qid"]))[:200]
    sel = sorted(nat + syn, key=lambda t: h256("jkl_k1_order", t["qid"]))
    if a.shard:
        i, n = map(int, a.shard.split("/"))
        sel = sel[i::n]
    if a.limit:
        sel = sel[:a.limit]
    arms = ["identity", "all_past", "question_only", "reasoning_only", "last32", "random32", "adjacent", "norm_matched"]
    arms += [f"single_p{p}" for p in range(2, D + 1)]
    if m == "tml":
        arms += ["all_past+conv", "last32+conv"]
    t0 = time.time()
    for t in sel:
        k = key(lane="k1", model=m, dataset=t["dataset"], qid=t["qid"], writer=D, seed=t["seed"])
        if k in done:
            continue
        nh, n0 = t["n_header"], len(t["prompt_ids"])
        frac = 0.25 + 0.5 * (int(h256("jkl_k1_cut", t["qid"])[:8], 16) / 0xFFFFFFFF)
        cut = max(8, int(t["n_reason"] * frac))
        ids = (t["prompt_ids"] + t["ids"][:nh + cut])[:4096]
        tl = len(ids)  # predict y_t = trace token at index tl (if any)
        y = (t["prompt_ids"] + t["ids"])[tl] if tl < n0 + len(t["ids"]) else None
        tail = [ids[-1]] + (L["prefix"] if L else [])
        q = items[t["qid"]]
        gold = q["gold"] if q.get("kind") == "mc" else None

        def readout(cache, P):
            Hh, _, _ = R.forward(tail, P, cache=cache)
            lp_next = R.logp(Hh[:1].float())[0]
            lab = None
            if L and gold:
                lpc = R.logp(Hh[-1:].float())[0]
                labs = LET[:q["n_options"]]
                v = torch.stack([lpc[L["ids"][X]] for X in labs])
                lab = torch.log_softmax(v, 0)
            return lp_next, lab
        HS, cS, _ = R.forward(ids[:-1], S)
        nextS, labS = readout(cS, S)
        del cS
        HD, cD, _ = R.forward(ids[:-1], D)
        nextD, labD = readout(copy.deepcopy(cD), D)
        rec = dict(key=k, cfg=CFG, model=m, qid=t["qid"], dataset=t["dataset"], kind="synthetic" if t["dataset"].startswith("h2_") else "natural",
                   n_prompt=n0, prefix_len=tl, cut=cut, y=y, gold=gold, arms={})

        def summ(nx, lb):
            pD, pX = nextD.exp(), nx.exp()
            M = 0.5 * (pD + pX)
            js = 0.5 * ((pD * (nextD - M.log())).nan_to_num().sum() + (pX * (nx - M.log())).nan_to_num().sum())
            r = dict(js_next=float(js.clamp_min(0)), flip=bool(nx.argmax() != nextD.argmax()),
                     nll_y=float(-nx[y]) if y is not None else None)
            if lb is not None:
                gi = LET.index(gold)
                other = torch.cat([lb[:gi], lb[gi + 1:]])
                pa, pb = labD.exp(), lb.exp()
                Ml = 0.5 * (pa + pb)
                r.update(gold_lp=float(lb[gi]), gold_margin=float(lb[gi] - other.max()),
                         label_js=float(0.5 * ((pa * (labD - Ml.log())).sum() + (pb * (lb - Ml.log())).sum()).clamp_min(0)))
            return r
        rec["arms"]["native_S"] = summ(nextS, labS)
        rec["arms"]["native_D"] = summ(nextD, labD)
        past = list(range(tl - 1))
        rng = random.Random(int(h256("jkl_k1_rand", t["qid"])[:8], 16))
        pool = past[:max(0, tl - 1 - 32)]
        sets = dict(all_past=past, question_only=list(range(min(n0, tl - 1))), reasoning_only=list(range(n0, tl - 1)),
                    last32=past[-32:], random32=sorted(rng.sample(pool, min(32, len(pool)))))
        g = torch.Generator().manual_seed(int(h256("jkl_k1_noise", t["qid"])[:8], 16))
        for arm in arms:
            c = copy.deepcopy(cD)
            base = arm.replace("+conv", "")
            if arm == "identity":
                edit(c, m, D, past, tl - 1, mode="identity")
            elif base in sets:
                edit(c, m, D, sets[base], tl - 1, conv=arm.endswith("+conv"))
            elif arm == "adjacent":
                edit(c, m, D, past, tl - 1, mode="adjacent")
            elif arm == "norm_matched":
                edit(c, m, D, past, tl - 1, mode="norm_matched", gen=g)
            elif arm.startswith("single_p"):
                edit(c, m, D, past, tl - 1, passes=[int(arm[8:])])
            nx, lb = readout(c, D)
            rec["arms"][arm] = summ(nx, lb)
            rec["arms"][arm]["n_positions"] = len(sets.get(base, past))
            del c
        del cD
        torch.cuda.empty_cache()
        with open(path, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    print(f"[jkl k1 {m}] done gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return 0


# ----------------------------------------------------------------- L2
def char_offsets(tok, ids):
    """character end offset of each token in tok.decode(ids) (incremental, verified against the full decode)."""
    ends, text = [], ""
    for i in range(len(ids)):
        text = tok.decode(ids[:i + 1], skip_special_tokens=False) if i % 64 == 63 or i == len(ids) - 1 else text + tok.decode([ids[i]], skip_special_tokens=False)
        ends.append(len(text))
    return ends, text


def l2_anchor(m, tok, r, inst_row):
    """-> dict(anchor=(a, b), control=(c, d), prefix_end, j, ...) in reasoning-token indices, or dict(reason=...)."""
    import h1_parse as H
    fam, Lc = inst_row["family"], inst_row["length"]
    A_ = inst_row["worlds"]["A"]["states"]
    inst = dict(inst_row["inst"])
    acc = H.account(m, tok, fam, inst, A_, r["out"], r["ids"], tok(H.END[m], add_special_tokens=False)["input_ids"][0], Lc)
    P = H.parse(m, fam, inst, A_, r["out"], Lc)
    segs, events = P["segs"], P["events"]
    first_seg = {j: s["first_seg"] for j, s in acc["steps"].items() if s["first_seg"] is not None}
    elig = [j for j in sorted(first_seg) if j <= Lc // 2 and Lc - j >= 2 and acc["steps"][j]["status"] == "present"]
    if not elig:
        return dict(reason="no_eligible_update")
    j = elig[0]
    nh = len(tok(HEADER[m], add_special_tokens=False)["input_ids"]) if HEADER[m] else 0
    rids = r["ids"][nh:r["n_reason"]]
    ends, text = char_offsets(tok, rids)
    if text.strip() != P["text"].strip() and not P["text"].startswith(text[:200].strip()[:50]):
        pass  # offsets are on the decoded reasoning ids; reasoning_text strips only the header
    shift = text.find(P["text"][:40]) if P["text"][:40] in text else 0

    def tok_span(ca, cb):
        ca, cb = ca + shift, cb + shift
        a_ = next((i for i, e in enumerate(ends) if e > ca), None)
        b_ = next((i + 1 for i, e in enumerate(ends) if e >= cb), None)
        return (a_, b_) if a_ is not None and b_ is not None and b_ > a_ else None
    sa, sb, _ = segs[first_seg[j]]
    an = tok_span(sa, sb)
    probe = P["text"][sa:sb].strip()[:24]
    if an is None or probe not in tok.decode(rids[max(0, an[0] - 1):an[1] + 1], skip_special_tokens=False):
        return dict(reason="anchor_unmapped")
    nxt = first_seg.get(j + 1)
    nxt_tok = tok_span(segs[nxt][0], segs[nxt][1])[0] if nxt is not None and tok_span(segs[nxt][0], segs[nxt][1]) else len(rids)
    kinds = {}
    for si, st, kd in events:
        kinds.setdefault(si, set()).add(kd)
    alen = an[1] - an[0]
    has_digit = any(ch.isdigit() for ch in P["text"][sa:sb])
    cands = []
    for si, (ca, cb, _) in enumerate(segs):
        if si in kinds or si == first_seg[j]:
            continue
        sp = tok_span(ca, cb)
        if sp is None or sp[1] > nxt_tok or not (0.5 <= (sp[1] - sp[0]) / max(1, alen) <= 2.0):
            continue
        if any(ch.isdigit() for ch in P["text"][ca:cb]) != has_digit:
            continue
        if sp[0] < an[1] and an[0] < sp[1]:
            continue
        dist = abs((sp[0] + sp[1]) / 2 - (an[0] + an[1]) / 2)
        if dist <= 512:
            cands.append((dist, sp))
    if not cands:
        return dict(reason="no_matched_control", j=j, anchor=an)
    ctrl = min(cands)[1]
    pend = max(an[1], ctrl[1])
    if pend > nxt_tok:
        return dict(reason="next_update_before_prefix_end", j=j)
    return dict(j=j, anchor=an, control=ctrl, prefix_end=pend, nh=nh, next_update_tok=nxt_tok, n_candidates=len(cands))


def top_p_sample(logits, gens, T=0.6, p=0.95):
    out = []
    for i in range(logits.shape[0]):
        z = logits[i].float() / T
        pr = torch.softmax(z, -1)
        sp, si = pr.sort(descending=True)
        cs = sp.cumsum(0)
        keep = cs - sp < p
        sp = sp * keep
        sp = sp / sp.sum()
        k = torch.multinomial(sp.cpu(), 1, generator=gens[i]).item()
        out.append(int(si[k]))
    return out


@torch.no_grad()
def l2_stop_ids(tok):
    """L2 suffixes run through the final answer: stop at EOS only. The end-of-reasoning token (Dory </think>, TML
    <|end_message|>) is followed by the boxed answer, so it must not stop decoding (v1 bug: every arm ended before
    the answer and was graded wrong)."""
    return {tok.eos_token_id}


def run_l2(R, a):
    import h1_parse as H
    from h1_account import grade_mc
    m = R.m
    S, D = SD[m]
    tok = R.tok
    path = f"{OUT}/l2/{m}.jsonl"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = done_keys(path)
    man = {r["qid"]: r for r in load_jsonl(f"{MAN}/fresh_synth.jsonl")}
    W = {r["qid"]: r for r in load_jsonl(f"{GEN}/l2w_{m}_p{D}.jsonl")}
    cells = {}
    for qid, r in W.items():
        q = man[qid]
        if a.split and q["split"] != a.split:
            continue
        cells.setdefault((q["family"], q["length"]), []).append(qid)
    order = []
    per = {c: sorted(v, key=lambda x: man[x]["rank"]) for c, v in cells.items()}
    k_ = 0
    while any(k_ < len(v) for v in per.values()) and len(order) < a.max_items:
        for c in sorted(per):
            if k_ < len(per[c]):
                order.append(per[c][k_])
        k_ += 1
    if a.shard:
        i, n = map(int, a.shard.split("/"))
        order = order[i::n]
    stop = l2_stop_ids(tok)
    t0 = time.time()
    for qid in order:
        kk = key(lane="l2", model=m, qid=qid, writer=D, config=L2_CAP)
        if kk in done:
            continue
        r, q = W[qid], man[qid]
        an = l2_anchor(m, tok, r, q)
        base = dict(key=kk, cfg=CFG, model=m, qid=qid, family=q["family"], length=q["length"], split=q["split"],
                    gold=q["worlds"]["A"]["gold"], writer_correct=None)
        if "reason" in an:
            with open(path, "a") as fh:
                fh.write(json.dumps(dict(base, eligible=False, **{k: (list(v) if isinstance(v, tuple) else v) for k, v in an.items()})) + "\n")
            continue
        nh = an["nh"]
        pref = r["prompt_ids"] + r["ids"][:nh + an["prefix_end"]]
        n0 = len(r["prompt_ids"]) + nh
        pos = {"anchor": list(range(n0 + an["anchor"][0], n0 + an["anchor"][1])),
               "control": list(range(n0 + an["control"][0], n0 + an["control"][1])), "identity": []}
        arms = [(arm, s) for arm in ("identity", "anchor", "control") for s in SEEDS[1:]]
        B = len(arms)
        x = torch.as_tensor(pref, device=R.model.device)[None].repeat(B, 1)
        R.set_depth(D)
        out = R.model(input_ids=x, use_cache=True, logits_to_keep=1)
        cache = out.cache
        h_last = R._h[:, -1]
        gens = [torch.Generator().manual_seed(gen_seed("l2", qid, s)) for _, s in arms]
        first = top_p_sample(A.readout(R.model, m, h_last, fp32=True), gens)
        # edit after the last prefix forward: current prediction identical across arms by construction
        for b, (arm, s) in enumerate(arms):
            if arm == "identity":
                continue
            s_, e_ = A.ARCH[m]["core"]
            for lay in range(s_, e_):
                for p in range(2, D + 1):
                    Kp, Vp = A.pass_kv(cache, m, lay, p)
                    K1, V1 = A.pass_kv(cache, m, lay, 1)
                    sl = slots_for(Kp, len(pref), pos[arm])
                    if sl:
                        ix = torch.as_tensor(sl, device=Kp.device)
                        Kp[b, :, ix, :] = K1[b, :, ix, :]
                        Vp[b, :, ix, :] = V1[b, :, ix, :]
        seqs = [[t_] for t_ in first]
        fin = [t_ in stop for t_ in first]
        cur = torch.as_tensor(first, device=x.device)[:, None]
        second_diff = None
        for step in range(1, L2_CAP):
            if all(fin):
                break
            o = R.model(input_ids=cur, cache=cache, use_cache=True, logits_to_keep=1)
            cache = o.cache
            lg = A.readout(R.model, m, R._h[:, -1], fp32=True)
            if step == 1:
                second_diff = {arm: float((lg[b] - lg[[i for i, (aa, ss) in enumerate(arms) if aa == "identity" and ss == s][0]]).abs().max())
                               for b, (arm, s) in enumerate(arms) if arm != "identity" and seqs[b][0] == seqs[[i for i, (aa, ss) in enumerate(arms) if aa == "identity" and ss == s][0]][0]}
            nxt = top_p_sample(lg, gens)
            for b in range(B):
                if not fin[b]:
                    seqs[b].append(nxt[b])
                    fin[b] = nxt[b] in stop
            cur = torch.as_tensor([seqs[b][-1] for b in range(B)], device=x.device)[:, None]
        del cache, out
        torch.cuda.empty_cache()
        rows = []
        prefix_text = tok.decode(r["ids"][:nh + an["prefix_end"]], skip_special_tokens=False)
        for b, (arm, s) in enumerate(arms):
            suf = tok.decode(seqs[b], skip_special_tokens=False)
            full = prefix_text + suf
            ok = bool(grade_mc(m, full, q["worlds"]["A"]["gold"]))
            finished = fin[b]
            acc = H.account(m, tok, q["family"], dict(q["inst"]), q["worlds"]["A"]["states"], full,
                            r["ids"][:nh + an["prefix_end"]] + seqs[b], tok(H.END[m], add_special_tokens=False)["input_ids"][0], q["length"])
            st = acc["steps"].get(an["j"] + 1, {})
            rows.append(dict(arm=arm, seed=s, n_suffix=len(seqs[b]), finished=finished, correct=ok and finished,
                             fp_tokens=len(seqs[b]) if ok and finished else L2_CAP,
                             next_update_status=st.get("status"), next_update_wrong=st.get("n_wrong"),
                             n_wrong=acc["n_wrong"], closed=acc["closed"]))
        with open(path, "a") as fh:
            fh.write(json.dumps(dict(base, eligible=True, j=an["j"], anchor=list(an["anchor"]), control=list(an["control"]),
                                     prefix_end=an["prefix_end"], n_prefix=len(pref), n_control_candidates=an["n_candidates"],
                                     second_step_logit_diff=second_diff, rows=rows)) + "\n")
    print(f"[jkl l2 {m}] done gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return 0


def main():
    torch.set_grad_enabled(False)
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default="")
    ap.add_argument("--split", default="blind")
    ap.add_argument("--max_items", type=int, default=800)
    a = ap.parse_args()
    ledger("start", f"kv_{a.task}", model=a.model, shard=a.shard)
    R = Runner(a.model, dtype=torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16)
    if a.model == "tml" and os.environ.get("TML_FAKEQUANT") == "1":
        import tml_fakequant
        tml_fakequant.patch_tml_experts(R.model)
    rc = {"k1": run_k1, "l2": run_l2}[a.task](R, a)
    ledger("done", f"kv_{a.task}", model=a.model, shard=a.shard)
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
