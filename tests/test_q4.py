"""Phase Q lane QB, Q4 offline tests: P5 record normalization (arm aliases, budgets from length), failure-penalized
cost, paired arm effects with seeds averaged within unit and worlds within base, matched-success length, relevant -
irrelevant specificity, tie-aware Spearman, per-seed association with a planted monotone link, no link -> CI covers 0.
  PYTHONPATH=src .venv/bin/python tests/test_q4.py
"""
import random
import sys

sys.path.insert(0, "src")
import q4_stats as S  # noqa: E402


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    assert cond, name


def fixture(link=True, n=60):
    rnd = random.Random(7)
    rows = []
    for i in range(n):
        st = f"ds{i % 3}"
        for w in ("A", "B"):
            mn = rnd.gauss(2, 1)
            drops = {"native": 0.0, "global_k1": rnd.uniform(0, 3), "dependency": rnd.uniform(0, 2),
                     "control": rnd.uniform(0, .5)}
            for arm, dr in drops.items():
                for s in S.SEEDS:
                    extra = (120 * dr if link else 0) + rnd.gauss(0, 30)
                    n_tok = int(max(50, 600 + extra + rnd.gauss(0, 20)))
                    ok = n_tok < 2048 and rnd.random() > .1
                    rows.append(S.norm(dict(qid=f"q{i}", world=w, base=f"q{i}", stratum=st, model="dory", arm=arm,
                                            seed=s, n_tokens=n_tok if ok else 2048, correct=ok, margin=mn - dr,
                                            first_step=int(dr < 1), repeat=int(dr > 2))))
    return rows


def main():
    x = S.norm(dict(qid="a", model="dory", arm="global_k1", seed=16101, n_tokens=700, correct=True))
    check("alias global_k1 -> rollback_all", x["arm"] == "rollback_all")
    check("budgets derived from length", x["correct_at"] == {512: False, 1024: True, 2048: True})
    check("cost success = length", S.cost(x) == 700)
    check("cost failure = cap", S.cost(dict(x, correct=False)) == S.CAP)
    check("tie-aware ranks", list(S._rank([3, 1, 1, 2])) == [3.0, 0.5, 0.5, 2.0])
    check("spearman monotone = 1", abs(S.spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1) < 1e-12)
    check("spearman constant -> None", S.spearman([1, 1, 1], [1, 2, 3]) is None)
    p5 = S.norm(dict(uid="u1", qid="q", model="dory", arm="dep", seed=16101, n=900, correct_512=False,
                     correct_1024=True, correct_2048=True, cost_2048=900, recalc=True, kind="synthetic"))
    q4 = S.norm(dict(uid="u1", qid="q", model="dory", arm="dep", seed=16101, margin=1.5, first_step=1))
    mm = S.merge(p5, q4)
    check("P5 fields parsed (correct_2048, budgets, recalc)", p5["correct"] and p5["correct_at"][512] is False
          and p5["repeat"] == 1.0 and p5["arm"] == "relevant")
    check("P5 + Q4 merge keeps both", mm["margin"] == 1.5 and mm["first_step"] == 1 and mm["n_tokens"] == 900)
    check("ineligible P5 rows dropped", S.norm(dict(eligible=False, arm="dep", seed=1)) is None)
    import q4_run as Q
    check("first-step labels", [Q.step_label("After step 5, x = 53.", "53", "0"), Q.step_label("Step 5: x = 0.", "5", "0"),
                                Q.step_label("Let me think", "53", "0"), Q.step_label("key is hi85", "hi85", "bu62")]
          == [1, 0, None, 1])
    rows = fixture(True)
    eff = S.effects(rows, nboot=500)
    g = {(r["contrast"], r["measure"]): r for r in eff}
    check("rollback costs more than native", g[("rollback_all-native", "cost")]["estimate"] > 50)
    check("relevant - irrelevant cost positive", g[("relevant-irrelevant", "cost")]["estimate"] > 0)
    check("margin drop recovered (rollback ~ -1.5)", abs(g[("rollback_all-native", "margin")]["estimate"] + 1.5) < .3)
    check("matched-success length row present", ("relevant-irrelevant", "len_matched_success") in g)
    check("units averaged into bases (n = 60)", g[("rollback_all-native", "cost")]["n"] == 60)
    asc = S.association(rows, nboot=300)
    a = {r["measure"]: r for r in asc}
    check("association per seed + pooled", len(asc) == 3)
    check("planted link: positive on each independent seed",
          all(a[f"spearman_drop_vs_extra_cost seed={s}"]["estimate"] > .3 for s in S.SEEDS))
    asc0 = {r["measure"]: r for r in S.association(fixture(False), nboot=300)}
    r0 = asc0["spearman_drop_vs_extra_cost pooled"]
    check(f"no link: pooled estimate near 0 ({r0['estimate']:.3f})", abs(r0["estimate"]) < .15)
    print("all q4 tests passed")


if __name__ == "__main__":
    main()
