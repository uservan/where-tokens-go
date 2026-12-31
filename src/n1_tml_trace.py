"""Phase N1: localize where the TML HF port stops matching the native SGLang engine (and finish the Phase M OOM cases).

--task layers  For each prefix dumped by the hooked SGLang server (n1_tml_native.py --task dump): the HF port
               (JKL_DTYPE bf16 | fp32) on the same ids with read-only hooks on every decoder layer and every router.
               Per visit (layer, pass) in execution order: relative L2 difference of the residual (layer output ==
               SGLang state.partial after the layer) at the dumped window (last 64 prefix positions), and router top-8
               set agreement at EVERY position, with the SGLang router margin (8th - 9th score) where the sets differ.
               First diverging visit per position = the first visit whose expert set differs. Final distribution:
               HF top-1 vs SGLang top-1 at every scored position.
               -> outputs/phase_n/n1/tml_trace/layers_{dtype}_p{P}.json (per prefix) ; aggregated by n1_stats
--task oom4    The 4 longest Phase M J0 traces whose fp32 dump ran out of memory: memory-safe fp32 forward in 512-token
               chunks (cache carried), plus one-shot forwards of the leading 2048 / 4096 tokens to compare the
               overlapping positions (chunked vs one-shot). Emitted-token lp / top-1 / margin saved in the Phase M
               dump layout (new directory; Phase M outputs untouched) so the bf16-vs-fp32 cross-check covers 40/40.
               -> outputs/phase_n/n1/tml_diag/dump_fp32_c512/*.npz, results/phase_n/n1/tml_oom4.json
  JKL_DTYPE=fp32 PYTHONPATH=src python src/n1_tml_trace.py --task layers --depth 5
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import torch

from n1_common import OUT, RES, gen_path, load_jsonl, prefix_ids, prefix_path, wjson


def bf16_from_bits(a):
    return torch.from_numpy(a.astype(np.int16)).view(torch.bfloat16).float()


def load_sgl_dump(d):
    """concatenate the per-call npz files of one request -> (window states {(l, p): [n, d]}, window pos,
    gates {(l, p): (pos, ids, margin)})."""
    H, pos, G = {}, None, {}
    for f in sorted(glob.glob(f"{d}/*.npz")):
        z = np.load(f)
        for k in z.files:
            if k.startswith("h_l"):
                l, p = k[3:].split("_p")
                H.setdefault((int(l), int(p)), []).append(z[k])
            elif k == "pos":
                pos = z[k] if pos is None else np.concatenate([pos, z[k]])
            elif k.startswith("g_ids_l"):
                l, p = k[7:].split("_p")
                key = (int(l), int(p))
                G.setdefault(key, []).append((z[f"g_pos_l{l}_p{p}"], z[k], z[f"g_margin_l{l}_p{p}"]))
    H = {k: torch.cat([bf16_from_bits(x) if x.dtype == np.int16 else torch.from_numpy(x) for x in v]) for k, v in H.items()}
    G = {k: tuple(np.concatenate([x[i] for x in v]) for i in range(3)) for k, v in G.items()}
    return H, pos, G


def hf_hooks(R):
    """read-only hooks: per call, layer outputs and router top-8 ids, keyed (layer, pass) in call order."""
    rec = dict(h={}, g={}, cnt={}, gcnt={}, win=None, off=0)
    layers = R.loc["layers"]

    def mk(li):
        def h(mod, inp, out):
            t = out[0] if isinstance(out, tuple) else out
            p = rec["cnt"].get(li, 0)
            rec["cnt"][li] = p + 1
            if rec["win"] is not None:
                w = rec["win"] - rec["off"]
                w = w[(w >= 0) & (w < t.shape[1])]
                if len(w):
                    rec["h"].setdefault((li, p), []).append(t[0, w].float().cpu())
        return h

    def mkg(li):
        def g(mod, inp, out):
            logits, w, idx = out
            p = rec["gcnt"].get(li, 0)
            rec["gcnt"][li] = p + 1
            rec["g"].setdefault((li, p), []).append(idx.sort(-1).values.cpu().numpy())
        return g
    hs = []
    for li, L in enumerate(layers):
        hs.append(L.register_forward_hook(mk(li)))
        for nm, mod in L.named_modules():
            if type(mod).__name__.endswith("TopKRouter"):
                hs.append(mod.register_forward_hook(mkg(li)))
    return rec, hs


@torch.no_grad()
def task_layers(a):
    import jkl_hf as J
    dt = torch.float32 if os.environ.get("JKL_DTYPE") == "fp32" else torch.bfloat16
    tag = "fp32" if dt == torch.float32 else "bf16"
    P = a.depth
    R = J.Runner("tml", dtype=dt)
    rec, _ = hf_hooks(R)
    G_ = {r["qid"]: r for r in load_jsonl(gen_path("tml", P))}
    Pf = {p["key"]: p for p in load_jsonl(prefix_path("tml", P))}
    idx = load_jsonl(f"{OUT}/native/tml_p{P}_dump/index.jsonl")
    out = []
    for r in idx:
        p = Pf[r["key"]]
        g = G_[p["qid"]]
        ids = prefix_ids(g, p)
        n0 = len(g["prompt_ids"])
        Hs, pos, Gs = load_sgl_dump(r["dump_dir"])
        if not Hs:
            continue
        rec["h"], rec["g"] = {}, {}
        rec["win"] = torch.as_tensor(pos, device=R.model.device)
        cache, hs = None, []
        for s0 in range(0, len(ids), a.chunk):
            rec["cnt"], rec["gcnt"], rec["off"] = {}, {}, s0
            Hc, cache, _ = R.forward(ids[s0:s0 + a.chunk], P, chunk=a.chunk, cache=cache)
            hs.append(Hc)
        H = torch.cat(hs)
        del cache
        rec["win"] = None
        rec["h"] = {k: torch.cat(v) for k, v in rec["h"].items()}
        visits = [(l, 0) for l in range(6)] + [(l, p_) for p_ in range(P) for l in range(6, 18)] + [(l, 0) for l in range(18, 24)]
        rows, first_div = [], np.full(len(ids), -1)
        for vi, (l, p_) in enumerate(visits):
            hh, sh = rec["h"].get((l, p_)), Hs.get((l, p_))
            row = dict(visit=vi, layer=l, pass_=p_ + 1)
            if hh is not None and sh is not None:
                d = (hh - sh).norm(dim=-1) / sh.norm(dim=-1).clamp_min(1e-12)
                row.update(rel_l2_mean=float(d.mean()), rel_l2_max=float(d.max()), exact_frac=float((hh == sh).all(-1).float().mean()))
            hg = rec["g"].get((l, p_))
            sg = Gs.get((l, p_))
            if hg is not None and sg is not None:
                hid = np.concatenate(hg)[:len(ids)]
                spos, sids, smg = sg
                sids = np.sort(sids.astype(np.int64), -1)
                o = np.argsort(spos)
                spos, sids, smg = spos[o], sids[o], smg[o]
                diff = (hid[spos] != sids).any(-1)
                row.update(route_agree=float(1 - diff.mean()), n_route_pos=int(len(spos)),
                           route_flip_margin_median=float(np.median(smg[diff])) if diff.any() else None,
                           route_flip_margin_p90=float(np.percentile(smg[diff], 90)) if diff.any() else None)
                newly = diff & (first_div[spos] < 0)
                first_div[spos[newly]] = vi
            rows.append(row)
        L = R.logp(H[n0 - 1:-1].float())
        z = np.load(f"{OUT}/native/tml_p{P}_dump/{r['key']}_srv.npz")
        hf_top1 = L.argmax(1).cpu().numpy()
        st = z["top_ids"][:, 0]
        n_ = min(len(st), len(hf_top1))
        out.append(dict(key=r["key"], n=len(ids), n_scored=int(n_), greedy_agree=float((hf_top1[:n_] == st[:n_]).mean()),
                        first_div_visit_hist={int(k): int(v) for k, v in zip(*np.unique(first_div, return_counts=True))},
                        visits=rows))
        print(f"[n1 trace {tag} p{P}] n={len(ids)} greedy={out[-1]['greedy_agree']:.4f} first visit with a route flip: "
              f"{min([v['visit'] for v in rows if v.get('route_agree', 1) < 1], default=None)}", flush=True)
        del H, L
        torch.cuda.empty_cache()
    wjson(f"{OUT}/tml_trace/layers_{tag}_p{P}.json", dict(dtype=tag, depth=P, rows=out))
    return 0


@torch.no_grad()
def task_oom4(a):
    import jkl_hf as J
    from jkl_common import MAN, SD
    dt = torch.float32
    R = J.Runner("tml", dtype=dt)
    T = [t for t in load_jsonl(f"{MAN}/discovery_traces_tml.jsonl") if J.j0_subset(t["qid"]) and t["role"] == "main"]
    T.sort(key=lambda t: len(t["prompt_ids"]) + len(t["ids"]))
    n = min(40, len(T))
    T = [T[int(i * (len(T) - 1) / max(1, n - 1))] for i in range(n)]
    od = f"{OUT}/tml_diag/dump_fp32_c512"
    os.makedirs(od, exist_ok=True)
    have = {os.path.basename(f) for f in glob.glob("outputs/phase_m/tml_diag/dump_fp32/*.npz")}
    res = []
    for t in T:
        ids = t["prompt_ids"] + t["ids"]
        n0 = len(t["prompt_ids"])
        for P in SD["tml"]:
            name = f"{J.h256('m_tml_dump', t['qid'], t['writer'], t['seed'], t['role'], P)[:16]}.npz"
            if name in have:
                continue
            fn = f"{od}/{name}"
            row = dict(name=name, depth=P, n_tokens=len(ids))
            H, _, _ = R.forward(ids, P, chunk=512)
            lp, top1, gap = [], [], []
            nxt = torch.as_tensor(ids[n0:], device=H.device)
            for s in range(0, len(nxt), 512):
                L = R.logp(H[n0 - 1 + s:n0 - 1 + s + min(512, len(nxt) - s)].float())
                lp.append(L.gather(1, nxt[s:s + 512, None])[:, 0])
                t2 = L.topk(2, dim=-1)
                top1.append(t2.indices[:, 0])
                gap.append(t2.values[:, 0] - t2.values[:, 1])
            lp, top1, gap = torch.cat(lp), torch.cat(top1), torch.cat(gap)
            if not os.path.exists(fn):
                np.savez_compressed(fn, lp=lp.cpu().numpy(), top1=top1.cpu().numpy(), gap=gap.cpu().numpy(),
                                    key=np.asarray([t["qid"], str(t["writer"]), str(t["seed"]), t["role"], str(P)]))
            # overlapping lengths: one-shot of the leading Lx tokens vs the 512-chunked run on the same positions
            for Lx in (2048, 4096):
                if Lx >= len(ids) or Lx <= n0 + 1:
                    continue
                try:
                    H1, _, _ = R.forward(ids[:Lx], P, chunk=Lx)
                    L1 = R.logp(H1[n0 - 1:Lx - 1].float())
                    l1 = L1.gather(1, nxt[:Lx - n0, None])[:, 0]
                    row[f"oneshot{Lx}_vs_c512_lp_max"] = float((l1 - lp[:Lx - n0]).abs().max())
                    row[f"oneshot{Lx}_vs_c512_top1_agree"] = float((L1.argmax(1) == top1[:Lx - n0]).float().mean())
                    del H1, L1
                except torch.OutOfMemoryError:
                    row[f"oneshot{Lx}"] = "oom"
                torch.cuda.empty_cache()
            res.append(row)
            print(json.dumps(row), flush=True)
            del H
            torch.cuda.empty_cache()
    wjson(f"{RES}/tml_oom4.json", dict(rows=res, note="memory-safe 512-chunk fp32 forward of the J0 traces whose Phase M fp32 dump OOMed"))
    return 0


def main():
    torch.set_grad_enabled(False)
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--depth", type=int, default=5)
    ap.add_argument("--chunk", type=int, default=2048)
    a = ap.parse_args()
    return {"layers": task_layers, "oom4": task_oom4}[a.task](a)


if __name__ == "__main__":
    sys.exit(main())
