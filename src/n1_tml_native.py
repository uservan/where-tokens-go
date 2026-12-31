"""Phase N1: TML native-hook validation against the SGLang server with the N1 plugin (script/run_n1_sgl.sh tmlhook).

--task ref    teacher-forced reference of every N1 prefix through the HOOKED server without a directive (rep h);
              compared with the default server (rep a: CUDA graphs + radix cache) by n1_stats: the plugin must not
              change native numerics.
--task edit   (design v2, 05:20) per prefix, n = 32 consecutive sites, the 40 trace tokens after the cut as fixed text:
                tf_<arm>   teacher-forced scoring of prefix + text[:-1] in ONE prefill with sites q0 = last prefix
                           position .. q0+31, arms none / identity / rollback / random: identity must equal none bit for
                           bit; the change at positions < q0 measures within-forward row coupling of the engine
                           (diagnostic: the MoE kernels depend on per-expert token counts).
                dec_<arm>  greedy decode of 40 tokens from the prefix with sites = the first 32 GENERATED positions
                           (the prefill stays native; every edit happens in a decode forward and is carried by the
                           cache); identity must reproduce none exactly; the first token (predicted by the native
                           prefill) must be bit-identical in every arm.
                batch      the same decodes submitted concurrently (rows share decode forwards) vs sequential.
                re_<arm>   teacher-forced re-scoring of prefix + decoded[:-1] with the same directive: argmax must equal
                           the decoded token (decode-with-edited-cache == one-shot recompute: cache persistence), with
                           the native none arm giving the noise floor of the same comparison.
--task dump   per-layer x pass residual capture (last 64 prefix positions) and router decisions (all positions) on 12
              prefixes spanning the bins, for the HF-vs-native divergence trace (n1_tml_trace.py).
  bash script/run_n1_sgl.sh GPU PORT tmlhook 5 TAG 'n1_tml_native.py --task ref' 'n1_tml_native.py --task edit'
"""
import argparse
import json
import os
import sys
import time
import uuid

import numpy as np
import requests

from n1_common import OUT, append_jsonl, done_keys, gen_path, load_jsonl, prefix_ids, prefix_path

N_EDIT, N_CONT = 32, 40


def post(url, body, tries=5):
    for att in range(tries):
        try:
            r = requests.post(f"{url}/generate", json=body, timeout=3600)
            r.raise_for_status()
            return r.json()
        except Exception:
            if att == tries - 1:
                raise
            time.sleep(5)


def rid(directive):
    return f"n1|{directive}|{uuid.uuid4().hex}" if directive else f"plain-{uuid.uuid4().hex}"


def tf(url, ids, start, directive=None, k=20):
    """teacher-forced lp of ids[start:] and top-k at their predicting positions."""
    rq = rid(directive)
    r = post(url, {"input_ids": ids, "rid": rq, "sampling_params": {"temperature": 1.0, "max_new_tokens": 1},
                   "return_logprob": True, "logprob_start_len": start - 1, "top_logprobs_num": k})
    n = len(ids) - start
    rows = r["meta_info"]["input_token_logprobs"][-n:]
    tops = r["meta_info"]["input_top_logprobs"][-n:]
    assert [x[1] for x in rows] == ids[start:]
    lp = np.asarray([x[0] for x in rows], np.float64)
    top = np.asarray([[t[1] for t in tp][:k] + [-1] * (k - len(tp)) for tp in tops], np.int64)
    tlp = np.asarray([[t[0] for t in tp][:k] + [np.nan] * (k - len(tp)) for tp in tops], np.float64)
    return lp, top, tlp, rq.split("|")[-1]


def dec(url, ids, n, directive=None, k=20):
    rq = rid(directive)
    r = post(url, {"input_ids": ids, "rid": rq, "sampling_params": {"temperature": 0.0, "max_new_tokens": n,
                                                                    "ignore_eos": True, "skip_special_tokens": False},
                   "return_logprob": True, "logprob_start_len": len(ids) - 1, "top_logprobs_num": k})
    out = r["output_ids"]
    lp = np.asarray([x[0] for x in r["meta_info"]["output_token_logprobs"]], np.float64)
    top = np.asarray([[t[1] for t in tp][:k] for tp in r["meta_info"]["output_top_logprobs"]], np.int64)
    return out, lp, top, rq.split("|")[-1]


def edit_dir(kind, q0, n, item, alpha=1.0):
    return f"op=edit;kind={kind};q0={q0};n={n};alpha={alpha if kind != 'identity' else 0.0};seed=417001;item={item}"


def task_ref(a, url):
    m, P = "tml", a.depth
    G = {r["qid"]: r for r in load_jsonl(gen_path(m, P))}
    od = f"{OUT}/ref/{m}_p{P}_h"
    os.makedirs(od, exist_ok=True)
    path = f"{od}/index.jsonl"
    done = done_keys(path)
    for p in load_jsonl(prefix_path(m, P)):
        if p["key"] in done:
            continue
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        lp, top, tlp, _ = tf(url, ids, len(g["prompt_ids"]))
        np.savez_compressed(f"{od}/{p['key']}.npz", lp=lp.astype(np.float32), top_ids=top.astype(np.int32),
                            top_lp=tlp.astype(np.float32))
        append_jsonl(path, [dict(key=p["key"], qid=p["qid"], n=len(lp), rep="h")])
    return 0


def task_edit(a, url):
    m, P = "tml", a.depth
    G = {r["qid"]: r for r in load_jsonl(gen_path(m, P))}
    od = f"{OUT}/native/{m}_p{P}_v2"
    os.makedirs(od, exist_ok=True)
    path = f"{od}/index.jsonl"
    done = done_keys(path)
    Pf = load_jsonl(prefix_path(m, P))
    if a.limit:
        Pf = sorted(Pf, key=lambda p: p["cut"])
        Pf = [Pf[int(i * (len(Pf) - 1) / max(1, a.limit - 1))] for i in range(a.limit)]
    arms = ["none", "identity"] + (["rollback", "random"] if P > 1 else [])
    for p in Pf:
        if p["key"] in done:
            continue
        t0 = time.time()
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        n0 = len(g["prompt_ids"])
        cont = g["ids"][p["cut"]:p["cut"] + N_CONT]
        q0 = len(ids) - 1
        res = dict(key=p["key"], qid=p["qid"], bin=p["bin"], cut=p["cut"], n_tokens=len(ids), depth=P)
        TF, DE, RE, UID = {}, {}, {}, {}
        qd = len(ids)  # decode arms: first edited position = first generated position (the prefill stays native)
        for arm in arms:
            dv = None if arm == "none" else edit_dir(arm, q0, N_EDIT, p["qid"])
            if len(cont) >= 2:
                TF[arm] = tf(url, ids + cont[:-1], n0, dv)
            dd = None if arm == "none" else edit_dir(arm, qd, N_EDIT, p["qid"])
            DE[arm] = dec(url, ids, N_CONT, dd)
            UID[arm] = DE[arm][3]
            RE[arm] = tf(url, ids + DE[arm][0][:-1], len(ids), dd)
        # batch: all arms submitted concurrently (decode rows share forwards) vs their sequential runs
        import concurrent.futures as cf
        with cf.ThreadPoolExecutor(len(arms)) as ex:
            futs = {arm: ex.submit(dec, url, ids, N_CONT, None if arm == "none" else edit_dir(arm, qd, N_EDIT, p["qid"]))
                    for arm in arms}
            DB = {arm: f.result() for arm, f in futs.items()}
        res["batch_tokens_equal_frac"] = float(np.mean([np.mean([x == y for x, y in zip(DB[a_][0], DE[a_][0])]) for a_ in arms]))
        res["batch_lp_max"] = float(max(np.abs(DB[a_][1] - DE[a_][1]).max() for a_ in arms))
        res["batch_identity_vs_none_tokens_equal"] = DB["identity"][0] == DB["none"][0]
        res["batch_identity_vs_none_lp_max"] = float(np.abs(DB["identity"][1] - DB["none"][1]).max())
        k0 = q0 - n0 + 1  # index (in the scored list) of the first token predicted from an edited position
        if TF:
            nl = TF["none"]
            res["tf_identity_vs_none_lp_max"] = float(np.abs(TF["identity"][0] - nl[0]).max())
            res["tf_identity_top_equal"] = bool((TF["identity"][1] == nl[1]).all())
            for arm in ("rollback", "random"):
                if arm in TF:
                    x = TF[arm]
                    res[f"tf_{arm}_prior_lp_max"] = float(np.abs(x[0][:k0] - nl[0][:k0]).max())
                    res[f"tf_{arm}_after_lp_absdiff_mean"] = float(np.abs(x[0][k0:] - nl[0][k0:]).mean())
                    res[f"tf_{arm}_after_top1_change"] = float((x[1][k0:, 0] != nl[1][k0:, 0]).mean())
        dn = DE["none"]
        for arm in ("rollback", "random"):
            if arm in DE:  # the first generated token is predicted from the (native) prefill: must be bit-identical
                res[f"dec_{arm}_first_lp_equal"] = bool(DE[arm][1][0] == dn[1][0] and (DE[arm][2][0] == dn[2][0]).all())
        res["dec_identity_tokens_equal"] = DE["identity"][0] == dn[0]
        res["dec_identity_lp_max"] = float(np.abs(DE["identity"][1] - dn[1]).max())
        for arm in arms:
            out = DE[arm][0]
            r_ = RE[arm]
            # r_ scores ids + out[:-1] from len(ids): entry i is the distribution that predicted out[i] (i < 39)
            res[f"re_{arm}_argmax_agree"] = float((r_[1][:, 0] == np.asarray(out[:-1])).mean())
            res[f"re_{arm}_lp_absdiff_max"] = float(np.abs(r_[0] - DE[arm][1][:-1]).max())
            res[f"re_{arm}_lp_absdiff_median"] = float(np.median(np.abs(r_[0] - DE[arm][1][:-1])))
            if arm in ("rollback", "random"):
                res[f"dec_{arm}_tokens_changed_frac"] = float(np.mean([x != y for x, y in zip(out, dn[0])]))
                ef = f"{OUT}/sgl/{a.tag}/edits/{UID[arm]}.jsonl"
                lg = load_jsonl(ef) if os.path.exists(ef) else []
                res[f"dec_{arm}_n_edits_logged"] = len(lg)
                if lg:
                    res[f"dec_{arm}_u_norm_median"] = float(np.median([x["u"] for x in lg]))
                    res[f"dec_{arm}_delta_norm_median"] = float(np.median([x["delta"] for x in lg]))
                    res[f"dec_{arm}_h_norm_median"] = float(np.median([x["h"] for x in lg]))
        res["sec"] = round(time.time() - t0, 1)
        append_jsonl(path, [res])
        print(f"[n1 tml native p{P}] {p['bin']} n={len(ids)} ident_tf={res.get('tf_identity_vs_none_lp_max')} "
              f"ident_dec={res['dec_identity_tokens_equal']} re_none={res['re_none_argmax_agree']:.3f} "
              f"re_rb={res.get('re_rollback_argmax_agree')} {res['sec']}s", flush=True)
    return 0


def task_dump(a, url):
    m, P = "tml", a.depth
    G = {r["qid"]: r for r in load_jsonl(gen_path(m, P))}
    Pf = sorted(load_jsonl(prefix_path(m, P)), key=lambda p: p["cut"])
    n = min(a.n_dump, len(Pf))
    Pf = [Pf[int(i * (len(Pf) - 1) / max(1, n - 1))] for i in range(n)]
    od = f"{OUT}/native/{m}_p{P}_dump"
    os.makedirs(od, exist_ok=True)
    path = f"{od}/index.jsonl"
    done = done_keys(path)
    for p in Pf:
        if p["key"] in done:
            continue
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        lo = max(0, len(ids) - 64)
        lp, top, tlp, uid = tf(url, ids, len(g["prompt_ids"]), f"op=dump;lo={lo};hi={len(ids)}")
        np.savez_compressed(f"{od}/{p['key']}_srv.npz", lp=lp, top_ids=top, top_lp=tlp)
        append_jsonl(path, [dict(key=p["key"], qid=p["qid"], uid=uid, lo=lo, n=len(ids), dump_dir=f"{OUT}/sgl/{a.tag}/dump/{uid}")])
    return 0


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--tag", required=True, help="lane tag (the plugin writes under outputs/phase_n/n1/sgl/TAG)")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n_dump", type=int, default=12)
    a = ap.parse_args()
    url = f"http://127.0.0.1:{a.port}"
    return {"ref": task_ref, "edit": task_edit, "dump": task_dump}[a.task](a, url)


if __name__ == "__main__":
    sys.exit(main())
