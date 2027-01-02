"""Phase Q lane QB, Q3 offline tests (CPU, tiny random HF Dory with real cache classes: sliding + full layers, 4 loops,
no weights) driving lane PA's p0_backend (the mapping itself is tested in tests/test_p0.py):
telescoping H + R = g exactly, path-1 interaction identity, M(r,r) == native (plain and through the identity assignment
path), cached == one-shot uncached, donor immutability, controls (K-only, V-only, identity, adjacent, same-world
re-prefill), bypass hook fires once and disarms, resume by key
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
    import p0_backend as B
    import q3_run as QR
    R = tiny_runner()
    be = object.__new__(B.Backend)
    be.m, be.R, be.loc, be.tok = "dory", R, R.loc, R.tok
    Q = QR.Q3("dory", be=be)
    g = torch.Generator().manual_seed(1)
    pre = torch.randint(5, 97, (20,), generator=g).tolist()
    cv, cf = [11, 12, 13], [14, 15]
    Ps = {r: Q.hist(pre, r) for r in (1, 2, 4)}
    check("history length = len(pre)-1", Ps[4].n == len(pre) - 1 and Ps[4].cache.get_seq_length() == len(pre) - 1)
    nat = {r: Q.margin(Ps[r], None, cv, cf)["m"] for r in Ps}
    ref = {r: Q.oneshot_lp(r, pre, cv) - Q.oneshot_lp(r, pre, cf) for r in Ps}
    check("cached native == one-shot uncached (1e-4)", all(abs(nat[r] - ref[r]) < 1e-4 for r in Ps))
    check("depths differ (non-degenerate fixture)", abs(nat[4] - nat[1]) > 1e-4)
    snap = [(l.keys.clone(), l.values.clone()) for l in Ps[4].cache.layers]
    M = {}
    for r in (1, 2, 4):
        for k in range(1, r + 1):
            c = be.rolled(Ps[r], Q.ops(Ps[r], r, k)) if k < r else None
            M[(r, k)] = Q.margin(Ps[r], c, cv, cf)["m"]
    check("M(r,r) == native", all(M[(r, r)] == nat[r] for r in Ps))
    c = be.rolled(Ps[4], Q.ops(Ps[4], 4, 4))
    check("identity through the P0 edit path == native exactly", Q.margin(Ps[4], c, cv, cf)["m"] == nat[4])
    check("history cap changes the margin", abs(M[(4, 1)] - nat[4]) > 1e-6)
    check("donor tensors bitwise unchanged", all(torch.equal(a, l.keys) and torch.equal(b, l.values)
                                               for (a, b), l in zip(snap, Ps[4].cache.layers)))
    check("repeat exact", Q.margin(Ps[4], None, cv, cf)["m"] == nat[4])
    Q._byp["n"] = 0
    bp = Q.margin(Ps[4], None, cv, cf, bypass=4)["m"]
    check("bypass hook fired once per scoring forward (2 candidates)", Q._byp["n"] == 2)
    check("bypass changes margin, then hook disarmed", abs(bp - nat[4]) > 1e-7
          and Q.margin(Ps[4], None, cv, cf)["m"] == nat[4])
    C.FINAL["dory"] = (2, 4)
    QR.eligible = lambda m, r, iv: True
    rec = Q.unit({}, [1, 2, 4], controls=True, seqs=(pre, cv, cf, {"visible": [False, False]}))
    Mu = {tuple(map(int, k.split(","))): v["m"] for k, v in rec["cells"].items()}
    check("unit grid == direct grid", all(Mu[c] == M[c] for c in M))
    check("unit controls present", {"k_only_4,2", "v_only_4,2", "identity", "adjacent", "same_world_reprefill",
                                    "bypass_mid_pass_b"} <= set(rec["ctrl"]))
    check("unit identity control == native", rec["ctrl"]["identity"]["m"] == rec["cells"]["4,4"]["m"])
    check("unit same-world re-prefill ~ native", abs(rec["ctrl"]["same_world_reprefill"]["m"] - nat[4]) < 1e-5)
    check("K-only and V-only differ from both", rec["ctrl"]["k_only_4,2"]["m"] != M[(4, 2)]
          and rec["ctrl"]["v_only_4,2"]["m"] != M[(4, 2)])
    check("unit donor immutable", rec["donor_immutable"])
    d = C.decompose(Mu, 2, 4)
    check("unit H+R==g", abs(d["resid"]) < 1e-12)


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
    for r in rows[:6]:   # real runner shape: control arms are dicts, "_ok" is a bool validity flag
        r["ctrl"] = {"k_only_4,2": {"m": 0.1}, "v_only_4,2": {"m": 0.2}, "identity": {"m": r["cells"]["4,4"]["m"]},
                     "_ok": True}
    sec = S.secondary(rows, "dory", nboot=200)
    check("secondary tolerates the bool _ok flag in ctrl", any(x["measure"] == "ctl_identity" for x in sec)
          and not any("_ok" in x["measure"] for x in sec)
          and all(x["interval"] == "2->4" for x in sec if x["measure"].startswith("ctl_")))
    U = S.units(rows, "dory", 2, 4)
    check("world-averaged within problem", len(U) == 48 and all(len(u["worlds"]) == 2 for u in U.values()))
    pr = S.primary(rows, "dory", 2, 4, nboot=2000)
    hrow = [r for r in pr if r["measure"] == "mean H"][0]
    check(f"H estimate equal-weights family x length ({hrow['estimate']:.3f} ~ 1.25)", abs(hrow["estimate"] - 1.25) < .06)
    rrow = [r for r in pr if r["measure"] == "mean R"][0]
    check("R CI covers -0.2", rrow["lo"] <= -0.2 <= rrow["hi"])
    check("status available, p valid", hrow["status"] == "available" and 0 < hrow["p"] <= 1)
    check("contract test names", hrow["test"] == "Q3-H-dory" and any(r["test"] == "Q3-HR-identity-dory" and
                                                                     r["estimate"] < 1e-9 for r in pr))
    un = S.primary([], "tml", 4, 5, nboot=100)
    check("unavailable rows keep p=None and status unavailable", all(r["status"] == "unavailable" for r in un if "identity" not in r["test"]))


def test_spans_stats():
    import q3_stats as S
    with tempfile.TemporaryDirectory() as d:
        old, C.OUT = C.OUT, d
        C.FINAL["dory"] = (2, 4)
        for i in range(30):
            for w in ("A", "B"):
                C.append(f"{d}/spans_dory_blind.jsonl", dict(
                    key=f"{i}{w}", ok=True, base=f"b{i}", stratum=f"s{i % 3}", native=1.0, dep_kv=0.2, dep_k=0.6,
                    dep_v=0.5, ctl_kv=[dict(m=0.9), dict(m=0.7)]))
        rows = {r["measure"]: r for r in S.spans("dory", "blind", nboot=200)}
        C.OUT = old
    check("span specificity = mean ctl - dep (0.6)", abs(rows["span_spec"]["estimate"] - 0.6) < 1e-9)
    check("H_dep = 0.8, n = 30 bases", abs(rows["span_H_dep"]["estimate"] - 0.8) < 1e-9 and rows["span_H_dep"]["n"] == 30)


if __name__ == "__main__":
    test_decompose()
    test_engine()
    test_resume()
    test_stats()
    test_spans_stats()
    print("all q3 tests passed")
