"""Phase N1 HF backend validation, one model x depth per call (jkl_hf.Runner; JKL_DTYPE=fp32 for the validated
Dory / Ouro paths, bf16 or fp32 for the TML diagnostic port).

Per N1 prefix (100 per model x depth, outputs/phase_n/n1/prefixes) - all on the same frozen prefixes:
 ref      chunked (2048) forward vs the native reference: serving teacher-forced top-1 / log p (Dory vLLM, TML SGLang;
          rep a, plus the reference's own rep a vs rep b noise) or, for Ouro (no serving engine), the official bf16
          uncached forward (as J0/M0). Greedy agreement, |emitted-token log p error| (median, p95, p99, max), both
          runtimes' top-1 - top-2 margins at every position (tails by margin and length bin).
 repeat   same-arm repeat of the chunked forward (run-to-run noise of the HF path).
 noop     patch hook armed but passing through (kind native) vs unhooked.
 identity patch path with alpha 0 at EVERY generated position (one forward) vs unhooked.
 oneshot  one-shot vs chunked (<= 8192 tokens).
 causal   last 8 tokens replaced -> every earlier final state must be unchanged.
 incr     last 16 positions decoded token by token on the chunked cache vs the chunked forward.
 batch    same 16 steps for 3 identical rows over a repeated cache vs B=1.
 edit     multi-site edit path that N5 uses, teacher-forced on the 40 trace tokens after the cut: the cache after
          prefix[:-1] is snapshotted; arms native / noop / identity / rollback / random (norm-matched) decode token by
          token, editing the 32 consecutive positions q0..q0+31 (q0 = last prefix position) at the middle core block.
          identity == native bitwise is required; positions < q0 are untouched by construction (snapshot) and checked in
          a one-shot edited forward of the whole text; cache persistence = the incremental edited run equals ONE forward
          over the same 40 tokens with the same 32 sites edited (max |log p| diff), and edited runs still differ from
          native after the last edit (steps 33-40); batch = the five arms as rows of one batch vs their B=1 runs.
 reset    a fresh native forward after all edited runs reproduces the first native forward bit for bit.
-> outputs/phase_n/n1/hf/{m}_p{P}_{variant}/index.jsonl (+ per-prefix npz of per-position arrays, private)
  JKL_DTYPE=fp32 PYTHONPATH=src python src/n1_hf.py --model dory --depth 4 [--limit 8]
"""
import argparse
import copy
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

import jkl_arch as A
from m7_common import mid_core_layer
from n1_common import OUT, append_jsonl, done_keys, gen_path, load_jsonl, prefix_ids, prefix_path
from n1_edit import MultiSitePatch

CHUNK = 2048
N_EDIT, N_CONT = 32, 40


def _js(lp, lq):
    m_ = torch.logsumexp(torch.stack([lp, lq]), 0) - np.log(2)
    return (0.5 * ((lp.exp() * (lp - m_)).sum(-1) + (lq.exp() * (lq - m_)).sum(-1))).clamp_min(0)


class Eng:
    """batched forward with the native cache -> final-normalized states [B, T, d] (Ouro: the official early-exit
    selection over the batch, as jkl_hf.Runner._ouro_select)."""

    def __init__(self, R):
        self.R, self.m = R, R.m
        self.patch = MultiSitePatch(R.loc["layers"][mid_core_layer(R.m)])

    def fwd(self, x, cache):
        R = self.R
        if self.m == "ouro":
            R._steps, R._gates = [], []
            out = R.model(input_ids=x, use_cache=True, past_key_values=cache, logits_to_keep=1)
            thr = R.model.early_exit_threshold
            rem = torch.ones_like(R._gates[0].squeeze(-1))
            pdf = []
            for i, g in enumerate(R._gates):
                lam = torch.sigmoid(g.squeeze(-1))
                if i < len(R._gates) - 1:
                    pdf.append(lam * rem)
                    rem = rem * (1.0 - lam)
                else:
                    pdf.append(rem)
            pdf = torch.stack(pdf, dim=2)
            if thr is None:
                st = torch.full(pdf.shape[:2], len(R._steps) - 1, device=pdf.device, dtype=torch.long)
            else:
                hit = torch.cumsum(pdf, dim=2) >= thr
                st = torch.argmax(hit.float(), dim=2)
                st[~hit.any(dim=2)] = pdf.shape[2] - 1
            Hs = torch.stack(R._steps, dim=2)
            H = torch.gather(Hs, 2, st[..., None, None].expand(-1, -1, 1, Hs.size(-1))).squeeze(2)
            R._steps, R._gates = [], []
            return H, out.past_key_values
        out = R.model(input_ids=x, use_cache=True, cache=cache, logits_to_keep=1)
        return R._h, out.cache

    def run(self, ids, P, cache=None, offset=0, chunk=CHUNK, arm=None, B=1):
        """ids: list (B identical rows) or tensor [B, T]; arm = (sites, rows) arms the patch for every call.
        -> (H [B, T, d], cache)"""
        self.R.set_depth(P)
        dev = self.R.model.device
        x = torch.as_tensor(ids, device=dev)
        if x.dim() == 1:
            x = x[None].repeat(B, 1)
        hs = []
        for s in range(0, x.shape[1], chunk):
            if arm is not None:
                self.patch.arm(arm[0], offset + s, P, arm[1])
            try:
                H, cache = self.fwd(x[:, s:s + chunk], cache)
            finally:
                if arm is not None:
                    assert self.patch.calls == P, (self.patch.calls, P)
                    self.patch.disarm()
            hs.append(H)
        return torch.cat(hs, 1), cache

    def logp(self, H):
        return F.log_softmax(A.readout(self.R.model, self.m, H, fp32=True), dim=-1)


def repeat_cache(cache, B):
    if type(cache).__module__.startswith("transformers_modules"):
        # Ouro's official cache: m7_run.repeat_cache returns an object with inconsistent per-layer batch sizes
        # (run 05:51 failed in modeling_ouro update); the callers fall back to a B-row prefill
        raise TypeError("ouro official cache: no repeat")
    from m7_run import repeat_cache as rc
    return rc(cache, B)


def per_pos(E, H, ids, n0, bs=1024):
    """log p of ids[n0:], fp32 argmax and top-1 - top-2 margin at the predicting positions."""
    nxt = torch.as_tensor(ids[n0:], device=H.device)
    lp, am, gap = [], [], []
    for s in range(0, len(nxt), bs):
        L = E.logp(H[n0 - 1 + s:min(n0 - 1 + s + bs, len(ids) - 1)].float())
        lp.append(L.gather(1, nxt[s:s + bs, None])[:, 0])
        t2 = L.topk(2, dim=1)
        am.append(t2.indices[:, 0])
        gap.append(t2.values[:, 0] - t2.values[:, 1])
    return torch.cat(lp), torch.cat(am), torch.cat(gap)


def srv_top1_margin(z):
    t = z["top_lp"].astype(np.float32)
    t = np.where(np.isfinite(t), t, -1e9)
    o = np.argsort(-t, axis=1, kind="stable")
    top1 = np.take_along_axis(z["top_ids"], o[:, :1], 1)[:, 0]
    s = -np.sort(-t, axis=1)
    return top1, s[:, 0] - s[:, 1]


def edit_tests(E, R, ids, cont, P, qid, res):
    """multi-site edit checks on one prefix (see module doc)."""
    m = R.m
    q0 = len(ids) - 1
    feed = [ids[-1]] + cont[:-1]  # token fed at abs position q0 + i predicts cont[i]
    n_ed = min(N_EDIT, len(feed))
    sites = set(range(q0, q0 + n_ed))
    _, snap = E.run(ids[:-1], P)
    arms = {"native": None, "noop": dict(kind="native", alpha=0.0), "identity": dict(kind="identity", alpha=0.0)}
    if P > 1:
        arms.update(rollback=dict(kind="rollback", alpha=1.0), random=dict(kind="random", alpha=1.0, seed=417001, item=qid))
    inc, logs = {}, {}
    for name, row in arms.items():
        cache = copy.deepcopy(snap)
        E.patch.reset_log()
        out = []
        for i, t in enumerate(feed):
            arm = ({q0 + i}, [row]) if (row is not None and i < n_ed) else None
            H, cache = E.run([t], P, cache=cache, offset=q0 + i, arm=arm)
            out.append(E.logp(H[0, -1:].float())[0])
        inc[name] = torch.stack(out)
        logs[name] = list(E.patch.log)
        del cache
    nat = inc["native"]
    res["edit_noop_vs_native_max"] = float((inc["noop"] - nat).abs().max())
    res["edit_identity_vs_native_max"] = float((inc["identity"] - nat).abs().max())
    res["edit_n_sites"] = n_ed
    res["edit_n_cont"] = len(feed)
    for name in ("rollback", "random"):
        if name not in inc:
            continue
        x = inc[name]
        js = _js(x, nat)
        res[f"edit_{name}_js_edited_mean"] = float(js[:n_ed].mean())
        res[f"edit_{name}_js_after_mean"] = float(js[n_ed:].mean()) if len(feed) > n_ed else None
        res[f"edit_{name}_top1_change_edited"] = float((x[:n_ed].argmax(1) != nat[:n_ed].argmax(1)).float().mean())
        lg = logs[name]
        res[f"edit_{name}_n_applied"] = len(lg)
        res[f"edit_{name}_u_norm_median"] = float(np.median([r[2] for r in lg])) if lg else None
        res[f"edit_{name}_delta_norm_median"] = float(np.median([r[4] for r in lg])) if lg else None
        res[f"edit_{name}_h_norm_median"] = float(np.median([r[3] for r in lg])) if lg else None
        res[f"edit_{name}_new_norm_median"] = float(np.median([r[5] for r in lg])) if lg else None
        # cache persistence: one forward over all fed tokens with the same sites edited == incremental edited run
        cache = copy.deepcopy(snap)
        H, _ = E.run(feed, P, cache=cache, offset=q0, arm=(sites, [arms[name]]))
        one = E.logp(H[0].float())
        res[f"edit_{name}_incr_vs_oneshot_max"] = float((one - x).abs().max())
        res[f"edit_{name}_incr_vs_oneshot_js_max"] = float(_js(one, x).max())
        del cache
    # native incremental vs native one forward over the same tokens (the numerical floor of the comparison above)
    cache = copy.deepcopy(snap)
    H, _ = E.run(feed, P, cache=cache, offset=q0)
    res["edit_native_incr_vs_oneshot_max"] = float((E.logp(H[0].float()) - nat).abs().max())
    del cache
    # future invariance of the edit: one whole-text forward with the sites edited leaves positions < q0 unchanged
    if P > 1:
        full = ids + cont[:-1]
        Hn, _ = E.run(full, P)
        He, _ = E.run(full, P, arm=(sites, [arms["rollback"]]))
        res["edit_prior_positions_maxabs"] = float((He[0, :q0] - Hn[0, :q0]).float().abs().max())
        res["edit_downstream_changed"] = bool((He[0, q0:] - Hn[0, q0:]).abs().max() > 0)
        del Hn, He
    # batch: all arms as rows of one batch over a repeated cache vs their B=1 runs
    names = list(arms)
    try:
        try:
            cache = repeat_cache(snap, len(names))
        except Exception as ex:  # noqa: BLE001
            res["edit_batch_repeat_cache"] = repr(ex)[:120]
            _, cache = E.run(ids[:-1], P, B=len(names))
        rows = [arms[n] or dict(kind="native", alpha=0.0) for n in names]
        out = []
        for i, t in enumerate(feed):
            arm = ({q0 + i}, rows) if i < n_ed else None
            H, cache = E.run([t], P, cache=cache, offset=q0 + i, arm=arm, B=len(names))
            out.append(E.logp(H[:, -1].float()))
        Bt = torch.stack(out, 1)
        res["edit_batch_vs_single_max"] = float(max((Bt[b] - inc[n]).abs().max() for b, n in enumerate(names)))
        res["edit_batch_top1_agree"] = float(np.mean([(Bt[b].argmax(1) == inc[n].argmax(1)).float().mean().item()
                                                      for b, n in enumerate(names)]))
        res["edit_batch_identity_vs_native_row_max"] = float((Bt[names.index("identity")] - Bt[0]).abs().max())
        del cache
    except Exception as e:  # noqa: BLE001
        res["edit_batch_error"] = repr(e)[:200]
    del snap


def ouro_ref(ref, ids, n0, P):
    import jkl_hf
    return jkl_hf.ouro_reference(ref, ids, n0, P)


@torch.no_grad()
def main():
    torch.set_grad_enabled(False)
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--oneshot_max", type=int, default=8192)
    ap.add_argument("--no_edit", action="store_true")
    a = ap.parse_args()
    m, P = a.model, a.depth
    dt = torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16
    variant = f"{'fp32' if dt == torch.float32 else 'bf16'}{os.environ.get('N1_VARIANT', '')}"
    import jkl_hf
    R = jkl_hf.Runner(m, dtype=dt)
    E = Eng(R)
    G = {r["qid"]: r for r in load_jsonl(gen_path(m, P))}
    Pf = load_jsonl(prefix_path(m, P))
    if not Pf:
        print(f"[n1 hf {m} p{P}] no frozen prefixes yet", flush=True)
        return 3
    if a.limit:
        Pf = sorted(Pf, key=lambda p: p["cut"])
        Pf = [Pf[int(i * (len(Pf) - 1) / max(1, a.limit - 1))] for i in range(a.limit)]
    od = f"{OUT}/hf/{m}_p{P}_{variant}"
    os.makedirs(od, exist_ok=True)
    path = f"{od}/index.jsonl"
    done = done_keys(path)
    ref = None
    if m == "ouro":
        import ouro_hf
        ref, _ = ouro_hf.load(P, attn="sdpa", dtype=torch.bfloat16)
    t_all = time.time()
    nfail = 0
    for p in Pf:
        if p["key"] in done:
            continue
        t0 = time.time()
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        n0 = len(g["prompt_ids"])
        cont = g["ids"][p["cut"]:p["cut"] + N_CONT]
        res = dict(key=p["key"], qid=p["qid"], task=p.get("task"), bin=p["bin"], cut=p["cut"], n_tokens=len(ids),
                   model=m, depth=P, variant=variant)
        try:
            H1, _ = E.run(ids, P)
            H1 = H1[0]
            lp1, am1, gap1 = per_pos(E, H1, ids, n0)
            arr = dict(hf_lp=lp1.cpu().numpy(), hf_top1=am1.cpu().numpy().astype(np.int32), hf_gap=gap1.cpu().numpy())
            # reference
            if m == "ouro":
                z = ouro_ref(ref, ids, n0, P)
                s_top1, s_gap = z["top_ids"][:, 0], np.full(len(z["lp"]), np.nan, np.float32)
                s_lp = z["lp"]
                res["reference"] = "official Ouro forward (bf16, uncached)"
            else:
                fa = f"{OUT}/ref/{m}_p{P}_a/{p['key']}.npz"
                if not os.path.exists(fa):
                    raise FileNotFoundError(fa)
                z = np.load(fa)
                s_top1, s_gap = srv_top1_margin(z)
                s_lp = z["lp"]
                res["reference"] = {"dory": "vLLM 0.35 teacher-forced", "tml": "SGLang (NVFP4 experts) teacher-forced"}[m]
                fb = f"{OUT}/ref/{m}_p{P}_b/{p['key']}.npz"
                if os.path.exists(fb):
                    zb = np.load(fb)
                    tb, gb = srv_top1_margin(zb)
                    arr.update(ref_b_lp=zb["lp"], ref_b_top1=tb)
            n_ = min(len(s_lp), len(lp1))
            assert n_ == len(lp1) == len(ids) - n0, (n_, len(lp1), len(s_lp))
            arr.update(ref_lp=np.asarray(s_lp, np.float32), ref_top1=np.asarray(s_top1, np.int32),
                       ref_gap=np.asarray(s_gap, np.float32))
            e = np.abs(arr["hf_lp"] - arr["ref_lp"])
            ok = arr["ref_top1"] >= 0
            res.update(n_pos=int(n_), greedy_agree=float((arr["hf_top1"] == arr["ref_top1"])[ok].mean()),
                       lp_err_median=float(np.median(e)), lp_err_max=float(e.max()))
            # repeat / noop / identity (all positions)
            H2, _ = E.run(ids, P)
            res["repeat_state_maxabs"] = float((H2[0] - H1).abs().max())
            del H2
            H3, _ = E.run(ids, P, arm=(set(), [dict(kind="native", alpha=0.0)]))
            res["noop_state_maxabs"] = float((H3[0] - H1).abs().max())
            del H3
            H4, _ = E.run(ids, P, arm=(set(range(n0 - 1, len(ids))), [dict(kind="identity", alpha=0.0)]))
            res["identity_all_sites_state_maxabs"] = float((H4[0] - H1).abs().max())
            del H4
            if len(ids) <= a.oneshot_max:
                H0, _ = E.run(ids, P, chunk=len(ids))
                l0, a0, _ = per_pos(E, H0[0], ids, n0)
                res["oneshot_vs_chunk_lp_max"] = float((l0 - lp1).abs().max())
                res["oneshot_vs_chunk_top1_agree"] = float((a0 == am1).float().mean())
                del H0
            if len(ids) - n0 > 16:
                alt = ids[:-8] + [(x + 7) % 1000 + 100 for x in ids[-8:]]
                Ha, _ = E.run(alt, P)
                res["causal_prior_state_maxabs"] = float((Ha[0, :-8] - H1[:-8]).abs().max())
                del Ha
            # incremental and batch (last 16 positions)
            k = min(16, len(ids) - n0)
            _, c1 = E.run(ids[:-k], P)
            try:
                cB = repeat_cache(c1, 3)
            except Exception as ex:  # noqa: BLE001  (Ouro's official cache: build the batch by a B=3 prefill)
                res["batch_repeat_cache"] = repr(ex)[:120]
                _, cB = E.run(ids[:-k], P, B=3)
            inc, incB = [], []
            for j in range(len(ids) - k, len(ids)):
                Hj, c1 = E.run(ids[j:j + 1], P, cache=c1, offset=j)
                inc.append(Hj[0, -1])
                if cB is not None:
                    HB, cB = E.run(ids[j:j + 1], P, cache=cB, offset=j, B=3)
                    incB.append(HB[:, -1])
            Li, Lc = E.logp(torch.stack(inc).float()), E.logp(H1[-k:].float())
            res["incr_vs_chunk_lp_max"] = float((Li - Lc).abs().max())
            res["incr_vs_chunk_js_max"] = float(_js(Li, Lc).max())
            res["incr_top1_agree"] = float((Li.argmax(1) == Lc.argmax(1)).float().mean())
            if incB:
                LB = E.logp(torch.stack(incB, 1).float())  # [3, k, V]
                res["batch_vs_single_lp_max"] = float((LB - Li[None]).abs().max())
                res["batch_rows_equal"] = bool((LB[1:] == LB[:1]).all())
                res["batch_top1_agree"] = float((LB.argmax(-1) == Li.argmax(-1)[None]).float().mean())
            del c1, cB
            # edit path
            if not a.no_edit and len(cont) >= 2:
                edit_tests(E, R, ids, cont, P, p["qid"], res)
            # reset: fresh native forward reproduces the first one bit for bit
            H5, _ = E.run(ids, P)
            res["reset_state_maxabs"] = float((H5[0] - H1).abs().max())
            del H5, H1
        except torch.OutOfMemoryError:
            torch.cuda.empty_cache()
            nfail += 1
            res["error"] = "oom"
            print(f"[n1 hf {m} p{P}] OOM on {len(ids)} tokens", flush=True)
            append_jsonl(f"{od}/errors.jsonl", [res])
            continue
        np.savez_compressed(f"{od}/{p['key']}.npz", **arr)
        res["sec"] = round(time.time() - t0, 1)
        append_jsonl(path, [res])
        torch.cuda.empty_cache()
        print(f"[n1 hf {m} p{P}] {p['bin']} n={len(ids)} greedy={res['greedy_agree']:.4f} "
              f"ident={res.get('edit_identity_vs_native_max')} {res['sec']}s", flush=True)
    print(f"[n1 hf {m} p{P} {variant}] done failed={nfail} hours={(time.time() - t_all) / 3600:.2f}", flush=True)
    return 3 if nfail else 0


if __name__ == "__main__":
    sys.exit(main())
