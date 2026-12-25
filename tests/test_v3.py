"""Unit tests for Phase C expansion / D helpers (run: PYTHONPATH=src python tests/test_v3.py)."""
from v3_frame import CAND, VERIFY, reasoning_of
from d2_stats import parse
from v3_score import canon_gold


class Tok:
    def __call__(self, s, add_special_tokens=False):
        return {"input_ids": s.split()}


def test_reasoning_of_truncated_tml():
    r, trunc = reasoning_of("tml", "<|message_model|><|content_thinking|>a b c")
    assert r == "a b c" and trunc


def test_reasoning_of_complete_tml():
    raw = "<|message_model|><|content_thinking|>x y<|end_message|><|message_model|><|content_text|>\\boxed{1}<|end_message|>"
    r, trunc = reasoning_of("tml", raw)
    assert r == "x y" and not trunc


def test_cand_verify_regex():
    assert CAND.search("So the answer is 5.")
    assert not CAND.search("Let x be 5.")
    assert VERIFY.search("Let me double-check the sum.")
    assert VERIFY.search("Check: 2+3=5.")
    assert not VERIFY.search("We compute the sum.")


def test_canon_gold_aime():
    assert canon_gold("aime", "025") == "25" and canon_gold("math500", "025") == "025"


def test_d2_parse_dory():
    r = {"out": "a b c</think>so \\boxed{7}", "n_cont": 9, "dataset": "gsm8k", "gold": "7", "finish": "stop"}
    o = parse("dory", Tok(), r)
    assert o["rem_reason"] == 3 and o["correct"] == 1.0 and o["ended"] == 1.0 and o["stop32"] == 1.0


def test_d2_parse_truncated():
    r = {"out": "a b c d", "n_cont": 4, "dataset": "gsm8k", "gold": "7", "finish": "length"}
    o = parse("dory", Tok(), r)
    assert o["rem_reason"] == 4 and o["correct"] == 0.0 and o["truncated"] == 1.0 and o["ended"] == 0.0


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
