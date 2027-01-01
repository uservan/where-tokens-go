"""Phase R lane RB: release lane RB's own validity holds (script/lanes_orb.json only) when their gate has passed.

  PYTHONPATH=src .venv/bin/python src/rb_release.py [--dry]
  phaser_b_r5_ouro_dev    released when p0_backend.intervention_ok('ouro', 3) (lane PA's P0 verdict)
  phaser_b_r5_ouro_blind  released when outputs/phase_r/rb/r5_gate_ouro.json has gate_pass true
Never touches another lane file; never releases a hold for any other reason. Atomic rewrite.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
LANES = "script/lanes_orb.json"


def gates():
    import p0_backend as B
    g = f"outputs/phase_r/rb/r5_gate_ouro.json"
    r5 = json.load(open(g)).get("gate_pass") if os.path.exists(g) else False
    return {"phaser_b_r5_ouro_dev": bool(B.intervention_ok("ouro", 3)),
            "phaser_b_r5_ouro_blind": bool(B.intervention_ok("ouro", 3) and r5)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    d = json.load(open(LANES))
    G = gates()
    changed = []
    for L in d["lanes"]:
        if L.get("hold") and G.get(L["tag"]):
            changed.append(L["tag"])
            if not a.dry:
                L.pop("hold")
    print(json.dumps(dict(gates=G, released=changed, dry=a.dry)), flush=True)
    if changed and not a.dry:
        tmp = LANES + ".tmp"
        json.dump(d, open(tmp, "w"), indent=1)
        open(tmp, "a").write("\n")
        os.replace(tmp, LANES)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
