"""Phase M lane C GPU engine: hook gate (M0 backend gate), M1 layer x pass capture (feeds M2-M5), M6 branch swap.

--task gate     100 excluded prefixes (Dory: J0 hash subset of the discovery traces; Ouro: held-out natural traces),
                spanning lengths, every validated depth. With the Phase M capture hooks installed and capturing:
                greedy agreement / |log p err| vs the trusted runtime (Dory: serving-runtime teacher-forced log-probs,
                j1s lane, depths S and D; Ouro: official uncached bf16 forward, every depth), hooked vs unhooked
                (bitwise), same-path rerun noise, residual reconstruction, causal mask (future tokens perturbed ->
                captured states at earlier sites unchanged), identity branch patch, one-shot vs chunked, incremental
                decode vs chunked (incl. captured-state index shift), cache restore. -> outputs/phase_m/gate/{m}.json
--task capture  M1 panel traces (src/m_panel.py): D-run layer x pass map at up to 32 sites per trace + native depth
                readouts at the same sites + M2 update geometry + M3 output-space decomposition + M4 raw logit lens.
                Scalars for every trace; fp16 vectors for the frozen full-vector subset (16 sites, selected layers).
                -> outputs/phase_m/m1/{m}/{key}.npz + index.jsonl (resume by key)
--task m6       200 dev items: replace one late-pass attention or MLP branch output at one prechosen event site (and a
                matched ordinary site) with the aligned first-pass output; immediate + next-32 teacher-forced NLL.
                -> outputs/phase_m/m6/{m}.jsonl
Index convention: the state at position j predicts token j+1; readouts are fp32 log-softmax of the native head.
  JKL_DTYPE=fp32 PYTHONPATH=src python src/m1_capture.py --model dory --task gate --n_gate 8
"""
import argparse
import copy
import json
import math
import os
import random
import time

import numpy as np
import torch
import torch.nn.functional as F

import jkl_arch as A
from jkl_common import MAN, SD, DEPTHS_ALL, h256, load_jsonl, sha
from jkl_hf import Runner, _js, j0_subset, ouro_reference
from m_hooks import Capture, dory_rates

CFGM = "phase-m-v1"
OUTM = "outputs/phase_m"
OUTJ = "outputs/phase_jkl"
CHUNK = 2048
MAXLEN = 12288          # longer traces are logged as omitted (no truncation)
N_SITES, N_FULL_SITES = 32, 16
NOISE_REL = 1e-4        # update vectors with |u| / |h| below this are "below noise" for angle statistics
_LOGIC = ("however", "but", "therefore", "thus", "so", "because", "if", "unless", "not", "since", "hence")
_CHECK = ("wait", "check", "verify", "recheck", "double", "actually", "hmm", "mistake", "correct", "recalculate")
CLASSES = ("ordinary", "step_start", "digit_op", "logical", "check_revision", "ending")


def mkey(**kw):
    f = ("task", "model", "dataset", "qid", "writer", "seed", "config")
    return sha([CFGM] + [kw.get(k) for k in f])


def done_keys(path):
    return {r["key"] for r in load_jsonl(path)}


def append(path, row):
    with open(path, "a") as fh:
        fh.write(json.dumps(row) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def tok_class(pieces, i, n):
    """class of token i (reasoning-relative pieces); ending = last 8 generated tokens."""
    pc = pieces[i]
    low = pc.strip().lower().strip(".,:;!?")
    if i >= n - 8:
        return "ending"
    if i > 0 and pieces[i - 1].endswith("\n") and pc.strip():
        return "step_start"
    if any(ch.isdigit() for ch in pc) or low in ("+", "-", "*", "/", "=", "<", ">", "^", "%", "×"):
        return "digit_op"
    if low in _CHECK:
        return "check_revision"
    if low in _LOGIC:
        return "logical"
    return "ordinary"


def select_sites(tok, ids, n0, qid, writer, k=N_SITES):
    """up to k positions j (state at j predicts ids[j+1]) in the generated region: k/2 uniform + k/2 stratified by the
    class of the NEXT token (event strata = every non-ordinary class), with inclusion probabilities. Frozen hash RNG.
    -> list of dict(pos, cur_class, next_class, p_incl, uniform, event)."""
    gen = list(range(n0, len(ids) - 1))
    if not gen:
        return []
    pieces = [tok.decode([t], skip_special_tokens=False) for t in ids[n0:]]
    n = len(pieces)
    cls = [tok_class(pieces, i, n) for i in range(n)]   # class of token at index n0 + i
    rng = random.Random(int(h256("phase_m_sites", qid, writer)[:8], 16))
    ku, ke = k // 2, k - k // 2
    uni = set(rng.sample(gen, min(ku, len(gen))))
    p_u = min(ku, len(gen)) / len(gen)
    strata = {}
    for j in gen:
        c = cls[j + 1 - n0]
        if c != "ordinary":
            strata.setdefault(c, []).append(j)
    ev, p_e = set(), {}
    if strata:
        per = max(1, ke // len(strata))
        for c in sorted(strata):
            v = strata[c]
            take = rng.sample(v, min(per, len(v)))
            ev |= set(take)
            for j in v:
                p_e[j] = min(per, len(v)) / len(v)
    out = []
    for j in sorted(uni | ev)[:k] if len(uni | ev) > k else sorted(uni | ev):
        pe = p_e.get(j, 0.0)
        out.append(dict(pos=j, cur_class=cls[j - n0] if j >= n0 else "prompt", next_class=cls[j + 1 - n0],
                        p_incl=1 - (1 - p_u) * (1 - pe), uniform=j in uni, event=j in ev))
    return out


class MRunner:
    """jkl_hf.Runner (fp32 when JKL_DTYPE=fp32) + Phase M capture hooks."""

    def __init__(self, m):
        dt = torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16
        self.R = Runner(m, dtype=dt)
        self.m, self.dtype = m, dt
        self.layers = self.R.loc["layers"]
        self.core = self.R.loc["core_range"]
        self.cap = Capture(self.R.model, self.layers, m, text=self.R.text)
        self.rates = dory_rates(self.layers) if m == "dory" else None
        self.W = self.R.model.lm_head.weight.float()
        if m == "dory":
            lh = self.R.model.lm_head
            self.scale = (lh.logit_scale.float() * lh.logit_scale_factor)
        else:
            self.scale = None

    def fwd(self, ids, P, sites=(), chunk=CHUNK, cache=None, loop=False):
        if cache is None:
            self.cap.set_sites(sites)
        return self.R.forward(ids, P, chunk=chunk, cache=cache, loop=loop)

    def logp(self, h):
        return self.R.logp(h.float())

    def z(self, h):
        """pre-softmax logits in fp32 (Dory: incl. per-token scale)."""
        z = F.linear(h.float(), self.W)
        return z * self.scale if self.scale is not None else z

    def final_norm(self, x):
        """native final norm without firing Runner hooks (lens readout of an intermediate residual)."""
        return self.R.loc["final_norm"].forward(x.to(self.dtype)).float()


def emitted_metrics(lp, nxt):
    p = lp.exp()
    ent = -(p * lp).nan_to_num().sum(1)
    return lp.gather(1, nxt[:, None])[:, 0], ent, lp.argmax(1)


# ----------------------------------------------------------------------------------------------------------- gate
def gate_traces(m, n):
    if m == "ouro":
        T = [t for t in load_jsonl(f"{MAN}/j0_traces_ouro.jsonl") if t["role"] == "main"]
    else:
        T = [t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if j0_subset(t["qid"]) and t["role"] == "main"]
    T.sort(key=lambda t: len(t["prompt_ids"]) + len(t["ids"]))
    n = min(n, len(T))
    return [T[int(i * (len(T) - 1) / max(1, n - 1))] for i in range(n)] if n else []


@torch.no_grad()
def run_gate(M, a):
    m, R = M.m, M.R
    S, D = SD[m]
    depths = list(DEPTHS_ALL[m])
    T = gate_traces(m, a.n_gate)
    srv = {}
    for P in (S, D):
        for r in load_jsonl(f"{OUTJ}/j1s/{m}_r{P}/index.jsonl") if m != "ouro" else []:
            srv[(P, r["qid"], r["writer"], r["seed"], r["role"])] = f"{OUTJ}/j1s/{m}_r{P}/{r['file']}"
    ref = None
    if m == "ouro":
        import ouro_hf
        ref, _ = ouro_hf.load(D, attn="sdpa", dtype=torch.bfloat16)
    mid = (M.core[0] + M.core[1] - 1) // 2
    res = {P: {k: [] for k in ("err", "greedy", "hook_vs_unhooked", "rerun", "recon", "future_state", "future_out",
                               "identity_patch", "oneshot_lp", "oneshot_js", "incr_js", "incr_state_rel", "restore",
                               "lens")} for P in depths}
    t0 = time.time()
    for ti, t in enumerate(T):
        ids = t["prompt_ids"] + t["ids"]
        n0 = len(t["prompt_ids"])
        if len(ids) > MAXLEN:
            continue
        sites = [s["pos"] for s in select_sites(R.tok, ids, n0, t["qid"], t["writer"])]
        for P in depths:
            r = res[P]
            H1, cache, _ = M.fwd(ids, P, sites)
            buf1 = {k: v.clone() for k, v in M.cap.buf.items()}
            lp1, am1 = R.lp_tokens(H1, ids, n0)
            # trusted runtime
            sp = "ref" if ref is not None else srv.get((P, t["qid"], t["writer"], t["seed"], t["role"]))
            if sp:
                z = ouro_reference(ref, ids, n0, P) if ref is not None else np.load(sp)
                e = (lp1.float() - torch.as_tensor(z["lp"].astype(np.float32), device=lp1.device)).abs()
                r["err"] += e.cpu().tolist()
                top = z["top_ids"][:, 0]
                ok = top >= 0
                r["greedy"] += (am1.cpu().numpy()[ok] == top[ok]).tolist()
            # reconstruction
            w, _ = M.cap.reconstruct(M.rates)
            r["recon"].append(w)
            # hooked vs unhooked (bitwise) and same-path rerun
            M.cap.remove()
            H0, _, _ = R.forward(ids, P)
            M.cap._install()
            r["hook_vs_unhooked"].append(float((H0.float() - H1.float()).abs().max()))
            H2, _, _ = M.fwd(ids, P, sites)
            r["rerun"].append(float((H2.float() - H1.float()).abs().max()))
            # causal mask: perturb the last 8 tokens; every captured state at sites < len-8 must be unchanged
            if len(ids) - n0 > 24:
                alt = ids[:-8] + [(x + 7) % 1000 + 100 for x in ids[-8:]]
                early = [s for s in sites if s < len(ids) - 8]
                Ha, _, _ = M.fwd(alt, P, early)
                d = 0.0
                idx = torch.as_tensor([sites.index(s) for s in early], device=H1.device)
                for k, v in M.cap.buf.items():
                    d = max(d, float((v - buf1[k][idx]).abs().max()))
                r["future_state"].append(d)
                r["future_out"].append(float((Ha[:-8].float() - H1[:-8].float()).abs().max()))
            # identity branch patch at the middle core layer, last pass, at a site (replace with itself)
            if sites:
                j = sites[len(sites) // 2]
                M.cap.patches = [dict(layer=mid, **{"pass": P}, name="attn_branch", pos=j, fn=lambda o: o.clone()),
                                 dict(layer=mid, **{"pass": P}, name="mlp_branch", pos=j, fn=lambda o: o.clone())]
                Hp, _, _ = M.fwd(ids, P, sites)
                applied = sum(q.get("applied", 0) for q in M.cap.patches)
                M.cap.patches = []
                r["identity_patch"].append(float((Hp.float() - H1.float()).abs().max()) if applied == 2 else float("nan"))
            # one-shot vs chunked
            if len(ids) <= 8192:
                Ho, _, _ = M.fwd(ids, P, sites, chunk=len(ids))
                lpo, _ = R.lp_tokens(Ho, ids, n0)
                r["oneshot_lp"].append(float((lpo - lp1).abs().max()))
                q0 = n0 + (len(ids) - n0) // 2
                r["oneshot_js"].append(float(_js(M.logp(Ho[q0:q0 + 64]), M.logp(H1[q0:q0 + 64])).max()))
                del Ho
            # incremental decode of the last 8 tokens vs chunked (+ captured state at the last position: index shift)
            if not (m == "ouro" and len(ids) > 4096):
                k = 8
                Hp, c2, _ = M.fwd(ids[:-k], P, [])
                snap = copy.deepcopy(c2)
                M.cap.set_sites([len(ids) - 1])
                inc = []
                for jj in range(len(ids) - k, len(ids)):
                    Hj, c2, _ = R.forward(ids[jj:jj + 1], P, cache=c2)
                    inc.append(Hj[-1])
                bufi = {kk: v.clone() for kk, v in M.cap.buf.items()}
                Li, Lc = M.logp(torch.stack(inc)), M.logp(H1[-k:])
                r["incr_js"].append(float(_js(Li, Lc).max()))
                M.fwd(ids, P, [len(ids) - 1])
                rel = 0.0
                for kk, v in bufi.items():
                    w_ = M.cap.buf[kk]
                    rel = max(rel, float((v - w_).norm() / w_.norm().clamp_min(1e-12)))
                r["incr_state_rel"].append(rel)
                c3 = copy.deepcopy(snap)
                M.cap.set_sites([])
                Hr, _, _ = R.forward(ids[len(ids) - k:len(ids) - k + 1], P, cache=c3)
                r["restore"].append(float((M.logp(Hr[-1:]) - Li[:1]).abs().max()))
                del snap, c2, c3
            del H1, H2, cache
            torch.cuda.empty_cache()
        if (ti + 1) % 10 == 0:
            print(f"[m gate {m}] {ti + 1}/{len(T)} {(time.time() - t0) / 60:.1f}m", flush=True)
    out = dict(model=m, dtype=str(M.dtype), n_traces=len(T), gpu=torch.cuda.get_device_name(),
               reference="official Ouro forward (bf16, uncached)" if m == "ouro" else "serving runtime teacher-forced log-probs (j1s)",
               gpu_hours=(time.time() - t0) / 3600)
    for P, r in res.items():
        e, g = np.asarray(r["err"]), np.asarray(r["greedy"])
        mx = lambda v: float(np.nanmax(v)) if len(v) else None
        o = dict(n_positions=int(len(e)), greedy_agreement=float(g.mean()) if len(g) else None,
                 lp_err_median=float(np.median(e)) if len(e) else None, lp_err_p95=float(np.percentile(e, 95)) if len(e) else None,
                 lp_err_p99=float(np.percentile(e, 99)) if len(e) else None, lp_err_max=mx(e),
                 hook_vs_unhooked_max=mx(r["hook_vs_unhooked"]), rerun_max=mx(r["rerun"]), recon_rel_max=mx(r["recon"]),
                 future_state_max=mx(r["future_state"]), future_out_max=mx(r["future_out"]),
                 identity_patch_max=mx(r["identity_patch"]), oneshot_lp_max=mx(r["oneshot_lp"]), oneshot_js_max=mx(r["oneshot_js"]),
                 incremental_js_max=mx(r["incr_js"]), incremental_state_rel_max=mx(r["incr_state_rel"]), restore_max=mx(r["restore"]))
        has_ref = o["greedy_agreement"] is not None
        o["reference_available"] = has_ref
        o["gate_pass"] = bool((not has_ref or (o["greedy_agreement"] >= .99 and o["lp_err_median"] <= .02))
                              and (o["hook_vs_unhooked_max"] or 0) == 0 and (o["future_state_max"] or 0) == 0
                              and (o["identity_patch_max"] or 0) == 0 and (o["recon_rel_max"] or 0) < 1e-4)
        out[str(P)] = o
    out["gate_pass"] = all(out[str(P)]["gate_pass"] for P in depths) and any(out[str(P)]["reference_available"] for P in depths)
    os.makedirs(f"{OUTM}/gate", exist_ok=True)
    tag = "" if a.n_gate >= 100 else f"_pilot{a.n_gate}"
    json.dump(out, open(f"{OUTM}/gate/{m}{tag}.json", "w"), indent=1)
    print(json.dumps(out, indent=1)[:4000])
    return 0


# -------------------------------------------------------------------------------------------------------- capture
def sel_layers(core):
    s, e = core
    n = e - s
    return sorted({s, s + round((n - 1) * .25), s + round((n - 1) * .5), s + round((n - 1) * .75), e - 1})


def cosd(a, b):
    return 1 - (a * b).sum(-1) / (a.norm(dim=-1) * b.norm(dim=-1)).clamp_min(1e-12)


def m3_decomp(M, zS_h, zD_h, lpS, lpD, freq_rank, Ks=(5, 20, 100), gen=None):
    """M3 at the final normalized state, per site. a,b = shallow (S) top-1 and runner-up (fixed).
    Exact: Δgap = (e_a - e_b) . Δz with effective head rows e_i (Dory: s_i W_i). Subspace energy of Δz = zD - zS
    (state space) on centered shallow top-K effective rows (orthonormal SVD basis, numerical rank r), vs equal-rank
    random and frequency-matched subspaces; projected-only / complement-only full-vocabulary logit replay JS."""
    W = M.W if M.scale is None else M.W * M.scale[:, None]
    dz = (zD_h - zS_h).float()
    zs = M.z(zS_h)
    zd = M.z(zD_h)
    t2 = zs.topk(2, dim=1).indices
    a_, b_ = t2[:, 0], t2[:, 1]
    gap = lambda z: z.gather(1, a_[:, None])[:, 0] - z.gather(1, b_[:, None])[:, 0]
    actual = gap(zd) - gap(zs)
    pred = ((W[a_] - W[b_]) * dz).sum(1)
    out = dict(m3_gap_actual=actual, m3_gap_dot=pred, m3_gap_recon_err=(actual - pred).abs(), m3_dz_norm=dz.norm(dim=1))
    topK = zs.topk(max(Ks), dim=1).indices
    d = dz.shape[1]
    for K in Ks:
        Ep, Er, Ef, rk, Jp, Jc = [], [], [], [], [], []
        for i in range(dz.shape[0]):
            rows = W[topK[i, :K]]
            rows = rows - rows.mean(0, keepdim=True)
            U, Sv, Vh = torch.linalg.svd(rows, full_matrices=False)
            r = int((Sv > Sv.max() * 1e-6 * max(rows.shape)).sum()) if len(Sv) else 0
            Q = Vh[:r].T  # [d, r] orthonormal basis of the row space
            x = dz[i]
            nx = x.norm().clamp_min(1e-12)
            xp = Q @ (Q.T @ x)
            Ep.append(float(xp.norm() ** 2 / nx ** 2))
            G = torch.randn(d, max(r, 1), device=x.device, generator=gen)
            Qr, _ = torch.linalg.qr(G)
            Er.append(float((Qr.T @ x).norm() ** 2 / nx ** 2) if r else 0.0)
            # frequency-matched: tokens with the nearest frequency rank to each top-K token, excluding the top-K
            fr = freq_rank[topK[i, :K]]
            alt = torch.clamp(fr + K + 1, max=len(freq_rank) - 1)
            ids_f = torch.argsort(freq_rank)[alt]
            rf = W[ids_f] - W[ids_f].mean(0, keepdim=True)
            _, Sf, Vf = torch.linalg.svd(rf, full_matrices=False)
            Qf = Vf[:r].T
            Ef.append(float((Qf.T @ x).norm() ** 2 / nx ** 2) if r else 0.0)
            rk.append(r)
            if K == 20:
                zp = M.z(zS_h[i:i + 1] + xp[None].to(zS_h.dtype))
                zc = M.z(zS_h[i:i + 1] + (x - xp)[None].to(zS_h.dtype))
                lpp, lpc = F.log_softmax(zp, -1), F.log_softmax(zc, -1)
                Jp.append(float(_js(lpp, lpD[i:i + 1])))
                Jc.append(float(_js(lpc, lpD[i:i + 1])))
        out[f"m3_energy_top{K}"] = torch.tensor(Ep)
        out[f"m3_energy_rand{K}"] = torch.tensor(Er)
        out[f"m3_energy_freq{K}"] = torch.tensor(Ef)
        out[f"m3_rank{K}"] = torch.tensor(rk)
        if K == 20:
            out["m3_replay_proj_js_to_D"] = torch.tensor(Jp)
            out["m3_replay_comp_js_to_D"] = torch.tensor(Jc)
    out["m3_js_SD"] = _js(lpS, lpD)
    return out


@torch.no_grad()
def capture_trace(M, t, row, freq_rank, gen):
    m, R = M.m, M.R
    S, D = SD[m]
    ids = t["prompt_ids"] + t["ids"]
    n0 = len(t["prompt_ids"])
    st = select_sites(R.tok, ids, n0, t["qid"], t["writer"])
    sites = [s["pos"] for s in st]
    dev = M.R.model.device
    jx = torch.as_tensor(sites, device=dev)
    nxt = torch.as_tensor([ids[j + 1] for j in sites], device=dev)
    sv = {}
    # native depth readouts at the sites (each validated depth, fresh state)
    final = {}
    for P in DEPTHS_ALL[m]:
        if P == D:
            continue
        H, _, _ = M.fwd(ids, P, [])
        final[P] = H[jx].float()
    H, _, _ = M.fwd(ids, D, sites)
    final[D] = H[jx].float()
    buf = M.cap.buf
    lp = {P: M.logp(final[P]) for P in final}
    for P in sorted(final):
        g, ent, top = emitted_metrics(lp[P], nxt)
        stop = lp[P].exp()[:, torch.as_tensor(R.stop_ids, device=dev)].sum(1)
        sv[f"rd_lp_d{P}"], sv[f"rd_ent_d{P}"], sv[f"rd_top1_d{P}"], sv[f"rd_stop_d{P}"] = g, ent, top, stop
    dps = sorted(final)
    for a_, b_ in list(zip(dps[:-1], dps[1:])) + ([(S, D)] if (S, D) not in zip(dps[:-1], dps[1:]) else []):
        sv[f"rd_js_d{a_}d{b_}"] = _js(lp[a_], lp[b_])
        sv[f"rd_flip_d{a_}d{b_}"] = (sv[f"rd_top1_d{a_}"] != sv[f"rd_top1_d{b_}"]).float()
        sv[f"rd_dlp_d{a_}d{b_}"] = sv[f"rd_lp_d{b_}"] - sv[f"rd_lp_d{a_}"]
    # M1 layer x pass map (D run) at every layer and pass
    s_, e_ = M.core
    L = len(M.layers)
    mp = {k: np.full((L, D, len(sites)), np.nan, np.float32) for k in
          ("rms_out", "rel_attn_upd", "rel_mlp_upd", "rel_layer_upd", "attn_branch_norm", "mlp_branch_norm",
           "cos_attn_upd_resid", "cos_mlp_upd_resid", "cosd_adj", "rell2_adj", "cosd_end1", "cos_attn_upd_prevpass",
           "cos_mlp_upd_prevpass")}
    for li in range(L):
        for p in range(1, (D if s_ <= li < e_ else 1) + 1):
            g = lambda nm: buf[(li, p, nm)]
            rin, hm, out_, ab, mb = g("resid_in"), g("h_mid"), g("out"), g("attn_branch"), g("mlp_branch")
            ua, um = hm - rin, out_ - hm
            nin = rin.norm(dim=1).clamp_min(1e-12)
            mp["rms_out"][li, p - 1] = out_.pow(2).mean(1).sqrt().cpu().numpy()
            mp["rel_attn_upd"][li, p - 1] = (ua.norm(dim=1) / nin).cpu().numpy()
            mp["rel_mlp_upd"][li, p - 1] = (um.norm(dim=1) / hm.norm(dim=1).clamp_min(1e-12)).cpu().numpy()
            mp["rel_layer_upd"][li, p - 1] = ((out_ - rin).norm(dim=1) / nin).cpu().numpy()
            mp["attn_branch_norm"][li, p - 1] = ab.norm(dim=1).cpu().numpy()
            mp["mlp_branch_norm"][li, p - 1] = mb.norm(dim=1).cpu().numpy()
            mp["cos_attn_upd_resid"][li, p - 1] = (1 - cosd(ua, rin)).cpu().numpy()
            mp["cos_mlp_upd_resid"][li, p - 1] = (1 - cosd(um, hm)).cpu().numpy()
            if p > 1:
                prev = buf[(li, p - 1, "out")]
                mp["cosd_adj"][li, p - 1] = cosd(out_, prev).cpu().numpy()
                mp["rell2_adj"][li, p - 1] = ((out_ - prev).norm(dim=1) / prev.norm(dim=1).clamp_min(1e-12)).cpu().numpy()
                mp["cosd_end1"][li, p - 1] = cosd(out_, buf[(li, 1, "out")]).cpu().numpy()
                pua = buf[(li, p - 1, "h_mid")] - buf[(li, p - 1, "resid_in")]
                pum = buf[(li, p - 1, "out")] - buf[(li, p - 1, "h_mid")]
                mp["cos_attn_upd_prevpass"][li, p - 1] = (1 - cosd(ua, pua)).cpu().numpy()
                mp["cos_mlp_upd_prevpass"][li, p - 1] = (1 - cosd(um, pum)).cpu().numpy()
    # M2 across-pass update geometry at matched coordinates (layer, site): h_r = out of layer at pass r
    m2 = {}
    if D >= 3:
        nU = D - 1
        for nm in ("cos_succ", "cos_nonadj", "norm_ratio", "proj_on_net", "below_noise"):
            m2[nm] = np.full((L, nU, len(sites)), np.nan, np.float32)
        m2["net_over_path"] = np.full((L, len(sites)), np.nan, np.float32)
        m2["cos_succ_indep_site"] = np.full((L, nU, len(sites)), np.nan, np.float32)
        perm = torch.roll(torch.arange(len(sites)), 1).to(dev)
        for li in range(s_, e_):
            Hs = [buf[(li, p, "out")] for p in range(1, D + 1)]
            U = [Hs[r] - Hs[r - 1] for r in range(1, D)]
            net = Hs[-1] - Hs[0]
            path = sum(u.norm(dim=1) for u in U)
            m2["net_over_path"][li] = (net.norm(dim=1) / path.clamp_min(1e-12)).cpu().numpy()
            nd = net / net.norm(dim=1, keepdim=True).clamp_min(1e-12)
            for r, u in enumerate(U):
                m2["below_noise"][li, r] = (u.norm(dim=1) / Hs[r].norm(dim=1).clamp_min(1e-12) < NOISE_REL).cpu().numpy()
                m2["proj_on_net"][li, r] = ((u * nd).sum(1) / u.norm(dim=1).clamp_min(1e-12)).cpu().numpy()
                if r + 1 < len(U):
                    m2["cos_succ"][li, r] = (1 - cosd(u, U[r + 1])).cpu().numpy()
                    m2["norm_ratio"][li, r] = (U[r + 1].norm(dim=1) / u.norm(dim=1).clamp_min(1e-12)).cpu().numpy()
                    m2["cos_succ_indep_site"][li, r] = (1 - cosd(u, U[r + 1][perm])).cpu().numpy()
                if r + 2 < len(U):  # nonoverlapping updates (no shared endpoint)
                    m2["cos_nonadj"][li, r] = (1 - cosd(u, U[r + 2])).cpu().numpy()
    # M4 raw logit lens: native final norm + head on the residual after layer quartiles at every pass of the D run,
    # vs the true readout (native depth-p run with the coda recomputed over the whole prefix)
    lens = {}
    for li in sel_layers(M.core):
        for p in range(1, D + 1):
            if (li, p, "out") not in buf:
                continue
            lpl = M.logp(M.final_norm(buf[(li, p, "out")]))
            g, ent, top = emitted_metrics(lpl, nxt)
            lens[f"lens_lp_L{li}_p{p}"] = g.cpu().numpy()
            lens[f"lens_js_to_D_L{li}_p{p}"] = _js(lpl, lp[D]).cpu().numpy()
            lens[f"lens_top1agree_D_L{li}_p{p}"] = (top == sv[f"rd_top1_d{D}"]).float().cpu().numpy()
    # M3 output-space decomposition S -> D at the final normalized state
    m3 = m3_decomp(M, final[S], final[D], lp[S], lp[D], freq_rank, gen=gen)
    save = {k: v.float().cpu().numpy() if torch.is_tensor(v) else v for k, v in {**sv, **m3}.items()}
    save.update({f"map_{k}": v for k, v in mp.items()})
    save.update({f"m2_{k}": v for k, v in m2.items()})
    save.update(lens)
    save["site_pos"] = np.asarray(sites, np.int32)
    save["site_rel"] = np.asarray([(j - n0) / max(1, len(ids) - n0) for j in sites], np.float32)
    save["site_p_incl"] = np.asarray([s["p_incl"] for s in st], np.float32)
    save["site_uniform"] = np.asarray([s["uniform"] for s in st], bool)
    save["site_event"] = np.asarray([s["event"] for s in st], bool)
    save["site_cur_class"] = np.asarray([CLASSES.index(s["cur_class"]) if s["cur_class"] in CLASSES else -1 for s in st], np.int8)
    save["site_next_class"] = np.asarray([CLASSES.index(s["next_class"]) for s in st], np.int8)
    save["next_tok"] = nxt.cpu().numpy().astype(np.int32)
    recon, _ = M.cap.reconstruct(M.rates)
    vec = None
    if row["full_vectors"]:
        fsel = sorted(range(len(sites)), key=lambda i: h256("phase_m_full_sites", t["qid"], t["writer"], sites[i]))[:N_FULL_SITES]
        fi = torch.as_tensor(sorted(fsel), device=dev)
        vec = {"site_idx": fi.cpu().numpy().astype(np.int16)}
        for li in sel_layers(M.core):
            for p in range(1, D + 1):
                for nm in ("out", "attn_branch", "mlp_branch", "resid_in"):
                    if (li, p, nm) in buf:
                        vec[f"v_{nm}_L{li}_p{p}"] = buf[(li, p, nm)][fi].half().cpu().numpy()
        for P in final:
            vec[f"v_final_d{P}"] = final[P][fi].half().cpu().numpy()
    return save, vec, recon


def freq_ranks(m, V, dev):
    """token frequency rank (0 = most frequent) from emitted tokens of the M1 panel traces (frequency proxy)."""
    cnt = np.zeros(V, np.int64)
    for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl"):
        np.add.at(cnt, np.asarray([x for x in t["ids"] if x < V], np.int64), 1)
    order = np.argsort(-cnt, kind="stable")
    rk = np.empty(V, np.int64)
    rk[order] = np.arange(V)
    return torch.as_tensor(rk, device=dev)


@torch.no_grad()
def run_capture(M, a):
    m = M.m
    outd = f"{OUTM}/m1/{m}"
    os.makedirs(outd, exist_ok=True)
    os.makedirs(f"{outd}_vec", exist_ok=True)
    path = f"{outd}/index.jsonl"
    done = done_keys(path)
    panel = load_jsonl(f"{OUTM}/manifest/m1_panel_{m}.jsonl")
    trs = {(t["qid"], t["writer"]): t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main"}
    if a.shard:
        i, n = map(int, a.shard.split("/"))
        panel = [r for k, r in enumerate(panel) if k % n == i]
    if a.limit:
        panel = panel[:a.limit]
    freq = freq_ranks(m, M.W.shape[0], M.R.model.device)
    gen = torch.Generator(device=M.R.model.device)
    t0, nf, nom = time.time(), 0, 0
    for r in panel:
        k = mkey(task="m1", model=m, dataset=r["dataset"], qid=r["qid"], writer=r["writer"], seed=r["seed"])
        if k in done:
            continue
        t = trs[(r["qid"], r["writer"])]
        n = len(t["prompt_ids"]) + len(t["ids"])
        if n > MAXLEN:
            append(path, dict(key=k, model=m, qid=r["qid"], writer=r["writer"], omitted="too_long", n=n))
            nom += 1
            continue
        gen.manual_seed(int(h256("phase_m_rand", r["qid"], r["writer"])[:8], 16))
        t1 = time.time()
        for att in range(3):
            try:
                save, vec, recon = capture_trace(M, t, r, freq, gen)
                break
            except torch.OutOfMemoryError:
                torch.cuda.empty_cache()
                save = None
        if save is None:
            nf += 1
            append(path, dict(key=k, model=m, qid=r["qid"], writer=r["writer"], failed="oom", n=n))
            continue
        tmp = f"{outd}/{k}.tmp.npz"
        np.savez_compressed(tmp, **save)
        os.replace(tmp, f"{outd}/{k}.npz")
        if vec is not None:
            np.savez_compressed(f"{outd}_vec/{k}.tmp.npz", **vec)
            os.replace(f"{outd}_vec/{k}.tmp.npz", f"{outd}_vec/{k}.npz")
        append(path, dict(key=k, cfg=CFGM, model=m, qid=r["qid"], dataset=r["dataset"], kind=r["kind"], split=r["split"],
                          writer=r["writer"], seed=r["seed"], n_prompt=len(t["prompt_ids"]), n=n, correct=t.get("correct"),
                          capped=t.get("capped"), full_vectors=vec is not None, recon_rel_max=recon, sec=round(time.time() - t1, 2)))
    print(f"[m1 {m}] done failed={nf} omitted={nom} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return nf


# ------------------------------------------------------------------------------------------------------------- M6
def m6_items(m, n=200):
    """200 dev panel items (D writer trace), hash order; event = first site whose NEXT token starts a step after the
    first 64 reasoning tokens; ordinary match = nearest position with an ordinary next token (>=16 tokens away).
    Fixed before any outcome is read; layer = middle core layer (round down), pass = last (fixed, never chosen)."""
    S, D = SD[m]
    panel = [r for r in load_jsonl(f"{OUTM}/manifest/m1_panel_{m}.jsonl") if r["split"] == "dev" and r["writer"] == D]
    return sorted(panel, key=lambda r: h256("phase_m_m6", r["qid"]))[:n]


@torch.no_grad()
def run_m6(M, a):
    m, R = M.m, M.R
    S, D = SD[m]
    path = f"{OUTM}/m6/{m}.jsonl"
    os.makedirs(f"{OUTM}/m6", exist_ok=True)
    done = done_keys(path)
    trs = {(t["qid"], t["writer"]): t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main"}
    mid = (M.core[0] + M.core[1] - 1) // 2
    items = m6_items(m, a.limit or 200)
    gen = torch.Generator(device=R.model.device)
    for r in items:
        k = mkey(task="m6", model=m, dataset=r["dataset"], qid=r["qid"], writer=D, seed=r["seed"])
        if k in done:
            continue
        t = trs[(r["qid"], D)]
        ids = t["prompt_ids"] + t["ids"]
        n0 = len(t["prompt_ids"])
        pieces = [R.tok.decode([x], skip_special_tokens=False) for x in t["ids"]]
        cls = [tok_class(pieces, i, len(pieces)) for i in range(len(pieces))]
        ev = next((n0 + i - 1 for i in range(65, len(pieces) - 40) if cls[i] == "step_start"), None)
        if ev is None:
            append(path, dict(key=k, model=m, qid=r["qid"], eligible=False, reason="no_step_start_event"))
            continue
        ords = [n0 + i - 1 for i in range(1, len(pieces) - 40) if cls[i] == "ordinary" and abs(n0 + i - 1 - ev) >= 16]
        if not ords:
            append(path, dict(key=k, model=m, qid=r["qid"], eligible=False, reason="no_ordinary_match"))
            continue
        od = min(ords, key=lambda j: abs(j - ev))
        end = min(len(ids), max(ev, od) + 34)
        x = ids[:end]
        gen.manual_seed(int(h256("phase_m_m6_rand", r["qid"])[:8], 16))
        rows = []
        for site_kind, j in (("event", ev), ("ordinary", od)):
            Hn, _, _ = M.fwd(x, D, [j])
            b = M.cap.buf
            first = {nm: b[(mid, 1, nm)][0].clone() for nm in ("attn_branch", "mlp_branch")}
            late = {nm: b[(mid, D, nm)][0].clone() for nm in ("attn_branch", "mlp_branch")}
            lpn = M.logp(Hn[j:j + 33])
            fut = torch.as_tensor(x[j + 1:j + 34], device=Hn.device)
            nll_n = -lpn[:len(fut)].gather(1, fut[:, None])[:, 0]
            arms = {"identity": {nm: late[nm] for nm in late}, "attn": {"attn_branch": first["attn_branch"]},
                    "mlp": {"mlp_branch": first["mlp_branch"]}, "both": dict(first)}
            for nm in ("attn_branch", "mlp_branch"):  # norm-matched random replacement displacement (both branches)
                dlt = first[nm] - late[nm]
                rv = torch.randn(dlt.shape, device=dlt.device, generator=gen)
                arms.setdefault("random", {})[nm] = late[nm] + rv / rv.norm() * dlt.norm()
            for arm, rep in arms.items():
                M.cap.patches = [dict(layer=mid, **{"pass": D}, name=nm, pos=j, vec=v) for nm, v in rep.items()]
                Hp, _, _ = M.fwd(x, D, [])
                ok = sum(q.get("applied", 0) for q in M.cap.patches) == len(rep)
                M.cap.patches = []
                lpp = M.logp(Hp[j:j + 33])
                nll_p = -lpp[:len(fut)].gather(1, fut[:, None])[:, 0]
                js = _js(lpp[:len(fut)], lpn[:len(fut)])
                tg = int(fut[0])
                srt = lpn[0].clone()
                srt[tg] = -1e30
                foil = int(srt.argmax())
                rows.append(dict(site=site_kind, arm=arm, applied=ok, d_nll_immediate=float(nll_p[0] - nll_n[0]),
                                 d_nll_next32=float((nll_p[1:] - nll_n[1:]).mean()) if len(fut) > 1 else None,
                                 js_immediate=float(js[0]), js_next32=float(js[1:].mean()) if len(fut) > 1 else None,
                                 flip=bool(lpp[0].argmax() != lpn[0].argmax()),
                                 d_margin=float((lpp[0, tg] - lpp[0, foil]) - (lpn[0, tg] - lpn[0, foil])),
                                 repl_norm={nm: float((v - late[nm]).norm()) for nm, v in rep.items()}))
        append(path, dict(key=k, cfg=CFGM, model=m, qid=r["qid"], dataset=r["dataset"], kind=r["kind"], eligible=True,
                          layer=mid, **{"pass": D}, event_pos=ev, ordinary_pos=od, n_prompt=n0, rows=rows))
    return 0


# ------------------------------------------------------------------------------------------------------- M4 (MC)
M4_CUTS = (0, 128, 512, 1024)
_MENTION = None


def visible_answer(text, letters):
    """an explicit answer letter already written in the reasoning prefix (literal mention), else None."""
    import re
    global _MENTION
    if _MENTION is None:
        _MENTION = re.compile(r"(?:answer|option|choice)\s*(?:is|:|would be|should be)?\s*\(?([A-J])\)?\b|\\boxed\{\s*([A-J])", re.I)
    hits = [a or b for a, b in _MENTION.findall(text)]
    hits = [h.upper() for h in hits if h.upper() in letters]
    return hits[-1] if hits else None


@torch.no_grad()
def run_m4mc(M, a):
    """natural MC panel traces (both writers): at 0/128/512/1024 reasoning tokens append the native close + answer cue
    and read the label distribution at every validated native depth (true readout, whole prefix recomputed) and with
    the raw lens at core-layer quartiles of the D run. Censored when the trace has fewer reasoning tokens."""
    from jkl_kv import label_ids
    m, R = M.m, M.R
    S, D = SD[m]
    L = label_ids(R.tok, m)
    path = f"{OUTM}/m4/{m}_mc.jsonl"
    os.makedirs(f"{OUTM}/m4", exist_ok=True)
    done = done_keys(path)
    items = {r["qid"]: r for r in load_jsonl(f"{OUTJ}/manifest/discovery_{m}.jsonl")}
    trs = {(t["qid"], t["writer"]): t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] == "main"}
    panel = [r for r in load_jsonl(f"{OUTM}/manifest/m1_panel_{m}.jsonl") if r["kind"] == "natural"]
    if a.limit:
        panel = panel[:a.limit]
    lays = sel_layers(M.core)
    for r in panel:
        k = mkey(task="m4mc", model=m, dataset=r["dataset"], qid=r["qid"], writer=r["writer"], seed=r["seed"])
        if k in done:
            continue
        t, it = trs[(r["qid"], r["writer"])], items[r["qid"]]
        nopt = int(it.get("n_options") or 4)
        letters = list(LETTERS[:nopt])
        lab = torch.as_tensor([L["ids"][x] for x in letters], device=R.model.device)
        nh = t["n_header"]
        cuts = []
        for c in M4_CUTS:
            if c > t["n_reason"]:
                cuts.append(dict(cut=c, censored=True))
                continue
            pre = t["prompt_ids"] + t["ids"][:nh + c]
            txt = R.tok.decode(t["ids"][nh:nh + c], skip_special_tokens=False) if c else ""
            x = pre + L["prefix"]
            j = len(x) - 1
            rec = dict(cut=c, censored=False, visible=visible_answer(txt, letters), remaining=int(t["n_reason"] - c))
            for P in DEPTHS_ALL[m]:
                H, _, _ = M.fwd(x, P, [j] if P == D else [])
                lp = F.log_softmax(M.z(H[j:j + 1])[0, lab], -1)
                rec[f"p_gold_d{P}"] = float(lp[letters.index(it["gold"])].exp()) if it["gold"] in letters else None
                rec[f"pred_d{P}"] = letters[int(lp.argmax())]
                if P == D:
                    for li in lays:
                        for p in range(1, D + 1):
                            if (li, p, "out") in M.cap.buf:
                                ll = F.log_softmax(M.z(M.final_norm(M.cap.buf[(li, p, "out")]))[0, lab], -1)
                                rec[f"lens_pred_L{li}_p{p}"] = letters[int(ll.argmax())]
            cuts.append(rec)
        append(path, dict(key=k, cfg=CFGM, model=m, qid=r["qid"], dataset=r["dataset"], split=r["split"], writer=r["writer"],
                          gold=it["gold"], n_options=nopt, n_reason=t["n_reason"], correct=t.get("correct"), cuts=cuts))
    return 0


LETTERS = "ABCDEFGHIJ"


def main():
    torch.set_grad_enabled(False)
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True, choices=("gate", "capture", "m6", "m4mc"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n_gate", type=int, default=100)
    ap.add_argument("--shard", default="")
    a = ap.parse_args()
    if a.model == "tml":
        tb = f"{OUTM}/manifest/tml_backend.json"
        ok = os.path.exists(tb) and json.load(open(tb)).get("gate_pass")
        if not ok:
            print("[m] TML backend not validated (lane B): TML runs are diagnostic only; hook map not implemented", flush=True)
            raise SystemExit(4)
    if a.task in ("capture", "m6", "m4mc") and not os.environ.get("M_ALLOW_UNGATED"):
        g = f"{OUTM}/gate/{a.model}.json"
        if not (os.path.exists(g) and json.load(open(g)).get("gate_pass")):
            print(f"[m] {a.model}: Phase M hook gate missing or failed ({g}); capture refused (diagnostic only)", flush=True)
            raise SystemExit(5)
    M = MRunner(a.model)
    rc = {"gate": run_gate, "capture": run_capture, "m6": run_m6, "m4mc": run_m4mc}[a.task](M, a)
    raise SystemExit(3 if rc else 0)


if __name__ == "__main__":
    main()
