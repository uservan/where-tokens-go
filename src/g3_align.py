"""Phase G §G3 (CPU): select successful pairs where D is shorter, segment the S reasoning into steps, align to D,
and freeze G4 candidates. Heuristic labels are EXPLORATORY unless validated by the blinded LLM audit (g3_audit.py).

Selection (per model x set, questions in frozen hash order sha("g3", qid), up to 100): the first seed in frozen order
(G0: replicate 0,1,2; G1: 1701,1702,1703) with S and D both correct, naturally finished, uncapped and D reasoning
shorter. Controls: up to 30 questions per set/model whose first both-correct uncapped seed has D equal or longer.
Funnel counts are written for every step.
Segmentation: blank-line paragraphs of the S (and D) reasoning; paragraphs over 600 characters are split at sentence
ends. Roles (regex, first match): finalization (boxed / final answer), check (verify, check, confirm, double-check,
sanity), abandoned (paragraph opens with Wait/Hmm/Actually/Alternatively/No,/But wait), equation (an "=" with digits
on both sides), state_update (otherwise).
Alignment (S step -> D): result values = number after the last "=" of each equation in the step (normalized: commas
stripped, decimals/fractions to exact rationals); content words = lowercase alphabetic tokens of 4+ letters minus
stopwords. Labels:
  retained     every result value occurs in D (as a number) and the normalized equation occurs in D
  paraphrased  every result value occurs in D but the normalized equation does not
  merged       retained/paraphrased whose first D paragraph also hosts the previous S step
  reordered    retained/paraphrased whose first D paragraph precedes the previous retained step's
  omitted      at least one non-trivial result value (not in the question, not 0/1) and none of them occur anywhere in
               the D output (reasoning or final);  verbal steps: content-word Jaccard to every D paragraph <= .1 with
               >= 8 content words (omitted_verbal)
  uncertain    everything else (no extractable result, partial overlap)
Verified: the step's last equation "<arithmetic> = <number>" evaluates exactly (Fractions) to the stated value.
G4 candidate (frozen here, before any continuation): the first omitted step that is verified, whose value differs from
the gold answer and does not occur in the final answer text, that is not a finalization step, whose left-hand numbers
all occur in the question or in the D reasoning before the anchor (compatible premises), and that has a downstream
anchor: the next S step labeled retained/paraphrased with a numeric result; the D anchor is the start of the D paragraph where that step's
first result value first occurs; the S anchor is the end of the omitted step. Corrupted value: deterministic +-1 on the
numerator (sign by hash), never equal to another value of the step or to the gold. Neutral restatement: the opening
words of the question body (instruction removed; cycled if shorter), cut to the step's token length. Retained-step deletion control: the first verified
retained step before the S anchor, if any. Type: arithmetic (verified numeric equation); logic and other are counted
from the role labels.
  python src/g3_align.py --which g0|g1  -> outputs/phase_g/g3/pairs_{which}.jsonl, results/phase_g/g3/funnel_{which}.csv
"""
import argparse
import collections
import csv
import glob
import json
import os
import re
from fractions import Fraction

from c_run import sha

OUT, RES = "outputs/phase_g/g3", "results/phase_g/g3"
END = {"tml": "<|end_message|>", "dory": "</think>"}
DEEP = {"tml": 5, "dory": 4}
STOP = set("this that with from have will would could should there their which where what when then than them they "
           "these those into onto also just only some such each very much more most many like make made because about "
           "after before since while being been were does done doing need let's lets okay maybe wait hmm actually "
           "answer question think".split())
NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?(?:/\d+)?(?![\w])")


def norm_num(s):
    s = s.replace(",", "")
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        return None


def nums(text):
    out = set()
    for x in NUM.findall(text):
        v = norm_num(x)
        if v is not None:
            out.add(v)
    for a, b in re.findall(r"\\[dt]?frac\{(-?\d+)\}\{(\d+)\}", text):
        if int(b):
            out.add(Fraction(int(a), int(b)))
    return out


def tex_arith(s):
    s = s.replace("\\times", "*").replace("\\cdot", "*").replace("\\div", "/").replace("×", "*").replace("÷", "/")
    s = re.sub(r"\\[dt]?frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", s)
    s = s.replace("{", "(").replace("}", ")").replace("^", "**").replace("\\left", "").replace("\\right", "")
    s = s.replace("$", "").replace("\\(", "").replace("\\)", "").replace("\\[", "").replace("\\]", "").replace(",", "")
    return s.strip()


def eval_arith(s):
    s = tex_arith(s)
    if not s or not re.fullmatch(r"[\d\s+\-*/().]+", s) or "**" in s and len(s) > 40:
        return None
    if not re.search(r"\d\s*[+\-*/]\s*[\d(]", s):  # needs at least one operation (a bare number is not a computation)
        return None
    try:
        s2 = re.sub(r"(\d+(?:\.\d+)?)", r"Fraction('\1')", s)
        v = eval(s2, {"Fraction": Fraction, "__builtins__": {}})
        return Fraction(v)
    except Exception:
        return None


def equations(text):
    """-> list of (lhs, rhs_value, norm_eq) for '... = number' chains (the last link of each chain)."""
    out = []
    for line in re.split(r"[\n;]|(?<=[.!?])\s", text):
        if "=" not in line or not re.search(r"\d", line):
            continue
        parts = [p for p in re.split(r"(?<![<>!=])=(?!=)", line)]
        if len(parts) < 2:
            continue
        rhs_m = NUM.findall(parts[-1])
        if not rhs_m:
            continue
        rhs = norm_num(rhs_m[0])
        lhs = parts[-2]
        lhs = re.split(r"[:,]\s|\bso\b|\bthus\b|\bhence\b|\bthen\b", lhs)[-1]
        out.append((lhs.strip(), rhs, re.sub(r"\s+", "", tex_arith(lhs)) + "=" + str(rhs), rhs_m[0]))
    return out


def segments(text):
    segs, pos = [], 0
    for para in re.split(r"(\n\s*\n)", text):
        if not para.strip() or re.fullmatch(r"\n\s*\n", para):
            pos += len(para)
            continue
        if len(para) > 600:
            chunks, cur = [], ""
            for s in re.split(r"(?<=[.!?])\s+", para):
                cur = (cur + " " + s).strip() if cur else s
                if len(cur) > 300:
                    chunks.append(cur)
                    cur = ""
            if cur:
                chunks.append(cur)
        else:
            chunks = [para]
        for ch in chunks:
            i = text.find(ch[:40], pos)
            i = pos if i < 0 else i
            segs.append((i, i + len(ch), ch))
            pos = i + len(ch)
    return segs


def role(t):
    lt = t.lower()
    if "\\boxed" in t or "final answer" in lt or "the answer is" in lt:
        return "finalization"
    if re.search(r"\b(verify|check|confirm|double-check|double check|sanity)\b", lt):
        return "check"
    if re.match(r"\s*(wait|hmm|actually|alternatively|no,|but wait)\b", lt):
        return "abandoned"
    if any(True for _ in equations(t)):
        return "equation"
    return "state_update"


def cwords(t):
    return {w for w in re.findall(r"[a-z]{4,}", t.lower()) if w not in STOP}


def align(q_text, s_reason, d_reason, d_out, gold):
    S, D = segments(s_reason), segments(d_reason)
    d_nums_all = nums(d_out)
    d_norm = re.sub(r"\s+", "", tex_arith(d_reason))
    d_para_nums = [nums(t) for _, _, t in D]
    d_para_cw = [cwords(t) for _, _, t in D]
    qn = nums(q_text)
    steps, prev_loc, prev_ret_loc = [], None, None
    for k, (a, b, t) in enumerate(S):
        eqs = equations(t)
        vals = [v for _, v, _, _ in eqs if v is not None]
        lab = "uncertain"
        loc = None
        if vals:
            if all(v in d_nums_all for v in vals):
                lab = "retained" if all(e[2] in d_norm for e in eqs) else "paraphrased"
                loc = next((j for j, s in enumerate(d_para_nums) if vals[0] in s), None)
            else:
                nontriv = [v for v in vals if v not in qn and v not in (0, 1)]
                if nontriv and not any(v in d_nums_all for v in nontriv):
                    lab = "omitted"
        else:
            cw = cwords(t)
            if len(cw) >= 8 and D:
                jac = max(len(cw & c) / max(1, len(cw | c)) for c in d_para_cw)
                if jac <= .1:
                    lab = "omitted_verbal"
                elif jac >= .5:
                    lab = "paraphrased"
                    loc = max(range(len(D)), key=lambda j: len(cw & d_para_cw[j]) / max(1, len(cw | d_para_cw[j])))
        if lab in ("retained", "paraphrased") and loc is not None:
            if prev_loc is not None and loc == prev_loc:
                lab = "merged"
            elif prev_ret_loc is not None and loc < prev_ret_loc:
                lab = "reordered"
            prev_ret_loc = loc if lab != "reordered" else prev_ret_loc
        prev_loc = loc
        ver_eqs = []  # verified arithmetic links: exact, or within the rounding of a decimal right-hand side
        for lhs, rhs, _, raw in eqs:
            ev = eval_arith(lhs)
            if ev is None or rhs is None:
                continue
            dec = len(raw.split(".")[1]) if "." in raw else None
            if ev == rhs or dec is not None and abs(float(ev) - float(rhs)) <= 0.5 * 10 ** -dec + 1e-12:
                if rhs not in qn and rhs not in (0, 1):
                    ver_eqs.append(dict(value=str(rhs), raw=raw, lhs=lhs, lhs_nums=[str(v) for v in nums(lhs)]))
        steps.append(dict(k=k, a=a, b=b, role=role(t), label=lab, vals=[str(v) for v in vals], verified=bool(ver_eqs) if eqs else None,
                          ver_eqs=ver_eqs, d_loc=loc))
    return S, D, steps


def g4_candidate(m, q_text, s_reason, d_reason, d_final, S, D, steps, gold, tok_len):
    goldv = nums(gold)
    fin = nums(d_final)
    for st in steps:
        if st["label"] != "omitted" or not st["ver_eqs"] or st["role"] == "finalization":
            continue
        nxt = next((s for s in steps[st["k"] + 1:] if s["label"] in ("retained", "paraphrased") and s["d_loc"] is not None
                    and s["vals"]), None)  # numeric anchors only
        if nxt is None:
            continue
        d_anchor = D[nxt["d_loc"]][0]
        avail = nums(q_text) | nums(d_reason[:d_anchor])
        text = S[st["k"]][2]
        eq = None
        for e in reversed(st["ver_eqs"]):  # the last verified link whose value is not the answer and whose inputs are available
            v = Fraction(e["value"])
            if v in goldv or v in fin or not all(Fraction(x) in avail for x in e["lhs_nums"]):
                continue
            eq = e
            break
        if eq is None:
            continue
        v = Fraction(eq["value"])
        sign = 1 if int(sha(["g4c", text])[:4], 16) % 2 else -1
        raw = eq["raw"].rstrip(",")
        if "." in raw:  # perturb the last decimal digit
            ip, fp = raw.split(".")
            cand = [Fraction(raw) + sign * Fraction(1, 10 ** len(fp)), Fraction(raw) - sign * Fraction(1, 10 ** len(fp))]
            fmt = lambda c: f"{float(c):.{len(fp)}f}"
        else:
            if "/" in raw:  # keep the written (unreduced) denominator
                num, den = (int(x) for x in raw.replace(",", "").split("/"))
                cand = [(num + sign, den), (num - sign, den)]
                cand = [Fraction(*x) for x in cand if x[0] != 0]
                fmt = lambda c, den=den: f"{c * den}/{den}"
            else:
                cand = [v + sign, v - sign]
                fmt = lambda c, comma="," in raw: f"{int(c):,}" if comma else str(int(c))
        cv = next(c for c in cand if c not in {Fraction(x) for x in st["vals"]} and c not in goldv)
        i = text.find(raw, text.find(eq["lhs"][-20:]) if eq["lhs"] else 0)
        if i < 0:
            i = text.rfind(raw)
        corrupted = text[:i] + fmt(cv) + text[i + len(raw):]
        n = tok_len(text)
        qw0 = q_text.split("\n\n", 1)[-1].split()  # question body without the answer-format instruction
        qw = qw0 * (1 + n // max(1, len(qw0)))  # cycle the question words when the question is shorter than the step
        lo, hi = 1, len(qw)
        while lo < hi:  # shortest prefix of the question with >= n tokens
            mid = (lo + hi) // 2
            if tok_len("Recall the problem: " + " ".join(qw[:mid])) >= n:
                hi = mid
            else:
                lo = mid + 1
        neutral = "Recall the problem: " + " ".join(qw[:lo])
        ret_ctrl = next((s for s in steps[:st["k"]] if s["label"] == "retained" and s["ver_eqs"] and s["role"] != "finalization"), None)
        return dict(step_k=st["k"], step_text=text, value=raw, corrupted_value=fmt(cv), corrupted_text=corrupted, equation=eq["lhs"],
                    neutral_text=neutral, neutral_len_diff=tok_len(neutral) - n, s_anchor=S[st["k"]][1], s_step_start=S[st["k"]][0],
                    d_anchor=d_anchor, anchor_step_k=nxt["k"], type="arithmetic",
                    retained_ctrl=None if ret_ctrl is None else dict(k=ret_ctrl["k"], a=ret_ctrl["a"], b=ret_ctrl["b"],
                                                                      text=S[ret_ctrl["k"]][2]))
    return None


# ---------------- loaders: per (model, set, qid) -> seeds in frozen order with S/D rows ----------------
def load_g0():
    from d2_reanalysis import outcome
    rows = collections.defaultdict(dict)
    dirs = ["outputs/phase_d/d2", "outputs/phase_d_v2/d2", "outputs/phase_d_v2/d2_seeds", "outputs/phase_f/d2_3seeds"]
    seen = set()
    for d in dirs:
        for fn in sorted(glob.glob(f"{d}/*_cont*.jsonl")):
            for l in open(fn):
                if '"frac_0"' not in l:
                    continue
                r = json.loads(l)
                uid = r.get("key2") or r.get("key")
                if uid in seen:
                    continue
                seen.add(uid)
                m = r["model"]
                k = (m, r["dataset"], r["qid"], r["replicate"], r["src_passes"])
                rows[k][r["cont_passes"]] = r
    out = collections.defaultdict(dict)
    for (m, ds, q, rep, src), v in sorted(rows.items(), key=lambda kv: (kv[0][:4], kv[0][4] != 1)):
        if 1 in v and DEEP[m] in v and v[1]["sampling_seed"] == v[DEEP[m]]["sampling_seed"] and rep not in out[(m, ds, q)]:
            out[(m, ds, q)][rep] = (v[1], v[DEEP[m]])
    return out


def load_g1():
    rows = collections.defaultdict(dict)
    seen = set()
    for fn in sorted(glob.glob("outputs/phase_g/g1/*_p*.s*of*.jsonl")):
        if os.path.basename(fn).startswith("pilot_"):
            continue
        for l in open(fn):
            r = json.loads(l)
            if r["key"] in seen:
                continue
            seen.add(r["key"])
            rows[(r["model"], r["dataset"], r["qid"], r["seed"])][r["depth"]] = r
    out = collections.defaultdict(dict)
    for (m, ds, q, s), v in rows.items():
        if 1 in v and DEEP[m] in v:
            out[(m, ds, q)][s] = (v[1], v[DEEP[m]])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--which", required=True, choices=["g0", "g1"])
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    from transformers import AutoTokenizer
    from loops import MODELS
    from g_grade import extract, grade
    from d2_reanalysis import outcome
    toks = {m: AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True) for m in DEEP}
    if a.which == "g0":
        from data import load_questions
        data = load_g0()
        qtext = {}
        for ds in {k[1] for k in data}:
            for q in load_questions(ds, 12100 if ds == "mmlupro" else 10 ** 6):
                qtext[q["qid"]] = (q["prompt_text"], q["answer"], "mc" if ds in ("gpqa", "mmlupro") else ds)
        seeds_order = (0, 1, 2)
    else:
        data = load_g1()
        qtext = {r["qid"]: (r["prompt_text"], r["gold"], r["kind"]) for r in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl"))}
        split = {r["qid"]: r["split"] for r in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl"))}
        seeds_order = (1701, 1702, 1703)

    def ok(m, ds, r):
        """-> (both-correct-natural-uncapped, n_reason, reasoning text, final text)."""
        if a.which == "g0":
            cnt = lambda s: len(toks[m](s, add_special_tokens=False)["input_ids"])
            o = outcome(m, ds, r["gold"], r["out"], r["n_cont"], r["finish"], cnt)
            good = o["correct"] and o["natural"] and not o["capped"]
            n = o["rem"]
        else:
            pred = extract(m, r["out"])
            good = r["closed"] and r["finish"] != "length" and grade(r["kind"], pred, r["gold"])
            n = r["n_reason"]
        reason, final = r["out"].split(END[m], 1) if END[m] in r["out"] else (r["out"], "")
        return good, n, reason, final

    funnel = collections.Counter()
    path = f"{OUT}/pairs_{a.which}.jsonl"
    with open(path, "w") as fh:
        for m in DEEP:
            tl = lambda s, m=m: len(toks[m](s, add_special_tokens=False)["input_ids"])
            for ds in sorted({k[1] for k in data if k[0] == m}):
                qs = sorted((k for k in data if k[0] == m and k[1] == ds), key=lambda k: sha(["g3", k[2]]))
                n_main = n_ctrl = 0
                for k in qs:
                    funnel[(m, ds, "questions")] += 1
                    pick = None
                    for s in seeds_order:
                        if s not in data[k]:
                            continue
                        rs, rd = data[k][s]
                        gs, ns, s_reason, s_final = ok(m, ds, rs)
                        gd, nd, d_reason, d_final = ok(m, ds, rd)
                        if gs and gd:
                            pick = (s, rs, rd, ns, nd, s_reason, s_final, d_reason, d_final)
                            break
                    if pick is None:
                        continue
                    funnel[(m, ds, "both_correct_uncapped_seed")] += 1
                    s, rs, rd, ns, nd, s_reason, s_final, d_reason, d_final = pick
                    kind = "main" if nd < ns else "control"
                    funnel[(m, ds, f"first_seed_{'D_shorter' if kind == 'main' else 'D_equal_or_longer'}")] += 1
                    if kind == "main" and n_main >= 100 or kind == "control" and n_ctrl >= 30:
                        continue
                    if kind == "main":
                        n_main += 1
                    else:
                        n_ctrl += 1
                    funnel[(m, ds, f"selected_{kind}")] += 1
                    q, gold, qkind = qtext[k[2]]
                    S, D, steps = align(q, s_reason, d_reason, d_reason + d_final, gold)
                    cand = g4_candidate(m, q, s_reason, d_reason, d_final, S, D, steps, gold, tl) if kind == "main" else None
                    funnel[(m, ds, "g4_candidate")] += cand is not None
                    rec = dict(which=a.which, model=m, dataset=ds, qid=k[2], seed=s, kind=kind, qkind=qkind, gold=gold,
                               split=split.get(k[2]) if a.which == "g1" else "phase_f_exploratory",
                               n_reason_S=ns, n_reason_D=nd, s_reason=s_reason, d_reason=d_reason, d_final=d_final,
                               s_ids=rs.get("out_ids"), d_ids=rd.get("out_ids"), steps=steps,
                               n_steps_D=len(D), g4=cand)
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    for st in steps:
                        funnel[(m, ds, f"label:{st['label']}")] += 1
                        funnel[(m, ds, f"role:{st['role']}")] += 1
    rows = [dict(model=k[0], dataset=k[1], item=k[2], n=v) for k, v in sorted(funnel.items())]
    with open(f"{RES}/funnel_{a.which}.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["model", "dataset", "item", "n"])
        w.writeheader()
        w.writerows(rows)
    print(f"[g3 {a.which}] wrote {path}")


if __name__ == "__main__":
    main()
