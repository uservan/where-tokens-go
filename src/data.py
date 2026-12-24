"""Benchmark loading with frozen sampling (seed 42)."""
import hashlib
import random

from datasets import load_dataset

INSTRUCTION = {
    "gsm8k": "Solve the following problem. Put your final answer as a number in \\boxed{}.",
    "math500": "Solve the following problem. Put your final answer in \\boxed{}.",
    "gpqa": "Answer the following multiple-choice question. Put the letter of your final answer (A, B, C, or D) in \\boxed{}.",
    "aime": "Solve the following problem. Put your final answer in \\boxed{}.",
    "olympiad": "Solve the following problem. Put your final answer in \\boxed{}.",
    "mmlupro": "Answer the following multiple-choice question. Put the letter of your final answer in \\boxed{}.",
}
LETTERS = "ABCD"


def load_questions(name, n, seed=42):
    """Return list of dicts: id, prompt_text, answer, meta, revision."""
    if name == "gsm8k":
        ds = load_dataset("openai/gsm8k", "main", split="test")
        idx = list(range(len(ds)))
        random.Random(seed).shuffle(idx)
        out = []
        for i in idx[:n]:
            ex = ds[i]
            out.append({
                "qid": f"gsm8k-test-{i}",
                "question": ex["question"],
                "answer": ex["answer"].split("####")[-1].strip().replace(",", ""),
                "meta": {},
            })
    elif name == "math500":
        ds = load_dataset("HuggingFaceH4/MATH-500", split="test")
        by_level = {}
        for i, ex in enumerate(ds):
            by_level.setdefault(ex["level"], []).append(i)
        rng = random.Random(seed)
        levels = sorted(by_level)
        if n >= len(ds):  # full set (levels are unequal, so n // 5 per level would drop some)
            per = {lv: len(by_level[lv]) for lv in levels}
        else:
            per = {lv: n // len(levels) for lv in levels}
            for lv in levels[: n - sum(per.values())]:
                per[lv] += 1
        out = []
        for lv in levels:
            ids = by_level[lv][:]
            rng.shuffle(ids)
            for i in ids[: per[lv]]:
                ex = ds[i]
                out.append({
                    "qid": f"math500-{ex['unique_id']}",
                    "question": ex["problem"],
                    "answer": ex["answer"],
                    "meta": {"level": lv, "subject": ex["subject"]},
                })
    elif name == "gpqa":
        # GPQA Diamond (gated). Question order: shuffle with seed. Choice order: fixed per
        # question (seeded by record ID), so it is identical across n, models and passes.
        ds = load_dataset("Idavidrein/gpqa", "gpqa_diamond", split="train")
        idx = list(range(len(ds)))
        random.Random(seed).shuffle(idx)
        out = []
        for i in idx[:n]:
            ex = ds[i]
            opts = [ex["Correct Answer"]] + [ex[f"Incorrect Answer {k}"] for k in (1, 2, 3)]
            order = list(range(4))
            random.Random(f"{seed}-{ex['Record ID']}").shuffle(order)
            choices = [opts[j].strip() for j in order]
            body = ex["Question"].strip() + "\n\n" + "\n".join(f"({L}) {c}" for L, c in zip(LETTERS, choices))
            out.append({
                "qid": f"gpqa-{ex['Record ID']}",
                "question": body,
                "answer": LETTERS[order.index(0)],
                "meta": {"choices": choices, "choice_order": order,
                         "domain": ex["High-level domain"], "subdomain": ex["Subdomain"]},
            })
    elif name == "aime":
        # AIME 2024 (I+II) and AIME 2025 (I+II): 60 problems, integer answers. Fixed order.
        ds = load_dataset("HuggingFaceH4/aime_2024", split="train")
        out = [{"qid": f"aime24-{ex['id']}", "question": ex["problem"], "answer": str(ex["answer"]),
                "meta": {"year": 2024}} for ex in ds]
        ds = load_dataset("MathArena/aime_2025", split="train")
        out += [{"qid": f"aime25-{ex['problem_idx']}", "question": ex["problem"], "answer": str(ex["answer"]),
                 "meta": {"year": 2025}} for ex in ds]
        out = out[:n]
    elif name == "olympiad":
        # OlympiadBench, open-ended English text-only competition math (674). Gold = final_answer
        # (comma-joined if several answers). Units, if any, are stated in the prompt.
        ds = load_dataset("Hothan/OlympiadBench", "OE_TO_maths_en_COMP", split="train")
        idx = list(range(len(ds)))
        random.Random(seed).shuffle(idx)
        out = []
        for i in idx[:n]:
            ex = ds[i]
            q = ex["question"].strip()
            if ex["context"] and ex["context"] != "None":
                q = ex["context"].strip() + "\n\n" + q
            if ex["unit"] and ex["unit"] != "None":
                q += f"\n\nGive the answer in {ex['unit']}."
            out.append({"qid": f"olympiad-{ex['id']}", "question": q, "answer": ", ".join(ex["final_answer"]),
                        "meta": {"subfield": ex["subfield"], "answer_type": ex["answer_type"],
                                 "multiple": ex["is_multiple_answer"]}})
    elif name == "mmlupro":
        # MMLU-Pro test, stratified by category: n // 14 per category (seeded), up to 10 options A-J.
        ds = load_dataset("TIGER-Lab/MMLU-Pro", split="test")
        by_cat = {}
        for i, c in enumerate(ds["category"]):
            by_cat.setdefault(c, []).append(i)
        rng = random.Random(seed)
        cats = sorted(by_cat)
        per = {c: n // len(cats) for c in cats}
        for c in cats[: n - sum(per.values())]:
            per[c] += 1
        out = []
        for c in cats:
            ids = by_cat[c][:]
            rng.shuffle(ids)
            for i in ids[: per[c]]:
                ex = ds[i]
                body = ex["question"].strip() + "\n\n" + "\n".join(
                    f"({'ABCDEFGHIJ'[k]}) {o.strip()}" for k, o in enumerate(ex["options"]))
                out.append({"qid": f"mmlupro-{ex['question_id']}", "question": body, "answer": ex["answer"],
                            "meta": {"category": c, "n_options": len(ex["options"]), "src": ex["src"]}})
    else:
        raise ValueError(f"unknown dataset {name}")
    for q in out:
        q["dataset"] = name
        q["revision"] = getattr(ds, "_fingerprint", None)
        q["prompt_text"] = f"{INSTRUCTION[name]}\n\n{q['question']}"
        q["prompt_hash"] = hashlib.sha256(q["prompt_text"].encode()).hexdigest()[:16]
    return out
