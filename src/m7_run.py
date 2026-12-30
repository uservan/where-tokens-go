"""Phase M7 single-site state rollback on the local HF engine (jkl_hf.Runner; validated backends only: Dory fp32).

Site (frozen once per model before any suffix generation, --task sites): synthetic = end of the first solver-verified
non-final update (H1 parser) of step j <= L//2 with >= 2 remaining steps in the D-writer trace, prefix free of an
explicit answer (no \\boxed, no end-of-reasoning); natural = 256 reasoning tokens, writer still live, no answer yet.
Ordinary site (block C): end of the matched non-update ('connective') segment of the same trace (L2 calipers).

Intervention: at the LAST prefix position, the residual output of the middle physical core block (round down;
mid_core_layer, recorded) is captured on pass 1 (h_first) and pass D (h_last) inside one D forward; u = h_last - h_first.
The pass-D output at that one position is replaced by h_last - alpha * dir in the same forward, so every downstream
operation (layers > mid of pass D, coda, head) and every cache / conv entry they write for this position is recomputed
from the patched state and kept for decoding. Earlier layers / passes and all positions < last are unchanged by design
(checked in --task det). Never a plain-text replay.
Implementation: prefix[:-1] is prefilled once (B=1, chunked), the cache is repeated over B arm rows, and the last
prefix token is run for all rows with the hook armed (per-row delta). Rows then decode jointly (T .6, top-p .95, EOS
only - the boxed answer follows end-of-reasoning), common random numbers per row seed across arms.
Arms (--block):
  B  native, identity (alpha 0 through the patch path), rollback (alpha 1), random (identical displacement norm,
     direction fixed by seed 417001/417002 per row seed) x row seeds 13101/13102, cap 2048; dev items also
     norm-preserving rollback / random (patched state rescaled to ||h_last||).
  C  frozen 25% subset (m7_sub25): rollback alpha .25/.5/.75, donor (u of an unrelated same-family eligible prefix,
     scaled to ||u||), fixed-next-token rollback (first suffix token = the native row's token, patched cache kept);
     ordinary-site native / rollback; reverse: native S, S + alpha (h_D - h_S) at the aligned layer (alpha .5 / 1)
     with h_D from a D forward of the identical prefix, norm-matched random injection.
  N  natural items: the four mandatory arms (secondary transfer).
  L  fixed 10% (m7_sub10) of synthetic items: the four mandatory arms at cap 4096 (censoring).
--task det   determinism / integrity gate on dev items (must pass before blocks run).
  python src/m7_run.py --model dory --task det|sites|run --block B [--split blind] [--shard i/n] [--limit N]
"""
import argparse
import copy
import json
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

import jkl_arch as A
from jkl_common import HEADER, SD
from m7_common import (CAP, CAP_LONG, CFG, GEN, M7, MAN, NAT_CUT, RANDOM_DIR_SEEDS, ROW_SEEDS, ALPHAS_DOSE, ALPHAS_REVERSE,
                       append_jsonl, done_keys, gen_seed, h256, key, load_jsonl, mid_core_layer, panel_natural,
                       panel_synth, sub10, sub25, wjsonl)

CHUNK = 2048


# ----------------------------------------------------------------------------------------------- patch mechanics
class SitePatch:
    """Forward hook on one physical core layer. Within an armed forward the k-th call is pass k. Captures the layer
    output at the last position for every pass (pre-patch) and adds spec(pass, cap) -> per-row delta [B, d] (or None)
    to it. Disarmed: the hook returns immediately (no clone, no change)."""

    def __init__(self, module):
        self.active, self.calls, self.spec, self.cap, self.new = False, 0, None, {}, {}
        module.register_forward_hook(self._h)

    def arm(self, spec=None):
        self.active, self.calls, self.spec, self.cap, self.new = True, 0, spec, {}, {}

    def disarm(self):
        self.active = False

    def _h(self, mod, inp, out):
        if not self.active:
            return None
        self.calls += 1
        t = out[0] if isinstance(out, tuple) else out
        c = self.calls
        self.cap[c] = t[:, -1].detach().clone()
        delta = self.spec(c, self.cap) if self.spec else None
        if delta is None:
            return None
        t2 = t.clone()
        t2[:, -1] = t[:, -1] + delta.to(t.dtype)
        self.new[c] = t2[:, -1].detach().clone()
        return (t2,) + tuple(out[1:]) if isinstance(out, tuple) else t2


def unit_random(d, seed, qid, dtype=torch.float64):
    """fixed random unit direction (depends only on seed and item id, never on outcomes)."""
    g = torch.Generator().manual_seed(int(h256("m7_rand", seed, qid)[:12], 16))
    v = torch.randn(d, generator=g, dtype=dtype)
    return v / v.norm()


def rollback_spec(rows, D, u_override=None):
    """rows: list of dicts(kind, alpha, rvec, donor_u, normpres). Returns spec(c, cap) for a D forward: at pass D,
    delta_b = -alpha_b * dir_b with dir = u (rollback), ||u|| r (random), donor_u * ||u|| / ||donor_u|| (donor);
    kind 'native' -> 0 (untouched values); normpres rescales the patched state to ||h_last||."""
    def spec(c, cap):
        if c != D:
            return None
        h1, hD = cap[1], cap[D]
        u = hD - h1
        out = torch.zeros_like(hD)
        for b, r in enumerate(rows):
            k = r["kind"]
            if k in ("native",):
                continue
            ub = u[b].double()
            if k in ("identity", "rollback", "fixed_next"):
                dv = ub
            elif k == "random":
                dv = r["rvec"].to(ub.device) * ub.norm()
            elif k == "donor":
                du = r["donor_u"].to(ub.device).double()
                dv = du * (ub.norm() / du.norm().clamp_min(1e-30))
            else:
                raise ValueError(k)
            new = hD[b].double() - r["alpha"] * dv
            if r.get("normpres"):
                new = new * (hD[b].double().norm() / new.norm().clamp_min(1e-30))
            out[b] = (new - hD[b].double()).to(out.dtype)
        return out
    return spec


def inject_spec(rows):
    """S-run reverse arms at pass 1: delta_b = alpha_b (h_D - h_S) (kind 'inject') or ||h_D - h_S|| alpha r ('rand_inject')."""
    def spec(c, cap):
        if c != 1:
            return None
        hS = cap[1]
        out = torch.zeros_like(hS)
        for b, r in enumerate(rows):
            if r["kind"] == "native":
                continue
            dD = (r["hD"].to(hS.device).double() - hS[b].double())
            dv = dD if r["kind"] == "inject" else r["rvec"].to(hS.device) * dD.norm()
            out[b] = (r["alpha"] * dv).to(out.dtype)
        return out
    return spec


def repeat_cache(cache, B):
    c = copy.deepcopy(cache)
    if B == 1:
        return c
    c.batch_repeat_interleave(B)
    for lay in getattr(c, "layers", []):
        for attr in ("conv_states", "recurrent_states"):
            cs = getattr(lay, attr, None)
            if cs:
                for j, t in list(cs.items()):
                    if t is not None and t.shape[0] == 1:
                        cs[j] = t.repeat_interleave(B, 0)
    return c


def select_cache(cache, idx):
    """cache.batch_select_indices plus the linear-attention conv / recurrent states, which the HF linear-attention
    cache layers (TML) inherit DynamicLayer.batch_select_indices for and so never prune (keys/values only)."""
    n0 = None
    for lay in getattr(cache, "layers", []):
        k = getattr(lay, "keys", None)
        if isinstance(k, torch.Tensor) and k.dim() > 0:
            n0 = k.shape[0]
            break
    cache.batch_select_indices(idx)
    for lay in getattr(cache, "layers", []):
        for attr in ("conv_states", "recurrent_states"):
            cs = getattr(lay, attr, None)
            if cs:
                for j, t in list(cs.items()):
                    if t is not None and t.shape[0] != len(idx) and (n0 is None or t.shape[0] == n0):
                        cs[j] = t.index_select(0, idx.to(t.device))
    return cache


def top_p_sample(logits, gens, T=0.6, p=0.95, k=2048):
    """batched nucleus sampling: nucleus found on GPU within the top-k (exact full sort fallback when the top-k mass
    is < p), one CPU multinomial draw per row from its own generator (common random numbers across arms)."""
    z = logits.float() / T
    pr = torch.softmax(z, -1)
    tv, ti = pr.topk(min(k, pr.shape[-1]), dim=-1)
    out = []
    tvc, tic = tv.cpu(), ti.cpu()
    for i in range(pr.shape[0]):
        sp, si = tvc[i], tic[i]
        if float(sp.sum()) < p:
            sp, si = pr[i].sort(descending=True)
            sp, si = sp.cpu(), si.cpu()
        cs = sp.cumsum(0)
        keep = cs - sp < p
        q = sp * keep
        q = q / q.sum()
        out.append(int(si[torch.multinomial(q, 1, generator=gens[i]).item()]))
    return out


# ----------------------------------------------------------------------------------------------------- engine
class Engine:
    def __init__(self, R):
        self.R, self.m = R, R.m
        self.S, self.D = SD[self.m]
        self.mid = mid_core_layer(self.m)
        self.patch = SitePatch(R.loc["layers"][self.mid])
        self.eos = R.tok.eos_token_id

    def _fwd(self, x, cache):
        o = self.R.model(input_ids=x, cache=cache, use_cache=True, logits_to_keep=1)
        return o.cache

    @torch.no_grad()
    def prefill(self, ids, P):
        """cache after ids (B=1, chunked)."""
        self.R.set_depth(P)
        self.patch.disarm()
        x = torch.as_tensor(ids, device=self.R.model.device)[None]
        cache = None
        for s in range(0, x.shape[1], CHUNK):
            cache = self._fwd(x[:, s:s + CHUNK], cache)
        return cache

    @torch.no_grad()
    def last(self, cache1, last_id, P, B, spec):
        """run the last prefix token for B rows over a repeated cache with the patch armed -> (logits [B, V] fp32,
        cache, captured pre-patch states {pass: [B, d]}, patched states {pass: [B, d]})."""
        self.R.set_depth(P)
        cache = repeat_cache(cache1, B)
        x = torch.full((B, 1), last_id, device=self.R.model.device, dtype=torch.long)
        self.patch.arm(spec)
        try:
            cache = self._fwd(x, cache)
        finally:
            self.patch.disarm()
        lg = A.readout(self.R.model, self.m, self.R._h[:, -1], fp32=True)
        return lg, cache, dict(self.patch.cap), dict(self.patch.new)

    @torch.no_grad()
    def decode(self, cache, first, gens, cap, P, prune=True, stop=None):
        """joint decode; finished rows leave the batch (cache.batch_select_indices), each row keeps its own generator.
        stop: extra stop ids (det only, to exercise pruning)."""
        self.R.set_depth(P)
        B = len(first)
        seqs = [[t] for t in first]
        eos = {self.eos} | set(stop or ())
        fin = [t in eos for t in first]
        act = [b for b in range(B) if not fin[b]]
        if len(act) < B and act and prune:
            select_cache(cache, torch.as_tensor(act, device=self.R.model.device))
        for _ in range(1, cap):
            if not act:
                break
            cur = torch.as_tensor([seqs[b][-1] for b in act], device=self.R.model.device)[:, None]
            cache = self._fwd(cur, cache)
            lg = A.readout(self.R.model, self.m, self.R._h[:, -1], fp32=True)
            nxt = top_p_sample(lg, [gens[b] for b in act])
            keep = []
            for i, b in enumerate(act):
                if fin[b]:
                    continue
                seqs[b].append(nxt[i])
                fin[b] = nxt[i] in eos
                if not fin[b] or not prune:
                    keep.append(i)
            if not prune and all(fin[b] for b in act):
                break
            if len(keep) < len(act):
                act = [act[i] for i in keep]
                if act:
                    select_cache(cache, torch.as_tensor(keep, device=self.R.model.device))
        return seqs, fin


def js(lp, lq):
    m_ = torch.logsumexp(torch.stack([lp, lq]), 0) - np.log(2)
    return 0.5 * ((lp.exp() * (lp - m_)).sum(-1) + (lq.exp() * (lq - m_)).sum(-1))


# ------------------------------------------------------------------------------------------------------ sites
def writer_rows(m):
    D = SD[m][1]
    return {r["qid"]: r for r in load_jsonl(f"{GEN}/m7w_{m}_p{D}.jsonl")}


_ANS_RX = None
_HEDGE = ("likely", "maybe", "probably", "perhaps", "?", " just ", "put ", "format", "e.g", "example", "or include",
          "or with", "should be", "need produce", "need provide", "something like")


def _answer_hits(text):
    import re
    global _ANS_RX
    if _ANS_RX is None:
        _ANS_RX = re.compile(r"\\boxed\{\s*(\\text\{)?\s*\(?[A-J]\)?|(?i:answer is|final answer)\s*[:=]?\s*(?i:option\s*)?\(?[A-J]\b")
    return list(_ANS_RX.finditer(text))


def _answer_visible(text, raw=False):
    """an explicit (committed) answer: an option letter inside \\boxed{...} or after 'answer is' / 'final answer'.
    Restating the instruction ('put the letter in \\boxed{}') has no letter and never matches. Unless raw, a match
    in the opening paragraph (before the first blank line) or inside a hedged format-planning sentence ('final likely just \\boxed{B}?', 'maybe with ...') is not an answer:
    the sentence around the match (from the previous sentence break to the next) is checked for hedge words."""
    para = text.find("\n\n")  # Dory plans the output format in its opening paragraph, before solving anything
    for mt in _answer_hits(text):
        if raw:
            return True
        if para < 0 or mt.start() < para:
            continue
        a = max(text.rfind(c, 0, mt.start()) for c in ".\n!") + 1
        bs = [k for k in (text.find(c, mt.end()) for c in ".\n!") if k >= 0]
        sent = " " + text[a:min(bs) + 1 if bs else len(text)].lower() + " "
        if not any(h in sent for h in _HEDGE):
            return True
    return False


def site_synth(m, tok, r, q):
    """first verified non-final update j <= L//2 with >= 2 remaining steps; ordinary site = L2 control segment."""
    import h1_parse as H
    from jkl_kv import char_offsets
    fam, Lc = q["family"], q["length"]
    A_ = q["worlds"]["A"]["states"]
    inst = dict(q["inst"])
    end_id = tok(H.END[m], add_special_tokens=False)["input_ids"][0]
    acc = H.account(m, tok, fam, inst, A_, r["out"], r["ids"], end_id, Lc)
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
        return dict(reason="anchor_unmapped", j=j)
    pend = an[1]
    if _answer_visible(tok.decode(rids[:pend], skip_special_tokens=False)):
        return dict(reason="answer_visible", j=j)
    nxt = first_seg.get(j + 1)
    sp_n = tok_span(segs[nxt][0], segs[nxt][1]) if nxt is not None else None
    nxt_tok = sp_n[0] if sp_n else len(rids)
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
        if any(ch.isdigit() for ch in P["text"][ca:cb]) != has_digit or (sp[0] < an[1] and an[0] < sp[1]):
            continue
        dist = abs((sp[0] + sp[1]) / 2 - (an[0] + an[1]) / 2)
        if dist <= 512 and not _answer_visible(tok.decode(rids[:sp[1]], skip_special_tokens=False)):
            cands.append((dist, sp))
    ordinary = min(cands)[1][1] if cands else None
    return dict(j=j, prefix_end=pend, nh=nh, anchor=list(an), ordinary_end=ordinary, next_update_tok=nxt_tok,
                remaining_steps=Lc - j, answer_visible_raw=_answer_visible(tok.decode(rids[:pend], skip_special_tokens=False), raw=True))


def site_natural(m, tok, r):
    nh = len(tok(HEADER[m], add_special_tokens=False)["input_ids"]) if HEADER[m] else 0
    if r["n_reason"] - nh <= NAT_CUT:
        return dict(reason="closed_before_cut")
    if _answer_visible(tok.decode(r["ids"][nh:nh + NAT_CUT], skip_special_tokens=False)):
        return dict(reason="answer_visible")
    return dict(prefix_end=NAT_CUT, nh=nh,
                answer_visible_raw=_answer_visible(tok.decode(r["ids"][nh:nh + NAT_CUT], skip_special_tokens=False), raw=True))


def build_sites(m, tok):
    """frozen once (atomic); never rebuilt. Eligibility is decided from the writer trace only (no outcome)."""
    path = f"{MAN}/m7_sites_{m}.jsonl"
    if os.path.exists(path):
        return {r["qid"]: r for r in load_jsonl(path)}
    W = writer_rows(m)
    syn = {q["qid"]: q for q in panel_synth()}
    nat = {q["qid"]: q for q in panel_natural()}
    rows = []
    for qid, r in sorted(W.items()):
        if qid in syn:
            s = site_synth(m, tok, r, syn[qid])
            base = dict(qid=qid, kind="synth", family=syn[qid]["family"], length=syn[qid]["length"], split=syn[qid]["split"],
                        group=syn[qid]["base"])
        elif qid in nat:
            s = site_natural(m, tok, r)
            base = dict(qid=qid, kind="natural", dataset=nat[qid]["dataset"], split=nat[qid]["split"], group=nat[qid]["group"])
        else:
            continue
        rows.append(dict(base, eligible="reason" not in s, writer_key=r["key"], **s))
    missing = (set(syn) | set(nat)) - set(W)
    for qid in sorted(missing):
        q = syn.get(qid) or nat.get(qid)
        rows.append(dict(qid=qid, kind="synth" if qid in syn else "natural", split=q["split"], eligible=False,
                         reason="no_writer_trace", family=q.get("family"), length=q.get("length"), dataset=q.get("dataset"),
                         group=q.get("base") or q.get("group")))
    # donors for block C: an unrelated eligible prefix of the same family (different base and length), hash-chosen
    el = [x for x in rows if x["eligible"] and x["kind"] == "synth"]
    for x in el:
        c = [y for y in el if y["family"] == x["family"] and y["group"] != x["group"] and y["length"] != x["length"]]
        x["donor"] = min(c, key=lambda y: h256("m7_donor", x["qid"], y["qid"]))["qid"] if c else None
    wjsonl(path, rows)
    return {r["qid"]: r for r in rows}


# ------------------------------------------------------------------------------------------------------- runs
def prefix_ids(r, s, end=None):
    return r["prompt_ids"] + r["ids"][:s["nh"] + (s["prefix_end"] if end is None else end)]


def grade(m, tok, r, s, q, seq, fin, end=None, kind="synth"):
    from g_grade import extract
    from h1_account import grade_mc
    pref = tok.decode(r["ids"][:s["nh"] + (s["prefix_end"] if end is None else end)], skip_special_tokens=False)
    full = pref + tok.decode(seq, skip_special_tokens=False)
    n_opt = 4 if kind == "synth" else q["n_options"]
    gold = q["worlds"]["A"]["gold"] if kind == "synth" else q["gold"]
    ok = bool(grade_mc(m, full, gold, n=n_opt)) and fin
    parse_fail = extract(m, full) is None
    out = dict(correct=ok, finished=fin, parse_fail=parse_fail, n_suffix=len(seq))
    if kind == "synth":
        import h1_parse as H
        acc = H.account(m, tok, q["family"], dict(q["inst"]), q["worlds"]["A"]["states"], full,
                        r["ids"][:s["nh"] + (s["prefix_end"] if end is None else end)] + seq,
                        tok(H.END[m], add_special_tokens=False)["input_ids"][0], q["length"])
        st = acc["steps"].get(s["j"] + 1, {})
        out.update(next_update_status=st.get("status"), n_wrong=acc["n_wrong"], restatements=acc["buckets"].get("restatement"),
                   closed=acc["closed"])
    return out


def row_metrics(lg, b, cap_, newst, mid_D, b_native=None):
    lp = F.log_softmax(lg, -1)
    d = dict()
    if b_native is not None:
        d["first_js_vs_native"] = float(js(lp[b], lp[b_native]))
        d["first_top1_same"] = bool(lg[b].argmax() == lg[b_native].argmax())
    if cap_ is not None:
        h1, hD = cap_[1][b].double(), cap_[mid_D][b].double()
        hn = newst.get(mid_D, cap_[mid_D])[b].double()
        d.update(norm_u=float((hD - h1).norm()), norm_h=float(hD.norm()), norm_new=float(hn.norm()),
                 norm_delta=float((hn - hD).norm()))
    return d


def run_item(E, R, a, s, r, q, kind, block, cap, donor_u=None):
    """-> list of row dicts for one item and block."""
    m, tok, D, S = E.m, R.tok, E.D, E.S
    rows_out = []

    def run_batch(ids, P, rows, spec_fn, cap_, first_from=None):
        cache1 = E.prefill(ids[:-1], P)
        lg, cache, cap_st, new_st = E.last(cache1, ids[-1], P, len(rows), spec_fn(rows))
        gens = [torch.Generator().manual_seed(gen_seed("m7", q_id, rw["seed"])) for rw in rows]  # CRN across arms and caps
        first = top_p_sample(lg, gens)
        if first_from:  # fixed-next-token rows take the native row's first token (same seed)
            for b, rw in enumerate(rows):
                if rw["kind"] == "fixed_next":
                    first[b] = first[first_from[b]]
        seqs, fin = E.decode(cache, first, gens, cap_, P)
        del cache, cache1
        torch.cuda.empty_cache()
        return lg, cap_st, new_st, seqs, fin

    q_id = q["qid"]
    dim = R.loc["lm_head"].weight.shape[1]
    rv = {sd: unit_random(dim, RANDOM_DIR_SEEDS[i], q_id) for i, sd in enumerate(ROW_SEEDS)}

    def rows_for(arms):
        rows = []
        for n, spec in arms:
            for sd in ROW_SEEDS:
                rr = dict(arm=n, seed=sd, **spec)
                if rr["kind"] in ("random", "rand_inject"):
                    rr["rvec"] = rv[sd]
                rows.append(rr)
        return rows

    def finish(rows, lg, cap_st, new_st, seqs, fin, P, end=None, extra=None):
        nat = {rw["seed"]: b for b, rw in enumerate(rows) if rw["kind"] == "native"}
        for b, rw in enumerate(rows):
            g = grade(m, tok, r, s, q, seqs[b], fin[b], end, kind)
            met = row_metrics(lg, b, cap_st if 1 in cap_st and P in cap_st else None, new_st, P, nat.get(rw["seed"]))
            sh = h256(*seqs[b])[:16]
            rec = dict(arm=rw["arm"], seed=rw["seed"], alpha=rw.get("alpha"), depth=P, cap=cap, first=seqs[b][0],
                       suffix_sha=sh, **g, **met)
            if extra:
                rec.update(extra)
            rows_out.append(rec)

    ids = prefix_ids(r, s)
    if block in ("B", "N", "L"):
        arms = [("native", dict(kind="native", alpha=0.0)), ("identity", dict(kind="identity", alpha=0.0)),
                ("rollback", dict(kind="rollback", alpha=1.0)), ("random", dict(kind="random", alpha=1.0))]
        if block == "B" and s["split"] == "dev":
            arms += [("rollback_np", dict(kind="rollback", alpha=1.0, normpres=True)),
                     ("random_np", dict(kind="random", alpha=1.0, normpres=True))]
        rows = rows_for(arms)
        out = run_batch(ids, D, rows, lambda rw: rollback_spec(rw, D), cap)
        finish(rows, *out, D)
    elif block == "C":
        arms = [("native", dict(kind="native", alpha=0.0))]
        arms += [(f"rollback_a{al}", dict(kind="rollback", alpha=al)) for al in ALPHAS_DOSE]
        arms += [("rollback", dict(kind="rollback", alpha=1.0)), ("fixed_next", dict(kind="fixed_next", alpha=1.0))]
        if donor_u is not None:
            arms += [("donor", dict(kind="donor", alpha=1.0, donor_u=donor_u))]
        rows = rows_for(arms)
        nat = {rw["seed"]: b for b, rw in enumerate(rows) if rw["kind"] == "native"}
        ff = {b: nat[rw["seed"]] for b, rw in enumerate(rows) if rw["kind"] == "fixed_next"}
        out = run_batch(ids, D, rows, lambda rw: rollback_spec(rw, D), cap, first_from=ff)
        hD_mid = out[1][D][0].detach().clone()  # pre-patch pass-D state at the site (row 0 = native)
        finish(rows, *out, D, extra=dict(site="update"))
        if s.get("ordinary_end"):
            rows = rows_for([("ord_native", dict(kind="native", alpha=0.0)), ("ord_rollback", dict(kind="rollback", alpha=1.0))])
            out = run_batch(prefix_ids(r, s, s["ordinary_end"]), D, rows, lambda rw: rollback_spec(rw, D), cap)
            finish(rows, *out, D, end=s["ordinary_end"], extra=dict(site="ordinary"))
        rows = rows_for([("S_native", dict(kind="native", alpha=0.0))] +
                        [(f"S_inject_a{al}", dict(kind="inject", alpha=al, hD=hD_mid)) for al in ALPHAS_REVERSE] +
                        [("S_random", dict(kind="rand_inject", alpha=1.0, hD=hD_mid))])
        out = run_batch(ids, S, rows, inject_spec, cap)
        lg, cap_st, new_st, seqs, fin = out
        nat = {rw["seed"]: b for b, rw in enumerate(rows) if rw["kind"] == "native"}
        for b, rw in enumerate(rows):
            g = grade(m, tok, r, s, q, seqs[b], fin[b], None, kind)
            hS = cap_st[1][b].double()
            hn = new_st.get(1, cap_st[1])[b].double()
            rows_out.append(dict(arm=rw["arm"], seed=rw["seed"], alpha=rw["alpha"], depth=S, cap=cap, first=seqs[b][0],
                                 suffix_sha=h256(*seqs[b])[:16], site="update", **g,
                                 first_js_vs_native=float(js(F.log_softmax(lg[b], -1), F.log_softmax(lg[nat[rw["seed"]]], -1))),
                                 norm_h=float(hS.norm()), norm_new=float(hn.norm()), norm_delta=float((hn - hS).norm()),
                                 norm_hD_minus_hS=float((hD_mid.double().to(hS.device) - hS).norm())))
    return rows_out


def donor_u(E, R, W, sites, qid):
    s, r = sites[qid], W[qid]
    ids = prefix_ids(r, s)
    cache1 = E.prefill(ids[:-1], E.D)
    _, _, cap_st, _ = E.last(cache1, ids[-1], E.D, 1, lambda c, cap: None)
    return (cap_st[E.D][0] - cap_st[1][0]).detach().double().cpu()


# ------------------------------------------------------------------------------------------------ determinism
def run_det(E, R, a):
    m = E.m
    W = writer_rows(m)
    sites = build_sites(m, R.tok)
    syn = {q["qid"]: q for q in panel_synth()}
    items = [x for x in sites.values() if x["eligible"] and x["kind"] == "synth" and x["split"] == "dev"]
    items = sorted(items, key=lambda x: h256("m7_det", x["qid"]))[:a.limit or 8]
    res = []
    D = E.D
    for s in items:
        r = W[s["qid"]]
        ids = prefix_ids(r, s)
        # (1) one-shot vs chunked-prefill + last token (B=1, no patch)
        E.R.set_depth(D)
        x = torch.as_tensor(ids, device=R.model.device)[None]
        E.patch.disarm()
        R.model(input_ids=x, use_cache=True, logits_to_keep=1)
        l_one = A.readout(R.model, m, R._h[:, -1], fp32=True)[0]
        cache1 = E.prefill(ids[:-1], D)
        l_two, _, _, _ = E.last(cache1, ids[-1], D, 1, None)
        base_noise = float((l_one - l_two[0]).abs().max())
        # (2) repeated cache: native / identity / rollback / random
        rows = [dict(kind="native", alpha=0.0), dict(kind="identity", alpha=0.0), dict(kind="rollback", alpha=1.0),
                dict(kind="random", alpha=1.0, rvec=unit_random(R.loc["lm_head"].weight.shape[1], 1, s["qid"]))]
        cache1 = E.prefill(ids[:-1], D)
        lg, cache, cap_st, new_st = E.last(cache1, ids[-1], D, 4, rollback_spec(rows, D))
        batch_noise = float((lg[0] - l_two[0]).abs().max())
        ident = float((lg[1] - lg[0]).abs().max())
        roll = float((lg[2] - lg[0]).abs().max())
        # (3) cache integrity: positions < last identical in every cache layer; at the last position layers <= mid of
        # pass D and every layer of passes < D identical; some layer > mid (pass D) or post layer changed
        s_, e_ = A.ARCH[m]["core"]
        n_c = A.n_cache_layers(m, D)
        prior_ok, unchanged_ok, changed_any, n_changed = True, True, False, 0
        last_slot = None
        for i in range(n_c):
            lay = cache.layers[i]
            K, V = lay.keys, lay.values
            if not torch.equal(K[0, :, :-1], K[1, :, :-1]) or not torch.equal(K[0, :, :-1], K[2, :, :-1]):
                prior_ok = False
            if i < A.ARCH[m]["n_layers"]:
                lay_phys, p = i, 1
            else:
                lay_phys, p = s_ + (i - A.ARCH[m]["n_layers"]) % (e_ - s_), 2 + (i - A.ARCH[m]["n_layers"]) // (e_ - s_)
            downstream = (p == D and lay_phys > E.mid and s_ <= lay_phys < e_) or (lay_phys >= e_)
            same_last = torch.equal(K[0, :, -1], K[2, :, -1]) and torch.equal(V[0, :, -1], V[2, :, -1])
            if not downstream and not same_last:
                unchanged_ok = False
            if downstream and not same_last:
                changed_any = True
                n_changed += 1
            if not (torch.equal(K[0], K[1]) and torch.equal(V[0], V[1])):
                unchanged_ok = False  # identity row must equal native everywhere
        # (4) decode 64 tokens: native and identity sequences equal under the same seed
        gens = [torch.Generator().manual_seed(gen_seed("m7det", s["qid"])) for _ in range(2)]
        lg2, cache2, _, _ = E.last(E.prefill(ids[:-1], D), ids[-1], D, 2, rollback_spec(rows[:2], D))
        first = top_p_sample(lg2, gens)
        seqs, _ = E.decode(cache2, first, gens, 64, D)
        # pruning: 4 rows with artificial stop ids (frequent tokens) decoded with and without leaving the batch
        st = set(int(t) for t in torch.as_tensor(r["ids"][s["nh"]:s["nh"] + 400]).bincount().topk(3).indices.tolist())
        outs = []
        for prune in (True, False):
            g4 = [torch.Generator().manual_seed(gen_seed("m7det4", s["qid"], b)) for b in range(4)]
            lg4, c4, _, _ = E.last(E.prefill(ids[:-1], D), ids[-1], D, 4, rollback_spec(rows, D))
            outs.append(E.decode(c4, top_p_sample(lg4, g4), g4, 96, D, prune=prune, stop=st)[0])
        prune_eq = outs[0] == outs[1]
        res.append(dict(qid=s["qid"], n_prefix=len(ids), oneshot_vs_chunked=base_noise, batch_vs_single=batch_noise,
                        identity_max_abs=ident, rollback_max_abs=roll, prior_positions_identical=prior_ok,
                        upstream_unchanged=unchanged_ok, downstream_changed=changed_any, n_downstream_layers_changed=n_changed,
                        decode_native_eq_identity=seqs[0] == seqs[1], prune_eq_noprune=prune_eq,
                        prune_lengths=[len(x) for x in outs[0]],
                        norm_u=float((cap_st[D][0] - cap_st[1][0]).double().norm()), norm_h=float(cap_st[D][0].double().norm())))
        torch.cuda.empty_cache()
    gate = bool(res) and all(x["identity_max_abs"] == 0.0 and x["prior_positions_identical"] and x["upstream_unchanged"]
                             and x["downstream_changed"] and x["decode_native_eq_identity"] for x in res)
    out = dict(cfg=CFG, model=m, dtype=os.environ.get("JKL_DTYPE", "bf16"), mid_layer=E.mid, core=list(A.ARCH[m]["core"]),
               D=D, n=len(res), gate_pass=gate, max_oneshot_vs_chunked=max([x["oneshot_vs_chunked"] for x in res], default=None),
               max_batch_vs_single=max([x["batch_vs_single"] for x in res], default=None),
               max_identity=max([x["identity_max_abs"] for x in res], default=None),
               median_rollback=float(np.median([x["rollback_max_abs"] for x in res])) if res else None, items=res)
    os.makedirs(M7, exist_ok=True)
    json.dump(out, open(f"{M7}/det_{m}.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "items"}), flush=True)
    return 0 if gate else 3


def run_blocks(E, R, a):
    m = E.m
    det = f"{M7}/det_{m}.json"
    if not (os.path.exists(det) and json.load(open(det))["gate_pass"]):
        print(f"[m7 {m}] determinism gate missing or failed: {det}", flush=True)
        return 3
    if a.split != "dev":  # statistical lock: no blind outcome before the dated manifest is committed
        import subprocess
        mf = "results/phase_m/manifest/m7_manifest.json"
        logged = subprocess.run(["git", "log", "--oneline", "-1", "--", mf], capture_output=True, text=True).stdout.strip()
        if not (os.path.exists(mf) and logged):
            print(f"[m7 {m}] blind run refused: {mf} not committed", flush=True)
            return 3
    W = writer_rows(m)
    sites = build_sites(m, R.tok)
    syn = {q["qid"]: q for q in panel_synth()}
    nat = {q["qid"]: q for q in panel_natural()}
    blk = a.block
    kind = "natural" if blk == "N" else "synth"
    el = [x for x in sites.values() if x["eligible"] and x["kind"] == kind]
    if blk == "C":
        el = [x for x in el if sub25(x["qid"])]
    if blk == "L":
        el = [x for x in el if sub10(x["qid"])]
    if a.split:
        el = [x for x in el if x["split"] == a.split]
    cells = {}
    for x in el:
        cells.setdefault(f"{x.get('family') or x.get('dataset')}_{x.get('length') or ''}", []).append(x)
    order, k_ = [], 0
    per = {c: sorted(v, key=lambda x: h256("m7_rank", x["qid"])) for c, v in cells.items()}
    while any(k_ < len(v) for v in per.values()):
        for c in sorted(per):
            if k_ < len(per[c]):
                order.append(per[c][k_])
        k_ += 1
    if a.limit:
        order = order[:a.limit]
    if a.shard:
        i, n = map(int, a.shard.split("/"))
        order = order[i::n]
    if a.subshard:
        i, n = map(int, a.subshard.split("/"))
        order = order[i::n]
    cap = CAP_LONG if blk == "L" else CAP
    path = f"{M7}/{blk}_{m}.jsonl"
    done = done_keys(path)
    t0 = time.time()
    n_done = 0
    for s in order:
        kk = key(lane="m7", block=blk, model=m, qid=s["qid"], cap=cap)
        if kk in done:
            continue
        r = W[s["qid"]]
        q = syn.get(s["qid"]) or nat.get(s["qid"])
        du = donor_u(E, R, W, sites, s["donor"]) if blk == "C" and s.get("donor") else None
        ti = time.time()
        rows = run_item(E, R, a, s, r, q, kind, blk, cap, du)
        rec = dict(key=kk, cfg=CFG, model=m, block=blk, qid=s["qid"], kind=kind, split=s["split"], group=s["group"],
                   family=s.get("family"), length=s.get("length"), dataset=s.get("dataset"), j=s.get("j"),
                   n_prefix=len(prefix_ids(r, s)), mid_layer=E.mid, donor=s.get("donor") if blk == "C" else None,
                   dtype=os.environ.get("JKL_DTYPE", "bf16"), t_sec=round(time.time() - ti, 1), rows=rows)
        append_jsonl(path, [rec])
        n_done += 1
        if n_done % 10 == 0:
            print(f"[m7 {m} {blk}] {n_done} items {(time.time() - t0) / 3600:.2f} h", flush=True)
    print(f"[m7 {m} {blk}] done {n_done} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True, choices=["det", "sites", "run"])
    ap.add_argument("--block", default="B", choices=["B", "C", "N", "L"])
    ap.add_argument("--split", default="")
    ap.add_argument("--shard", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--subshard", default="", help="internal: worker c/k of this shard")
    ap.add_argument("--procs", type=int, default=0, help="worker processes on this GPU (0 = auto: 3 on >120 GB, else 2; TML 2 / 1)")
    a = ap.parse_args()
    torch.set_grad_enabled(False)
    if a.task == "run" and not a.subshard:
        big = torch.cuda.get_device_properties(0).total_memory > 120e9
        # TML bf16 replicas are ~50 GB each: 2 fit an H200, 1 an H100 NVL
        k = a.procs or ((2 if big else 1) if a.model == "tml" else (3 if big else 2))
        if k > 1:  # decode is launch-bound: k independent workers per GPU, deterministic partition of this shard
            import subprocess
            import sys
            ps = [subprocess.Popen([sys.executable] + sys.argv + ["--subshard", f"{c}/{k}"]) for c in range(k)]
            rc = [p.wait() for p in ps]
            print(f"[m7 {a.model} {a.block}] workers exit {rc}", flush=True)
            return max(rc)
    if a.task == "sites":
        from loops import load_tokenizer
        tok = load_tokenizer(a.model)
        S = build_sites(a.model, tok)
        print(json.dumps({k: sum(1 for x in S.values() if x["kind"] == k and x["eligible"]) for k in ("synth", "natural")}))
        return 0
    from jkl_hf import Runner
    dt = torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16
    R = Runner(a.model, dtype=dt)
    E = Engine(R)
    return run_det(E, R, a) if a.task == "det" else run_blocks(E, R, a)


if __name__ == "__main__":
    raise SystemExit(main())
