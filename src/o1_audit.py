"""O1 anchor audit with an independent second solver path (lane B; no external judges, no model outputs).

  .venv/bin/python src/o1_audit.py [ledger.jsonl] -> results/phase_o/o1/audit.csv, audit_reasons.csv,
                                                    outputs/phase_o/review/o1_review_queue.jsonl (private)

Sample: every blind natural anchor (the plan asks for 200 stratified by source; fewer exist, so all are audited) plus
every dev natural anchor (reported separately). Second path, sharing no parser code with o1_arith / o1_logic:
  arithmetic  Python `ast` over the RAW reference (SVAMP Equation, Calc-MAWPS expression + its gadget chain outputs,
              ASDiv formula with units removed by a separate regex): the anchor must be a BinOp of the raw reference with
              the same operator and operand values, its value must match, it must have a parent operation (or be
              used by a later equation), the reference must reproduce the gold answer; operands must be grounded in the
              question text (else ambiguous: implicit constant); the unit head must occur in the question (else
              unsupported); leakage = value / foil visible in the question, equal to the answer, or the answer in a
              note / the derivation.
  logic       o1_logic.ld_verify2: token-level re-parse + brute-force rank search (unique model, gold, anchor holds,
              negation unsatisfiable, not the queried position, not stated, foil != answer).
Label precedence: leaking > unsupported > ambiguous > correct.
"""
import ast
import collections
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o1_common import P_LEDGER, P_REVIEW, RES1, load_jsonl  # noqa: E402

WORDS = dict(zero=0, one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12,
             thirteen=13, fourteen=14, fifteen=15, sixteen=16, seventeen=17, eighteen=18, nineteen=19, twenty=20, thirty=30,
             forty=40, fifty=50, sixty=60, seventy=70, eighty=80, ninety=90, hundred=100)
MULT = dict(twice=2, double=2, doubles=2, half=.5, triple=3, thrice=3)


def nums2(text):
    """independent number finder (floats)."""
    t = text.replace(",", "").lower()
    out = {float(x) for x in re.findall(r"\d+\.\d+|\d+", t)}
    for w in re.findall(r"[a-z]+(?:-[a-z]+)?", t):
        if "-" in w:
            a, b = w.split("-", 1)
            if a in WORDS and b in WORDS:
                out.add(float(WORDS[a] + WORDS[b]))
        elif w in WORDS:
            out.add(float(WORDS[w]))
    return out


def mult_words(text):
    return {float(v) for w, v in MULT.items() if re.search(rf"\b{w}\b", text.lower())}


def _eq(a, b):
    return abs(a - b) <= 1e-6 * max(1, abs(a), abs(b))


def _val(n):
    if isinstance(n, ast.Constant):
        return float(n.value)
    if isinstance(n, ast.BinOp):
        a, b = _val(n.left), _val(n.right)
        return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b, ast.Div: a / b if b else float("nan")}[type(n.op)]
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return -_val(n.operand)
    raise ValueError(type(n).__name__)


OPSYM = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}


def binops(tree):
    """-> list of (op, left value, right value, value, has_parent)."""
    par = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            par[c] = n
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.BinOp):
            out.append((OPSYM[type(n.op)], _val(n.left), _val(n.right), _val(n), isinstance(par.get(n), ast.BinOp)))
    return out


def raw_parts(r):
    ds, raw = r["dataset"], r.get("raw_ref")
    return ds, raw


def arith_verify(r, raw):
    a, q = r["anchor"], r["question"]
    m = re.fullmatch(r"(\d+(?:\.\d+)?) ([-+*/]) (\d+(?:\.\d+)?)", a["expr"])
    if not m:
        return "unsupported", "anchor expr shape"
    x, op, y = float(m.group(1)), m.group(2), float(m.group(3))
    v, foil, ans = float(a["value"]), float(a["foil"]), r["grader"]["value"]
    # 1. raw reference
    ds = r["dataset"]
    if ds == "asdiv":
        parts = [p for p in raw.split(";") if p.strip()]
        exprs = []
        for p in parts:
            lhs, rhs = p.split("=")
            lhs = re.sub(r"\([^()]*[A-Za-z][^()]*\)", " ", lhs)
            exprs.append(lhs.strip())
    else:
        exprs = [raw]
    found, gold_ok, later_use = False, False, False
    vals = []
    for k, e in enumerate(exprs):
        try:
            tree = ast.parse(e.strip(), mode="eval")
        except SyntaxError:
            return "unsupported", "raw reference unparsable"
        vals.append(_val(tree.body))
        for o, l, rr, val, hp in binops(tree):
            if o == op and _eq(l, x) and _eq(rr, y) and _eq(val, v):
                found = True
                later_use = later_use or hp or any(_eq(val, vv) for e2 in exprs[k + 1:] for vv in nums2(e2))
    if not found:
        return "unsupported", "anchor not an operation of the raw reference"
    if not later_use:
        return "unsupported", "anchor has no dependent operation"
    gold_ok = abs(vals[-1] - ans) <= max(1e-4 * abs(ans), 0.005)
    if not gold_ok:
        return "unsupported", "reference does not reproduce the gold answer"
    if ds == "mawps" and r.get("raw_chain"):
        outs = [float(z) for z in re.findall(r"<output>\s*(-?\d+(?:\.\d+)?)", r["raw_chain"])]
        if not any(_eq(z, v) for z in outs):
            return "unsupported", "value absent from the Calc-MAWPS gadget chain"
    # 2. leakage
    qn = nums2(q)
    if any(_eq(v, z) for z in qn):
        return "leaking", "value visible in question"
    if any(_eq(foil, z) for z in qn):
        return "leaking", "foil visible in question"
    if _eq(v, ans) or _eq(foil, ans):
        return "leaking", "candidate equals the answer"
    for arm, t in r["notes"].items():
        if arm == "len_chars":
            continue
        if any(_eq(ans, z) for z in nums2(t)):
            return "leaking", f"answer in {arm} note"
    if any(_eq(z, w) for z in nums2(r["notes"]["neutral"]) for w in (v, foil)):
        return "leaking", "candidate in neutral note"
    if a["derivation"] and any(_eq(ans, z) for z in nums2(a["derivation"])):
        return "leaking", "answer in derivation"
    # 3. grounding and unit
    earlier = nums2(a["derivation"])
    for z in (x, y):
        if not any(_eq(z, w) for w in qn | earlier) and not any(_eq(z, w) for w in mult_words(q)):
            return "ambiguous", f"operand {z:g} not in the question (implicit constant)"
    head = a["unit"].split()[-1].lower()
    qw = {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)*", q)} | {w.lower().rstrip("s") for w in re.findall(r"[A-Za-z]+", q)}
    if head.rstrip("s") not in qw and head.rstrip("es") not in qw and (head[:-3] + "y") not in qw:
        return "unsupported", f"unit '{a['unit']}' not grounded in the question"
    if a["unit_source"] == "np_heuristic":
        for z in (x, y):
            ctx = [m2.group(1).lower() for m2 in re.finditer(rf"(?<![\d.]){re.escape(_fmtf(z))}(?![\d.]) ([A-Za-z]+)", q.replace(",", ""))]
            if len({c.rstrip("s") for c in ctx}) > 1:
                return "ambiguous", f"operand {z:g} mentioned with different nouns"
    return "correct", "raw reference BinOp, gold reproduced, grounded, no leak"


def _fmtf(z):
    return str(int(z)) if float(z).is_integer() else str(z)


def raw_refs():
    """raw reference text per natural item, reloaded from the datasets (independent of the ledger)."""
    import o1_build as B
    out = {}
    for ds in ("asdiv", "svamp", "mawps", "bbh_ld"):
        cands, _ = B.pool(ds)
        for c in cands:
            iid = f"o1-{ds}-{c['native_id']}"
            out[iid] = c["raw"]
    return out


def verify(row, raw):
    """-> (label, reason) for one rendered natural row and its raw dataset record."""
    import o1_logic as LG
    if row["dataset"] == "bbh_ld":
        return LG.ld_verify2(raw["input"], row["answer"], row["anchor"])
    key = {"asdiv": "formula", "svamp": "equation", "mawps": "expression"}[row["dataset"]]
    r = dict(row, raw_chain=raw.get("chain"))
    try:
        return arith_verify(r, raw[key])
    except (ValueError, ZeroDivisionError, KeyError, SyntaxError) as e:
        return "unsupported", f"verifier2 error {type(e).__name__}"


LABELS = ("correct", "ambiguous", "unsupported", "leaking")


def write_reports(records, outdir, review_path):
    """records: dict(id, dataset, split (candidate hash split), in_ledger, label, reason, row)."""
    os.makedirs(outdir, exist_ok=True)
    os.makedirs(os.path.dirname(review_path), exist_ok=True)
    with open(review_path, "w") as fh:
        for x in records:
            r = x["row"]
            fh.write(json.dumps(dict(id=r["id"], dataset=r["dataset"], split=x["split"], in_ledger=x["in_ledger"],
                                     question=r["question"], derivation=r["anchor"]["derivation"],
                                     statement=r["anchor"]["statement"], masked=r["anchor"]["masked"],
                                     foil=r["anchor"]["foil"], unit=r["anchor"]["unit"],
                                     notes={k: v for k, v in r["notes"].items() if k != "len_chars"}, answer=r["answer"],
                                     verifier2_label=x["label"], verifier2_reason=x["reason"], human_label=None,
                                     human_note=None), ensure_ascii=False) + "\n")
    agg = collections.defaultdict(collections.Counter)
    for x in records:
        sp = "blind" if x["split"] == "blind" else "dev+pilot"
        for k in ((x["dataset"], sp), ("ALL", sp), (x["dataset"], "all"), ("ALL", "all")):
            agg[k][x["label"]] += 1
    with open(f"{outdir}/audit.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dataset", "split", "n"] + list(LABELS) + ["correct_rate", "excluded_from_ledger"])
        for (ds, sp), c in sorted(agg.items()):
            n = sum(c.values())
            w.writerow([ds, sp, n] + [c[l] for l in LABELS] + [round(c["correct"] / n, 4) if n else "",
                                                             c["unsupported"] + c["leaking"]])
    rc = collections.Counter((x["dataset"], "blind" if x["split"] == "blind" else "dev+pilot", x["label"],
                              re.sub(r"operand [\d.]+ ", "operand N ", x["reason"])) for x in records if x["label"] != "correct")
    with open(f"{outdir}/audit_reasons.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dataset", "split", "label", "reason", "n"])
        for k, v in sorted(rc.items()):
            w.writerow(list(k) + [v])
    return {f"{k[0]}|{k[1]}": dict(v) for k, v in sorted(agg.items())}


def main():
    """re-run the second path on a ledger (check that every ledger row is correct/ambiguous)."""
    import o1_build as B
    path = sys.argv[1] if len(sys.argv) > 1 else P_LEDGER
    refs = {}
    for ds in ("asdiv", "svamp", "mawps", "bbh_ld"):
        for c in B.pool(ds)[0]:
            refs[f"o1-{ds}-{c['native_id']}"] = c["raw"]
    c = collections.Counter()
    for r in load_jsonl(path):
        if r["kind"] == "natural":
            lab, why = verify(r, refs[r["id"]])
            c[lab] += 1
            assert lab == r["audit"]["label"], (r["id"], lab, r["audit"])
    print(dict(c))


if __name__ == "__main__":
    main()
