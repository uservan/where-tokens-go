"""Phase Q lane QB, Q3 offline tests (CPU, tiny random HF Dory with real cache classes: sliding + full layers, 4 loops,
no weights; fake Ouro list cache for the (p-1)*48+l layout):
telescoping H + R = g exactly, path-1 interaction identity, M(r,r) == native (plain and through the identity assignment
path), cached == one-shot uncached, donor immutability, adjacent donors without cascade, deep-run pass-k history ==
native depth-k history, position-restricted caps (sliding window skip accounting), bypass hook fires once, resume by key
(torn last line), primary-row statistics (paired, within-problem world averaging, equal family x length weights).
  PYTHONPATH=src .venv/bin/python tests/test_q3.py
"""
import os
import sys
import tempfile
import types

import torch

sys.path.insert(0, "src")
torch.set_grad_enabled(False)

import jkl_arch as A  # noqa: E402
import q3_core as C  # noqa: E402

NL, S_, E_, D = 6, 2, 4, 4
A.ARCH["dory"].update(core=(S_, E_), n_layers=NL)
C.NATIVE["dory"] = (1, 2, 4)


def tiny_runner():
    from transformers import DoryConfig, DoryForCausalLM
    from jkl_hf import Runner
    torch.manual_seed(0)
    cfg = DoryConfig(vocab_size=97, hidden_size=32, intermediate_size=64, num_hidden_layers=NL, num_attention_heads=2,
                     num_key_value_heads=1, head_dim=16, sliding_window=8, n_input_layers=2, n_output_layers=2,
                     n_recurrent_loops=D, max_position_embeddings=256)
    cfg._attn_implementation = "sdpa"
    model = DoryForCausalLM(cfg).float().eval()
    for p in model.parameters():
        p.data.add_(torch.randn_like(p) * 0.05)
    R = Runner.__new__(Runner)
    R.m, R.model = "dory", model
    R.loc = A.locate(model, "dory")
    R.text = R.loc["text"]
    R._h, R._loop, R._steps, R._gates, R.exit_hist, R.capture_loop = None, [], [], [], {}, False
    R.loc["final_norm"].register_forward_hook(R._hook_final)
    R.loc["core"][-1].register_forward_hook(R._hook_loop)
    R.tok = types.SimpleNamespace()
    return R


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    assert cond, name


def test_decompose():
    import random
    rnd = random.Random(3)
    M = {(r, k): rnd.uniform(-5, 5) for r in (1, 2, 4) for k in range(1, r + 1)}
    for a, b in C.intervals("dory"):
        d = C.decompose(M, a, b)
        check(f"H+R==g exactly ({a}->{b})", d["H"] + d["R"] == d["g"] or abs(d["resid"]) < 1e-12)
        check(f"interaction R-R1 == H1-H ({a}->{b})", abs((d["R"] - d["R1"]) - (d["H1"] - d["H"])) < 1e-12)
        check(f"ladder sums to M(b,b)-M(b,1) ({a}->{b})", abs(sum(d["ladder"]) - (M[(b, b)] - M[(b, 1)])) < 1e-12)
    check("telescopes over all intervals", C.telescopes(M, "dory"))
    check("missing cell -> None", C.decompose({(4, 4): 1.0}, 2, 4) is None)
    check("grid triangular with raw k=3 donor", (4, 3) in C.grid_cells("dory") and (2, 3) not in C.grid_cells("dory"))


def test_engine():
    import q3_run as QR
    R = tiny_runner()
    Q = QR.Q3("dory", R=R)
    g = torch.Generator().manual_seed(1)
    pre = torch.randint(5, 97, (20,), generator=g).tolist()
    cv, cf = [11, 12, 13], [14, 15]
    caches = {r: Q.hist(pre, r) for r in (1, 2, 4)}
    check("history length = len(pre)-1", caches[4].get_seq_length() == len(pre) - 1)
    nat = {r: Q.margin(caches[r], r, pre, cv, cf)["m"] for r in caches}
    ref = {r: Q.oneshot(r, pre, cv) - Q.oneshot(r, pre, cf) for r in caches}
    check("cached native == one-shot uncached (1e-4)", all(abs(nat[r] - ref[r]) < 1e-4 for r in caches))
    check("depths differ (non-degenerate fixture)", abs(nat[4] - nat[1]) > 1e-4)
    # donor immutability and identity
    snap = [(l.keys.clone(), l.values.clone()) for l in caches[4].layers]
    fp = C.cache_fingerprint(caches[4])
    M = {}
    for r in (1, 2, 4):
        for k in range(1, r + 1):
            capd, info = C.cap_history(caches[r], "dory", r, k)
            M[(r, k)] = Q.margin(capd, r, pre, cv, cf)["m"]
    check("M(r,r) == native exactly", all(M[(r, r)] == nat[r] for r in caches))
    idc, info = C.cap_history(caches[4], "dory", 4, donor=C.identity_donor())
    check("identity assignment path touches every pass", info["n_maps"] == 4)
    check("identity path == native exactly", Q.margin(idc, 4, pre, cv, cf)["m"] == nat[4])
    check("history cap changes the margin", abs(M[(4, 1)] - nat[4]) > 1e-6)
    check("donor fingerprint unchanged", C.cache_fingerprint(caches[4]) == fp)
    check("donor tensors bitwise unchanged", all(torch.equal(a, l.keys) and torch.equal(b, l.values)
                                               for (a, b), l in zip(snap, caches[4].layers)))
    check("repeat exact", Q.margin(caches[4], 4, pre, cv, cf)["m"] == nat[4])
    # adjacent donor: pass p gets ORIGINAL pass p-1 (no cascade to pass 1)
    adj, _ = C.cap_history(caches[4], "dory", 4, donor=lambda p: max(1, p - 1))
    l = S_
    orig3 = caches[4].layers[A.cache_index("dory", l, 3)].keys
    new4 = adj.layers[A.cache_index("dory", l, 4)].keys
    orig1 = caches[4].layers[A.cache_index("dory", l, 1)].keys
    check("adjacent donor: pass4 := original pass3", torch.equal(new4, orig3) and not torch.equal(new4, orig1))
    # causality: pass-k history of the deep run == native depth-k history
    mx = 0.0
    for k in (1, 2):
        for l in C.core_layers("dory"):
            Kr, Vr = C._kv(caches[4], A.cache_index("dory", l, k))
            Kk, Vk = C._kv(caches[k], A.cache_index("dory", l, k))
            mx = max(mx, float((Kr - Kk).abs().max()), float((Vr - Vk).abs().max()))
    check(f"deep-run pass-k history == native depth-k ({mx:.1e})", mx < 1e-5)
    # K-only + V-only vs both
    ko, _ = C.cap_history(caches[4], "dory", 4, 2, parts="k")
    i3 = A.cache_index("dory", l, 3)
    check("K-only leaves V native", torch.equal(ko.layers[i3].values, caches[4].layers[i3].values)
          and torch.equal(ko.layers[i3].keys, caches[4].layers[A.cache_index("dory", l, 2)].keys))
    # position-restricted cap: only those slots change; sliding layers count skipped positions
    pos = [1, 17]
    pc, info = C.cap_history(caches[4], "dory", 4, 1, positions=pos)
    changed = set()
    full_i = A.cache_index("dory", 3, 4) if 3 in C.core_layers("dory") else None
    for li in range(len(pc.layers)):
        a, b = pc.layers[li].keys, caches[4].layers[li].keys
        if a.shape == b.shape and not torch.equal(a, b):
            diff = (a - b).abs().sum((0, 1, 3)).nonzero().flatten().tolist()
            T, tot = b.shape[-2], getattr(caches[4].layers[li], "cumulative_length", b.shape[-2])
            changed |= {d + tot - T for d in diff}
    check(f"position cap changes only requested positions {sorted(changed)}", changed <= set(pos) and changed)
    check("sliding window skips counted", info["skipped"] > 0)
    # unchanged-world control: independent re-prefill donor == native up to recompute noise
    c2 = Q.hist(pre, 4)
    sw, _ = C.cap_history(caches[4], "dory", 4, donor=lambda p: p, src=c2)
    check("same-world re-prefill donor ~ native", abs(Q.margin(sw, 4, pre, cv, cf)["m"] - nat[4]) < 1e-5)
    # bypass of one current-position recurrent update
    Q._byp["n"] = 0
    bp = Q.margin(caches[4], 4, pre, cv, cf, bypass=4)["m"]
    check("bypass hook fired once per scoring forward (2 candidates)", Q._byp["n"] == 2)
    check("bypass changes margin, then hook disarmed", abs(bp - nat[4]) > 1e-7
          and Q.margin(caches[4], 4, pre, cv, cf)["m"] == nat[4])
    # full unit record via monkeypatched sequences
    Q.unit_seqs = lambda it: (pre, cv, cf, {"visible": [False, False]})
    C.FINAL["dory"] = (2, 4)
    rec = Q.unit({}, [1, 2, 4], controls=True)
    Mu = {tuple(map(int, k.split(","))): v["m"] for k, v in rec["cells"].items()}
    check("unit grid == direct grid", all(abs(Mu[c] - M[c]) == 0 for c in M))
    check("unit controls present", {"k_only_4,2", "v_only_4,2", "identity", "adjacent", "same_world_reprefill",
                                    "bypass_mid_pass_b"} <= set(rec["ctrl"]))
    check("unit identity control == native", rec["ctrl"]["identity"]["m"] == rec["cells"]["4,4"]["m"])
    check("unit donor immutable", rec["donor_immutable"])
    d = C.decompose(Mu, 2, 4)
    check("unit H+R==g", abs(d["resid"]) < 1e-12)


def test_ouro_lists():
    class FakeOuro:
        pass
    A.ARCH["ouro"]["n_layers"] = 3
    A.ARCH["ouro"]["core"] = (0, 3)
    c = FakeOuro()
    c.key_cache = [torch.full((1, 1, 4, 2), float(i)) for i in range(3 * 3)]
    c.value_cache = [torch.full((1, 1, 4, 2), 100. + i) for i in range(3 * 3)]
    n, _ = C.cap_history(c, "ouro", 3, 1)
    check("ouro layout: pass3 layer2 := pass1 layer2", float(n.key_cache[2 * 3 + 2][0, 0, 0, 0]) == 2.0
          and float(n.value_cache[1 * 3 + 0][0, 0, 0, 0]) == 100.0)
    check("ouro donor untouched", float(c.key_cache[8][0, 0, 0, 0]) == 8.0)


def test_resume():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.jsonl")
        C.append(p, dict(key="a", v=1))
        with open(p, "a") as f:
            f.write('{"key": "b", "v"')   # torn line after preemption
        check("resume: done keys skip torn line", C.done_keys(p) == {"a"})
        check("key deterministic", C.key("q3", "dory", "x", "A") == C.key("q3", "dory", "x", "A"))


def test_stats():
    import q3_stats as S
    rows = []
    import random
    rnd = random.Random(5)
    for fam in ("modaff", "swap"):
        for L in (4, 8):
            for i in range(12):
                for w in ("A", "B"):
                    H = 1.0 + (0.5 if fam == "swap" else 0) + rnd.gauss(0, .1)
                    R = -0.2 + rnd.gauss(0, .1)
                    mA = rnd.gauss(0, 1)
                    cells = {"2,2": {"m": mA}, "4,2": {"m": mA + R}, "4,4": {"m": mA + R + H},
                             "4,1": {"m": mA + R + H - 2}, "2,1": {"m": mA - 1}, "1,1": {"m": mA - 1.5},
                             "4,3": {"m": mA + R + H - .1}}
                    rows.append(dict(model="dory", qid=f"{fam}{L}-{i}", base=f"{fam}{L}-{i}", world=w, family=fam,
                                     length=L, stratum=f"{fam}_{L}", split="blind", cells=cells, ctrl={}))
    U = S.units(rows, "dory", 2, 4)
    check("world-averaged within problem", len(U) == 48 and all(len(u["worlds"]) == 2 for u in U.values()))
    pr = S.primary(rows, "dory", 2, 4, nboot=2000)
    hrow = [r for r in pr if r["measure"] == "mean H"][0]
    check(f"H estimate equal-weights family x length ({hrow['estimate']:.3f} ~ 1.25)", abs(hrow["estimate"] - 1.25) < .06)
    rrow = [r for r in pr if r["measure"] == "mean R"][0]
    check("R CI covers -0.2", rrow["lo"] <= -0.2 <= rrow["hi"])
    check("status available, p valid", hrow["status"] == "available" and 0 < hrow["p"] <= 1)
    un = S.primary([], "tml", 4, 5, nboot=100)
    check("unavailable rows keep p=None and status unavailable", all(r["status"] == "unavailable" for r in un))


if __name__ == "__main__":
    test_decompose()
    test_ouro_lists()
    A.ARCH["ouro"].update(n_layers=48, core=(0, 48))
    test_engine()
    test_resume()
    test_stats()
    print("all q3 tests passed")
