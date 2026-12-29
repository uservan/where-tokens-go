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
--task k2   cross shallow/deep donor K and V (K-only / V-only / both; all core layers and each single core layer) on the
            first 200 frozen K1 prefixes, plus same-depth matched-world donors (world B, alternate wording) on dev fresh
            synthetic prefixes (--block all|depth|world); see run_k2.
--task k3   site-level edits of stored K/V at position j after its forward (late <- pass 1; mean ablation late / all
            passes; K / V / both) at up to 150 matched sites per J3 quadrant + random; teacher-forced future loss at
            offsets 1..128 from y_(j+2); y_(j+1) is scored before the edit; see run_k3 / k3_select.
  python src/jkl_kv.py --model dory --task k1 [--limit N] [--shard i/n]
"""
import argparse
import collections
import copy
import json
import os
import random
import time

import numpy as np
import torch
import torch.nn.functional as F

import jkl_arch as A
from jkl_common import CFG, CLOSE, CUE, GEN, HEADER, L2_CAP, LET, MAN, OUT, SD, SEEDS, done_keys, gen_seed, h256, key, ledger, load_jsonl, wjsonl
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


def k1_selection(m):
    """frozen K1 prefixes: 200 natural logic + 200 synthetic D-writer discovery traces (hash order)."""
    S, D = SD[m]
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main" and t["writer"] == D
         and not j0_subset(t["qid"]) and t["n_reason"] >= 64]
    nat = sorted([t for t in T if t["dataset"] in NAT_LOGIC], key=lambda t: h256("jkl_k1", t["qid"]))[:200]
    syn = sorted([t for t in T if t["dataset"].startswith("h2_")], key=lambda t: h256("jkl_k1", t["qid"]))[:200]
    return items, sorted(nat + syn, key=lambda t: h256("jkl_k1_order", t["qid"]))


def k1_prefix(t):
    """-> (prefix ids, tl, y_t (trace token at index tl or None), cut): hash-fixed 25-75% point of the reasoning."""
    nh, n0 = t["n_header"], len(t["prompt_ids"])
    frac = 0.25 + 0.5 * (int(h256("jkl_k1_cut", t["qid"])[:8], 16) / 0xFFFFFFFF)
    cut = max(8, int(t["n_reason"] * frac))
    ids = (t["prompt_ids"] + t["ids"][:nh + cut])[:4096]
    tl = len(ids)  # predict y_t = trace token at index tl (if any)
    y = (t["prompt_ids"] + t["ids"])[tl] if tl < n0 + len(t["ids"]) else None
    return ids, tl, y, cut


@torch.no_grad()
def run_k1(R, a):
    m = R.m
    S, D = SD[m]
    tok = R.tok
    L = label_ids(tok, m)
    path = f"{OUT}/k1/{m}.jsonl"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = done_keys(path)
    items, sel = k1_selection(m)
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
        n0 = len(t["prompt_ids"])
        ids, tl, y, cut = k1_prefix(t)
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

# ----------------------------------------------------------------- K2 / K3 (generic cache edits, testable on a toy)
def kv_copy(cache, donor, m, layers, passes, positions, n_cached, k=True, v=True, donor_pass=None):
    """cache (layer, p) K and/or V at absolute `positions` <- donor (layer, donor_pass or p). donor may be `cache`
    itself (identity when donor_pass is None). Both caches must hold the same n_cached positions (matched slots)."""
    for lay in layers:
        for p in passes:
            Kp, Vp = A.pass_kv(cache, m, lay, p)
            Ks, Vs = A.pass_kv(donor, m, lay, donor_pass or p)
            if Ks.shape[-2] != Kp.shape[-2]:
                raise ValueError("donor / recipient slot mismatch")
            sl = slots_for(Kp, n_cached, positions)
            if not sl:
                continue
            ix = torch.as_tensor(sl, device=Kp.device)
            if k:
                Kp[..., ix, :] = Ks[..., ix, :].clone()
            if v:
                Vp[..., ix, :] = Vs[..., ix, :].clone()


def kv_mean_ablate(cache, m, layers, passes, j, n_cached, k=True, v=True):
    """replace the stored K and/or V of position j with the mean over the visible earlier slots of the same
    (layer, pass); position j must be the last cached one (edit after its forward). No earlier slot -> untouched."""
    for lay in layers:
        for p in passes:
            Kp, Vp = A.pass_kv(cache, m, lay, p)
            sl = slots_for(Kp, n_cached, [j])
            if not sl or sl[0] == 0:
                continue
            s_ = sl[0]
            for T, do in ((Kp, k), (Vp, v)):
                if do:
                    T[..., s_, :] = T[..., :s_, :].float().mean(-2).to(T.dtype)


def core_layers(m):
    s, e = A.ARCH[m]["core"]
    return list(range(s, e))


K3_OFFSETS = (1, 2, 4, 8, 16, 32, 64, 128)


def k3_arms(m, D):
    """name -> edit(cache, j, n_cached) for the stored K/V of site j only (core layers)."""
    L = core_layers(m)
    late, allp = list(range(2, D + 1)), list(range(1, D + 1))
    arms = {"identity": lambda c, j, n: kv_copy(c, c, m, L, allp, [j], n)}
    for kv, (k, v) in (("K", (True, False)), ("V", (False, True)), ("KV", (True, True))):
        arms[f"late_pass1_{kv}"] = (lambda k, v: lambda c, j, n: kv_copy(c, c, m, L, late, [j], n, k=k, v=v, donor_pass=1))(k, v)
        arms[f"mean_late_{kv}"] = (lambda k, v: lambda c, j, n: kv_mean_ablate(c, m, L, late, j, n, k=k, v=v))(k, v)
        arms[f"mean_all_{kv}"] = (lambda k, v: lambda c, j, n: kv_mean_ablate(c, m, L, allp, j, n, k=k, v=v))(k, v)
    return arms


@torch.no_grad()
def k3_site(fwd, ids, j, H, arms, tail=()):
    """Site intervention. fwd(chunk, cache, scores=True) -> (fp32 log-probs [len(chunk), V] or None, cache). Prefill < j, then the
    forward of site j itself (its log-probs predict y_(j+1)), THEN edit the stored K/V of j (n_cached = j + 1) on a deep
    copy per arm and teacher-force ids[j+1 : j+1+H] (+ tail). Row r of an arm's output predicts y_(j+2+r).
    -> (lp_j [V], {'base': rows, arm: rows})."""
    c = None
    if j > 0:
        _, c = fwd(ids[:j], None, scores=False)
    lpj, c = fwd(ids[j:j + 1], c)
    chunk = list(ids[j + 1:j + 1 + H]) + list(tail)
    out = {}
    for name, fn in [("base", None)] + list(arms.items()):
        ce = copy.deepcopy(c)
        if fn is not None:
            fn(ce, j, j + 1)
        out[name], _ = fwd(chunk, ce)
        del ce
    return lpj[-1], out


def js_rows(lp, lq):
    p, q = lp.exp(), lq.exp()
    lm = (0.5 * (p + q)).clamp_min(1e-45).log()
    return (0.5 * ((p * (lp - lm)).nan_to_num().sum(-1) + (q * (lq - lm)).nan_to_num().sum(-1))).clamp_min(0)


K3_MAX_POS = 6144


def k3_select(m, tok, per_q=150):
    """frozen K3 sites (written once to MAN/k3_sites_{m}.jsonl). Dev discovery main traces (both writers) scored in
    J1. Quadrants by dev upper/lower quartiles of JS and D-run last-pass motion (cosdist p(D-1)->pD), as in
    jkl_stats_j1 J3; plus a 'random' pool (any eligible dev position). Eligible site j: reasoning position (j >= n0),
    j <= 6144, >= 8 future tokens. Matching bins: shallow-reader entropy tertile x relative position tertile x
    natural/synthetic x digit/other token at j; per bin the same number of distinct questions in every quadrant
    (min over quadrants), scaled to <= per_q per quadrant; one site per question per quadrant."""
    path = f"{MAN}/k3_sites_{m}.jsonl"
    if os.path.exists(path):
        return load_jsonl(path)
    S, D = SD[m]
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    tr = {(t["qid"], t["writer"], t["seed"]): t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main"}
    rows = list({r["key"]: r for r in load_jsonl(f"{OUT}/j1/{m}/index.jsonl") if r["role"] == "main"
                 and items[r["qid"]]["split"] == "dev" and (r["qid"], r["writer"], r["seed"]) in tr}.values())
    memo = {}
    is_digit = lambda t: memo.setdefault(t, any(ch.isdigit() for ch in tok.decode([t], skip_special_tokens=False)))
    Z = {}
    for r in rows:
        z = np.load(f"{OUT}/j1/{m}/{r['key']}.npz")
        Z[r["key"]] = dict(js=z["js"].astype(np.float64), mot=z[f"cosdist_p{D - 1}{D}"].astype(np.float64), ent=z["entS"].astype(np.float64))
    js = np.concatenate([z["js"] for z in Z.values()])
    mot = np.concatenate([z["mot"] for z in Z.values()])
    ent = np.concatenate([z["ent"] for z in Z.values()])
    thr = dict(js_lo=np.percentile(js, 25), js_hi=np.percentile(js, 75), mot_lo=np.percentile(mot, 25), mot_hi=np.percentile(mot, 75),
               ent_t1=np.percentile(ent, 100 / 3), ent_t2=np.percentile(ent, 200 / 3))
    cand = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))  # quad -> bin -> qid -> [site]
    for r in rows:
        t = tr[(r["qid"], r["writer"], r["seed"])]
        z = Z[r["key"]]
        ids = t["prompt_ids"] + t["ids"]
        n0, n = len(t["prompt_ids"]), len(z["js"])
        src = "synthetic" if t["dataset"].startswith("h2_") else "natural"
        for i in range(1, n):
            j = n0 - 1 + i
            if j > K3_MAX_POS or len(ids) - (j + 2) < 8:
                continue
            hj, lj = z["js"][i] >= thr["js_hi"], z["js"][i] <= thr["js_lo"]
            hm, lm_ = z["mot"][i] >= thr["mot_hi"], z["mot"][i] <= thr["mot_lo"]
            quad = ("highMotion_highJS" if hm and hj else "highMotion_lowJS" if hm and lj else
                    "lowMotion_highJS" if lm_ and hj else "lowMotion_lowJS" if lm_ and lj else None)
            eb = int(z["ent"][i] > thr["ent_t1"]) + int(z["ent"][i] > thr["ent_t2"])
            pb = min(2, int(3 * i / n))
            dig = is_digit(ids[j])
            b = (eb, pb, src, "digit" if dig else "other")
            site = dict(qid=t["qid"], dataset=t["dataset"], writer=t["writer"], seed=t["seed"], j=j, i=i, n_prompt=n0,
                        n_total=len(ids), ent_bin=eb, pos_bin=pb, source=src, digit=dig, entS=round(float(z["ent"][i]), 5),
                        js=float(z["js"][i]), motion=float(z["mot"][i]), rel_pos=round(i / n, 4), future_avail=len(ids) - (j + 2))
            for qd in ([quad] if quad else []) + ["random"]:
                cand[qd][b][t["qid"]].append(site)
    quads = ["highMotion_highJS", "highMotion_lowJS", "lowMotion_highJS", "lowMotion_lowJS", "random"]
    bins = sorted({b for qd in quads for b in cand[qd]}, key=str)
    avail = {b: min(len(cand[qd][b]) for qd in quads) for b in bins}
    tot = sum(avail.values())
    scale = min(1.0, per_q / max(1, tot))
    want = {b: int(avail[b] * scale) for b in bins}
    rem = sorted(bins, key=lambda b: -(avail[b] * scale - want[b]))
    for b in rem[:max(0, min(per_q, tot) - sum(want.values()))]:
        want[b] += 1
    sel = []
    for qd in quads:
        used = set()
        for b in sorted(bins, key=lambda b: (avail[b], str(b))):  # scarce bins first
            qs = sorted((q for q in cand[qd][b] if q not in used), key=lambda q: h256("jkl_k3", m, qd, q))
            for q in qs[:want[b]]:
                used.add(q)
                ss = cand[qd][b][q]
                s_ = ss[int(h256("jkl_k3_pos", m, qd, q)[:8], 16) % len(ss)]
                sel.append(dict(s_, quadrant=qd, bin=list(map(str, b)), thresholds={k: float(v) for k, v in thr.items()}))
    wjsonl(path, sel)
    return sel


@torch.no_grad()
def run_k3(R, a):
    m = R.m
    S, D = SD[m]
    tok = R.tok
    L = label_ids(tok, m)
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    tr = {(t["qid"], t["writer"], t["seed"]): t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main"}
    sites = k3_select(m, tok)
    if a.limit:
        sites = sites[:a.limit]
    path = f"{OUT}/k3/{m}.jsonl"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = done_keys(path)
    arms = k3_arms(m, D)
    t0 = time.time()

    def fwd(chunk, cache, scores=True):
        Hh, cache, _ = R.forward(chunk, D, cache=cache)
        return (R.logp(Hh.float()) if scores else None), cache
    for s_ in sites:
        k = key(lane="k3", model=m, qid=s_["qid"], writer=s_["writer"], seed=s_["seed"], quadrant=s_["quadrant"], j=s_["j"])
        if k in done:
            continue
        t = tr[(s_["qid"], s_["writer"], s_["seed"])]
        ids = t["prompt_ids"] + t["ids"]
        j = s_["j"]
        H = min(max(K3_OFFSETS), len(ids) - (j + 2))
        q = items[t["qid"]]
        gold = q["gold"] if q.get("kind") == "mc" and L else None
        tail = L["prefix"] if gold else []
        lpj, out = k3_site(fwd, ids, j, H, arms, tail=tail)
        y = torch.as_tensor(ids[j + 2:j + 2 + H], device=lpj.device)
        base = out["base"]
        nll_b = -base[:H].gather(1, y[:, None])[:, 0]
        rec = dict(key=k, cfg=CFG, model=m, **{x: s_[x] for x in ("qid", "dataset", "writer", "seed", "quadrant", "j", "entS", "js",
                                                                   "motion", "rel_pos", "source", "digit", "ent_bin", "pos_bin")},
                   H=H, censored=H < max(K3_OFFSETS), y1_top1=int(lpj.argmax()), y1_lp=float(lpj[ids[j + 1]]),
                   offsets=[o for o in K3_OFFSETS if o <= H], arms={})
        if gold:
            labs = LET[:q["n_options"]]
            gi = labs.index(gold)

            def lab(rows):
                v = torch.stack([rows[-1][L["ids"][X]] for X in labs])
                return torch.log_softmax(v, 0)
            lb_b = lab(base)
        for name in arms:
            o = out[name]
            nll = -o[:H].gather(1, y[:, None])[:, 0]
            dn = (nll - nll_b).double().cpu().numpy()
            js = js_rows(o[:H], base[:H]).double().cpu().numpy()
            r = dict(dnll={str(off): float(dn[off - 1]) for off in K3_OFFSETS if off <= H},
                     js={str(off): float(js[off - 1]) for off in K3_OFFSETS if off <= H},
                     mean_dnll=float(dn.mean()), mean_js=float(js.mean()), max_js=float(js.max()), argmax_js_offset=int(js.argmax()) + 1,
                     max_abs=float((o[:H] - base[:H]).abs().max()))
            if gold:
                lb = lab(o)
                other = torch.cat([lb[:gi], lb[gi + 1:]])
                ob = torch.cat([lb_b[:gi], lb_b[gi + 1:]])
                pa, pb = lb_b.exp(), lb.exp()
                Ml = 0.5 * (pa + pb)
                r.update(delta_gold_margin=float((lb[gi] - other.max()) - (lb_b[gi] - ob.max())),
                         label_js=float(0.5 * ((pa * (lb_b - Ml.log())).sum() + (pb * (lb - Ml.log())).sum()).clamp_min(0)))
            rec["arms"][name] = r
        if rec["arms"]["identity"]["max_abs"] != 0.0:
            ledger("warn", "k3_identity_nonzero", model=m, key=k, max_abs=rec["arms"]["identity"]["max_abs"])
        del out
        torch.cuda.empty_cache()
        with open(path, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
    print(f"[jkl k3 {m}] done gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return 0


K2_FUT = 32


class AttnTap:
    """forward hooks on the core layers' self_attn: output at the first chunk position, per (layer, pass) in call order."""

    def __init__(self, R):
        self.on, self.rec = False, collections.defaultdict(list)
        s, e = A.ARCH[R.m]["core"]
        for lay in range(s, e):
            R.loc["layers"][lay].self_attn.register_forward_hook(self._mk(lay))

    def _mk(self, lay):
        def h(mod, inp, out):
            if self.on:
                o = out[0] if isinstance(out, tuple) else out
                self.rec[lay].append(o[0, 0].detach().float())
        return h

    def grab(self, f):
        self.rec = collections.defaultdict(list)
        self.on = True
        try:
            r = f()
        finally:
            self.on = False
        return r, {l: torch.stack(v) for l, v in self.rec.items()}  # [passes, d]


def k2_matched_world(m, tok, D, limit_items=150):
    """dev fresh-synthetic items with a D-writer l2w trace, world-B prompt of equal token length, different midpoint and
    answer. -> list of dict(qid, ids_A, ids_B, ids_alt (or None), tl, y, goldA, goldB)."""
    man = {r["qid"]: r for r in load_jsonl(f"{MAN}/fresh_synth.jsonl")}
    W = {r["qid"]: r for r in load_jsonl(f"{GEN}/l2w_{m}_p{D}.jsonl")}
    enc = lambda text: tok(tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False, add_generation_prompt=True),
                           add_special_tokens=False)["input_ids"]
    out, skipped = [], collections.Counter()
    for qid in sorted(W, key=lambda q: h256("jkl_k2w", q)):
        q, r = man.get(qid), W[qid]
        if q is None or q["split"] != "dev":
            continue
        A_, B_ = q["worlds"]["A"], q["worlds"]["B"]
        if A_["gold"] == B_["gold"] or A_["mid"] == B_["mid"]:
            skipped["same_gold_or_mid"] += 1
            continue
        pa = enc(A_["prompt_text"])
        if pa != r["prompt_ids"]:
            skipped["prompt_ids_mismatch"] += 1
            continue
        pb = enc(B_["prompt_text"])
        if len(pb) != len(pa):
            skipped["B_length_mismatch"] += 1
            continue
        alt = q.get("alt_wording") or {}
        pc = enc(alt["prompt_text"]) if alt.get("prompt_text") else None
        if pc is not None and len(pc) != len(pa):
            pc = None
            skipped["alt_length_mismatch"] += 1
        if r["n_reason"] < 64:
            skipped["short_reasoning"] += 1
            continue
        nh = len(tok(HEADER[m], add_special_tokens=False)["input_ids"]) if HEADER[m] else 0
        frac = 0.25 + 0.5 * (int(h256("jkl_k2w_cut", qid)[:8], 16) / 0xFFFFFFFF)
        cut = max(8, int(r["n_reason"] * frac))
        rs = r["ids"][:nh + cut]
        tl = min(len(pa) + len(rs), 4096)
        full = pa + r["ids"]
        out.append(dict(qid=qid, dataset=f"h2_{q['family']}_{q['length']}", family=q["family"], length=q["length"], n_prompt=len(pa),
                        ids_A=(pa + rs)[:tl], ids_B=(pb + rs)[:tl], ids_alt=(pc + rs)[:tl] if pc else None,
                        fut=full[tl - 1:tl + K2_FUT], goldA=A_["gold"], goldB=B_["gold"], n_options=len(q["options"]), tl=tl))
        if len(out) >= limit_items:
            break
    return out, dict(skipped)


@torch.no_grad()
def run_k2(R, a):
    """K2. (a) cross-depth block on the first 200 frozen K1 prefixes: at D, for passes p >= 2 the stored K and/or V of
    every historical position is replaced by the shallow run's (native S, final pass S) entry of the same physical layer
    and position; the query and the current position are recomputed (edit between forwards), downstream layers
    recompute. All core layers (K-only / V-only / both) and every single core layer (K / V / both). (b) matched-world
    block: same depth, same pass donor from the solver-verified altered world B (equal token length, different midpoint
    and answer) and from the alternate-wording prompt (same world) where token-equal; all passes / late passes /
    question-only. Readout chunk = current token + 32 teacher-forced future trace tokens + close + answer cue: next-token
    JS / flip / NLL (row 0), mean future NLL (rows 1..32), label log-probs at the cue (cut = prefix + 32). Attention
    output at the first chunk position per (layer, pass) for the attention-norm / redistribution proxy."""
    m = R.m
    S, D = SD[m]
    tok = R.tok
    L = label_ids(tok, m)
    tap = AttnTap(R)
    LC = core_layers(m)
    late = list(range(2, D + 1))
    path = f"{OUT}/k2/{m}.jsonl"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = done_keys(path)
    t0 = time.time()

    def readout(chunk, cache, labs):
        (Hh, _, _), att = tap.grab(lambda: R.forward(chunk, D, cache=cache))
        lp = R.logp(Hh.float())
        lab = None
        if labs:
            v = torch.stack([lp[-1][L["ids"][X]] for X in labs])
            lab = torch.log_softmax(v, 0)
        return lp, lab, att

    def summ(lp, lab, att, base, gis):
        lpb, labb, attb = base
        r = dict(js_next=float(js_rows(lp[0], lpb[0])), flip=bool(lp[0].argmax() != lpb[0].argmax()))
        if lab is not None:
            for nm, gi in gis.items():
                other = torch.cat([lab[:gi], lab[gi + 1:]])
                r[f"lp_{nm}"] = float(lab[gi])
                r[f"margin_{nm}"] = float(lab[gi] - other.max())
            pa, pb = labb.exp(), lab.exp()
            Ml = 0.5 * (pa + pb)
            r["label_js"] = float(0.5 * ((pa * (labb - Ml.log())).sum() + (pb * (lab - Ml.log())).sum()).clamp_min(0))
        ra, ca = {}, {}
        for l in LC:
            if l in att and l in attb:
                o, ob = att[l], attb[l]
                ra[l] = ((o.norm(dim=-1) / ob.norm(dim=-1).clamp_min(1e-12)) - 1).tolist()
                ca[l] = (1 - (o * ob).sum(-1) / (o.norm(dim=-1) * ob.norm(dim=-1)).clamp_min(1e-12)).tolist()
        r["attn_rel_norm"] = ra
        r["attn_cosdist"] = ca
        return r

    def fut_nll(lp, fut):
        y = torch.as_tensor(fut[1:], device=lp.device)
        if len(y) == 0:
            return None, None
        rows = lp[:len(y)].gather(1, y[:, None])[:, 0]
        return float(-rows[0]), float(-rows[1:].mean()) if len(y) > 1 else None

    def run_arms(cache_D, donors, arms, chunk, labs, gis, fut, n_cached):
        base = readout(chunk, copy.deepcopy(cache_D), labs)
        res = {}
        for name, fn in [("native_D", None)] + arms:
            if name == "native_D":
                lp, lab, att = base
            else:
                c = copy.deepcopy(cache_D)
                fn(c)
                lp, lab, att = readout(chunk, c, labs)
                del c
            r = summ(lp, lab, att, base, gis)
            r["nll_y"], r["fut_nll"] = fut_nll(lp, fut)
            res[name] = r
        return res, base

    # ---- (a) cross-depth on 200 frozen K1 prefixes
    if a.block in ("all", "depth"):
        items, sel = k1_selection(m)
        sel = sel[:200]
        if a.limit:
            sel = sel[:a.limit]
        for t in sel:
            k = key(lane="k2", block="depth", model=m, dataset=t["dataset"], qid=t["qid"], writer=D, seed=t["seed"])
            if k in done:
                continue
            ids, tl, y, cut = k1_prefix(t)
            full = t["prompt_ids"] + t["ids"]
            fut = full[tl - 1:tl + K2_FUT]
            q = items[t["qid"]]
            gold = q["gold"] if q.get("kind") == "mc" and L else None
            labs = LET[:q["n_options"]] if gold else None
            chunk = fut + (L["prefix"] if gold else [])
            _, cS, _ = R.forward(ids[:-1], S)
            _, cD, _ = R.forward(ids[:-1], D)
            n = tl - 1
            past = list(range(n))
            # S final pass vs D pass S of the same layer (identical computation up to pass S; logged)
            dmax = max(float((A.pass_kv(cS, m, l, S)[0] - A.pass_kv(cD, m, l, S)[0]).abs().max()) for l in LC)
            arms = [("identity", lambda c: kv_copy(c, c, m, LC, late, past, n))]
            for kv, (kk, vv) in (("K", (True, False)), ("V", (False, True)), ("KV", (True, True))):
                arms.append((f"all_{kv}", (lambda kk, vv: lambda c: kv_copy(c, cS, m, LC, late, past, n, k=kk, v=vv, donor_pass=S))(kk, vv)))
            for l in LC:
                for kv, (kk, vv) in (("K", (True, False)), ("V", (False, True)), ("KV", (True, True))):
                    arms.append((f"L{l}_{kv}", (lambda l, kk, vv: lambda c: kv_copy(c, cS, m, [l], late, past, n, k=kk, v=vv, donor_pass=S))(l, kk, vv)))
            gis = {"gold": LET.index(gold)} if gold else {}
            res, base = run_arms(cD, None, arms, chunk, labs, gis, fut, n)
            # native S reference (same chunk at depth S)
            (HsS, _, _) = R.forward(chunk, S, cache=cS)
            lpS = R.logp(HsS.float())
            rS = dict(js_next=float(js_rows(lpS[0], base[0][0])), flip=bool(lpS[0].argmax() != base[0][0].argmax()))
            rS["nll_y"], rS["fut_nll"] = fut_nll(lpS, fut)
            if gold:
                v = torch.log_softmax(torch.stack([lpS[-1][L["ids"][X]] for X in labs]), 0)
                gi = LET.index(gold)
                rS["margin_gold"] = float(v[gi] - torch.cat([v[:gi], v[gi + 1:]]).max())
                rS["lp_gold"] = float(v[gi])
            res["native_S"] = rS
            del cS, cD
            torch.cuda.empty_cache()
            rec = dict(key=k, cfg=CFG, block="depth", model=m, qid=t["qid"], dataset=t["dataset"],
                       kind="synthetic" if t["dataset"].startswith("h2_") else "natural", prefix_len=tl, cut=cut, gold=gold,
                       n_future=len(fut) - 1, donor_pass=S, pass_S_kv_maxdiff=dmax, arms=res)
            with open(path, "a") as fh:
                fh.write(json.dumps(rec) + "\n")
    # ---- (b) matched worlds (same depth, same pass donors)
    if a.block in ("all", "world"):
        W, skipped = k2_matched_world(m, tok, D)
        ledger("info", "k2_world_selection", model=m, n=len(W), skipped=skipped)
        if a.limit:
            W = W[:a.limit]
        allp = list(range(1, D + 1))
        for w in W:
            k = key(lane="k2", block="world", model=m, qid=w["qid"], writer=D)
            if k in done:
                continue
            tl = w["tl"]
            n = tl - 1
            past, qpos = list(range(n)), list(range(w["n_prompt"]))
            fut = w["fut"]
            labs = LET[:w["n_options"]] if L else None
            chunk = fut + (L["prefix"] if L else [])
            _, cA, _ = R.forward(w["ids_A"][:-1], D)
            _, cB, _ = R.forward(w["ids_B"][:-1], D)
            cC = R.forward(w["ids_alt"][:-1], D)[1] if w["ids_alt"] else None
            arms = [("identity", lambda c: kv_copy(c, c, m, LC, allp, past, n))]
            NC = list(range(A.ARCH[m]["n_layers"]))
            for dn, dc in (("B", cB), ("alt", cC)):
                if dc is None:
                    continue
                for kv, (kk, vv) in (("K", (True, False)), ("V", (False, True)), ("KV", (True, True))):
                    arms.append((f"{dn}_all_{kv}", (lambda dc, kk, vv: lambda c: kv_copy(c, dc, m, LC, allp, past, n, k=kk, v=vv))(dc, kk, vv)))
                    arms.append((f"{dn}_late_{kv}", (lambda dc, kk, vv: lambda c: kv_copy(c, dc, m, LC, late, past, n, k=kk, v=vv))(dc, kk, vv)))
                arms.append((f"{dn}_question_KV", (lambda dc: lambda c: kv_copy(c, dc, m, LC, allp, qpos, n))(dc)))
                # positive control: every layer's (incl. non-shared) pass-1 entries plus all shared passes
                arms.append((f"{dn}_everylayer_KV", (lambda dc: lambda c: (kv_copy(c, dc, m, [l for l in NC if l not in LC], [1], past, n),
                                                                           kv_copy(c, dc, m, LC, allp, past, n)))(dc)))
            gis = {"goldA": LET.index(w["goldA"]), "goldB": LET.index(w["goldB"])} if L else {}
            res, base = run_arms(cA, None, arms, chunk, labs, gis, fut, n)
            lpB, labB, _ = readout(chunk, copy.deepcopy(cB), labs)
            rB = dict(js_next=float(js_rows(lpB[0], base[0][0])))
            if labB is not None:
                pa, pb = base[1].exp(), labB.exp()
                Ml = 0.5 * (pa + pb)
                rB["label_js"] = float(0.5 * ((pa * (base[1] - Ml.log())).sum() + (pb * (labB - Ml.log())).sum()).clamp_min(0))
            if labB is not None:
                for nm, gi in gis.items():
                    rB[f"lp_{nm}"] = float(labB[gi])
                    rB[f"margin_{nm}"] = float(labB[gi] - torch.cat([labB[:gi], labB[gi + 1:]]).max())
            res["native_B"] = rB
            del cA, cB, cC
            torch.cuda.empty_cache()
            rec = dict(key=k, cfg=CFG, block="world", model=m, qid=w["qid"], dataset=w["dataset"], kind="synthetic",
                       prefix_len=tl, goldA=w["goldA"], goldB=w["goldB"], has_alt=w["ids_alt"] is not None, n_future=len(fut) - 1, arms=res)
            with open(path, "a") as fh:
                fh.write(json.dumps(rec) + "\n")
    print(f"[jkl k2 {m}] done gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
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
    ap.add_argument("--block", default="all", help="K2: all | depth | world")
    a = ap.parse_args()
    ledger("start", f"kv_{a.task}", model=a.model, shard=a.shard)
    R = Runner(a.model, dtype=torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16)
    if a.model == "tml" and os.environ.get("TML_FAKEQUANT") == "1":
        import tml_fakequant
        tml_fakequant.patch_tml_experts(R.model)
    rc = {"k1": run_k1, "l2": run_l2, "k2": run_k2, "k3": run_k3}[a.task](R, a)
    ledger("done", f"kv_{a.task}", model=a.model, shard=a.shard)
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
