"""Phase O0(b): reconstruct the N2 650 blind IDs, Ouro top-up manifest and statistics (CPU; N2 files read-only).

  python src/o0_n2.py --task manifest   freeze outputs/phase_o/o0/manifest_topup.json once (refuses to change a frozen
                                        manifest) + results/phase_o/o0/manifest_hashes.json (ID hashes only)
  python src/o0_n2.py --task keys       expected vs present keys per block -> results/phase_o/o0/topup_keys.csv
  python src/o0_n2.py --task stats      results/phase_o/o0/n2_*.csv (initial 132 / incremental / cumulative kept apart)

Estimator = N2's (n2_stats): p_correct@1024 total generated tokens, D writer minus S writer, readers S/D x seeds
14102/14103 averaged within ID, datasets equal within domain, domains equal; DomJoint cluster bootstrap (10,000 draws,
seed 417, centered plus-one p). The cumulative estimate contains the initial 132 and is NOT an independent confirmation.
"""
import argparse
import collections
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import o0_common as C0  # noqa: E402
from n2_common import BUDGETS, FAIL_COST, MAIN_CUT, PRIMARY_BUDGET, READER_SEEDS, has_proposal, items  # noqa: E402
from jkl_common import wcsv  # noqa: E402


def blind_items():
    return [q for q in items("nat") if q["split"] == "blind"]


def all_keys():
    have = set()
    for P in (C0.S, C0.MIDW, C0.D):
        have |= C0.keys_in(C0.wpath(C0.N2GEN, P), C0.wpath(C0.GEN0, P))
    for R in (C0.S, C0.D):
        have |= C0.keys_in(C0.cpath(C0.N2GEN, R), C0.cpath(C0.GEN0, R))
    return have


def task_manifest():
    B = blind_items()
    assert len(B) == 650, len(B)
    W = {P: C0.writers_union(P) for P in (C0.S, C0.D)}
    have = all_keys()
    init = sorted(q["qid"] for q in B if C0.complete(q["qid"], W, have))
    blocks = C0.make_blocks(B, W, have)
    man = dict(cfg="phase-o0-v1", frozen=time.strftime("%Y-%m-%dT%H:%M:%S%z"), n_blind=len(B), initial_complete=init,
               n_initial=len(init), blocks=blocks, block_ranks=list(C0.BLOCK_RANKS),
               note="b0 = repair of IDs with both Ouro writers but an incomplete crossing (N2 block-2 reader lane ran "
                    "before the D writers finished); b1..b4 = IDs with no Ouro writer, balanced over the 8 datasets by "
                    "stable hash rank (cumulative 10/25/50/all per dataset); s20 = frozen 20% (sub20 blind) for Ouro "
                    "writer 3 vs 4 with identical readers 1 and 4")
    missing = set(q["qid"] for q in B) - set(init)
    topup = set(blocks["b0"]) | {x for k in ("b1", "b2", "b3", "b4") for x in blocks[k]}
    assert missing == topup, (len(missing), len(topup))
    man["n_missing"] = len(missing)
    if os.path.exists(C0.MANIFEST):
        old = C0.load_manifest()
        if old["initial_complete"] != init and old["n_initial"] != man["n_initial"]:
            print("[o0 manifest] frozen manifest exists and differs in the initial set; keeping the frozen one")
        print(f"[o0 manifest] frozen {old['frozen']}: {old['n_initial']} initial, {old['n_missing']} missing; unchanged")
        man = old
    else:
        os.makedirs(C0.OUT0, exist_ok=True)
        json.dump(man, open(C0.MANIFEST + ".tmp", "w"), indent=1)
        os.replace(C0.MANIFEST + ".tmp", C0.MANIFEST)
    os.makedirs(C0.RES0, exist_ok=True)
    ds = {q["qid"]: q["dataset"] for q in B}
    hashes = dict(frozen=man["frozen"], n_blind=man["n_blind"], blind_sha=C0.ids_sha(ds), n_initial=man["n_initial"],
                  initial_sha=C0.ids_sha(man["initial_complete"]), n_missing=man["n_missing"],
                  blocks={k: dict(n=len(v), sha=C0.ids_sha(v), by_dataset=dict(collections.Counter(ds[x] for x in v)))
                          for k, v in man["blocks"].items()})
    json.dump(hashes, open(f"{C0.RES0}/manifest_hashes.json", "w"), indent=1)
    print(json.dumps({k: v["n"] for k, v in hashes["blocks"].items()}), "initial", man["n_initial"], "missing",
          man["n_missing"])


def task_keys(quiet=False):
    man = C0.load_manifest()
    W = {P: C0.writers_union(P) for P in (C0.S, C0.MIDW, C0.D)}
    have = all_keys()
    rows = []
    for b, ids in man["blocks"].items():
        wr = (C0.MIDW,) if b == "s20" else (C0.S, C0.D)
        exp = unk = pres = comp = 0
        for q in ids:
            ks, u = C0.expected_keys(q, W, wr)
            exp += len(ks)
            unk += u
            pres += sum(k in have for k in ks)
            comp += (u == 0 and all(k in have for k in ks))
        rows.append(dict(block=b, n_ids=len(ids), writers="/".join(map(str, wr)), readers="1/4",
                         expected_keys_known=exp, present=pres, pending_known=exp - pres, writers_missing=unk,
                         ids_complete=comp, ids_pending=len(ids) - comp))
    os.makedirs(C0.RES0, exist_ok=True)
    wcsv(f"{C0.RES0}/topup_keys.csv", rows)
    if not quiet:
        for r in rows:
            print(r)
    return rows


# ------------------------------------------------------------------------------------------------ statistics
def load_all():
    import n2_stats as S2
    Q = {q["qid"]: q for q in items("nat")}
    W, C = {}, {}
    for P in (C0.S, C0.MIDW, C0.D):
        for qid, r in C0.writers_union(P).items():
            _, v = S2.grade_text("ouro", r["kind"], r["out"], r["gold"], r["n_options"])
            r["verdict"] = v if r["finish"] == "stop" else "unfinished"
            W[(qid, P)] = r
    for R in (C0.S, C0.D):
        for r in C0.conts_union(R).values():
            _, v = S2.grade_text("ouro", r["kind"], r["out"], r["gold"], r["n_options"])
            r["verdict"] = v if r["finish"] == "stop" else "unfinished"
            C[(r["qid"], r["writer"], R, r["cut"], r["arm"], r["seed"])] = r
    return Q, W, C


def cells(Q, W, C, units, writers, readers, cut=MAIN_CUT, arm="clean"):
    """n2_stats.cells generalised to any writer pair / reader pair; identical cell definitions."""
    out, st = {}, {}
    for qid in units:
        if any((qid, w) not in W for w in writers):
            continue
        cell, s0, ok = {}, {}, True
        for w in writers:
            wr = W[(qid, w)]
            lv = C0.live(wr, cut)
            s0[w] = "live" if lv else "closed_before_cut"
            for R in readers:
                for s in READER_SEEDS:
                    if not lv:
                        cell[(w, R, s)] = dict(n_total=wr["n_gen"], finished=wr["finish"] == "stop", verdict=wr["verdict"])
                        continue
                    r = C.get((qid, w, R, cut, arm, s))
                    if r is None:
                        ok = False
                        continue
                    cell[(w, R, s)] = dict(n_total=r["n_header"] + r.get("n_body", cut) + r["n_gen"],
                                           finished=r["finish"] == "stop", verdict=r["verdict"])
        if ok:
            out[qid], st[qid] = cell, s0
    return out, st


def analyse_set(name, units, Q, W, C, writers, readers, res, tok_text=None):
    import n2_stats as S2
    from i_boot import row
    lo_w, hi_w = writers
    cl, st = cells(Q, W, C, units, writers, readers)
    u = sorted(cl)
    base = dict(set=name, writers=f"{lo_w}v{hi_w}", readers="/".join(map(str, readers)), n_target=len(units))
    if not u:
        res["primary"].append(dict(base, contrast=f"writer_{hi_w}_minus_{lo_w}_p_correct", budget=PRIMARY_BUDGET, n=0,
                                   note="no complete crossing yet"))
        return
    J = S2.DomJoint(u, Q)
    mw = lambda d, w: np.mean([d[(w, R, s)] for R in readers for s in READER_SEEDS])
    ce = lambda d, w, R: np.mean([d[(w, R, s)] for s in READER_SEEDS])
    for B in BUDGETS:
        succ = {q: {k: float(S2.outcome(r, B)[0] == "correct") for k, r in c.items()} for q, c in cl.items()}
        diff = {q: mw(d, hi_w) - mw(d, lo_w) for q, d in succ.items()}
        pt, bs, n, nds = J.stat(diff)
        res["primary" if B == PRIMARY_BUDGET else "budgets"].append(
            row(dict(base, contrast=f"writer_{hi_w}_minus_{lo_w}_p_correct", budget=B), pt, bs, n, nds))
        for w in writers:
            for R in readers:
                pt, bs, n, nds = J.stat({q: ce(d, w, R) for q, d in succ.items()})
                res["cells"].append(row(dict(base, budget=B, writer=w, reader=R, measure="p_correct"), pt, bs, n, nds))
        if B != PRIMARY_BUDGET:
            continue
        # early-finish (closure) decomposition, both-live and no-explicit-answer subset
        cat = {q: ("both_finished" if all(v == "closed_before_cut" for v in st[q].values()) else
                   "both_live" if all(v == "live" for v in st[q].values()) else "one_finished") for q in u}
        for c in ("both_finished", "one_finished", "both_live"):
            pt, bs, n, nds = J.stat({q: (diff[q] if cat[q] == c else 0.0) for q in u})
            res["decomposition"].append(row(dict(base, component=c, n_in_component=sum(v == c for v in cat.values())),
                                            pt, bs, n, nds))
        bl = {q: diff[q] for q in u if cat[q] == "both_live"}
        pt, bs, n, nds = J.stat(bl)
        res["subsets"].append(row(dict(base, subset="both_live"), pt, bs, n, nds))
        if tok_text is not None:
            af = {q: diff[q] for q in bl if not any(has_proposal(tok_text(W[(q, w)], MAIN_CUT)) for w in writers)}
            pt, bs, n, nds = J.stat(af)
            res["subsets"].append(row(dict(base, subset="both_live_no_explicit_answer"), pt, bs, n, nds))
        # per domain, leave-one-domain-out, leave-one-dataset-out
        for dom in sorted({Q[x]["domain"] for x in u}):
            Jd = S2.DomJoint([x for x in u if Q[x]["domain"] == dom], Q)
            pt, bs, n, nds = Jd.stat(diff)
            res["per_domain"].append(row(dict(base, domain=dom), pt, bs, n, nds))
            Jl = S2.DomJoint([x for x in u if Q[x]["domain"] != dom], Q)
            pt, bs, n, nds = Jl.stat(diff)
            res["lodo"].append(row(dict(base, left_out=f"domain:{dom}"), pt, bs, n, nds))
        for ds in sorted({Q[x]["dataset"] for x in u}):
            Jl = S2.DomJoint([x for x in u if Q[x]["dataset"] != ds], Q)
            pt, bs, n, nds = Jl.stat(diff)
            res["lodo"].append(row(dict(base, left_out=f"dataset:{ds}"), pt, bs, n, nds))
        # failure and cap statistics (outcome mix per writer x reader, writer caps, continuation caps)
        mix = collections.Counter()
        for q, c in cl.items():
            for (w, R, s), r in c.items():
                mix[(w, R, S2.outcome(r, B)[0])] += 1
        for (w, R, o), v in sorted(mix.items()):
            res["failures"].append(dict(base, budget=B, writer=w, reader=R, outcome=o, n=v))
        for w in writers:
            ws = [W[(q, w)] for q in u]
            res["caps"].append(dict(base, role="writer", depth=w, n=len(ws),
                                    frac_writer_cap_8192=round(float(np.mean([x["finish"] != "stop" for x in ws])), 4),
                                    frac_closed_before_cut=round(float(np.mean([not C0.live(x) for x in ws])), 4)))
        for R in readers:
            cs = [C[(q, w, R, MAIN_CUT, "clean", s)] for q in u for w in writers for s in READER_SEEDS
                  if (q, w, R, MAIN_CUT, "clean", s) in C]
            if cs:
                res["caps"].append(dict(base, role="reader", depth=R, n=len(cs),
                                        frac_continuation_cap_4096=round(float(np.mean([x["finish"] != "stop" for x in cs])), 4),
                                        tokens_to_correct_fail_cost=FAIL_COST))
    res["coverage"].append(dict(base, n_complete=len(u), by_dataset=json.dumps(dict(collections.Counter(Q[x]["dataset"] for x in u)))))


def three_writers_132(man, res):
    """All three writers (TML, Dory, Ouro) on the original common 132 Ouro IDs, N2 estimator, N2 data only."""
    import n2_stats as S2
    from i_boot import row
    from n2_common import SD
    ids = man["initial_complete"]
    for m in ("tml", "dory", "ouro"):
        S, D = SD[m]
        Q, W, C = S2.load(m)
        cl, _ = S2.cells(m, Q, W, C, MAIN_CUT, "clean", ids)
        u = sorted(cl)
        J = S2.DomJoint(u, Q)
        mw = lambda d, w: np.mean([d[(w, R, s)] for R in (S, D) for s in READER_SEEDS])
        for B in (PRIMARY_BUDGET,) + tuple(b for b in BUDGETS if b != PRIMARY_BUDGET):
            succ = {q: {k: float(S2.outcome(r, B)[0] == "correct") for k, r in c.items()} for q, c in cl.items()}
            pt, bs, n, nds = J.stat({q: mw(d, D) - mw(d, S) for q, d in succ.items()})
            res["three_writers_132"].append(row(dict(set="initial_132", model=m, S=S, D=D, budget=B,
                                                     contrast="D_writer_minus_S_writer_p_correct"), pt, bs, n, nds))
            for w in (S, D):
                pt, bs, n, nds = J.stat({q: mw(d, w) for q, d in succ.items()})
                res["three_writers_132"].append(row(dict(set="initial_132", model=m, S=S, D=D, budget=B,
                                                         contrast=f"level_writer_{w}"), pt, bs, n, nds))


def done_blocks():
    """blocks whose O0 lanes (script/lanes_oa.json) all logged 'all done'; b0 also needs its writers (from N2)."""
    from o_status import o0_block_of
    log = open("outputs/phase_i/logs/i.log", errors="replace").read()
    by = collections.defaultdict(list)
    for L in json.load(open("script/lanes_oa.json"))["lanes"]:
        b = o0_block_of(L["tag"])
        if b:
            by[b].append(f"[i] {L['tag']} all done" in log)
    return {b for b, v in by.items() if v and all(v)}


def task_stats():
    from i_boot import add_bh
    import n2_stats as S2
    man = C0.load_manifest()
    Q, W, C = load_all()
    res = collections.defaultdict(list)
    init = man["initial_complete"]
    done_b = done_blocks()
    blk = lambda names: sorted({x for k in names if k in done_b for x in man["blocks"][k]})
    incr = blk(("b0", "b1", "b2", "b3", "b4"))
    tt = lambda wr, cut: S2._prefix_text("ouro", wr, cut)
    res["blocks_included"].append(dict(done_blocks=";".join(sorted(done_b)), note="interim selection guard: only blocks whose "
                                       "O0 lanes all logged 'all done' enter any estimate (IDs whose writers closed before "
                                       "the cut complete first, which is the N2 block-2 bias)"))
    for name, units in (("initial_132", init), ("incremental", incr), ("cumulative", sorted(set(init) | set(incr))),
                        ("incremental_b0_repair", blk(("b0",))),
                        ("n2_blocks12_repaired_162", sorted(set(init) | set(blk(("b0",)))))):
        analyse_set(name, units, Q, W, C, (C0.S, C0.D), (C0.S, C0.D), res, tt)
    if "s20" in done_b:  # 3 vs 4 only on s20 IDs whose 1/4 crossing is also complete by block (initial or done blocks)
        s20 = sorted(set(man["blocks"]["s20"]) & (set(init) | set(incr)))
        res["blocks_included"].append(dict(done_blocks="s20", note=f"s20 IDs with a block-complete 1/4 crossing: {len(s20)} "
                                           f"of {len(man['blocks']['s20'])}"))
        cl3, _ = cells(Q, W, C, s20, (C0.S, C0.MIDW, C0.D), (C0.S, C0.D))
        for w in ((C0.MIDW, C0.D), (C0.S, C0.MIDW), (C0.S, C0.D)):
            analyse_set("s20_common_all_three_writers", sorted(cl3), Q, W, C, w, (C0.S, C0.D), res)
    three_writers_132(man, res)
    os.makedirs(C0.RES0, exist_ok=True)
    for k, v in res.items():
        wcsv(f"{C0.RES0}/n2_{k}.csv", add_bh(v) if v and any("p" in r for r in v) else v)
    for r in res["primary"]:
        print({k: r.get(k) for k in ("set", "writers", "n", "estimate", "lo", "hi", "p")})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=("manifest", "keys", "stats"))
    a = ap.parse_args()
    {"manifest": task_manifest, "keys": task_keys, "stats": task_stats}[a.task]()


if __name__ == "__main__":
    main()
