"""Phase P0 GPU validation of the P0 backend (src/p0_backend.py), one model x depth per call. Frozen gates: GATES below
(committed before any intervention outcome; see results/phase_p/p0/TESTS_FROZEN.md).

Prefixes: the 100 excluded N1 BBH prefixes per model x depth (20 per generated-length bin 32-256 ... 4096-8192) with
their native references (outputs/phase_n/n1/hf/{m}_p{P}_fp32/{key}.npz: ref_lp / ref_top1 = Dory vLLM teacher-forced,
Ouro official bf16 uncached). cont = the next 8 trace tokens after the cut.

--task hf (Dory, Ouro; HF fp32), per prefix:
  ref        chunked teacher-forced forward through the P0 Runner vs native reference: greedy agreement, |lp| error.
  branch     cached branch score of cont from the prefix cache vs the chunked full forward over ids+cont (and vs a
             one-shot forward when <= 8192 tokens): one-step vs cached agreement.
  repeat     the same branch twice (exact), B = 1 repeat noise.
  future     scores of cont[:4] equal the first 4 of cont (candidate tail cannot leak backwards).
  identity   rollback k = P (all core layers, all past, kv / k / v), single-pass identity, prev-pass identity at P=1
             n/a, read-override identity and Q-swap identity at the middle core layer: exactly 0.
  mask       empty position set: exactly 0; ops write exactly the requested slots (core, passes >= 2; slot map for
             sliding layers, out-of-window positions skipped).
  restore    native prefix cache fingerprint unchanged after every edit and branch; native rescoring bit-identical.
  prefix     prefix property: deep (P) cache pass-1 / pre-layer history == native depth-1 cache (and Ouro pass 1..3
             == native depth 3 when P = 4): max |diff|.
  edited     positive control k = 1 (effect size, JS at the query); edited incremental (token by token on the rolled
             cache) vs edited one forward over cont, against the same native floor.
--task tml (native SGLang server, readout only): teacher-forced seq_lp_top of the prefix vs N1 rep a (greedy, |lp|),
  and branch (prefix + cont) vs full-sequence scoring of cont.
--task verdict  (CPU) -> results/phase_p/validation_parts/pa.csv, results/phase_p/p0/backend_verdict.json
  JKL_DTYPE=fp32 PYTHONPATH=src python src/p0_validate.py --task hf --model dory --depth 4 [--limit 4]
"""
import argparse
import csv
import glob
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n1_common import append_jsonl, done_keys, gen_path, load_jsonl, prefix_ids, prefix_path  # noqa: E402

OUT = "outputs/phase_p/p0/val"
RES = "results/phase_p"
N1HF = "outputs/phase_n/n1/hf"
N1REF = "outputs/phase_n/n1/ref"
N_CONT = 8
GATES = dict(
    greedy_min=0.99, lp_median_max=0.02,                     # vs native reference (pooled over 100 prefixes)
    branch_vs_full_median_max=0.02, branch_vs_full_max=0.1,  # one-step vs cached (N3 rule)
    repeat_max=0.0, identity_max=0.0, restore_max=0.0, mask_empty_max=0.0, qswap_identity_max=0.0,
    read_identity_max=0.0, mask_slots_exact=1.0,
    future_max=1e-4, prefix_property_max=1e-5,
    edited_incr_vs_one_max_abs=1e-3, edited_incr_vs_one_floor_mult=3.0,  # <= max(1e-3, 3 x native incr-vs-one floor)
    positive_control_min_frac=0.5,  # k=1 rollback changes the query distribution (JS > 1e-6) on >= 50% of prefixes (P>1)
)


def _js(lp, lq):
    import torch
    p, q = lp.exp(), lq.exp()
    lm = (0.5 * (p + q)).clamp_min(1e-45).log()
    return float((0.5 * ((p * (lp - lm)).nan_to_num().sum(-1) + (q * (lq - lm)).nan_to_num().sum(-1))).clamp_min(0))


def mx(a, b):
    return float(max(abs(x - y) for x, y in zip(a, b))) if len(a) else 0.0


def run_hf(a):
    import torch
    import jkl_arch as A
    import p0_backend as B
    torch.set_grad_enabled(False)
    m, P = a.model, a.depth
    be = B.Backend(m)
    G = {r["qid"]: r for r in load_jsonl(gen_path(m, P))}
    Pf = load_jsonl(prefix_path(m, P))
    if a.limit:
        Pf = sorted(Pf, key=lambda p: p["cut"])
        Pf = [Pf[int(i * (len(Pf) - 1) / max(1, a.limit - 1))] for i in range(a.limit)]
    od = f"{OUT}/{m}_p{P}"
    os.makedirs(od, exist_ok=True)
    path = f"{od}/index.jsonl"
    done = done_keys(path)
    s, e = A.ARCH[m]["core"]
    mid = s + (e - s - 1) // 2
    t_all, nfail = time.time(), 0
    for p in Pf:
        if p["key"] in done:
            continue
        t0 = time.time()
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        n0 = len(g["prompt_ids"])
        cont = g["ids"][p["cut"]:p["cut"] + N_CONT]
        res = dict(key=p["key"], qid=p["qid"], bin=p["bin"], n_tokens=len(ids), model=m, depth=P, n_cont=len(cont))
        try:
            z = np.load(f"{N1HF}/{m}_p{P}_fp32/{p['key']}.npz")
            # ref: chunked teacher-forced over the prefix through the P0 runner
            H, _, _ = be.R.forward(ids + cont, P)
            lp, am = be.R.lp_tokens(H, ids + cont, n0)
            lp, am = lp.cpu().numpy(), am.cpu().numpy()
            k_ = len(ids) - n0
            ref_lp, ref_top = z["ref_lp"][:k_], z["ref_top1"][:k_]
            err = np.abs(lp[:k_] - ref_lp)
            ok = ref_top >= 0
            res.update(n_pos=int(k_), greedy_agree=float((am[:k_] == ref_top)[ok].mean()), lp_err_median=float(np.median(err)),
                       lp_err_p95=float(np.quantile(err, .95)), lp_err_max=float(err.max()),
                       greedy_agree_n=int(((am[:k_] == ref_top) & ok).sum()), greedy_n=int(ok.sum()))
            full_cont = [float(x) for x in lp[k_:]]
            del H
            # branch (cached) vs full forward; one-shot when short enough
            pre = be.prefill(ids, P)
            fp0 = B.storage_fingerprint(pre.cache, m, P)
            nat = be.branch(pre, cont)
            res["branch_vs_full_max"] = mx(nat["lp"], full_cont)
            res["branch_vs_full_median"] = float(np.median([abs(x - y) for x, y in zip(nat["lp"], full_cont)]))
            if len(ids) + len(cont) <= 8192:
                Ho = be.oneshot(ids + cont[:-1], P)
                L = be.R.logp(Ho[len(ids) - 1:].float())
                one = L.gather(1, torch.as_tensor(cont, device=L.device)[:, None])[:, 0].tolist()
                res["branch_vs_oneshot_max"] = mx(nat["lp"], one)
                del Ho, L
            res["repeat_max"] = mx(be.branch(pre, cont)["lp"], nat["lp"])
            res["future_max"] = mx(be.branch(pre, cont[:4])["lp"], nat["lp"][:4])
            allpos = list(range(pre.n))
            idm = 0.0
            for kv in ("kv", "k", "v"):
                c = be.rolled(pre, B.rollback_ops(m, P, P, allpos, kv=kv))
                idm = max(idm, mx(be.branch(pre, cont, cache=c)["lp"], nat["lp"]), B.max_storage_diff(c, pre.cache, m, P))
                del c
            if P > 1:
                c = be.rolled(pre, B.single_pass_ops(m, P, P, P, allpos))
                idm = max(idm, mx(be.branch(pre, cont, cache=c)["lp"], nat["lp"]))
                del c
            res["identity_max"] = idm
            # read-override identity (every core pass, all past) and Q-swap identity (middle core layer, all passes)
            reads = {}
            for l in range(s, e):
                for pp in range(1, P + 1):
                    i = A.cache_index(m, l, pp)
                    K, V = B.kv_at(pre.cache, m, i)
                    reads[i] = dict(K=K, V=V, positions=allpos)
            res["read_identity_max"] = mx(be.branch(pre, cont[:1], reads=reads)["lp"], nat["lp"][:1])
            del reads
            q = B.QSwap(be, mid)
            q.arm(replace={pp: pp for pp in range(1, P + 1)})
            rq = be.branch(pre, cont)
            res["qswap_calls"] = q.calls
            q.disarm()
            q.remove()
            res["qswap_identity_max"] = mx(rq["lp"], nat["lp"])
            # mask
            c = be.rolled(pre, B.rollback_ops(m, P, 1, []))
            res["mask_empty_max"] = max(mx(be.branch(pre, cont, cache=c)["lp"], nat["lp"]), B.max_storage_diff(c, pre.cache, m, P))
            del c
            if P > 1:
                sel = sorted({0, n0 // 2, n0, pre.n // 2, pre.n - 1})
                c = be.rolled(pre, B.rollback_ops(m, P, 1, sel))
                okslots, nent = 0, 0
                for ent in B.cache_map(m, P):
                    K0, _ = B.kv_at(pre.cache, m, ent["idx"])
                    K1, _ = B.kv_at(c, m, ent["idx"])
                    off = pre.n - K0.shape[-2]
                    ch = {off + x for x in torch.nonzero((K0 - K1).abs().amax(dim=(0, 1, 3))).flatten().tolist()}
                    if ent["role"] == "core" and ent["pass_"] > 1:
                        K1n, _ = B.kv_at(pre.cache, m, A.cache_index(m, ent["layer"], 1))
                        want = {x for x in sel if 0 <= x - off < K0.shape[-2]}
                        want = {x for x in want if not torch.equal(K0[..., x - off, :], K1n[..., x - off, :])}
                        okslots += ch == want
                    else:
                        okslots += not ch
                    nent += 1
                res["mask_slots_exact"] = okslots / nent
                del c
            # restore / no alias
            res["restore_max"] = max(mx(be.branch(pre, cont)["lp"], nat["lp"]),
                                     0.0 if B.storage_fingerprint(pre.cache, m, P) == fp0 else 1.0)
            # prefix property vs native shallower depths
            pp_max = 0.0
            for S in sorted({1, 3} & set(range(1, P))) if m == "ouro" else ([1] if P > 1 else []):
                sh = be.prefill(ids, S)
                for ent in B.cache_map(m, S):
                    (K0, V0), (K1, V1) = B.kv_at(sh.cache, m, ent["idx"]), B.kv_at(pre.cache, m, ent["idx"])
                    if ent["role"] == "post":
                        continue  # coda / output layers are computed from the last pass: not shared (k0 map)
                    pp_max = max(pp_max, float((K0.float() - K1.float()).abs().max()), float((V0.float() - V1.float()).abs().max()))
                del sh
            res["prefix_property_max"] = pp_max if P > 1 else None
            # positive control and edited incremental vs one forward
            if P > 1:
                c = be.rolled(pre, B.rollback_ops(m, P, 1, allpos))
                ed = be.branch(pre, cont, cache=c, want_dist=True)
                nd = be.next_dist(pre)
                res["k1_js_query"] = _js(ed["dist"], nd)
                res["k1_cont_lp_maxabs"] = mx(ed["lp"], nat["lp"])
                cc = B.clone(c)
                feed = [pre.last] + cont[:-1]
                inc = []
                for i, t in enumerate(feed):
                    Hh, cc = be.forward_feed(pre, [t], cc)
                    inc.append(float(be.R.logp(Hh[-1:].float())[0, cont[i]]))
                res["edited_incr_vs_one_max"] = mx(inc, ed["lp"])
                del cc, c
                cc = B.clone(pre.cache)
                inc = []
                for i, t in enumerate(feed):
                    Hh, cc = be.forward_feed(pre, [t], cc)
                    inc.append(float(be.R.logp(Hh[-1:].float())[0, cont[i]]))
                res["native_incr_vs_one_max"] = mx(inc, nat["lp"])
                del cc
            del pre
        except torch.OutOfMemoryError:
            torch.cuda.empty_cache()
            nfail += 1
            res["error"] = "oom"
            append_jsonl(f"{od}/errors.jsonl", [res])
            print(f"[p0 val {m} p{P}] OOM n={len(ids)}", flush=True)
            continue
        res["sec"] = round(time.time() - t0, 1)
        append_jsonl(path, [res])
        torch.cuda.empty_cache()
        print(f"[p0 val {m} p{P}] {p['bin']} n={len(ids)} greedy={res['greedy_agree']:.4f} id={res['identity_max']} "
              f"br={res['branch_vs_full_max']:.2e} {res['sec']}s", flush=True)
    print(f"[p0 val {m} p{P}] done failed={nfail} hours={(time.time() - t_all) / 3600:.2f}", flush=True)
    return 3 if nfail else 0


def run_readfix(a):
    """re-test of the read-override identity against a SAME-LENGTH native branch (the frozen test compared a 1-token
    read branch with an 8-token native branch, so kernel shapes differed) + one-token read vs storage k=1 equality."""
    import torch
    import jkl_arch as A
    import p0_backend as B
    torch.set_grad_enabled(False)
    m, P = a.model, a.depth
    be = B.Backend(m)
    G = {r["qid"]: r for r in load_jsonl(gen_path(m, P))}
    Pf = load_jsonl(prefix_path(m, P))
    if a.limit:
        Pf = sorted(Pf, key=lambda p: p["cut"])[:a.limit]
    path = f"{OUT}/{m}_p{P}/readfix.jsonl"
    done = done_keys(path)
    s, e = A.ARCH[m]["core"]
    for p in Pf:
        if p["key"] in done:
            continue
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        cont = g["ids"][p["cut"]:p["cut"] + 1]
        pre = be.prefill(ids, P)
        allpos = list(range(pre.n))
        nat1 = be.branch(pre, cont)
        same, p1 = {}, {}
        for l in range(s, e):
            for pp in range(1, P + 1):
                i = A.cache_index(m, l, pp)
                K, V = B.kv_at(pre.cache, m, i)
                same[i] = dict(K=K, V=V, positions=allpos)
                if pp > 1:
                    K1, V1 = B.kv_at(pre.cache, m, A.cache_index(m, l, 1))
                    p1[i] = dict(K=K1, V=V1, positions=allpos)
        res = dict(key=p["key"], n_tokens=len(ids), read_identity_vs_1tok_max=mx(be.branch(pre, cont, reads=same)["lp"], nat1["lp"]))
        if P > 1:
            st = be.branch(pre, cont, cache=be.rolled(pre, B.rollback_ops(m, P, 1, allpos)))
            res["read_vs_storage_k1_1tok_max"] = mx(be.branch(pre, cont, reads=p1)["lp"], st["lp"])
        else:
            res["read_vs_storage_k1_1tok_max"] = 0.0
        append_jsonl(path, [res])
        del pre
        torch.cuda.empty_cache()
        print(f"[p0 readfix {m} p{P}] n={len(ids)} id={res['read_identity_vs_1tok_max']} rs={res['read_vs_storage_k1_1tok_max']}", flush=True)
    return 0


def run_tml(a):
    import p0_backend as B
    P = a.depth
    T = B.TMLNative(a.port, P)
    G = {r["qid"]: r for r in load_jsonl(gen_path("tml", P))}
    Pf = load_jsonl(prefix_path("tml", P))
    if a.limit:
        Pf = sorted(Pf, key=lambda p: p["cut"])
        Pf = [Pf[int(i * (len(Pf) - 1) / max(1, a.limit - 1))] for i in range(a.limit)]
    od = f"{OUT}/tml_p{P}"
    os.makedirs(od, exist_ok=True)
    path = f"{od}/index.jsonl"
    done = done_keys(path)
    t_all = time.time()
    for p in Pf:
        if p["key"] in done:
            continue
        t0 = time.time()
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        n0 = len(g["prompt_ids"])
        cont = g["ids"][p["cut"]:p["cut"] + N_CONT]
        fa = f"{N1REF}/tml_p{P}_a/{p['key']}.npz"
        if not os.path.exists(fa):
            continue
        z = np.load(fa)
        lp, top = T.c.seq_lp_top(ids, n0, 1)
        lp = np.asarray(lp, np.float64)
        rt = np.asarray(z["top_lp"], np.float32)
        rtop = z["top_ids"][np.arange(len(rt)), np.argmax(np.where(np.isfinite(rt), rt, -1e9), 1)]
        mytop = np.asarray([t[0][0] if t else -1 for t in top])
        k_ = min(len(lp), len(z["lp"]))
        err = np.abs(lp[:k_] - z["lp"][:k_])
        full = T.branch_ids(ids[:n0], ids[n0:] + cont)["lp"][-len(cont):]
        br = T.branch_ids(ids, cont)["lp"]
        br2 = T.branch_ids(ids, cont)["lp"]
        res = dict(key=p["key"], qid=p["qid"], bin=p["bin"], n_tokens=len(ids), model="tml", depth=P, n_pos=int(k_),
                   greedy_agree=float((mytop[:k_] == rtop[:k_]).mean()), greedy_agree_n=int((mytop[:k_] == rtop[:k_]).sum()),
                   greedy_n=int(k_), lp_err_median=float(np.median(err)), lp_err_p95=float(np.quantile(err, .95)),
                   lp_err_max=float(err.max()), branch_vs_full_max=mx(br, full),
                   branch_vs_full_median=float(np.median([abs(x - y) for x, y in zip(br, full)])), repeat_max=mx(br, br2),
                   sec=round(time.time() - t0, 1))
        append_jsonl(path, [res])
        print(f"[p0 val tml p{P}] {p['bin']} greedy={res['greedy_agree']:.4f} br={res['branch_vs_full_max']:.3f}", flush=True)
    print(f"[p0 val tml p{P}] done hours={(time.time() - t_all) / 3600:.2f}", flush=True)
    return 0


def verdict(a):
    """pooled gates per model x depth -> validation_parts/pa.csv and p0/backend_verdict.json (CPU)."""
    rows, ver = [], {}
    for f in sorted(glob.glob(f"{OUT}/*_p*/index.jsonl")):
        tag = os.path.basename(os.path.dirname(f))
        m, P = tag.split("_p")[0], int(tag.split("_p")[1])
        R = load_jsonl(f)
        if not R:
            continue
        n = len(R)
        src = f"p0_validate {tag} ({n} prefixes)"

        def add(metric, value, thr, passes):
            rows.append(dict(model=m, variant="hf_fp32" if m != "tml" else "sglang_native", depth=P, metric=metric,
                             value=value, threshold=thr, passes=passes, source=src))
            return passes

        g = sum(r["greedy_agree_n"] for r in R) / max(1, sum(r["greedy_n"] for r in R))
        med = float(np.median([r["lp_err_median"] for r in R]))
        ok_read = add("greedy_agreement_pooled", round(g, 5), f">= {GATES['greedy_min']}", g >= GATES["greedy_min"])
        ok_read &= add("lp_err_median_of_prefix_medians", round(med, 5), f"<= {GATES['lp_median_max']}", med <= GATES["lp_median_max"])
        add("lp_err_p95_max", round(max(r["lp_err_p95"] for r in R), 4), "report", True)
        add("lp_err_max", round(max(r["lp_err_max"] for r in R), 4), "report", True)
        for b in sorted({r["bin"] for r in R}, key=lambda x: int(x.split("-")[0])):
            rb = [r for r in R if r["bin"] == b]
            add(f"greedy_agreement_bin_{b}", round(sum(r["greedy_agree_n"] for r in rb) / max(1, sum(r["greedy_n"] for r in rb)), 5),
                "report (tail)", True)
        bm = float(np.median([r["branch_vs_full_median"] for r in R]))
        bx = max(r["branch_vs_full_max"] for r in R)
        ok_read &= add("branch_vs_full_median", bm, f"<= {GATES['branch_vs_full_median_max']}", bm <= GATES["branch_vs_full_median_max"])
        ok_read &= add("branch_vs_full_max", bx, f"<= {GATES['branch_vs_full_max']}", bx <= GATES["branch_vs_full_max"])
        rp = max(r["repeat_max"] for r in R)
        ok_read &= add("repeat_max", rp, "== 0", rp <= GATES["repeat_max"])
        ref_ok = g >= GATES["greedy_min"] and med <= GATES["lp_median_max"] and bm <= GATES["branch_vs_full_median_max"]
        v = dict(n_prefixes=n, readout_validated=bool(ok_read and n >= 100), readout_gate_pass_partial=bool(ok_read),
                 readout_reference_gate=bool(ref_ok and n >= 100),  # greedy + median + branch median only (report)
                 intervention_validated=False, batch_validated=False)
        if m != "tml":
            ok_int = True
            x = max(r["read_identity_max"] for r in R)  # frozen test, compared a 1-token read branch with an 8-token native
            add("read_identity_max", x, f"<= {GATES['read_identity_max']}", x <= GATES["read_identity_max"])  # branch (kept)
            for k_, thr in (("identity_max", "identity_max"),
                            ("qswap_identity_max", "qswap_identity_max"), ("mask_empty_max", "mask_empty_max"),
                            ("restore_max", "restore_max"), ("future_max", "future_max")):
                x = max(r[k_] for r in R)
                ok_int &= add(k_, x, f"<= {GATES[thr]}", x <= GATES[thr])
            if "branch_vs_oneshot_max" in R[0] or any("branch_vs_oneshot_max" in r for r in R):
                add("branch_vs_oneshot_max", max(r.get("branch_vs_oneshot_max", 0) for r in R), "report", True)
            if P > 1:
                ms = min(r["mask_slots_exact"] for r in R)
                ok_int &= add("mask_slots_exact_min", ms, "== 1", ms >= GATES["mask_slots_exact"])
                pp = max(r["prefix_property_max"] for r in R)
                ok_int &= add("prefix_property_max", pp, f"<= {GATES['prefix_property_max']}", pp <= GATES["prefix_property_max"])
                worst = max(r["edited_incr_vs_one_max"] - max(GATES["edited_incr_vs_one_max_abs"],
                                                               GATES["edited_incr_vs_one_floor_mult"] * r["native_incr_vs_one_max"]) for r in R)
                ok_int &= add("edited_incr_vs_one_excess_over_allowance", worst, "<= 0", worst <= 0)
                add("native_incr_vs_one_max", max(r["native_incr_vs_one_max"] for r in R), "report (floor)", True)
                frac = float(np.mean([r["k1_js_query"] > 1e-6 for r in R]))
                ok_int &= add("positive_control_k1_frac_js_gt_1e-6", frac, f">= {GATES['positive_control_min_frac']}",
                              frac >= GATES["positive_control_min_frac"])
                add("k1_js_query_median", float(np.median([r["k1_js_query"] for r in R])), "report", True)
            v["intervention_validated"] = bool(ok_int and v["readout_validated"])  # storage path + Q swap (read path below)
            rf = load_jsonl(f"{OUT}/{tag}/readfix.jsonl")
            ok_rd = False
            if rf:
                x = max(r["read_identity_vs_1tok_max"] for r in rf)
                ok_rd = add("read_identity_vs_same_length_native_max", x, "== 0 (revised 16:55, see deviations)", x == 0.0)
                y = max(r["read_vs_storage_k1_1tok_max"] for r in rf)
                ok_rd &= add("read_vs_storage_k1_one_token_max", y, "<= 1e-5 (revised 16:55)", y <= 1e-5)
                ok_rd &= add("readfix_n_prefixes", len(rf), ">= 100", len(rf) >= 100)
            v["read_override_validated"] = bool(ok_rd and v["intervention_validated"])
            v["intervention_gate_pass_partial"] = bool(ok_int)
            v["batch_note"] = "B = 1 only (edited batch rows not validated by P0; N1 depth-4 batch failed)"
        ver[f"{m}_p{P}"] = v
    os.makedirs(f"{RES}/validation_parts", exist_ok=True)
    os.makedirs(f"{RES}/p0", exist_ok=True)
    with open(f"{RES}/validation_parts/pa.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, ["model", "variant", "depth", "metric", "value", "threshold", "passes", "source"])
        w.writeheader()
        w.writerows(rows)
    json.dump(dict(gates=GATES, verdict=ver, updated=time.strftime("%Y-%m-%d %H:%M %Z")),
              open(f"{RES}/p0/backend_verdict.json.tmp", "w"), indent=1)
    os.replace(f"{RES}/p0/backend_verdict.json.tmp", f"{RES}/p0/backend_verdict.json")
    print(json.dumps(ver, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=("hf", "tml", "verdict", "readfix"))
    ap.add_argument("--model")
    ap.add_argument("--depth", type=int)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--port", type=int)
    ap.add_argument("--backend")
    a = ap.parse_args()
    if a.task == "verdict":
        return verdict(a)
    if a.task == "readfix":
        return run_readfix(a)
    return run_hf(a) if a.task == "hf" else run_tml(a)


if __name__ == "__main__":
    sys.exit(main())
