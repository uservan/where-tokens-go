"""Phase R lane RA validity release: drop the hold on the Ouro seed-9102 generation lanes once the 8-item excluded pilot
(results/phase_r/pilot/ouro_pilot.json) completed and passes the frozen go rule:
  all 8 items generated with both bmax 8 and bmax 1; parse / cap behaviour sane (capped <= 6 of 8 at bmax 8);
  batch vs single correct counts within 3 of 8 (sampled decoding; per-row generators).
Only lanes in script/lanes_ora.json are touched (atomic rewrite). --dry prints the decision only.
  PYTHONPATH=src .venv/bin/python src/ra_release.py [--dry]
"""
import json
import os
import sys

LANES = "script/lanes_ora.json"
PILOT = "results/phase_r/pilot/ouro_pilot.json"


def pilot_ok():
    if not os.path.exists(PILOT):
        return False, "pilot not run yet"
    p = json.load(open(PILOT))
    o = p.get("outcomes", {})
    b8, b1 = o.get("b8", {}), o.get("b1", {})
    if b8.get("n") != 8 or b1.get("n") != 8:
        return False, f"pilot incomplete: {b8.get('n')} / {b1.get('n')} rows"
    if b8.get("capped", 0) > 6:
        return False, "pilot: too many capped generations"
    if abs(b8.get("correct", 0) - b1.get("correct", 0)) > 3:
        return False, "pilot: batch vs single correct counts differ by > 3"
    return True, f"pilot passed: b8 {b8}, b1 {b1}, agreement {p.get('mean_token_agreement')}"


def main():
    ok, why = pilot_ok()
    print(f"[ra_release] {why}")
    if not ok or "--dry" in sys.argv:
        return
    c = json.load(open(LANES))
    n = 0
    for L in c["lanes"]:
        if L["tag"].startswith(("phaser_a_ouro_syn_p", "phaser_a_ouro_nat_p")) and L.get("hold", "").startswith("validity: awaiting lane RA 8-item Ouro pilot"):
            L.pop("hold")
            L["released"] = why[:200]
            n += 1
    if n:
        tmp = LANES + ".tmp"
        json.dump(c, open(tmp, "w"), indent=1)
        os.replace(tmp, LANES)
    print(f"[ra_release] released {n} lanes")


if __name__ == "__main__":
    main()
