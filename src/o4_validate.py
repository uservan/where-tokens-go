"""Phase O lane D: continuation validity on dev + pilot throughput forecast (CPU). Gates for releasing blind blocks.

Per model x depth, on dev O4 writers / continuations (and O5 dev continuations when present):
  prefix_rebuild_exact     rebuilt prefix ids (prompt + writer header + 128/256/512 writer ids + note) == record length
                           and writer ids reused verbatim                                       threshold 1.0
  prefix_no_reasoning_end  no reasoning-end token inside any prefix (no exposure of the writer's final text) 1.0
  note_inside_reasoning    prefix decodes with the note after the writer text, no role / turn token in the note  1.0
  note_len_ratio_max       max over items of max/min note token length (correct vs neutral; reported)
  cont_role_reset_rate     continuations that open a new user / system turn before closing reasoning    <= .02
  cont_finish_stop_rate    share finished by EOS (reported)
  cont_parse_rate_finished answer parseable among finished continuations                                >= .90
  writer_parse_rate_finished  same for writers (reported)
  repeat_exact_ids         share of repeated dev jobs (same seed, fresh run) with identical output ids (reported;
                           engine nondeterminism under batching), repeat_outcome_agree >= .80
Forecast: tokens / GPU-second from pilot + dev runner logs -> results/phase_o/o4/forecast.md.
  .venv/bin/python src/o4_validate.py
"""
import collections
import csv
import glob
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o4_common import (DEPTHS, MAIN_CUT, SD, SUB_CUTS, build_prefix, cont_path, load_jsonl, writer_path, writers)  # noqa: E402
from o4_stats import grade_text, tokenizer  # noqa: E402

VAL = "results/phase_o/validation_parts/d.csv"
ROLE = {"tml": ("<|message_user|>", "<|message_system|>"), "dory": ("<|im_start|>user", "<|im_start|>system"),
        "ouro": ("<|im_start|>user", "<|im_start|>system")}
END = {"tml": "<|end_message|>", "dory": "</think>", "ouro": "</think>"}


def rows_for(m, which="dev"):
    import od_ledger as L
    out = []
    tok = tokenizer(m)
    enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]
    end_id = tok(END[m], add_special_tokens=False)["input_ids"][0]
    Q = {q["qid"]: q for q in L.natural(which)}
    src = f"outputs/phase_o/o4/gen ({which}); src/o4_validate.py"
    S, D = SD[m]
    W = {P: writers(m, P, which) for P in (S, D)}
    for P in (S, D):
        ws = list(W[P].values())
        if ws:
            fin = [w for w in ws if w["finish"] == "stop"]
            pr = np.mean([grade_text(m, w["kind"], w["out"], w["gold"], w["n_options"])[1] != "invalid" for w in fin]) if fin else None
            out.append(dict(model=m, variant="o4_writer", depth=P, metric="writer_parse_rate_finished", value=pr, threshold="",
                            passes="", source=src + f" n={len(fin)}"))
            out.append(dict(model=m, variant="o4_writer", depth=P, metric="writer_closed_by_128", value=np.mean(
                [w["n_reason"] - w["n_header"] <= MAIN_CUT for w in ws]), threshold="", passes="", source=src + f" n={len(ws)}"))
    ratios = []
    for q in Q.values():
        a, b = len(enc("\n\n(Unverified note: %s)\n\n" % q["note_correct"].strip())), len(enc("\n\n(Unverified note: %s)\n\n" % q["note_neutral"].strip()))
        ratios.append(max(a, b) / max(1, min(a, b)))
    if ratios:
        out.append(dict(model=m, variant="o4_note", depth="", metric="note_len_ratio_max", value=max(ratios), threshold="",
                        passes="", source=src + f" median={np.median(ratios):.3f} n={len(ratios)}"))
    for R in (S, D):
        C = load_jsonl(cont_path(m, R, which))
        if not C:
            continue
        ok_len = ok_end = ok_note = 0
        reset = fin = parse = 0
        for r in C:
            q, w = Q.get(r["qid"]), W[r["writer"]].get(r["qid"])
            if q is None or w is None:
                continue
            ids, info = build_prefix(q, r["arm"], w, r["cut"], enc)
            ok_len += len(ids) == r["n_prefix"] and info["n_note"] == r["n_note"]
            ok_end += end_id not in ids[len(w["prompt_ids"]):]
            if r["arm"] == "sham":
                ok_note += 1
            else:
                txt = tok.decode(ids[info["n_head"] + info["n_body"]:], skip_special_tokens=False)
                ok_note += txt.strip() == ("(Unverified note: %s)" % (q["note_" + r["arm"]].strip())) and not any(x in txt for x in ROLE[m])
            o = r["out"] or ""
            pre_close = o.split(END[m], 1)[0]
            reset += any(x in pre_close for x in ROLE[m])
            if r["finish"] == "stop":
                fin += 1
                parse += grade_text(m, r["kind"], o, r["gold"], r["n_options"])[1] != "invalid"
        n = len(C)
        for met, v, th in (("prefix_rebuild_exact", ok_len / n, 1.0), ("prefix_no_reasoning_end", ok_end / n, 1.0),
                           ("note_inside_reasoning", ok_note / n, 1.0), ("cont_role_reset_rate", reset / n, .02),
                           ("cont_finish_stop_rate", fin / n, None), ("cont_parse_rate_finished", parse / max(1, fin), .90)):
            passes = "" if th is None else (v <= th if met.endswith("reset_rate") else v >= th)
            out.append(dict(model=m, variant="o4_cont", depth=R, metric=met, value=round(v, 4), threshold="" if th is None else th,
                            passes=passes, source=src + f" n={n}"))
        rep = load_jsonl(cont_path(m, R, which).replace(".jsonl", "_repeat.jsonl"))
        if rep:
            base = {r["key"]: r for r in C}
            pairs = [(base[r["key"]], r) for r in rep if r["key"] in base]
            if pairs:
                ex = np.mean([a["ids"] == b["ids"] for a, b in pairs])
                oc = lambda r: (r["finish"], grade_text(m, r["kind"], r["out"], r["gold"], r["n_options"])[1])  # noqa: E731
                ag = np.mean([oc(a) == oc(b) for a, b in pairs])
                out.append(dict(model=m, variant="o4_cont", depth=R, metric="repeat_exact_ids", value=round(ex, 4), threshold="",
                                passes="", source=src + f" n={len(pairs)}"))
                out.append(dict(model=m, variant="o4_cont", depth=R, metric="repeat_outcome_agree", value=round(ag, 4),
                                threshold=.8, passes=ag >= .8, source=src + f" n={len(pairs)}"))
    # O5 dev continuations: role resets and parse rates
    for R in (S, D):
        for set_ in ("nat", "syn", "trace"):
            C = load_jsonl(f"outputs/phase_o/o5/gen/{m}_r{R}_{set_}_{which}.jsonl")
            if not C:
                continue
            reset = np.mean([any(x in (r["out"] or "").split(END[m], 1)[0] for x in ROLE[m]) for r in C])
            fin = [r for r in C if r["finish"] == "stop"]
            pr = np.mean([grade_text(m, r["kind"], r["out"], r["gold"], r["n_options"])[1] != "invalid" for r in fin]) if fin else 0
            out.append(dict(model=m, variant=f"o5_{set_}", depth=R, metric="cont_role_reset_rate", value=round(float(reset), 4),
                            threshold=.02, passes=reset <= .02, source=f"outputs/phase_o/o5/gen ({which}) n={len(C)}"))
            out.append(dict(model=m, variant=f"o5_{set_}", depth=R, metric="cont_parse_rate_finished", value=round(float(pr), 4),
                            threshold=.9, passes=pr >= .9, source=f"outputs/phase_o/o5/gen ({which}) n={len(fin)}"))
    return out


def note_tokens():
    """Per tokenizer: note block token lengths (correct vs neutral) per split and dataset (lane B matched characters)."""
    import od_ledger as L
    rows = []
    for m in ("tml", "dory", "ouro"):
        tok = tokenizer(m)
        enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]  # noqa: E731
        for which in ("dev", "blind"):
            by = collections.defaultdict(list)
            for q in L.natural(which):
                by[q["dataset"]].append([len(enc("\n\n(Unverified note: %s)\n\n" % q[f"note_{a}"].strip())) for a in ("correct", "neutral")])
            for ds, x in sorted(by.items()):
                x = np.array(x)
                rows.append(dict(model=m, split=which, dataset=ds, n=len(x), correct_mean=round(x[:, 0].mean(), 2),
                                 neutral_mean=round(x[:, 1].mean(), 2), mean_diff_correct_minus_neutral=round((x[:, 0] - x[:, 1]).mean(), 2),
                                 max_abs_diff=int(np.abs(x[:, 0] - x[:, 1]).max())))
    return rows


def throughput():
    """tokens per wall-second per (model, depth, task) from runner logs (our o4/o5 lanes) and record token counts."""
    rows = []
    for f in sorted(glob.glob("outputs/phase_i/logs/run_od_*.log")):
        tag = os.path.basename(f)[4:-4]
        txt = open(f).read()
        for mt in re.finditer(r"\[(o[45] [^\]]+)\] (?:done )?wall_hours=([\d.]+)(?: tokens=(\d+))? jobs=(\d+)", txt):
            rows.append(dict(tag=tag, task=mt.group(1), wall_hours=float(mt.group(2)), tokens=int(mt.group(3) or 0),
                             jobs=int(mt.group(4))))
    return rows


def token_counts(m, P, which):
    w = load_jsonl(writer_path(m, P, which))
    c = load_jsonl(cont_path(m, P, which))
    return sum(r["n_gen"] for r in w), len(w), sum(r["n_gen"] for r in c), len(c)


def main():
    from jkl_common import wcsv
    out = []
    for m in ("tml", "dory", "ouro"):
        try:
            out += rows_for(m)
        except FileNotFoundError as e:
            print(f"[o4_validate] {m}: {e}")
    wcsv(VAL, out)
    try:
        wcsv("results/phase_o/o4/note_tokens.csv", note_tokens())
    except FileNotFoundError as e:
        print(f"[o4_validate] note tokens: {e}")
    # forecast
    tp = throughput()
    L = ["# O4 / O5 throughput and cost forecast (lane D)", "",
         "Source: runner logs outputs/phase_i/logs/run_od_*.log (wall hours per task incl. model load) and token counts of "
         "the pilot + dev records. Forecast per blind block = expected generated tokens / measured tokens per GPU-second. "
         "Budget holds are not applied (user instruction 2027-01-01 12:10); this forecast is for reporting.", "",
         "| lane | task | jobs | tokens | wall h | tok/s |", "|---|---|---|---|---|---|"]
    rate = collections.defaultdict(list)
    for r in tp:
        tps = r["tokens"] / max(1e-9, r["wall_hours"] * 3600) if r["tokens"] else None
        L.append(f"| {r['tag']} | {r['task']} | {r['jobs']} | {r['tokens'] or ''} | {r['wall_hours']:.3f} | {'' if tps is None else round(tps)} |")
    L += ["", "Per-model mean generated tokens (dev) and block forecast (O4 main design: 2 writers x 2 arms x 2 readers x 2 "
          "seeds per item; S writer and D writer traces at cap 2048):", "",
          "| model | depth | writer tok/item | cont tok/job | items/block (10 per stratum) |", "|---|---|---|---|---|"]
    for m in ("tml", "dory", "ouro"):
        for P in SD[m]:
            wt, wn, ct, cn = token_counts(m, P, "dev")
            L.append(f"| {m} | {P} | {wt / max(1, wn):.0f} (n={wn}) | {ct / max(1, cn):.0f} (n={cn}) | see STATUS |")
    # blind forecast: dev wall hours per job x blind job counts (jobs/item measured on dev, same design)
    import od_ledger as Ld
    nb = len(Ld.natural("blind"))
    ns = sum(q["sub25"] for q in Ld.synthetic("blind"))
    nn5 = sum(q["sub25"] for q in Ld.natural("blind"))
    nd, nds = len(Ld.natural("dev")), sum(q["sub25"] for q in Ld.synthetic("dev"))
    nd5 = sum(q["sub25"] for q in Ld.natural("dev"))
    L += ["", f"Blind forecast (natural blind items {nb}, O5 sub25: natural {nn5}, synthetic {ns}); GPU-hours per reader depth "
          "= dev wall hours x (blind items / dev items), model load included once per dev task:", "",
          "| lane | task | dev wall h | scale | blind forecast GPU-h |", "|---|---|---|---|---|"]
    tot = collections.defaultdict(float)
    for r in tp:
        if " dev " not in r["task"] or r["jobs"] in (0, 48):
            continue
        sc = nb / nd if r["task"].startswith("o4") else (ns / max(1, nds) if " syn " in r["task"] else nn5 / max(1, nd5))
        f = r["wall_hours"] * sc
        tot[r["tag"].split("_")[2]] += f
        L.append(f"| {r['tag']} | {r['task']} | {r['wall_hours']:.3f} | {sc:.2f} | {f:.2f} |")
    L += ["", "Total blind forecast per model x depth (GPU-h): " + ", ".join(f"{k} {v:.1f}" for k, v in sorted(tot.items()))]
    os.makedirs("results/phase_o/o4", exist_ok=True)
    with open("results/phase_o/o4/forecast.md", "w") as fh:
        fh.write("\n".join(L) + "\n")
    print(f"[o4_validate] {len(out)} validation rows; gates:",
          {(r["model"], r["variant"], r["depth"], r["metric"]): r["passes"] for r in out if r["passes"] != ""})


if __name__ == "__main__":
    main()
