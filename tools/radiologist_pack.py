"""Blinded sample pack for the optional radiologist review of Gen Fights Cancer flags.

    python tools/radiologist_pack.py v04 /mnt/project-files/gfc/radiologist/

Draws a fixed, seeded sample from one run: up to 20 cases the network sent to a human and 20 it closed, from checked
cases only. The radiologist sees the written findings (5th-edition words) and the reader's category, nothing else:
no outcome, no rule hit, no validator range, no pathology. Two files:
  pack-<run>.csv   what the radiologist fills in (one row per case, shuffled)
  key-<run>.json   kept apart until the answers are back: case id, network outcome, pathology
"""
import csv
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from cases import core  # noqa: E402

C = core()
FLAG = ("UNDER_CALL", "OVER_CALL", "CANNOT_JUDGE", "NO_CONSENSUS")


def main(run, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = json.loads((ROOT / "docs" / "data" / run / "cases.json").read_text())["rows"]
    rows = [r for r in rows if r["final"] != "NOT_CHECKED"]
    rnd = random.Random(int(hashlib.sha256(f"gfc-radiologist-{run}".encode()).hexdigest(), 16))
    sent = sorted([r for r in rows if r["final"] in FLAG], key=lambda r: r["case_id"])
    closed = sorted([r for r in rows if r["final"] == "CONSISTENT"], key=lambda r: r["case_id"])
    pick = rnd.sample(sent, min(20, len(sent))) + rnd.sample(closed, min(20, len(closed)))
    rnd.shuffle(pick)
    key = []
    with open(out / f"pack-{run}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "finding", "reader_category", "your_answer (FITS / TOO_LOW / TOO_HIGH / CANNOT_TELL)", "lowest category you would accept",
                    "highest category you would accept", "comment (optional, no patient details)"])
        for i, r in enumerate(pick, 1):
            c = {"type": r["type"], "mass_shape": [], "mass_margins": [], "calc_type": [], "calc_distribution": [], "tool_band": ""}
            for x in r["findings"]:
                for fld in ("mass_shape", "mass_margins", "calc_type", "calc_distribution"):
                    if x in C.VOCAB[fld] and (fld.startswith("mass") == (r["type"] == "mass")):
                        c[fld].append(x)
            finding = C.describe(c).replace("\n", "; ")
            w.writerow([i, finding, r["category"], "", "", "", ""])
            key.append({"item": i, "case_id": r["case_id"], "network": r["final"], "rules": r["rules_outcome"], "pathology": r["result"]})
    (out / f"key-{run}.json").write_text(json.dumps(key, indent=1))
    print(f"{len(pick)} items: {sum(k['network'] in FLAG for k in key)} sent to a human, {sum(k['network'] == 'CONSISTENT' for k in key)} closed")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
