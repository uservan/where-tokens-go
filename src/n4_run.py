"""Phase N lane D, N4 GPU engine: is the shallow top-K output concentration specific to recurrence?

For every frozen panel text (src/n4_panel.py) and model, teacher-forced on identical text content, at the frozen common
word/line-boundary sites (state at j predicts the token at the boundary) and at the previous position j-1:
  pairs X -> Y of normalized final-space states (both through the model's own final norm and head):
    recurrent  native depth pairs (S->D and adjacent), every depth a fresh whole-prefix forward (Phase M fp32 path);
               within-loop layer pairs of the D run: residual after 50/75/90 % of the unrolled layer calls -> final
               (raw lens, final norm + head; descriptive, not compute-equivalent)
    dense      residual after 50/75/90 % of the blocks -> final (same final norm + head)
    both       within-depth same-model perturbation controls: clean final -> final with isotropic noise of relative
               norm 0.05 / 0.2 added to every reasoning position at the 50 % layer call (seeded per text)
  per pair, site, K in 5/20/100 and subspace type (top = shallow top-K centred head rows; rand = equal-rank random;
  freq = frequency-matched tokens; ent = top-K of an entropy-matched unrelated site (other item, same model and pair);
  lab = label-shuffled (K random vocabulary tokens); fixed = fixed dev vocabulary subset; prev = shallow top-K of the
  previous position; deep = Y's own top-K, outcome-selected diagnostic):
    energy share of dz = Y - X in the subspace, numerical rank, projected-only and complement-only full-vocabulary
    replay JS to Y (exact nats);
  plus JS(X, Y), entropies, top-1 probabilities, flips and the exact gap identity (e_a - e_b) . dz (a, b = X top-2).
--task gate   validation on the first n dev texts: hooked == unhooked (bitwise), zero-noise perturbation == clean,
              future invariance (last 8 tokens replaced, same length: earlier states and taps identical; edit applied
              only after the cut leaves earlier states identical), head identity (recomputed logits vs model logits;
              final tap through the final norm == final state), decomposition identity (proj + comp == dz, full replay
              JS == 0), gap identity. -> outputs/phase_n/n4/gate_{model}.json
--task run    every panel text (resume by key) -> outputs/phase_n/n4/{source}/{model}/{pid}.npz + index.jsonl
  JKL_DTYPE=fp32 PYTHONPATH=src python src/n4_run.py --model qwen3 --task gate --source phase_m_dev
"""
import argparse
import json
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

from n4_common import DENSE_FRACS, KS, MODELS, OUTN, CFGN, append, load_jsonl, sha

OUT = f"{OUTN}/n4"
TYPES = ("top", "rand", "freq", "ent", "lab", "fixed", "prev", "deep")
EPS = (0.05, 0.2)
POOL = 64  # previous items kept for the entropy-matched unrelated-site control


def _js(lp, lq):
    p, q = lp.exp(), lq.exp()
    lm = (0.5 * (p + q)).clamp_min(1e-45).log()
    return (0.5 * ((p * (lp - lm)).nan_to_num().sum(-1) + (q * (lq - lm)).nan_to_num().sum(-1))).clamp_min(0)


def _t(o):
    return o[0] if isinstance(o, tuple) else o


class Tap:
    """Counts decoder-layer calls within one model forward (global unrolled call index g = 0, 1, ...). Captures the
    output of calls in `want` (all positions, fp32 clone) and optionally adds `noise` to the output of call `pcall` at
    positions >= pfrom. Never modifies a tensor otherwise (hooked == unhooked is tested)."""

    def __init__(self, root, layers):
        self.root, self.layers = root, layers
        self.want, self.buf, self.g = set(), {}, 0
        self.pcall, self.pfrom, self.peps, self.pgen = None, None, 0.0, None
        self.applied = 0
        self.h = [root.register_forward_pre_hook(self._pre)] + [L.register_forward_hook(self._post) for L in layers]

    def _pre(self, mod, args):
        self.g = 0

    def _post(self, mod, args, out):
        g = self.g
        self.g += 1
        o = _t(out)
        new = None
        if self.pcall is not None and g == self.pcall:
            x = o.clone()
            seg = x[0, self.pfrom:].float()
            u = torch.randn(seg.shape, generator=self.pgen, device="cpu").to(seg.device)
            u = u / u.norm(dim=-1, keepdim=True).clamp_min(1e-12)
            x[0, self.pfrom:] = (seg + self.peps * seg.norm(dim=-1, keepdim=True) * u).to(x.dtype)
            self.applied += 1
            new = x
        if g in self.want:
            self.buf[g] = (new if new is not None else o)[0].float().clone()
        if new is None:
            return None
        return (new,) + tuple(out[1:]) if isinstance(out, tuple) else new

    def remove(self):
        for h in self.h:
            h.remove()
        self.h = []


class Model:
    def __init__(self, m):
        self.m, self.kind = m, MODELS[m]["kind"]
        dt = torch.float32
        if self.kind == "recurrent":
            import jkl_arch as A
            from jkl_hf import Runner
            from jkl_common import SD, DEPTHS_ALL
            self.R = Runner(m, dtype=dt)
            self.model = self.R.model
            self.layers = list(self.R.loc["layers"])
            self.root = self.R.text
            self.norm = self.R.loc["final_norm"]
            self.S, self.D = SD[m]
            self.depths = list(DEPTHS_ALL[m])
            self.A = A
        else:
            os.environ["USE_HUB_KERNELS"] = "NO"  # plain PyTorch modules for dense models (no hub kernel swaps)
            from transformers import AutoModelForCausalLM
            c = MODELS[m]
            self.model = AutoModelForCausalLM.from_pretrained(c["repo"], revision=c["rev"], dtype=dt,
                                                              attn_implementation="sdpa", device_map="cuda").eval()
            base = self.model.model
            self.layers = list(base.layers)
            self.root = base
            self.norm = base.norm
            self.depths = [1]
            assert getattr(self.model.lm_head, "bias", None) is None
            self._hn = None
            self.norm.register_forward_hook(self._hook_norm)
        W = self.model.lm_head.weight.float()
        if m == "dory":
            lh = self.model.lm_head
            W = W * (lh.logit_scale.float() * lh.logit_scale_factor)[:, None]
        self.Weff = W  # effective head rows: z = Weff h (exact; linear for every model used here)
        self.V = W.shape[0]
        self.tap = Tap(self.root, self.layers)
        self.n_layers = len(self.layers)

    def _hook_norm(self, mod, args, out):
        self._hn = _t(out)

    def n_calls(self, P=None):
        if self.kind == "dense":
            return self.n_layers
        s, e = self.R.loc["core_range"]
        return self.n_layers + (P - 1) * (e - s)

    def frac_call(self, f, P=None):
        return max(0, int(round(f * self.n_calls(P))) - 1)

    @torch.no_grad()
    def forward(self, ids, P=None, logits=False):
        """-> final normalized states [T, d] fp32 (and dense with logits=True: model logits [T, V] fp32)."""
        if self.kind == "recurrent":
            self.tap.g = 0
            H, _, _ = self.R.forward(ids, P, chunk=len(ids) + 1)
            return H.float(), None
        x = torch.as_tensor(ids, device="cuda")[None]
        out = self.model(input_ids=x, use_cache=False, logits_to_keep=0 if logits else 1)
        return self._hn[0].float(), (out.logits[0].float() if logits else None)

    def z(self, h):
        return F.linear(h.float(), self.Weff)

    def lnorm(self, x):
        """native final norm without firing any forward hook (Runner hooks record every final-norm call)."""
        return self.norm.forward(x.to(self.model.dtype)).float()


# --------------------------------------------------------------------------------------------- decomposition
def _basis(rows):
    """rows [n, K, d] -> (Vh [n, K, d], mask [n, K]) orthonormal basis of the centred row space, numerical rank."""
    c = (rows - rows.mean(1, keepdim=True)).double()
    # Gram eigendecomposition (fp64, ascending) on the CPU: batched cusolver syevd failed (INTERNAL_ERROR) on H200
    ev, U = torch.linalg.eigh((c @ c.transpose(1, 2)).cpu())
    ev, U = ev.to(c.device), U.to(c.device)
    S = ev.clamp_min(0).sqrt()
    tol = S.amax(1, keepdim=True) * 1e-6 * max(rows.shape[1], rows.shape[2])
    msk = S > tol
    Vh = (U.transpose(1, 2) @ c) / torch.where(msk, S, torch.ones_like(S))[..., None]
    return Vh.float() * msk[..., None], msk


def decompose(M, hX, hY, lpX, lpY, ids_by_type, gen):
    """hX, hY [n, d] normalized final-space states; ids_by_type: type -> [n, K_max] token ids (or None).
    -> dict of numpy arrays per site."""
    dz = (hY - hX).float()
    nx2 = (dz * dz).sum(1).clamp_min(1e-30)
    out = {}
    zX, zY = M.z(hX), M.z(hY)
    t2 = zX.topk(2, dim=1).indices
    a_, b_ = t2[:, 0], t2[:, 1]
    gap = lambda z: z.gather(1, a_[:, None])[:, 0] - z.gather(1, b_[:, None])[:, 0]
    actual = gap(zY) - gap(zX)
    pred = ((M.Weff[a_] - M.Weff[b_]) * dz).sum(1)
    out["gap_actual"], out["gap_err"] = actual, (actual - pred).abs()
    out["js_XY"] = _js(lpX, lpY)
    pX, pY = lpX.exp(), lpY.exp()
    out["ent_X"] = -(pX * lpX).nan_to_num().sum(1)
    out["ent_Y"] = -(pY * lpY).nan_to_num().sum(1)
    out["p1_X"] = pX.amax(1)
    out["flip"] = (lpX.argmax(1) != lpY.argmax(1)).float()
    out["dz_rel"] = dz.norm(dim=1) / hX.norm(dim=1).clamp_min(1e-12)
    n, d = dz.shape
    rank_top = {}
    for typ in ("top",) + tuple(t for t in TYPES if t != "top"):
        for K in KS:
            if typ == "rand":
                r = rank_top[K]
                G = torch.randn(n, d, K, generator=gen, device=gen.device).to(dz.device)
                Q, _ = torch.linalg.qr(G)  # [n, d, min(d, K)]
                msk = torch.arange(Q.shape[2], device=dz.device)[None] < r[:, None]
                coef = torch.einsum("ndk,nd->nk", Q, dz) * msk
                xp = torch.einsum("ndk,nk->nd", Q, coef)
                rk = r
            else:
                ids = ids_by_type.get(typ)
                if ids is None:
                    continue
                ids = ids[:, :K]
                ok = (ids >= 0).all(1)
                Vh, msk = _basis(M.Weff[ids.clamp_min(0)])
                coef = torch.einsum("nkd,nd->nk", Vh, dz) * msk
                xp = torch.einsum("nkd,nk->nd", Vh, coef)
                rk = msk.sum(1)
                if typ == "top":
                    rank_top[K] = rk
                bad = ~ok
            e = (xp * xp).sum(1) / nx2
            lpp = F.log_softmax(M.z(hX + xp), -1)
            lpc = F.log_softmax(M.z(hX + (dz - xp)), -1)
            jp, jc = _js(lpp, lpY), _js(lpc, lpY)
            if typ != "rand":
                e, jp, jc = [torch.where(bad, torch.full_like(v, float("nan")), v) for v in (e, jp, jc)]
            out[f"E_{typ}{K}"], out[f"R_{typ}{K}"] = e, rk.float()
            out[f"JP_{typ}{K}"], out[f"JC_{typ}{K}"] = jp, jc
    return {k: v.float().cpu().numpy() for k, v in out.items()}


# ------------------------------------------------------------------------------------------------- per text
def states_for(M, row, P_tap=None):
    """all pair endpoints for one text. -> dict name -> [T, d] fp32 on device (only positions needed are used)."""
    rm = row["models"][M.m]
    ids = rm["head"] + rm["ids"]
    st = {}
    if M.kind == "recurrent":
        for P in M.depths:
            M.tap.want = {M.frac_call(f, P) for f in DENSE_FRACS} if P == M.D else set()
            M.tap.buf = {}
            H, _ = M.forward(ids, P)
            st[f"d{P}"] = H
            if P == M.D:
                for f in DENSE_FRACS:
                    st[f"L{int(f * 100)}"] = M.lnorm(M.tap.buf[M.frac_call(f, P)])
        P = M.D
    else:
        M.tap.want = {M.frac_call(f) for f in DENSE_FRACS}
        M.tap.buf = {}
        H, _ = M.forward(ids)
        st["final"] = H
        for f in DENSE_FRACS:
            st[f"L{int(f * 100)}"] = M.lnorm(M.tap.buf[M.frac_call(f)])
        P = None
    M.tap.want, M.tap.buf = set(), {}
    for eps in EPS:
        M.tap.pcall, M.tap.pfrom, M.tap.peps = M.frac_call(.5, P), len(rm["head"]), eps
        M.tap.pgen = torch.Generator().manual_seed(int(sha(["n4_pert", row["pid"], M.m, eps]), 16) % (2 ** 62))
        M.tap.applied = 0
        H, _ = M.forward(ids, P)
        assert M.tap.applied == 1, M.tap.applied
        st[f"pert{int(eps * 100):02d}"] = H
    M.tap.pcall = None
    return st


def pairs_of(M):
    fin = f"d{M.D}" if M.kind == "recurrent" else "final"
    pr = []
    if M.kind == "recurrent":
        dp = M.depths
        pr.append(("nat_S_D", f"d{M.S}", f"d{M.D}"))
        pr += [(f"nat_{a}_{b}", f"d{a}", f"d{b}") for a, b in zip(dp[:-1], dp[1:]) if (a, b) != (M.S, M.D)]
    pr += [(f"lens_L{int(f * 100)}", f"L{int(f * 100)}", fin) for f in DENSE_FRACS]
    pr += [(f"pert{int(e * 100):02d}", fin, f"pert{int(e * 100):02d}") for e in EPS]
    return pr


class EntPool:
    """entropy-matched unrelated-site donor: shallow top-K ids of sites from up to POOL previous items (other qid)."""

    def __init__(self):
        self.items = []  # (qid, {pair: (ent [n], top [n, Kmax])})

    def add(self, qid, d):
        self.items.append((qid, d))
        self.items = self.items[-POOL:]

    def donor(self, qid, pair, ent):
        cand = [(e, t) for q, d in self.items if q != qid and pair in d for e, t in [d[pair]]]
        if not cand:
            return None
        E = np.concatenate([c[0] for c in cand])
        T = np.concatenate([c[1] for c in cand])
        j = np.abs(E[None, :] - ent[:, None]).argmin(1)
        return T[j]


@torch.no_grad()
def score_text(M, row, vocab, pool, gen):
    rm = row["models"][M.m]
    pos = rm["pos"]
    if not pos:
        return None
    dev = M.Weff.device
    jx = torch.as_tensor(pos, device=dev)
    jp = jx - 1
    t0 = time.time()
    st = states_for(M, row)
    torch.cuda.synchronize()
    t_fwd = time.time() - t0
    Kx = max(KS)
    freq_rank = vocab["freq_rank"]
    by_rank = vocab["by_rank"]
    fixed = vocab["fixed"]
    res, keep = {}, {}
    n = len(pos)
    for name, X, Y in pairs_of(M):
        hX, hY, hXp = st[X][jx], st[Y][jx], st[X][jp]
        lpX, lpY = F.log_softmax(M.z(hX), -1), F.log_softmax(M.z(hY), -1)
        topX = lpX.topk(Kx, dim=1).indices
        fr = freq_rank[topX]
        alt = (fr + Kx + 1).clamp(max=len(by_rank) - 1)
        lab = torch.randint(0, M.V, (n, Kx), generator=gen, device=gen.device).to(dev)
        entX = (-(lpX.exp() * lpX).nan_to_num().sum(1)).cpu().numpy()
        don = pool.donor(row["qid"], name, entX)
        ids = dict(top=topX, freq=by_rank[alt], lab=lab, fixed=fixed[None, :Kx].expand(n, Kx),
                   prev=F.log_softmax(M.z(hXp), -1).topk(Kx, dim=1).indices, deep=lpY.topk(Kx, dim=1).indices,
                   ent=torch.as_tensor(don, device=dev) if don is not None else None)
        d = decompose(M, hX, hY, lpX, lpY, ids, gen)
        for k, v in d.items():
            res[f"{name}|{k}"] = v
        keep[name] = (entX, topX.cpu().numpy())
    pool.add(row["qid"], keep)
    res["_t_fwd"] = np.asarray([t_fwd])
    return res


def load_vocab(source, m, dev, V):
    """frequency ranks restricted to the head's V rows (tokenizer length can exceed or fall short of V)."""
    z = np.load(f"{OUT}/vocab_{source}_{m}.npz")
    fr = np.asarray(z["freq_rank"], np.int64)
    if len(fr) < V:
        fr = np.concatenate([fr, fr.max() + 1 + np.arange(V - len(fr))])
    by = np.argsort(fr[:V], kind="stable")
    rk = np.empty(V, np.int64)
    rk[by] = np.arange(V)
    fixed = np.asarray([t for t in z["fixed"] if t < V], np.int64)
    assert len(fixed) >= max(KS)
    return dict(freq_rank=torch.as_tensor(rk, device=dev), by_rank=torch.as_tensor(by, device=dev),
                fixed=torch.as_tensor(fixed, device=dev))


# ------------------------------------------------------------------------------------------------------ gate
@torch.no_grad()
def run_gate(M, a):
    rows = [r for r in load_jsonl(f"{OUT}/panel_{a.source}.jsonl") if r["split"] == "dev"]
    rows = rows[::max(1, len(rows) // a.n_gate)][:a.n_gate]
    t0 = time.time()
    rec = {k: [] for k in ("hook_vs_unhooked", "zero_noise", "future_state", "future_tap", "future_edit", "head_logits",
                           "final_tap", "decomp_sum", "full_replay_js", "gap_rel_err", "rerun")}
    Ps = [M.S, M.D] if M.kind == "recurrent" else [None]
    for r in rows:
        rm = r["models"][M.m]
        ids = rm["head"] + rm["ids"]
        n0 = len(rm["head"])
        for P in Ps:
            last = M.n_calls(P) - 1
            # unhooked reference
            M.tap.remove()
            H0, _ = M.forward(ids, P)
            M.tap = Tap(M.root, M.layers)
            M.tap.want = {M.frac_call(.5, P), last}
            H1, Z1 = M.forward(ids, P, logits=True)
            rec["hook_vs_unhooked"].append(float((H1 - H0).abs().max()))
            buf1 = {k: v.clone() for k, v in M.tap.buf.items()}
            H2, _ = M.forward(ids, P)
            rec["rerun"].append(float((H2 - H1).abs().max()))
            # final tap through the final norm == final state (call counting check)
            rec["final_tap"].append(float((M.lnorm(buf1[last]) - H1).abs().max()))
            # head identity
            if Z1 is not None:
                rec["head_logits"].append(float((M.z(H1) - Z1).abs().max() / Z1.abs().max()))
            else:
                zr = M.A.readout(M.model, M.m, H1[-64:], fp32=True).float()
                rec["head_logits"].append(float((M.z(H1[-64:]) - zr).abs().max() / zr.abs().max()))
            # zero-noise perturbation == clean
            M.tap.want = set()
            M.tap.pcall, M.tap.pfrom, M.tap.peps = M.frac_call(.5, P), n0, 0.0
            M.tap.pgen = torch.Generator().manual_seed(1)
            Hz, _ = M.forward(ids, P)
            rec["zero_noise"].append(float((Hz - H1).abs().max()))
            # future invariance: replace the last 8 tokens (same length)
            cut = len(ids) - 8
            alt = ids[:cut] + [(x + 7) % 1000 + 100 for x in ids[cut:]]
            M.tap.pcall = None
            M.tap.want = {M.frac_call(.5, P), last}
            Ha, _ = M.forward(alt, P)
            rec["future_state"].append(float((Ha[:cut] - H1[:cut]).abs().max()))
            rec["future_tap"].append(max(float((M.tap.buf[k][:cut] - buf1[k][:cut]).abs().max()) for k in buf1))
            # edit applied only after the cut: earlier states identical
            M.tap.want = set()
            M.tap.pcall, M.tap.pfrom, M.tap.peps = M.frac_call(.5, P), cut, 0.2
            M.tap.pgen = torch.Generator().manual_seed(2)
            He, _ = M.forward(ids, P)
            rec["future_edit"].append(float((He[:cut] - H1[:cut]).abs().max()))
            M.tap.pcall = None
            # decomposition identities on the scored sites (shallow -> deep, or lens 50 -> final)
            jx = torch.as_tensor(rm["pos"][:16], device=H1.device)
            hY = H1[jx]
            hX = (M.lnorm(buf1[M.frac_call(.5, P)]))[jx]
            dz = hY - hX
            Vh, msk = _basis(M.Weff[M.z(hX).topk(20, dim=1).indices])
            coef = torch.einsum("nkd,nd->nk", Vh, dz) * msk
            xp = torch.einsum("nkd,nk->nd", Vh, coef)
            rec["decomp_sum"].append(float(((xp + (dz - xp)) - dz).abs().max()))
            lpY = F.log_softmax(M.z(hY), -1)
            rec["full_replay_js"].append(float(_js(F.log_softmax(M.z(hX + dz), -1), lpY).max()))
            t2 = M.z(hX).topk(2, dim=1).indices
            gapf = lambda z: z.gather(1, t2[:, :1])[:, 0] - z.gather(1, t2[:, 1:])[:, 0]
            act = gapf(M.z(hY)) - gapf(M.z(hX))
            pred = ((M.Weff[t2[:, 0]] - M.Weff[t2[:, 1]]) * dz).sum(1)
            rec["gap_rel_err"].append(float(((act - pred).abs() / act.abs().clamp_min(1e-6)).median()))
            del H0, H1, H2, Hz, Ha, He, buf1
            torch.cuda.empty_cache()
    mx = lambda v: float(np.max(v)) if v else None
    o = dict(model=M.m, kind=M.kind, repo=MODELS[M.m]["repo"], n_texts=len(rows), depths=[p for p in Ps if p],
             gpu=torch.cuda.get_device_name(), minutes=(time.time() - t0) / 60, **{f"{k}_max": mx(v) for k, v in rec.items()})
    o["gate_pass"] = bool(o["hook_vs_unhooked_max"] == 0 and o["zero_noise_max"] == 0 and o["future_state_max"] == 0
                          and o["future_tap_max"] == 0 and o["future_edit_max"] == 0 and o["head_logits_max"] < 1e-5
                          and o["final_tap_max"] < 1e-5 and o["full_replay_js_max"] < 1e-6 and o["gap_rel_err_max"] < 1e-3)
    os.makedirs(OUT, exist_ok=True)
    json.dump(o, open(f"{OUT}/gate_{M.m}.json", "w"), indent=1)
    print(json.dumps(o, indent=1))
    return 0


@torch.no_grad()
def run(M, a):
    rows = load_jsonl(f"{OUT}/panel_{a.source}.jsonl")
    if a.split:
        rows = [r for r in rows if r["split"] == a.split]
    if a.limit:
        rows = rows[:a.limit]
    od = f"{OUT}/{a.source}/{M.m}"
    os.makedirs(od, exist_ok=True)
    idx = f"{od}/index.jsonl"
    done = {r["key"] for r in load_jsonl(idx)}
    vocab = load_vocab(a.source, M.m, M.Weff.device, M.V)
    pool = EntPool()
    t0, nd = time.time(), 0
    for r in rows:
        key = sha([CFGN, "n4", "v2", M.m, MODELS[M.m].get("rev", MODELS[M.m]["repo"]), r["pid"], len(r["sites"])])
        f = f"{od}/{r['pid']}.npz"
        if key in done and os.path.exists(f):  # rebuild the entropy pool from the stored shallow top-K
            z = np.load(f)
            pool.add(r["qid"], {k[:-len("|keep_ent")]: (z[k], z[k[:-3] + "top"]) for k in z.files if k.endswith("|keep_ent")})
            continue
        gen = torch.Generator(device="cuda").manual_seed(int(sha(["n4_gen", r["pid"], M.m]), 16) % (2 ** 62))
        t1 = time.time()
        res = score_text(M, r, vocab, pool, gen)
        if res is None:
            append(idx, dict(key=key, pid=r["pid"], qid=r["qid"], model=M.m, skipped="no_sites"))
            continue
        for name, (e, t) in pool.items[-1][1].items():
            res[f"{name}|keep_ent"] = e
            res[f"{name}|keep_top"] = t.astype(np.int32)
        np.savez(f + ".tmp.npz", **res)
        os.replace(f + ".tmp.npz", f)
        append(idx, dict(key=key, pid=r["pid"], qid=r["qid"], model=M.m, n_sites=len(r["models"][M.m]["pos"]),
                         n_tok=r["models"][M.m]["n_tok"], sec=round(time.time() - t1, 2),
                         sec_fwd=round(float(res["_t_fwd"][0]), 2)))
        nd += 1
        if nd % 10 == 0:
            print(f"[n4 {M.m}] {nd} texts {(time.time() - t0) / 60:.1f} min", flush=True)
    print(f"[n4 {M.m}] done {nd} new texts in {(time.time() - t0) / 60:.1f} min", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=list(MODELS))
    ap.add_argument("--task", default="run", choices=("gate", "run"))
    ap.add_argument("--source", default="phase_m_dev")
    ap.add_argument("--split", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n_gate", type=int, default=8)
    ap.add_argument("--model_arg_ignored", default=None)
    a = ap.parse_args()
    M = Model(a.model)
    return run_gate(M, a) if a.task == "gate" else run(M, a)


if __name__ == "__main__":
    raise SystemExit(main())
