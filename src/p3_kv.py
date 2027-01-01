"""Phase P lane PC: thin adapter over lane PA's trusted backend (src/p0_backend.py, results/phase_p/p0/BACKEND_API.md),
shared by P3 / P4 / P5.

Semantics: `pre = prefill(ids, P)` caches ids[:-1] natively at depth P; the query position j = len(ids) - 1 is fed first
by every branch, so its query, K and V come from the D current passes reading the (possibly edited) history. Edits are
p0_backend EditOps applied by p0_backend.edit_kv to a deep copy of the native prefix cache, reading only from an
immutable donor (the native prefix cache itself, or the aligned other world's native cache): no cascading overwrites.
Candidates are teacher forced with p0_backend.Backend.branch (one independent deep copy per candidate).

Prompt ids follow the O2 pre cut exactly (o3_common / n5_run convention: chat template + native thinking header, Ouro
"<think>\\n" opened explicitly), which is the canonical prefix of results/phase_p/primary_parts/CONTRACT.md; see
results/phase_p/deviations_parts/pc.md for the check against Backend.prompt_ids.
Eligibility: p0_backend.intervention_ok(m, P) (results/phase_p/p0/backend_verdict.json) before any causal use.
"""
import torch

import jkl_arch as A
import p0_backend as PB
from jkl_common import SD

DEPTHS = {"dory": (1, 2, 4), "ouro": (1, 2, 3, 4), "tml": (1, 3, 5)}


STORAGE_GATES = ("greedy_agreement_pooled", "lp_err_median_of_prefix_medians", "branch_vs_full_median",
                 "branch_vs_full_max", "repeat_max", "identity_max", "mask_empty_max", "restore_max", "future_max",
                 "mask_slots_exact_min", "prefix_property_max", "edited_incr_vs_one_excess_over_allowance",
                 "positive_control_k1_frac_js_gt_1e-6")


def storage_gate(m, P, path="results/phase_p/validation_parts/pa.csv"):
    """every P0 gate that the STORAGE-edit path (EditOps + prefill/branch) depends on passed for (m, P) in lane PA's
    validation rows. Excludes read_identity_max (ReadOverride, P2 read-time swaps) and Q-swap: P3/P4/P5 never use them."""
    import csv
    import os
    if not os.path.exists(path):
        return False, "pa_validation_missing"
    rows = {r["metric"]: r for r in csv.DictReader(open(path))
            if r["model"] == m and r["depth"] == str(P) and r["variant"].startswith("hf_fp32")}
    miss = [g for g in STORAGE_GATES if g not in rows]
    bad = [g for g in STORAGE_GATES if g in rows and rows[g]["passes"] != "True"]
    if miss or bad:
        return False, "storage_gates_missing:" + ";".join(miss) + "|failed:" + ";".join(bad)
    return True, "p0_storage_gates_pass"


def gate(m, P):
    if PB.intervention_ok(m, P):
        return True, "ok"
    return storage_gate(m, P)


def core(m):
    s, e = A.ARCH[m]["core"]
    return list(range(s, e))


def ops_rollback(m, P, positions, kv="kv", k=1, layers=None):
    return PB.rollback_ops(m, P, k, positions, layers=layers, kv=kv)


def ops_identity(m, P, positions):
    return PB.rollback_ops(m, P, P, positions)


def ops_donor(m, P, positions, passes=None, kv="kv"):
    """every (core layer, pass) <- the SAME (layer, pass) of a donor cache (aligned other world)."""
    kk, vv = "k" in kv, "v" in kv
    pos = tuple(sorted(set(positions)))
    return [PB.EditOp(l, p, p, pos, kk, vv) for l in core(m) for p in (passes or range(1, P + 1))]


def ops_single(m, P, p, donor_pass, positions, kv="kv"):
    return PB.single_pass_ops(m, P, p, donor_pass, positions, kv=kv)


def salience(cache, m, n_cached, positions, P):
    """per position: mean over core layers and passes 2..P of the relative rollback perturbation
    (|K_p - K_1| / |K_p| + |V_p - V_1| / |V_p|) / 2 (norms over kv heads x head_dim). Native cache only, no outcome."""
    pos = list(positions)
    acc = torch.zeros(len(pos), dtype=torch.float64)
    cnt = torch.zeros(len(pos), dtype=torch.float64)
    for lay in core(m):
        K1, V1 = PB.kv_at(cache, m, A.cache_index(m, lay, 1))
        off = n_cached - K1.shape[-2]
        keep = [(i, a - off) for i, a in enumerate(pos) if 0 <= a - off < K1.shape[-2]]
        if not keep:
            continue
        ii = torch.as_tensor([i for i, _ in keep])
        ix = torch.as_tensor([s for _, s in keep], device=K1.device)
        f = lambda X: X[0][:, ix, :].transpose(0, 1).reshape(len(keep), -1).double()  # noqa: E731
        b, d = f(K1), f(V1)
        for p in range(2, P + 1):
            Kp, Vp = PB.kv_at(cache, m, A.cache_index(m, lay, p))
            a, c = f(Kp), f(Vp)
            r = ((a - b).norm(dim=1) / a.norm(dim=1).clamp_min(1e-30) + (c - d).norm(dim=1) / c.norm(dim=1).clamp_min(1e-30)) / 2
            acc[ii] += r.cpu()
            cnt[ii] += 1
    return (acc / cnt.clamp_min(1)).tolist()


def fingerprint(cache, m, P, positions=None, n_cached=None):
    """float64 sum of |K| + |V| over core layers x passes (optionally restricted to absolute positions)."""
    s = 0.0
    for lay in core(m):
        for p in range(1, P + 1):
            K, V = PB.kv_at(cache, m, A.cache_index(m, lay, p))
            if positions is not None:
                sl = PB.slots_of(K, n_cached, positions)
                if not sl:
                    continue
                ix = torch.as_tensor(sl, device=K.device)
                K, V = K[..., ix, :], V[..., ix, :]
            s += float(K.double().abs().sum() + V.double().abs().sum())
    return s


class KV:
    def __init__(self, m):
        self.m = m
        self.be = PB.Backend(m)
        self.R, self.tok = self.be.R, self.be.tok
        self.S, self.D = SD[m]
        self.core = core(m)
        self.runtime = f"{m}_hf_fp32_B1_p0backend"

    def enc(self, t):
        return self.tok(t, add_special_tokens=False)["input_ids"]

    def prompt_ids(self, text):
        from n5_run import prompt_ids
        return prompt_ids(self.m, self.tok, text)

    @property
    def hdr(self):
        from o3_common import HEADER
        return self.enc(HEADER[self.m]) if HEADER[self.m] else []

    def prefill(self, ids, P):
        return self.be.prefill(ids, P)

    def edited(self, pre, ops, donor=None):
        """deep copy of the native prefix cache with ops applied (donor: another Prefix's immutable native cache)."""
        if not ops:
            return PB.clone(pre.cache)
        return self.be.rolled(pre, ops, donor=None if donor is None else donor.cache)

    def score(self, pre, cache, cands):
        """-> (per-candidate per-token log-probs, fp32 next-token log-probs at the query [V])."""
        out, q = [], None
        for i, c in enumerate(cands):
            r = self.be.branch(pre, c, cache=cache, want_dist=(i == 0))
            out.append([float(x) for x in r["lp"]])
            if i == 0:
                q = r["dist"]
        return out, q

    def oneshot_lp(self, ids, start, P):
        H = self.be.oneshot(ids, P)
        lp = self.R.logp(H[start - 1:-1].float())
        t = torch.as_tensor(ids[start:], device=lp.device)
        return lp.gather(1, t[:, None])[:, 0].double().cpu().tolist()
