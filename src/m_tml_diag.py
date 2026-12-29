"""Phase M lane B: why does the TML HF port disagree with the serving runtime (SGLang, NVFP4 experts)?

Tasks (--task):
  margin   CPU. Join every J1-HF TML trace (outputs/phase_jkl/j1/tml, HF bf16 or the --j1dir variant) with the serving
           teacher-forced scores of the same ids (outputs/phase_jkl/j1s/tml_r{1,5}). Per position: emitted-token lp error,
           HF vs serving top-1 agreement, both runtimes' top-1 - top-2 margins. Disagreement is classified by margin bin
           (a near-tie flip is expected from any numerics change; a flip at a large margin is a port defect).
           -> results/phase_m/tml_diag/margin_bins.csv, margin_summary.json (aggregates only).
  routing  GPU. HF TML on J0-style excluded prefixes in bf16 and fp32: per MoE layer and pass, top-8 expert set
           overlap bf16 vs fp32 and the router margin (8th - 9th score) at positions where the sets differ; per layer
           relative difference of the residual stream. -> outputs/phase_m/tml_diag/routing_{tag}.json
  serve    GPU (needs an SGLang TML server): re-score the J0 traces twice (concurrency 1 and 32) to measure same-path
           noise of the reference itself. -> outputs/phase_m/tml_diag/serve_r{P}_c{conc}/*.npz
"""
import argparse
import collections
import json
import os
import sys

import numpy as np

OUT = "outputs/phase_jkl"
MOUT = "outputs/phase_m/tml_diag"
RES = "results/phase_m/tml_diag"
BINS = [0, .01, .05, .1, .25, .5, 1, 2, 1e9]  # top-1 - top-2 log-prob margin (nats)


def _bin(x):
    return int(np.searchsorted(BINS, x, side="right") - 1)


def bin_label(i):
    return f"[{BINS[i]:g},{BINS[i + 1]:g})" if BINS[i + 1] < 1e8 else f">={BINS[i]:g}"


def server_margin(top_lp):
    """top-1 - top-2 from the stored serving top-20 log-probs (fp16; -inf/nan padded)."""
    t = top_lp.astype(np.float32)
    t = np.where(np.isfinite(t), t, -1e9)
    s = -np.sort(-t, axis=1)
    return s[:, 0] - s[:, 1]


def margin_stats(hf_lp, hf_top1, hf_gap, srv_lp, srv_top_ids, srv_top_lp):
    """per-position arrays -> dict of arrays (aligned, finite only)."""
    n = min(len(hf_lp), len(srv_lp))
    hf_lp, hf_top1, hf_gap = hf_lp[:n], hf_top1[:n], hf_gap[:n]
    srv_lp, srv_top_ids, srv_top_lp = srv_lp[:n], srv_top_ids[:n], srv_top_lp[:n]
    t = srv_top_lp.astype(np.float32)
    t = np.where(np.isfinite(t), t, -1e9)
    order = np.argsort(-t, axis=1, kind="stable")
    srv_top1 = np.take_along_axis(srv_top_ids, order[:, :1], 1)[:, 0]
    ok = srv_top1 >= 0
    return dict(err=np.abs(hf_lp - srv_lp)[ok], agree=(hf_top1 == srv_top1)[ok], hf_gap=hf_gap[ok],
                srv_gap=server_margin(srv_top_lp)[ok])


def task_margin(a):
    os.makedirs(RES, exist_ok=True)
    idx = [json.loads(l) for l in open(f"{a.j1dir}/index.jsonl")]
    srv = {}
    for P in (1, 5):
        for l in open(f"{OUT}/j1s/tml_r{P}/index.jsonl"):
            r = json.loads(l)
            srv[(P, r["qid"], r["writer"], r["seed"], r["role"])] = f"{OUT}/j1s/tml_r{P}/{r['file']}"
    acc = {P: collections.defaultdict(list) for P in (1, 5)}
    n_tr = collections.Counter()
    for r in idx:
        z = np.load(f"{a.j1dir}/{r['key']}.npz")
        for P, sfx in ((1, "S"), (5, "D")):
            sp = srv.get((P, r["qid"], r["writer"], r["seed"], r["role"]))
            if not sp:
                continue
            s = np.load(sp)
            st = margin_stats(z[f"lp{sfx}"], z[f"top1{sfx}"], z[f"gap{sfx}"], s["lp"], s["top_ids"], s["top_lp"])
            for k, v in st.items():
                acc[P][k].append(v)
            n_tr[P] += 1
        if a.limit and n_tr[1] >= a.limit:
            break
    rows, summ = [], {}
    for P in (1, 5):
        d = {k: np.concatenate(v) for k, v in acc[P].items()}
        g = np.minimum(d["hf_gap"], d["srv_gap"])  # the smaller of the two runtimes' margins
        b = np.array([_bin(x) for x in g])
        n = len(d["agree"])
        dis = ~d["agree"]
        summ[f"P{P}"] = dict(n_traces=n_tr[P], n_positions=int(n), greedy_agreement=float(d["agree"].mean()),
                             lp_err_median=float(np.median(d["err"])), lp_err_p95=float(np.percentile(d["err"], 95)),
                             frac_disagree_margin_lt_0p1=float((dis & (g < .1)).sum() / max(dis.sum(), 1)),
                             frac_disagree_margin_ge_0p5=float((dis & (g >= .5)).sum() / max(dis.sum(), 1)),
                             agreement_excl_margin_lt_0p1=float(d["agree"][g >= .1].mean()),
                             share_positions_margin_lt_0p1=float((g < .1).mean()))
        for i in range(len(BINS) - 1):
            m = b == i
            if m.any():
                rows.append(dict(depth=P, margin_bin=bin_label(i), n=int(m.sum()), share=round(float(m.mean()), 5),
                                 agreement=round(float(d["agree"][m].mean()), 5),
                                 n_disagree=int((~d["agree"][m]).sum()),
                                 lp_err_median=round(float(np.median(d["err"][m])), 5)))
    import csv
    tag = a.tag
    with open(f"{RES}/margin_bins{tag}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    json.dump(summ, open(f"{RES}/margin_summary{tag}.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


def _routers(model):
    return [m for m in model.modules() if type(m).__name__.endswith("TopKRouter")]


def task_determinism(a):
    """GPU. Separate run-to-run noise, future sensitivity, chunking and precision for the HF TML port.
    For n excluded J0 traces and each depth: (1) one-shot forward twice (same path), (2) chunked (2048) forward,
    (3) last 8 tokens altered -> states before them, (4) optional deterministic mode. Router top-8 sets are recorded at
    every router call (layer x pass in call order) so flips can be counted against (1)/(3), with the router margin
    (8th - 9th biased score) at flipped positions."""
    import torch
    sys.path.insert(0, "src")
    import jkl_hf as J
    from jkl_common import MAN, SD, load_jsonl
    if a.deterministic:
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        torch.use_deterministic_algorithms(True, warn_only=True)
    torch.set_grad_enabled(False)
    dt = torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16
    R = J.Runner("tml", dtype=dt)
    rec = []

    def hook(mod, inp, out):
        logits, w, idx = out
        sc = torch.sigmoid(logits.float()) + mod.e_score_correction_bias
        top9 = torch.topk(sc, 9, dim=-1).values
        rec.append((idx.sort(-1).values.cpu(), (top9[:, 7] - top9[:, 8]).cpu()))
    for r in _routers(R.model):
        r.register_forward_hook(hook)
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_tml.json".replace(".json", ".jsonl"))
         if J.j0_subset(t["qid"]) and t["role"] == "main"]
    T = [t for t in T if len(t["prompt_ids"]) + len(t["ids"]) <= a.max_len]
    T.sort(key=lambda t: len(t["prompt_ids"]) + len(t["ids"]))
    n = min(a.n, len(T))
    T = [T[int(i * (len(T) - 1) / max(1, n - 1))] for i in range(n)]
    S, D = SD["tml"]
    out = []
    srv_index = {}
    for P_ in (S, D):
        for l in open(f"{OUT}/j1s/tml_r{P_}/index.jsonl"):
            r_ = json.loads(l)
            srv_index[(P_, r_["qid"], r_["writer"], r_["seed"], r_["role"])] = f"{OUT}/j1s/tml_r{P_}/{r_['file']}"

    def run(ids, P, chunk):
        rec.clear()
        H, _, loops = R.forward(ids, P, chunk=chunk, loop=True)
        return H.float(), [l.float() for l in loops], list(rec)

    def route_cmp(ra, rb, upto=None):
        flips, margins, tot = 0, [], 0
        for (ia, ma), (ib, mb) in zip(ra, rb):
            k = ia.shape[0] if upto is None else min(upto, ia.shape[0])
            d = (ia[:k] != ib[:k]).any(-1)
            flips += int(d.sum())
            tot += k
            if d.any():
                margins += ma[:k][d].tolist()
        return flips, tot, margins

    for t in T:
        ids = t["prompt_ids"] + t["ids"]
        n0 = len(t["prompt_ids"])
        for P in (S, D):
            Ha, La, ra = run(ids, P, len(ids))
            Hb, Lb, rb = run(ids, P, len(ids))
            Hc, Lc, rc = run(ids, P, J.CHUNK)
            alt = ids[:-8] + [(x + 7) % 1000 + 100 for x in ids[-8:]]
            Hd, Ld, rd = run(alt, P, len(alt))
            la, lb, lc = R.logp(Ha[n0 - 1:-1]), R.logp(Hb[n0 - 1:-1]), R.logp(Hc[n0 - 1:-1])
            tgt = torch.as_tensor(ids[n0:], device=la.device)[:, None]
            # serving reference (j1s) for this trace: which HF path matches it better?
            sv = {}
            sp = srv_index.get((P, t["qid"], t["writer"], t["seed"], t["role"]))
            if sp:
                z = np.load(sp)
                for nm, lx in (("oneshot", la), ("chunk", lc)):
                    st = margin_stats(lx.gather(1, tgt)[:, 0].cpu().numpy(), lx.argmax(1).cpu().numpy(),
                                      np.zeros(len(tgt), np.float32), z["lp"], z["top_ids"], z["top_lp"])
                    sv[f"srv_top1_agree_{nm}"] = float(st["agree"].mean())
                    sv[f"srv_lp_err_median_{nm}"] = float(np.median(st["err"]))
                    sv[f"srv_lp_err_p95_{nm}"] = float(np.percentile(st["err"], 95))
            # one-shot vs chunked error by offset after the last chunk boundary (prediction position q = n0-1+i)
            dl = (la.gather(1, tgt) - lc.gather(1, tgt)).abs()[:, 0].cpu().numpy()
            dtop = (la.argmax(1) != lc.argmax(1)).cpu().numpy()
            q = np.arange(n0 - 1, n0 - 1 + len(dl))
            off = q % J.CHUNK
            chunk_i = q // J.CHUNK
            by_off = {}
            for lo, hi in ((0, 16), (16, 128), (128, 512), (512, 2048)):
                mm = (chunk_i >= 1) & (off >= lo) & (off < hi)
                if mm.any():
                    by_off[f"{lo}-{hi}"] = dict(n=int(mm.sum()), lp_diff_mean=float(dl[mm].mean()),
                                                top1_flip=float(dtop[mm].mean()))
            mm = chunk_i == 0
            by_off["first_chunk"] = dict(n=int(mm.sum()), lp_diff_mean=float(dl[mm].mean()) if mm.any() else None,
                                         top1_flip=float(dtop[mm].mean()) if mm.any() else None)
            f_rep, n_rep, m_rep = route_cmp(ra, rb)
            f_fut, n_fut, m_fut = route_cmp(ra, rd, upto=len(ids) - 8)
            nrm = Ha.norm(dim=-1).mean()
            per_pass = [dict(rep=float((x - y).abs().max()), fut=float((x[:-8] - z[:-8]).abs().max()),
                             chunk=float((x - w).abs().max())) for x, y, z, w in zip(La, Lb, Ld, Lc)]
            out.append(dict(qid_hash=J.h256("m_tml", t["qid"])[:12], depth=P, n_tokens=len(ids),
                            state_norm_mean=float(nrm),
                            repeat_state_maxabs=float((Ha - Hb).abs().max()),
                            repeat_lp_maxabs=float((la.gather(1, tgt) - lb.gather(1, tgt)).abs().max()),
                            repeat_top1_agree=float((la.argmax(1) == lb.argmax(1)).float().mean()),
                            chunk_lp_maxabs=float((la.gather(1, tgt) - lc.gather(1, tgt)).abs().max()),
                            chunk_top1_agree=float((la.argmax(1) == lc.argmax(1)).float().mean()),
                            future_state_maxabs=float((Ha[:-8] - Hd[:-8]).abs().max()),
                            route_flips_repeat=f_rep, route_flips_future=f_fut, route_flips_chunk=route_cmp(ra, rc)[0]
                            if len(rc) == len(ra) else None, route_calls=len(ra), route_tokens=n_rep,
                            route_flip_margin_median_repeat=float(np.median(m_rep)) if m_rep else None,
                            route_flip_margin_median_future=float(np.median(m_fut)) if m_fut else None,
                            loop_end=per_pass, chunk_err_by_offset=by_off, **sv))
            print(json.dumps({k: v for k, v in out[-1].items() if k not in ("loop_end",)}), flush=True)
            del Ha, Hb, Hc, Hd, La, Lb, Lc, Ld
            torch.cuda.empty_cache()
    os.makedirs(MOUT, exist_ok=True)
    tag = (f"{'fp32' if dt == torch.float32 else 'bf16'}{'_det' if a.deterministic else ''}"
           f"{'_nokernels' if os.environ.get('USE_HUB_KERNELS', 'YES').upper() in ('NO', '0', 'FALSE') else ''}")
    json.dump(dict(dtype=str(dt), deterministic=bool(a.deterministic), rows=out, gpu=torch.cuda.get_device_name()),
              open(f"{MOUT}/determinism_{tag}.json", "w"), indent=1)


def task_serve(a, rest):
    """Serving runtime same-path noise. Re-score the 100 J0 traces (same selection as jkl_hf j0) on this SGLang server
    twice: concurrency 1 and concurrency 32, and compare each with the stored j1s scores (concurrency 32, whole panel
    in flight) and with each other: greedy agreement and |lp| differences of the reference against itself."""
    sys.path.insert(0, "src")
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    b, _ = ap.parse_known_args(rest)
    from g_gen_util import Client, run_pool
    from jkl_common import MAN, load_jsonl, h256
    P = b.depth
    c = Client("tml", b.backend, b.port)
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_tml.jsonl")
         if int(h256("jkl_j0_subset", t["qid"])[:8], 16) % 19 == 0 and t["role"] == "main"]
    T.sort(key=lambda t: len(t["prompt_ids"]) + len(t["ids"]))
    n = min(a.n, len(T))
    T = [T[int(i * (len(T) - 1) / max(1, n - 1))] for i in range(n)]
    srv = {}
    for l in open(f"{OUT}/j1s/tml_r{P}/index.jsonl"):
        r = json.loads(l)
        srv[(r["qid"], r["writer"], r["seed"], r["role"])] = f"{OUT}/j1s/tml_r{P}/{r['file']}"
    res = {}
    for conc in (1, 32):
        od = f"{MOUT}/serve_r{P}_c{conc}"
        os.makedirs(od, exist_ok=True)
        path = f"{od}/index.jsonl"
        done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
        jobs = []
        for t in T:
            k = h256("m_tml_serve", t["qid"], t["writer"], t["seed"], t["role"], P, conc)[:16]
            if k not in done:
                jobs.append(dict(k=k, t=t))

        def one(j, od=od):
            t = j["t"]
            ids = t["prompt_ids"] + t["ids"]
            lp, top = c.seq_lp_top(ids, len(t["prompt_ids"]), 20)
            np.savez_compressed(f"{od}/{j['k']}.npz", lp=np.asarray(lp, np.float32),
                                top_ids=np.asarray([[i for i, _ in r] + [-1] * (20 - len(r)) for r in top], np.int32),
                                top_lp=np.asarray([[v for _, v in r] + [np.nan] * (20 - len(r)) for r in top], np.float16))
            return dict(key=j["k"], qid=t["qid"], writer=t["writer"], seed=t["seed"], role=t["role"], n=len(lp))
        fail = run_pool(jobs, one, path, conc, f"m_tml serve r{P} c{conc}")
        if fail:
            return 3
        res[conc] = {(r["qid"], r["writer"], r["seed"], r["role"]): f"{od}/{r['key']}.npz"
                     for r in map(json.loads, open(path))}

    def top1(z):
        t = z["top_lp"].astype(np.float32)
        t = np.where(np.isfinite(t), t, -1e9)
        return np.take_along_axis(z["top_ids"], np.argmax(t, 1)[:, None], 1)[:, 0]

    out = {}
    for name, A_, B_ in (("c1_vs_c32", res[1], res[32]), ("c1_vs_j1s", res[1], srv), ("c32_vs_j1s", res[32], srv)):
        err, agr, gaps = [], [], []
        for k, fa in A_.items():
            fb = B_.get(k)
            if not fb:
                continue
            za, zb = np.load(fa), np.load(fb)
            n_ = min(len(za["lp"]), len(zb["lp"]))
            err.append(np.abs(za["lp"][:n_] - zb["lp"][:n_]))
            agr.append(top1(za)[:n_] == top1(zb)[:n_])
            gaps.append(np.minimum(server_margin(za["top_lp"][:n_]), server_margin(zb["top_lp"][:n_])))
        e, g, m = np.concatenate(err), np.concatenate(agr), np.concatenate(gaps)
        out[name] = dict(n_traces=len(err), n_positions=int(len(e)), greedy_agreement=float(g.mean()),
                         lp_err_median=float(np.median(e)), lp_err_p95=float(np.percentile(e, 95)),
                         lp_err_max=float(e.max()), agreement_margin_ge_0p1=float(g[m >= .1].mean()),
                         exact_lp_equal_frac=float((e == 0).mean()))
    os.makedirs(RES, exist_ok=True)
    json.dump(out, open(f"{RES}/serve_noise_r{P}.json", "w"), indent=1)
    print(json.dumps(out, indent=1))
    return 0


def task_dump(a):
    """GPU. Per-position HF outputs on the J0 traces (default chunked path, as every HF lane uses): emitted-token lp,
    top-1, top-1 - top-2 margin. One file per dtype; compare dtypes / to serving with --task xcmp."""
    import torch
    sys.path.insert(0, "src")
    import jkl_hf as J
    from jkl_common import MAN, SD, load_jsonl
    torch.set_grad_enabled(False)
    dt = torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16
    R = J.Runner("tml", dtype=dt)
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_tml.jsonl") if J.j0_subset(t["qid"]) and t["role"] == "main"]
    T.sort(key=lambda t: len(t["prompt_ids"]) + len(t["ids"]))
    n = min(a.n, len(T))
    T = [T[int(i * (len(T) - 1) / max(1, n - 1))] for i in range(n)]
    tag = f"{'fp32' if dt == torch.float32 else 'bf16'}"
    od = f"{MOUT}/dump_{tag}"
    os.makedirs(od, exist_ok=True)
    for t in T:
        ids = t["prompt_ids"] + t["ids"]
        n0 = len(t["prompt_ids"])
        for P in SD["tml"]:
            fn = f"{od}/{J.h256('m_tml_dump', t['qid'], t['writer'], t['seed'], t['role'], P)[:16]}.npz"
            if os.path.exists(fn):
                continue
            H, _, _ = R.forward(ids, P)
            L = R.logp(H[n0 - 1:-1].float())
            tg = torch.as_tensor(ids[n0:], device=L.device)[:, None]
            t2 = L.topk(2, dim=-1)
            np.savez_compressed(fn, lp=L.gather(1, tg)[:, 0].cpu().numpy(), top1=t2.indices[:, 0].cpu().numpy(),
                                gap=(t2.values[:, 0] - t2.values[:, 1]).cpu().numpy(),
                                key=np.asarray([t["qid"], str(t["writer"]), str(t["seed"]), t["role"], str(P)]))
            del H, L
            torch.cuda.empty_cache()
    print(f"[m_tml dump {tag}] {len(T)} traces", flush=True)
    return 0


def task_xcmp(a):
    """CPU. HF bf16 vs HF fp32 (same implementation, precision only) and each vs serving, on identical positions."""
    import glob
    os.makedirs(RES, exist_ok=True)
    srv = {}
    for P in (1, 5):
        for l in open(f"{OUT}/j1s/tml_r{P}/index.jsonl"):
            r = json.loads(l)
            srv[(r["qid"], str(r["writer"]), str(r["seed"]), r["role"], str(P))] = f"{OUT}/j1s/tml_r{P}/{r['file']}"
    out = {}
    for P in ("1", "5"):
        acc = collections.defaultdict(list)
        for fa in glob.glob(f"{MOUT}/dump_bf16/*.npz"):
            fb = fa.replace("dump_bf16", "dump_fp32")
            if not os.path.exists(fb):
                continue
            za, zb = np.load(fa), np.load(fb)
            k = tuple(za["key"].tolist())
            if k[4] != P or k not in srv:
                continue
            zs = np.load(srv[k])
            n = min(len(za["lp"]), len(zb["lp"]), len(zs["lp"]))
            sa = margin_stats(za["lp"], za["top1"], za["gap"], zs["lp"], zs["top_ids"], zs["top_lp"])
            sb = margin_stats(zb["lp"], zb["top1"], zb["gap"], zs["lp"], zs["top_ids"], zs["top_lp"])
            acc["bf16_fp32_agree"].append(za["top1"][:n] == zb["top1"][:n])
            acc["bf16_fp32_err"].append(np.abs(za["lp"][:n] - zb["lp"][:n]))
            acc["gap"].append(np.minimum(za["gap"][:n], zb["gap"][:n]))
            acc["bf16_srv_agree"].append(sa["agree"])
            acc["fp32_srv_agree"].append(sb["agree"])
            acc["bf16_srv_err"].append(sa["err"])
            acc["fp32_srv_err"].append(sb["err"])
            # do the two precisions disagree with serving at the same positions?
            acc["both_wrong"].append((~sa["agree"][:n]) & (~sb["agree"][:n]))
            acc["any_wrong"].append((~sa["agree"][:n]) | (~sb["agree"][:n]))
        if not acc:
            continue
        d = {k: np.concatenate(v) for k, v in acc.items()}
        g = d["gap"]
        out[f"P{P}"] = dict(n_positions=int(len(d["bf16_fp32_agree"])),
                            hf_bf16_vs_hf_fp32_greedy=float(d["bf16_fp32_agree"].mean()),
                            hf_bf16_vs_hf_fp32_lp_err_median=float(np.median(d["bf16_fp32_err"])),
                            hf_bf16_vs_hf_fp32_lp_err_p95=float(np.percentile(d["bf16_fp32_err"], 95)),
                            hf_bf16_vs_hf_fp32_greedy_margin_ge_0p1=float(d["bf16_fp32_agree"][g >= .1].mean()),
                            hf_bf16_vs_serving_greedy=float(d["bf16_srv_agree"].mean()),
                            hf_fp32_vs_serving_greedy=float(d["fp32_srv_agree"].mean()),
                            hf_bf16_vs_serving_lp_err_median=float(np.median(d["bf16_srv_err"])),
                            hf_fp32_vs_serving_lp_err_median=float(np.median(d["fp32_srv_err"])),
                            serving_flip_shared_by_both_precisions=float(d["both_wrong"].sum() / max(d["any_wrong"].sum(), 1)))
    json.dump(out, open(f"{RES}/precision_xcmp.json", "w"), indent=1)
    print(json.dumps(out, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--j1dir", default=f"{OUT}/j1/tml")
    ap.add_argument("--tag", default="", help="suffix for result files (e.g. _fp32)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--max_len", type=int, default=6000)
    ap.add_argument("--deterministic", action="store_true")
    a, rest = ap.parse_known_args()
    if a.task == "margin":
        return task_margin(a)
    if a.task == "dump":
        return task_dump(a)
    if a.task == "xcmp":
        return task_xcmp(a)
    if a.task == "serve":
        return task_serve(a, rest)
    if a.task == "determinism":
        return task_determinism(a)
    raise SystemExit(f"unknown task {a.task}")


if __name__ == "__main__":
    sys.exit(main())
