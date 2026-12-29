"""Phases J0-J2 local HF engine (one GPU, one model; depth switched per call because both TML and Dory read the loop
count from the config at every forward, so S and D share weights and use separate caches).

Index convention (kept explicit everywhere): the final hidden state h at position j predicts token j+1; the cached
K/V at position j represent token j. For y_t (t >= n_prompt) the score comes from position t-1, never from its own
input state. Logits are recomputed in fp32 from the captured final-normalized state (the native head incl. TML softcap
and Dory logit scale, jkl_arch.readout), then log-softmax in fp32 - before any sampling transform.

--task j0   validation per depth on 100 excluded discovery traces (hash subset 'j0', spanning length bins; never used
            in J1-J5 statistics): (a) chunked-cache prefill (2048) and token-by-token incremental decode of the last 16
            positions vs one-shot forward; (b) hooked vs unhooked; (c) against the serving runtime that wrote the traces
            (server teacher-forced log-probs and top-1 from the j1s lane): greedy agreement and |log p| error of every
            emitted token (median, p95, max), first and last generated token, exact shift; (d) causality: changing text
            after t leaves positions <= t unchanged; (e) identity KV patch (pass-p entries overwritten with a clone of
            themselves) and snapshot/restore reproduce the logits exactly; (f) deep-run pass-k loop-end state vs native
            depth-k run (early tap equivalence). Gate: greedy >= .99 and median |log p err| <= .02 nats vs server.
            -> outputs/phase_jkl/j0/{m}.json + results/phase_jkl/validation.csv (written by jkl_stats_j1)
--task j1   every discovery trace (main S/D writers, seed-2, middle writers) replayed at reader S and reader D with
            identical prefix ids and fresh state; per scored position: log p_S, log p_D of the emitted token, ranks,
            entropies, top-1 ids (flip), top-2 gaps, EOS/close-thinking mass, exact full-vocabulary JS (nats).
            J2 (same pass): per position loop-end residual summaries of the D run: adjacent-pass cosine distance,
            relative L2, RMS norms, cumulative path, net/path ratio; S->D distance of the final normalized state.
            -> outputs/phase_jkl/j1/{m}/{key}.npz + index.jsonl (private)
  python src/jkl_hf.py --model dory --task j0
"""
import argparse
import copy
import json
import math
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

import jkl_arch as A
from jkl_common import CFG, END, MAN, OUT, SD, done_keys, h256, key, ledger, load_jsonl

CHUNK = 2048


def j0_subset(qid):
    return int(h256("jkl_j0_subset", qid)[:8], 16) % 19 == 0  # ~5% of the panel, excluded from J1-J5 statistics


class Runner:
    def __init__(self, m, dtype=torch.bfloat16):
        self.m = m
        S, D = SD[m]
        if m == "ouro":  # envs/ouro: official remote code; depth = OuroModel.total_ut_steps, switched per call
            import ouro_hf
            self.model, self.tok = ouro_hf.load(D, attn="sdpa", dtype=dtype)
        else:
            from loops import load, load_tokenizer
            self.model = load(m, D, attn="sdpa" if m == "dory" else "eager", dtype=dtype)
            self.tok = load_tokenizer(m)
        self.loc = A.locate(self.model, m)
        self.text = self.loc["text"]
        self._h = None
        self._loop = []
        self._steps, self._gates = [], []  # Ouro: normalized state and exit-gate logit after every UT step
        self.exit_hist = {}  # Ouro: {(depth, exit step): n positions} under the shipped threshold rule
        self.capture_loop = False
        if m == "ouro":
            self.loc["final_norm"].register_forward_hook(self._hook_step)
            self.loc["extra"]["early_exit_gate"].register_forward_hook(self._hook_gate)
        else:
            self.loc["final_norm"].register_forward_hook(self._hook_final)
            self.loc["core"][-1].register_forward_hook(self._hook_loop)
        end = self.tok(END[m], add_special_tokens=False)["input_ids"][0]
        eos = self.tok.eos_token_id
        self.stop_ids = sorted({end, eos} - {None})

    def _hook_final(self, mod, inp, out):
        self._h = out[0] if isinstance(out, tuple) else out

    def _hook_step(self, mod, inp, out):
        self._steps.append(out[0] if isinstance(out, tuple) else out)

    def _hook_gate(self, mod, inp, out):
        self._gates.append(out)

    def _ouro_select(self):
        """Official OuroForCausalLM readout (early_exit_threshold, modeling_ouro.py 805-835), replicated in the model
        dtype: exit pdf from the per-step gates, first step whose cumulative prob >= threshold (else the last), and
        the normalized state of that step. -> (H [T, d] of batch row 0, exit steps [T])."""
        thr = self.model.early_exit_threshold
        rem = torch.ones_like(self._gates[0].squeeze(-1))
        pdf = []
        for i, g in enumerate(self._gates):
            lam = torch.sigmoid(g.squeeze(-1))
            if i < len(self._gates) - 1:
                pdf.append(lam * rem)
                rem = rem * (1.0 - lam)
            else:
                pdf.append(rem)
        pdf = torch.stack(pdf, dim=2)
        if thr is None:
            st = torch.full(pdf.shape[:2], len(self._steps) - 1, device=pdf.device, dtype=torch.long)
        else:
            hit = torch.cumsum(pdf, dim=2) >= thr
            st = torch.argmax(hit.float(), dim=2)
            st[~hit.any(dim=2)] = pdf.shape[2] - 1
        Hs = torch.stack(self._steps, dim=2)
        H = torch.gather(Hs, 2, st[..., None, None].expand(-1, -1, 1, Hs.size(-1))).squeeze(2)
        return H[0], st[0]

    def _hook_loop(self, mod, inp, out):
        if self.capture_loop:
            self._loop.append((out[0] if isinstance(out, tuple) else out).detach())

    def set_depth(self, P):
        c = self.text.config
        if self.m == "ouro":
            self.text.total_ut_steps = P
            c.total_ut_steps = P  # official cache size = 48 x total_ut_steps
        elif self.m == "tml":
            c.loop_num_passes = P
        else:
            c.n_recurrent_loops = P
        assert A.get_depth(self.model, self.m) == P

    @torch.no_grad()
    def forward(self, ids, P, chunk=CHUNK, cache=None, loop=False):
        """Chunked prefill with the native cache. -> (final normalized states [T, d] (bf16 on device), cache,
        loop-end states list per pass [T, d] if loop)."""
        self.set_depth(P)
        dev = self.model.device
        hs, loops = [], [[] for _ in range(P)] if loop else None
        x = torch.as_tensor(ids, device=dev)[None]
        for s in range(0, x.shape[1], chunk):
            self._loop = []
            self.capture_loop = loop
            if self.m == "ouro":
                self._steps, self._gates = [], []
                out = self.model(input_ids=x[:, s:s + chunk], use_cache=True, past_key_values=cache, logits_to_keep=1)
                cache = out.past_key_values
                assert len(self._steps) == P and len(self._gates) == P, (len(self._steps), P)
                Hc, st = self._ouro_select()
                hs.append(Hc)
                for e, n in zip(*torch.unique(st, return_counts=True)):
                    self.exit_hist[(P, int(e))] = self.exit_hist.get((P, int(e)), 0) + int(n)
                if loop:  # Ouro loop-end state = the normalized state that feeds the next step (and the readout)
                    for k in range(P):
                        loops[k].append(self._steps[k][0])
                self._steps, self._gates = [], []
                continue
            kw = dict(input_ids=x[:, s:s + chunk], use_cache=True, cache=cache)
            try:
                out = self.model(**kw, logits_to_keep=1)
            except TypeError:
                out = self.model(**kw)
            cache = out.cache
            hs.append(self._h[0])
            if loop:
                assert len(self._loop) == P, (len(self._loop), P)
                for k in range(P):
                    loops[k].append(self._loop[k][0])
        self.capture_loop = False
        H = torch.cat(hs)
        return H, cache, ([torch.cat(l) for l in loops] if loop else None)

    def logp(self, H):
        return F.log_softmax(A.readout(self.model, self.m, H, fp32=True), dim=-1)

    def lp_tokens(self, H, ids, n0, bs=1024):
        """log p of ids[n0:] from positions n0-1 .. len-2, and the fp32 argmax there (chunked over positions)."""
        nxt = torch.as_tensor(ids[n0:], device=H.device)
        lp, am = [], []
        for s in range(0, len(nxt), bs):
            L = self.logp(H[n0 - 1 + s:min(n0 - 1 + s + bs, len(ids) - 1)].float())
            lp.append(L.gather(1, nxt[s:s + bs, None])[:, 0])
            am.append(L.argmax(1))
        return torch.cat(lp), torch.cat(am)


def _crop(cache, n):
    """drop cache entries beyond n positions (DynamicCache.crop; sliding layers keep their last slots)."""
    if hasattr(cache, "crop"):
        cache.crop(n)


def _js(lp, lq):
    """exact JS (nats) between rows of two fp32 log-prob matrices."""
    p, q = lp.exp(), lq.exp()
    lm = (0.5 * (p + q)).clamp_min(1e-45).log()
    return (0.5 * ((p * (lp - lm)).nan_to_num().sum(1) + (q * (lq - lm)).nan_to_num().sum(1))).clamp_min(0)


def metrics_pair(lpS, lpD, nxt, stop_ids):
    """per-position metrics for two fp32 log-prob matrices [n, V] and the emitted next tokens [n]."""
    pS, pD = lpS.exp(), lpD.exp()
    a = lambda t: t.float().cpu().numpy()
    gS, gD = lpS.gather(1, nxt[:, None])[:, 0], lpD.gather(1, nxt[:, None])[:, 0]
    rS = (lpS > gS[:, None]).sum(1)
    rD = (lpD > gD[:, None]).sum(1)
    eS = -(pS * lpS).nan_to_num().sum(1)
    eD = -(pD * lpD).nan_to_num().sum(1)
    t2S, t2D = lpS.topk(2, dim=1), lpD.topk(2, dim=1)
    M = 0.5 * (pS + pD)
    lM = M.clamp_min(1e-45).log()
    js = 0.5 * ((pS * (lpS - lM)).nan_to_num().sum(1) + (pD * (lpD - lM)).nan_to_num().sum(1))
    st = torch.as_tensor(stop_ids, device=lpS.device)
    return dict(lpS=a(gS), lpD=a(gD), rankS=a(rS).astype(np.int32), rankD=a(rD).astype(np.int32), entS=a(eS), entD=a(eD),
                top1S=a(t2S.indices[:, 0]).astype(np.int32), top1D=a(t2D.indices[:, 0]).astype(np.int32),
                gapS=a(t2S.values[:, 0] - t2S.values[:, 1]), gapD=a(t2D.values[:, 0] - t2D.values[:, 1]),
                stopS=a(pS[:, st].sum(1)), stopD=a(pD[:, st].sum(1)), js=a(js.clamp_min(0)))


def loop_summaries(loops):
    """loops: list over passes of [n, d] loop-end residuals (D run). -> per-position arrays (float32)."""
    X = [l.float() for l in loops]
    out = {}
    path = torch.zeros(X[0].shape[0], device=X[0].device)
    for k in range(len(X)):
        out[f"rms_p{k + 1}"] = X[k].pow(2).mean(1).sqrt()
    for k in range(len(X) - 1):
        a, b = X[k], X[k + 1]
        na, nb = a.norm(dim=1), b.norm(dim=1)
        d = (b - a).norm(dim=1)
        out[f"cosdist_p{k + 1}{k + 2}"] = 1 - (a * b).sum(1) / (na * nb).clamp_min(1e-12)
        out[f"rell2_p{k + 1}{k + 2}"] = d / na.clamp_min(1e-12)
        path = path + d
    if len(X) > 1:
        net = (X[-1] - X[0]).norm(dim=1)
        out["path"] = path
        out["net"] = net
        out["net_over_path"] = net / path.clamp_min(1e-12)
    return {k: v.cpu().numpy().astype(np.float32) for k, v in out.items()}


def score_trace(R, t, want_loops=True):
    m = R.m
    S, D = SD[m]
    ids = t["prompt_ids"] + t["ids"]
    n0 = len(t["prompt_ids"])
    HS, _, _ = R.forward(ids, S)
    HD, _, loops = R.forward(ids, D, loop=want_loops)
    pos = torch.arange(n0 - 1, len(ids) - 1, device=HS.device)  # position j predicts token j+1
    nxt = torch.as_tensor(ids[n0:], device=HS.device)
    res = {k: [] for k in ()}
    acc = {}
    for s in range(0, len(pos), 1024):
        p = pos[s:s + 1024]
        lpS, lpD = R.logp(HS[p]), R.logp(HD[p])
        mt = metrics_pair(lpS, lpD, nxt[s:s + 1024], R.stop_ids)
        hS, hD = HS[p].float(), HD[p].float()
        mt["final_cosdist_SD"] = (1 - (hS * hD).sum(1) / (hS.norm(dim=1) * hD.norm(dim=1)).clamp_min(1e-12)).cpu().numpy()
        mt["final_rell2_SD"] = ((hD - hS).norm(dim=1) / hS.norm(dim=1).clamp_min(1e-12)).cpu().numpy()
        if loops is not None:
            mt.update(loop_summaries([l[p] for l in loops]))
        for k, v in mt.items():
            acc.setdefault(k, []).append(v)
        del lpS, lpD
    return {k: np.concatenate(v) for k, v in acc.items()}


def run_j1(R, a):
    m = R.m
    outd = f"{OUT}/j1/{m}"
    os.makedirs(outd, exist_ok=True)
    path = f"{outd}/index.jsonl"
    done = done_keys(path)
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if not j0_subset(t["qid"])]
    T.sort(key=lambda t: (t["role"] != "main", h256("jkl_j1_order", t["qid"], t["writer"], t["seed"])))
    if a.limit:
        T = T[:a.limit]
    todo = [t for t in T if key(lane="j1", model=m, dataset=t["dataset"], qid=t["qid"], writer=t["writer"], seed=t["seed"],
                                arm=t["role"]) not in done]
    print(f"[jkl j1 {m}] todo={len(todo)}", flush=True)
    t0, nfail = time.time(), 0
    for i, t in enumerate(todo):
        k = key(lane="j1", model=m, dataset=t["dataset"], qid=t["qid"], writer=t["writer"], seed=t["seed"], arm=t["role"])
        t1 = time.time()
        try:
            mt = score_trace(R, t)
        except torch.OutOfMemoryError:
            torch.cuda.empty_cache()
            nfail += 1
            ledger("error", "j1", model=m, key=k, err="oom", n=len(t["ids"]))
            continue
        np.savez_compressed(f"{outd}/{k}.npz", **mt)
        with open(path, "a") as fh:
            fh.write(json.dumps(dict(key=k, cfg=CFG, model=m, qid=t["qid"], dataset=t["dataset"], writer=t["writer"],
                                     role=t["role"], seed=t["seed"], n_prompt=len(t["prompt_ids"]), n=len(t["ids"]),
                                     sec=round(time.time() - t1, 2))) + "\n")
        if (i + 1) % 50 == 0:
            print(f"[jkl j1 {m}] {i + 1}/{len(todo)} {(time.time() - t0) / 60:.1f}m", flush=True)
    print(f"[jkl j1 {m}] done {len(todo)} failed={nfail} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return nfail


@torch.no_grad()
def run_j0(R, a):
    m = R.m
    S, D = SD[m]
    os.makedirs(f"{OUT}/j0", exist_ok=True)
    if m == "ouro":  # held-out pool: natural-set traces (Phase I nat lanes), disjoint from the J1/K1 cohort items
        T = [t for t in load_jsonl(f"{MAN}/j0_traces_ouro.jsonl") if t["role"] == "main"]
    else:
        T = [t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if j0_subset(t["qid"]) and t["role"] == "main"]
    T.sort(key=lambda t: len(t["prompt_ids"]) + len(t["ids"]))
    # span length bins: take evenly over the sorted lengths
    n = min(a.n_j0, len(T))
    T = [T[int(i * (len(T) - 1) / max(1, n - 1))] for i in range(n)] if n else []
    srv = {}
    ref = None
    if m == "ouro":
        # trusted reference = the official forward itself (bf16, uncached, shipped early-exit readout): the Phase I
        # Ouro writer runtime equals the official cache exactly (I1 v2), and Ouro has no serving runtime
        import ouro_hf
        ref, _ = ouro_hf.load(D, attn="sdpa", dtype=torch.bfloat16)
    for P in (S, D):
        for r in load_jsonl(f"{OUT}/j1s/{m}_r{P}/index.jsonl") if m != "ouro" else []:
            srv[(P, r["qid"], r["writer"], r["seed"], r["role"])] = f"{OUT}/j1s/{m}_r{P}/{r['file']}"
    res = {P: dict(err=[], greedy=[], first=[], last=[], oneshot_vs_chunk=[], incr_vs_oneshot=[], hook=[], future=[],
                   identity=[], restore=[], tap=[], incr_js=[], incr_lp=[], incr_top1=[], oneshot_js=[], restore_js=[], identity_js=[], restore_top1=[], identity_top1=[]) for P in (S, D)}
    for t in T:
        ids = t["prompt_ids"] + t["ids"]
        n0 = len(t["prompt_ids"])
        for P in (S, D):
            r = res[P]
            # (a) one-shot (if it fits) vs chunked
            H1, cache, loops = R.forward(ids, P, chunk=CHUNK, loop=True)
            lp1, am1 = R.lp_tokens(H1, ids, n0)
            # Ouro per-pass KV is ~1.6 MB/token at depth 4 (bf16): copy-based checks (incremental / restore /
            # identity) only up to ouro_full_max tokens (covers every K1 prefix, <= 4096); longer traces keep the
            # chunked-vs-reference, one-shot and causality checks
            long_ouro = m == "ouro" and len(ids) > a.ouro_full_max
            if m == "ouro":
                del cache
                cache = None
                torch.cuda.empty_cache()
            if len(ids) <= a.oneshot_max:
                H0, _, _ = R.forward(ids, P, chunk=len(ids))
                lp0, _ = R.lp_tokens(H0, ids, n0)
                r["oneshot_vs_chunk"].append(float((lp0 - lp1).abs().max()))
                for q0 in range(n0, len(ids) - 1, 1024):  # full-vocab JS one-shot vs chunked (subsampled blocks)
                    a0, a1 = R.logp(H0[q0:q0 + 64].float()), R.logp(H1[q0:q0 + 64].float())
                    r["oneshot_js"].append(float(_js(a0, a1).max()))
                del H0
            # incremental decode of the last k positions vs chunked; snapshot / identity / restore on the same cache
            cache2 = None
            if not long_ouro:
                k = min(16, len(ids) - n0)
                Hp, cache2, _ = R.forward(ids[:-k], P)
                snap = copy.deepcopy(cache2)  # full object copy: K/V, TML conv states, sliding counters
                inc = []
                for j in range(len(ids) - k, len(ids)):
                    Hj, cache2, _ = R.forward(ids[j:j + 1], P, cache=cache2)
                    inc.append(Hj[-1])
                Hi = torch.stack(inc)
                del cache2  # (memory: Ouro per-pass KV)
                cache2 = None
                Li, Lc = R.logp(Hi.float()), R.logp(H1[-k:].float())
                r["incr_vs_oneshot"].append(float((Li - Lc).abs().max()))
                r["incr_js"].append(float(_js(Li, Lc).max()))
                nx = torch.as_tensor(ids[len(ids) - k + 1:] , device=Li.device)
                if len(nx):
                    r["incr_lp"].append(float((Li[:-1].gather(1, nx[:, None]) - Lc[:-1].gather(1, nx[:, None])).abs().max()))
                r["incr_top1"] += (Li.argmax(1) == Lc.argmax(1)).float().cpu().tolist()
                cache3 = copy.deepcopy(snap)
                Hr, _, _ = R.forward(ids[len(ids) - k:len(ids) - k + 1], P, cache=cache3)
                La, Lb = R.logp(Hr[-1:].float()), R.logp(Hi[:1].float())
                r["restore"].append(float((La - Lb).abs().max()))
                r["restore_js"].append(float(_js(La, Lb).max()))
                r["restore_top1"].append(float(La.argmax() == Lb.argmax()))
                if P > 1:
                    del cache3
                    cache3 = copy.deepcopy(snap)
                    s_, e_ = A.ARCH[m]["core"]
                    for P2 in range(2, P + 1):
                        for lay in range(s_, e_):
                            Kp, Vp = A.pass_kv(cache3, m, lay, P2)
                            Kp.copy_(Kp.clone())
                            Vp.copy_(Vp.clone())
                    Hid, _, _ = R.forward(ids[len(ids) - k:len(ids) - k + 1], P, cache=cache3)
                    La = R.logp(Hid[-1:].float())
                    r["identity"].append(float((La - Lb).abs().max()))
                    r["identity_js"].append(float(_js(La, Lb).max()))
                    r["identity_top1"].append(float(La.argmax() == Lb.argmax()))
                del snap, cache3
            # (b) hooked vs unhooked: final-norm hook only captures; compare against model logits path
            # (d) causality: change the last 8 tokens, positions before them unchanged
            if len(ids) - n0 > 16:
                alt = ids[:-8] + [(x + 7) % 1000 + 100 for x in ids[-8:]]
                Ha, _, _ = R.forward(alt, P)
                r["future"].append(float((Ha[:-8].float() - H1[:-8].float()).abs().max()))
            # (c) vs server
            sp = srv.get((P, t["qid"], t["writer"], t["seed"], t["role"])) if ref is None else "ref"
            if sp:
                z = ouro_reference(ref, ids, n0, P) if ref is not None else np.load(sp)
                lps = torch.as_tensor(z["lp"].astype(np.float32), device=lp1.device)
                e = (lp1.float() - lps.float()).abs()
                r["err"] += e.cpu().tolist()
                r["first"].append(float(e[0]))
                r["last"].append(float(e[-1]))
                top = z["top_ids"][:, 0]
                hf_top = am1.cpu().numpy()
                ok = top >= 0
                r["greedy"] += (hf_top[ok] == top[ok]).tolist()
            # (f) deep-run pass-k loop-end state vs native depth-k run
            if P == D and len(ids) <= a.oneshot_max:
                for kk in sorted({S, *([x for x in A.ARCH[m]["depths"] if x < D][:1])}):
                    _, _, lk = R.forward(ids, kk, loop=True)
                    r["tap"].append(dict(k=kk, maxabs=float((lk[kk - 1].float() - loops[kk - 1].float()).abs().max()),
                                         rel=float(((lk[kk - 1].float() - loops[kk - 1].float()).norm() / loops[kk - 1].float().norm()))))
            del H1, cache, cache2, loops
            torch.cuda.empty_cache()
    out = {}
    for P, r in res.items():
        e = np.asarray(r["err"])
        g = np.asarray(r["greedy"])
        out[P] = dict(n_traces=len(T), n_positions=int(len(e)), greedy_agreement=float(g.mean()) if len(g) else None,
                      lp_err_median=float(np.median(e)) if len(e) else None, lp_err_p95=float(np.percentile(e, 95)) if len(e) else None,
                      lp_err_max=float(e.max()) if len(e) else None, first_token_err_median=float(np.median(r["first"])) if r["first"] else None,
                      last_token_err_median=float(np.median(r["last"])) if r["last"] else None,
                      oneshot_vs_chunk_max=max(r["oneshot_vs_chunk"]) if r["oneshot_vs_chunk"] else None,
                      incremental_vs_chunk_max=max(r["incr_vs_oneshot"]) if r["incr_vs_oneshot"] else None,
                      incremental_js_max=max(r["incr_js"]) if r["incr_js"] else None,
                      incremental_js_median=float(np.median(r["incr_js"])) if r["incr_js"] else None,
                      incremental_emitted_lp_max=max(r["incr_lp"]) if r["incr_lp"] else None,
                      incremental_top1_agreement=float(np.mean(r["incr_top1"])) if r["incr_top1"] else None,
                      oneshot_js_max=max(r["oneshot_js"]) if r["oneshot_js"] else None,
                      future_change_max=max(r["future"]) if r["future"] else None,
                      identity_patch_max=max(r["identity"]) if r["identity"] else None,
                      restore_max=max(r["restore"]) if r["restore"] else None,
                      restore_js_max=max(r["restore_js"]) if r["restore_js"] else None,
                      restore_top1_agreement=float(np.mean(r["restore_top1"])) if r["restore_top1"] else None,
                      identity_js_max=max(r["identity_js"]) if r["identity_js"] else None,
                      identity_top1_agreement=float(np.mean(r["identity_top1"])) if r["identity_top1"] else None, early_tap=r["tap"][:12])
        out[P]["gate_pass"] = bool(out[P]["greedy_agreement"] is not None and out[P]["greedy_agreement"] >= .99
                                   and out[P]["lp_err_median"] is not None and out[P]["lp_err_median"] <= .02)
    out["reference"] = ("official Ouro forward (bf16, uncached, shipped early-exit threshold readout)" if m == "ouro" else
                        "serving runtime teacher-forced log-probs (j1s lane, the runtime that wrote the traces)")
    if m == "ouro":
        out["exit_step_hist"] = {f"P{P}_step{e + 1}": n for (P, e), n in sorted(R.exit_hist.items())}
    out["gpu"] = torch.cuda.get_device_name()
    json.dump(dict(out, dtype=os.environ.get("JKL_DTYPE", "bf16"), fakequant=os.environ.get("TML_FAKEQUANT") == "1"),
              open(f"{OUT}/j0/{m}{'_fq' if m == 'tml' and os.environ.get('TML_FAKEQUANT') == '1' else ''}{'_fp32' if os.environ.get('JKL_DTYPE') == 'fp32' else ''}{os.environ.get('JKL_J0_TAG', '')}.json", "w"), indent=1)
    print(json.dumps(out, indent=1)[:3000])
    return 0


@torch.no_grad()
def ouro_reference(ref, ids, n0, P, bs=2048):
    """Official uncached forward at depth P: log p of the emitted ids[n0:] (fp32 log-softmax of the official logits)
    and the official top-1, in the j1s npz layout (lp [n], top_ids [n, 1])."""
    ref.model.total_ut_steps = P
    ref.model.config.total_ut_steps = P
    x = torch.as_tensor(ids, device=ref.device)[None]
    lg = ref(input_ids=x, use_cache=False).logits[0]  # [T, V], official dtype
    nxt = torch.as_tensor(ids[n0:], device=lg.device)
    lp, top = [], []
    for s in range(0, len(nxt), bs):
        L = F.log_softmax(lg[n0 - 1 + s:n0 - 1 + s + min(bs, len(nxt) - s)].float(), dim=-1)
        lp.append(L.gather(1, nxt[s:s + bs, None])[:, 0])
        top.append(L.argmax(1))
    del lg
    return dict(lp=torch.cat(lp).cpu().numpy(), top_ids=torch.cat(top).cpu().numpy()[:, None])


SITE_KINDS = ("random", "step_onset", "interior", "number", "operator", "logical_switch", "recheck", "ending")
_LOGIC = ("however", "but", "therefore", "thus", "so", "because", "if", "unless", "not")
_RECHECK = ("wait", "check", "verify", "recheck", "double", "actually", "hmm")


def pick_sites(tok, ids, n0, qid, k=32):
    """up to k scored positions (index j = state predicting token j+1) of each kind, frozen hash order."""
    import random as _r
    gen = list(range(n0, len(ids) - 1))
    if not gen:
        return []
    pieces = [tok.decode([t], skip_special_tokens=False) for t in ids[n0:]]
    kinds = {kd: [] for kd in SITE_KINDS}
    for i, pc in enumerate(pieces[:-1]):
        j = n0 + i
        low = pc.strip().lower()
        if i > 0 and pieces[i - 1].endswith("\n"):
            kinds["step_onset"].append(j)
        elif any(ch.isdigit() for ch in pc):
            kinds["number"].append(j)
        elif low in ("+", "-", "*", "/", "=", "<", ">", "^"):
            kinds["operator"].append(j)
        elif low in _LOGIC:
            kinds["logical_switch"].append(j)
        elif low in _RECHECK:
            kinds["recheck"].append(j)
        else:
            kinds["interior"].append(j)
    kinds["ending"] = gen[-4:]
    rng = _r.Random(int(h256("jkl_sites", qid)[:8], 16))
    kinds["random"] = rng.sample(gen, min(4, len(gen)))
    out, per = [], max(1, k // len(SITE_KINDS))
    for kd in SITE_KINDS:
        v = kinds[kd]
        rng.shuffle(v)
        out += [(kd, j) for j in sorted(v[:per])]
    return out[:k]


@torch.no_grad()
def run_sites(R, a):
    """J2 selected-site vectors + J4 native logit lens: for 240 discovery items per model (balanced across datasets /
    families, D writer main trace, <= 8192 tokens), at up to 32 sites: loop-end residual of every pass of the D run and
    the final normalized state of a native run at EVERY validated depth (early tap of depth k == native depth k with
    the coda recomputed, so the lens is the native head). Saved fp16 (private); readouts in fp32 at analysis time."""
    m = R.m
    S, D = SD[m]
    outd = f"{OUT}/sites/{m}"
    os.makedirs(outd, exist_ok=True)
    path = f"{outd}/index.jsonl"
    done = done_keys(path)
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main" and t["writer"] == D
         and not j0_subset(t["qid"]) and len(t["prompt_ids"]) + len(t["ids"]) <= 8192]
    byds = {}
    for t in sorted(T, key=lambda t: h256("jkl_sites_pick", t["qid"])):
        byds.setdefault(t["dataset"], []).append(t)
    sel, k = [], 0
    while len(sel) < (a.limit or 240) and any(k < len(v) for v in byds.values()):
        for ds in sorted(byds):
            if k < len(byds[ds]) and len(sel) < (a.limit or 240):
                sel.append(byds[ds][k])
        k += 1
    t0 = time.time()
    for t in sel:
        kk = key(lane="sites", model=m, dataset=t["dataset"], qid=t["qid"], writer=D, seed=t["seed"])
        if kk in done:
            continue
        ids = t["prompt_ids"] + t["ids"]
        n0 = len(t["prompt_ids"])
        sites = pick_sites(R.tok, ids, n0, t["qid"])
        jx = torch.as_tensor([j for _, j in sites], device=R.model.device)
        save = {}
        HD, _, loops = R.forward(ids, D, loop=True)
        for p_ in range(D):
            save[f"loop_p{p_ + 1}"] = loops[p_][jx].half().cpu().numpy()
        save[f"final_d{D}"] = HD[jx].half().cpu().numpy()
        for d in A.ARCH[m]["depths"]:
            if d == D:
                continue
            Hd, _, _ = R.forward(ids, d)
            save[f"final_d{d}"] = Hd[jx].half().cpu().numpy()
        # J4 native lens (fp32): rank of the emitted next token and top-1 per depth; earliest stable top-1 depth
        nt = torch.as_tensor([ids[j + 1] for _, j in sites], device=R.model.device)
        depths = sorted(A.ARCH[m]["depths"])
        tops, ranks = [], []
        for d in depths:
            Lp = R.logp(torch.as_tensor(save[f"final_d{d}"], device=R.model.device).float())
            g = Lp.gather(1, nt[:, None])
            ranks.append((Lp > g).sum(1).cpu().numpy())
            tops.append(Lp.argmax(1).cpu().numpy())
        save["lens_depths"] = np.asarray(depths, np.int32)
        save["lens_rank_next"] = np.stack(ranks).astype(np.int32)
        save["lens_top1"] = np.stack(tops).astype(np.int32)
        # exact logit-gap decomposition S -> D for (a = emitted next token, b = S top-1 competitor != a)
        hS = torch.as_tensor(save[f"final_d{S}"], device=R.model.device).float()
        hDf = torch.as_tensor(save[f"final_d{D}"], device=R.model.device).float()
        W = R.model.lm_head.weight
        zS = F.linear(hS, W.float())
        zD = F.linear(hDf, W.float())
        if m == "dory":
            sc = R.model.lm_head.logit_scale.float() * R.model.lm_head.logit_scale_factor
            zS, zD = zS * sc, zD * sc
        zS2 = zS.clone()
        zS2.scatter_(1, nt[:, None], -1e30)
        b = zS2.argmax(1)
        dvec = torch.stack([A.gap_direction(R.model, m, int(nt[i]), int(b[i])) for i in range(len(nt))])
        dh = hDf - hS
        pred = (dvec * dh).sum(1)
        gap = lambda z: z.gather(1, nt[:, None])[:, 0] - z.gather(1, b[:, None])[:, 0]
        actual = gap(zD) - gap(zS)
        dn = dvec / dvec.norm(dim=1, keepdim=True).clamp_min(1e-12)
        along = (dn * dh).sum(1)
        save["gap_change_actual"] = actual.cpu().numpy()
        save["gap_change_dot"] = pred.cpu().numpy()
        save["gap_recon_abs_err"] = (actual - pred).abs().cpu().numpy()
        save["dh_along_dir"] = along.cpu().numpy()
        save["dh_orth_norm"] = (dh - along[:, None] * dn).norm(dim=1).cpu().numpy()
        save["dh_norm"] = dh.norm(dim=1).cpu().numpy()
        save["gap_pre_softcap"] = np.asarray(m == "tml")
        save["site_pos"] = np.asarray([j for _, j in sites], np.int32)
        save["next_tok"] = np.asarray([ids[j + 1] for _, j in sites], np.int32)
        np.savez_compressed(f"{outd}/{kk}.npz", **save)
        with open(path, "a") as fh:
            fh.write(json.dumps(dict(key=kk, cfg=CFG, model=m, qid=t["qid"], dataset=t["dataset"], split=items[t["qid"]]["split"],
                                     kinds=[kd for kd, _ in sites], n=len(ids))) + "\n")
    print(f"[jkl sites {m}] done gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return 0


def main():
    torch.set_grad_enabled(False)  # inference only (no autograd graph; .numpy() safe)
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n_j0", type=int, default=100)
    ap.add_argument("--oneshot_max", type=int, default=8192)
    ap.add_argument("--ouro_full_max", type=int, default=4096, help="Ouro J0: copy-based checks up to this length")
    a = ap.parse_args()
    ledger("start", f"hf_{a.task}", model=a.model)
    R = Runner(a.model, dtype=torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16)
    if a.model == "tml" and os.environ.get("TML_FAKEQUANT") == "1":  # SGLang SM90 NVFP4/MXFP8 expert emulation
        import tml_fakequant
        tml_fakequant.patch_tml_experts(R.model)
        print("[jkl] TML fake-quant experts patched", flush=True)
    rc = {"j0": run_j0, "j1": run_j1, "sites": run_sites}[a.task](R, a)
    ledger("done" if not rc else "error", f"hf_{a.task}", model=a.model, failed=rc)
    raise SystemExit(3 if rc else 0)


if __name__ == "__main__":
    main()
