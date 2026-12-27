"""Phase H §H2: fresh synthetic state-chain instances (CPU, frozen once).

Four G2 families (modaff, swap, pointer, bool) x chain lengths 4/8/12/16 x 300 base instances = 4,800, plus 8 pilot
instances per family (excluded from every analysis). The G2 generators, renderers, options and independent solver are
reused unchanged, except that the pointer table has 24 keys (a 16-cycle would return to the start key at L = 16).
Each base instance keeps two worlds (A is the evaluated question; B is the minimal upstream change used by H4 as a
plausible incorrect midpoint that changes the final answer).

Disjointness from G2: an instance is rejected if its normalized problem text (world A without options) or its world-A
state trajectory occurs in outputs/phase_g/g2/instances.jsonl. Validation: unique answer among the options, solver
re-derivation of both worlds, shortcut/degenerate filters as in G2. Gold label position balanced over A-D per cell.
Split: 25% development / 75% blind by base-problem hash (all variants of a base share the split).
Frozen orders: h2_rank (H2 wave growth), h3_rank (first 75 per cell), h4_rank (first 50 per cell).
  python src/h_tasks.py -> outputs/phase_h/manifest/h2_instances.jsonl, results/phase_h/manifest/h2_summary.json
"""
import collections
import hashlib
import json
import os
import random
import re

import g2_tasks as G

OUT = "outputs/phase_h/manifest"
RES = "results/phase_h/manifest"
LENGTHS = (4, 8, 12, 16)
N = 300
NPILOT = 8


def h(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def gen_pointer24(rng, L):
    pref = [a + b for a in "bcdfghkmnprstvz" for b in "aeiou"]
    keys = [f"{p}{rng.randrange(10, 100)}" for p in rng.sample(pref, 24)]
    if len(set(keys)) < 24:
        return None
    perm = keys[:]
    rng.shuffle(perm)
    nxt = dict(zip(perm, perm[1:] + perm[:1]))  # one 24-cycle: walks up to 16 hops never repeat
    def run(k0):
        s = [k0]
        for _ in range(L):
            s.append(nxt[s[-1]])
        return s
    k0 = rng.choice(keys)
    k1 = rng.choice([k for k in keys if k != k0])
    return dict(table=nxt), {"A": dict(start=k0, states=run(k0)), "B": dict(start=k1, states=run(k1))}


GEN = dict(G.GEN, pointer=gen_pointer24)


def norm_problem(txt):
    body = txt.split("\n\n", 1)[1].rsplit("\n\n", 1)[0]
    return re.sub(r"\s+", " ", body.lower()).strip()


def traj(fam, st, inst=None):
    """State trajectory; bool trajectories carry the variable names (only 2^(L+1) truth sequences exist)."""
    return json.dumps([fam, st["states"], inst.get("names") if inst and fam == "bool" else None])


def g2_index():
    probs, trajs = set(), set()
    p = "outputs/phase_g/g2/instances.jsonl"
    if not os.path.exists(p):
        return probs, trajs
    for r in map(json.loads, open(p)):
        probs.add(norm_problem(r["worlds"]["A"]["prompt_text"]))
        probs.add(norm_problem(r["worlds"]["B"]["prompt_text"]))
    return probs, trajs  # G2 did not store trajectories; they are rebuilt below from the generator seeds


def g2_trajs():
    """Re-simulate every G2 instance from its stored generator seed (deterministic) to get its state trajectories."""
    out = set()
    p = "outputs/phase_g/g2/instances.jsonl"
    if not os.path.exists(p):
        return out
    for r in map(json.loads, open(p)):
        g = G.GEN[r["family"]](random.Random(r["gen_seed"]), r["length"])
        if g:
            out.add(traj(r["family"], g[1]["A"], g[0]))
            out.add(traj(r["family"], g[1]["B"], g[0]))
    return out


def make(fam, L, seed, pos_a):
    gs = int(h("h2", fam, L, seed)[:12], 16)
    rng = random.Random(gs)
    g = GEN[fam](rng, L)
    if g is None:
        return None, "gen"
    inst, W = g
    if fam == "swap":
        inst["objs"] = W["A"]["start"]
    k = L // 2
    aA, aB = G.answer(fam, inst, W["A"]), G.answer(fam, inst, W["B"])
    mA, mB = G.val_str(fam, inst, W["A"], k), G.val_str(fam, inst, W["B"], k)
    if aA == aB or mA == mB:
        return None, "no_change"
    if fam == "modaff" and (aA == str(W["A"]["start"]) or aB == str(W["B"]["start"])
                            or len(set(W["A"]["states"])) < len(W["A"]["states"])
                            or len(set(W["B"]["states"])) < len(W["B"]["states"])):
        return None, "shortcut_or_degenerate"
    if fam == "swap" and (aA == W["A"]["start"][inst["query"]] or aB == W["B"]["start"][inst["query"]]):
        return None, "shortcut_or_degenerate"
    if fam == "pointer" and (aA == W["A"]["start"] or aB == W["B"]["start"]):
        return None, "shortcut_or_degenerate"
    opts, pos_b = G.options(fam, inst, aA, aB, rng, pos_a)
    tpl = int(h("h2tpl", fam, L, seed)[:4], 16) % 2
    wl = {}
    for w, st, ans, pos, mid in (("A", W["A"], aA, pos_a, mA), ("B", W["B"], aB, pos_b, mB)):
        txt = G.render(fam, tpl, inst, st, L, opts)
        if G.solve(fam, txt) != ans or opts.count(ans) != 1:
            return None, "solver_mismatch"
        wl[w] = dict(prompt_text=txt, gold=G.LAB[pos], answer=ans, mid=mid,
                     states=[G.val_str(fam, inst, st, i) for i in range(L + 1)])
    inst_js = {k2: v for k2, v in inst.items() if k2 != "objs"}
    if fam == "swap":
        inst_js["objs"] = inst["objs"]
    return dict(family=fam, length=L, template=tpl, gen_seed=gs, inst=inst_js, options=opts, worlds=wl,
                _traj=traj(fam, W["A"], inst), _trajB=traj(fam, W["B"], inst)), None


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    path = f"{OUT}/h2_instances.jsonl"
    assert not os.path.exists(path), "frozen"
    g2p, _ = g2_index()
    g2t = g2_trajs()
    rows, rej = [], collections.Counter()
    seen_p, seen_t = set(), set()
    for fam in G.FAMILIES:
        for L in LENGTHS:
            made, seed = 0, 0
            while made < N + NPILOT:
                seed += 1
                r, why = make(fam, L, seed, made % 4)
                if r is None:
                    rej[why] += 1
                    continue
                np_ = norm_problem(r["worlds"]["A"]["prompt_text"])
                if np_ in g2p or r["_traj"] in g2t or r["_trajB"] in g2t:
                    rej["overlaps_g2"] += 1
                    continue
                if np_ in seen_p or r["_traj"] in seen_t:
                    rej["duplicate"] += 1
                    continue
                seen_p.add(np_)
                seen_t.add(r["_traj"])
                del r["_traj"], r["_trajB"]
                base = h("h2base", fam, L, seed)[:12]
                r["base"] = base
                # the first NPILOT accepted instances per family are pilots only at length 8 (balanced, excluded later)
                r["pilot"] = made >= N and L == 8
                if made >= N and L != 8:
                    made += 1
                    continue
                r["split"] = "dev" if int(h("h2split", base)[:8], 16) % 4 == 0 else "blind"
                for k in ("h2", "h3", "h4"):
                    r[f"{k}_rank"] = h(f"{k}rank", base)[:12]
                rows.append(r)
                made += 1
    # within-cell ranks (ints) by frozen hash
    for k in ("h2", "h3", "h4"):
        cells = collections.defaultdict(list)
        for r in rows:
            if not r["pilot"]:
                cells[(r["family"], r["length"])].append(r)
        for v in cells.values():
            for i, r in enumerate(sorted(v, key=lambda r: r[f"{k}_rank"])):
                r[f"{k}_idx"] = i
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    main_rows = [r for r in rows if not r["pilot"]]
    summ = dict(n=len(main_rows), pilot=len(rows) - len(main_rows), rejected=dict(rej), sha=h(open(path).read())[:16],
                by_cell={f"{f}_{L}": sum(r["family"] == f and r["length"] == L for r in main_rows) for f in G.FAMILIES for L in LENGTHS},
                blind=sum(r["split"] == "blind" for r in main_rows),
                gold_pos={f"{f}_{L}": dict(collections.Counter(r["worlds"]["A"]["gold"] for r in main_rows
                                                                if r["family"] == f and r["length"] == L))
                          for f in G.FAMILIES for L in LENGTHS})
    json.dump(summ, open(f"{RES}/h2_summary.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k != "gold_pos"}))


if __name__ == "__main__":
    main()
