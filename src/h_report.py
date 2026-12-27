"""Phase H: key result tables as markdown (results/phase_h/TABLES.md), built from the aggregate CSVs only.
  python src/h_report.py
"""
import csv
import os

RES = "results/phase_h"


def rd(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def f(x, n=3):
    try:
        return f"{float(x):.{n}f}"
    except (TypeError, ValueError):
        return "–" if x in (None, "") else str(x)


def ci(r, n=3):
    if not r.get("estimate"):
        return "n/a"
    return f"{f(r['estimate'], n)} [{f(r['lo'], n)}, {f(r['hi'], n)}]"


def table(head, rows):
    s = "| " + " | ".join(head) + " |\n|" + "---|" * len(head) + "\n"
    for r in rows:
        s += "| " + " | ".join(str(x) for x in r) + " |\n"
    return s + "\n"


def main():
    out = ["# Phase H key tables (generated from aggregate CSVs)\n"]
    P = rd(f"{RES}/h2/primary.csv")
    if P:
        out.append("## H2 primary (blind, h2_idx >= 50, seed 8101, paired correct uncapped)\n")
        out.append(table(["model", "outcome", "n pairs (all / correct-uncapped / used)", "estimate [95% CI]", "98.75% simult.", "p", "p Holm"],
                         [[r["model"], r["outcome"], f"{r['n_pairs_all']} / {r['n_pairs_correct_uncapped']} / {r['n']}", ci(r, 4),
                           f"[{f(r.get('lo_98.75'), 4)}, {f(r.get('hi_98.75'), 4)}]", f(r["p"], 4), f(r.get("p_holm"), 4)] for r in P]))
    E = rd(f"{RES}/h2/exploratory.csv")
    if E:
        keep = [r for r in E if r["sample"] in ("blind_all",) and r["outcome"] in (
            "coverage_D_minus_S", "first_update_tokens_S_minus_D", "coverage_D_minus_S_allpairs", "accuracy_D_minus_S",
            "gen_tokens_S_minus_D_allpairs", "coverage_upper_D_minus_S") or r["outcome"].startswith("bucket_tokens") and r["sample"] == "blind_all"
            or r["outcome"].startswith("first_update_tokens_") and r["sample"] == "blind_all"]
        out.append("## H2 sensitivity / decomposition (all blind, seed 8101)\n")
        out.append(table(["model", "outcome", "n", "estimate [95% CI]", "q_bh"], [[r["model"], r["outcome"], r["n"], ci(r, 3), f(r.get("q_bh"), 4)] for r in keep]))
        adj = [r for r in E if r["sample"] == "blind_adjacent_both_seeds"]
        if adj:
            out.append("## H2 adjacent depths (blind, both seeds)\n")
            out.append(table(["model", "S", "D", "outcome", "n", "estimate [95% CI]"], [[r["model"], r["S"], r["D"], r["outcome"], r["n"], ci(r, 3)] for r in adj]))
    A = rd(f"{RES}/h3/arms.csv")
    if A:
        out.append("## H3 arms\n")
        out.append(table(["model", "P", "arm", "n", "correct", "cap", "gen tok", "reason tok", "coverage", "fu tok/step", "fmt complete", "fmt exact", "fmt only in final"],
                         [[r["model"], r["P"], r["arm"], r["n"], f(r["correct"]), f(r["cap"]), f(r["gen_tokens"], 0), f(r["reason_tokens"], 0), f(r["coverage"]),
                           f(r["first_update_tok_per_step"], 1), f(r.get("fmt_complete")), f(r.get("fmt_exact")), f(r.get("fmt_only_in_final"))] for r in A]))
        C = rd(f"{RES}/h3/contrasts.csv")
        out.append(table(["model", "contrast", "n", "estimate [95% CI]", "q_bh"], [[r["model"], r["contrast"], r["n"], ci(r, 1), f(r.get("q_bh"), 4)] for r in C]))
    A = rd(f"{RES}/h4/arms.csv")
    if A:
        out.append("## H4 arms\n")
        out.append(table(["model", "P", "budget", "arm", "n", "correct", "cap", "mid regenerated", "wrong answer", "net tokens"],
                         [[r["model"], r["P"], r["budget"], r["arm"], r["n"], f(r["correct"]), f(r["cap"]), f(r["mid_regenerated"]), f(r["wrong_answer"]),
                           f(r["net_tokens_incl_insertion"], 0)] for r in A]))
        C = [r for r in rd(f"{RES}/h4/contrasts.csv") if "S_minus_D" in r["contrast"] or "propagation" in r["contrast"]]
        out.append(table(["model", "budget", "contrast", "n", "estimate [95% CI]", "p", "q_bh"],
                         [[r["model"], r["budget"], r["contrast"], r["n"], ci(r), f(r["p"], 4), f(r.get("q_bh"), 4)] for r in C]))
    C = rd(f"{RES}/h5/contrasts.csv")
    if C:
        out.append("## H5 paired gain by deadline\n")
        out.append(table(["model", "contrast", "deadline", "n q", "estimate [95% CI]", "p", "q_bh"],
                         [[r["model"], r["contrast"], r["cut"], r["n"], ci(r), f(r["p"], 4), f(r.get("q_bh"), 4)] for r in C]))
        T = rd(f"{RES}/h5/repro_4096.csv")
        if T:
            out.append(table(["file", "n", "exact reproduction", "mean first divergence", "mean length"], [[r["file"], r["n"], r["exact"], r["mean_first_divergence"], r["mean_len"]] for r in T]))
    C = rd(f"{RES}/h6/contrasts.csv")
    if C:
        out.append("## H6 generation (S vs D)\n")
        out.append(table(["model", "contrast", "order", "n q", "estimate [95% CI]", "q_bh"], [[r["model"], r["contrast"], r["order"], r["n"], ci(r), f(r.get("q_bh"), 4)] for r in C]))
        PC = rd(f"{RES}/h6/prob_contrasts.csv")
        out.append("## H6 probabilities at reasoning cuts (reader D - reader S on identical prefixes)\n")
        out.append(table(["model", "src P", "cut", "contrast", "n", "estimate [95% CI]"], [[r["model"], r.get("src_P", ""), r.get("cut", ""), r["contrast"], r["n"], ci(r) if r.get("lo") else f(r.get("estimate"))] for r in PC]))
    C = rd(f"{RES}/h1/audit.csv")
    if C:
        out.append("## H1 parser audit (local LLM judges)\n")
        out.append(table(list(C[0].keys()), [list(r.values()) for r in C]))
    C = rd(f"{RES}/h1_natural/contrasts.csv")
    if C:
        out.append("## Natural-data proxies (G1, exploratory)\n")
        out.append(table(["proxy", "model", "contrast", "n q", "estimate [95% CI]", "q_bh"], [[r["proxy"], r["model"], r["contrast"], r["n"], ci(r), f(r.get("q_bh"), 4)] for r in C]))
    open(f"{RES}/TABLES.md", "w").write("".join(out))
    print(f"wrote {RES}/TABLES.md ({sum(len(x) for x in out)} chars)")


if __name__ == "__main__":
    main()
