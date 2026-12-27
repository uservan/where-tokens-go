"""Phase G graders (single-answer extraction locked by fixtures in tests/test_phase_g.py).

Answer = last \\boxed{...} in the text after the reasoning delimiter (TML <|end_message|>, Dory </think>); if the
reasoning never closed the answer is None (counted incorrect; sensitivity re-grades from the full text).
  mc       option letter A-J (single letter, \\text{}/parentheses stripped); multiple letters -> parse failure
  svamp    exact rational comparison: integers, decimals, a/b, \\frac{a}{b}, commas, units/$ stripped
  minerva  math_verify symbolic equivalence (as for MATH500/Olympiad)
"""
import re
from fractions import Fraction

from analyze import last_boxed

END = {"tml": "<|end_message|>", "dory": "</think>", "ouro": "</think>"}


def final_text(model, out, sensitivity=False):
    e = END[model]
    if e in out:
        return out.split(e, 1)[1]
    return out if sensitivity else None


def extract(model, out, sensitivity=False):
    t = final_text(model, out, sensitivity)
    return None if t is None else last_boxed(t)


def mc_pick(pred, n=10):
    x = re.sub(r"\\text(bf)?\{([^}]*)\}", r"\2", pred).strip().strip("$ ").strip()
    x = re.sub(r"^\(([A-Za-z])\)", r"\1", x).strip()
    m = re.fullmatch(r"([A-J])(?:[\).:]?(?:\s.*)?)", x, re.S)
    if not m or m.group(1) not in "ABCDEFGHIJ"[:n]:
        return None
    return m.group(1)


def to_frac(x):
    x = x.replace(",", "").replace("\\$", "").replace("$", "").replace("\\%", "").replace("%", "")
    x = re.sub(r"\\(text|mathrm)\{[^}]*\}", "", x).replace("\\!", "").replace("\\,", "").strip()
    m = re.fullmatch(r"-?\\[dt]?frac\{(-?\d+)\}\{(-?\d+)\}", x)
    if m:
        f = Fraction(int(m.group(1)), int(m.group(2)))
        return -f if x.startswith("-") else f
    x = re.sub(r"\s*[a-zA-Z]+\.?$", "", x).strip()
    m = re.fullmatch(r"(-?\d+)\s*/\s*(\d+)", x)
    if m:
        return Fraction(int(m.group(1)), int(m.group(2)))
    try:
        return Fraction(x)
    except (ValueError, ZeroDivisionError):
        return None


def grade(kind, pred, gold, n_options=10):
    if pred is None:
        return False
    if kind == "mc":
        return mc_pick(pred, n_options) == gold
    if kind == "svamp":
        p, g = to_frac(pred), to_frac(gold)
        return p is not None and g is not None and p == g
    from math_verify import parse, verify
    try:
        return bool(verify(parse(f"${gold}$"), parse(f"\\boxed{{{pred}}}")))
    except Exception:
        return False
