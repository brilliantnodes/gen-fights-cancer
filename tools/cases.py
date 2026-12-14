"""CBIS-DDSM rows to Gen Fights Cancer cases (codes only), using the contract's own core block."""
import csv, glob, json, os, sys, types
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "contracts" / "gen_fights_cancer.py"
DATA = Path(os.environ.get("GFC_DATA", str(ROOT / "data")))

def core():
    src = CONTRACT.read_text(); b, e = "# ==== gfc_core: begin", "# ==== gfc_core: end ===="
    ns = {"__name__": "gfc_core"}; exec(compile(src[src.index(b):src.index(e) + len(e)], str(CONTRACT), "exec"), ns)
    return types.SimpleNamespace(**ns)

def load():
    out = {}
    for f in sorted(glob.glob(str(DATA / "*_case_description_*_set.csv"))):
        split = "heldout" if "_test_" in f else "dev"
        for x in csv.DictReader(open(f)):
            k = (x["patient_id"], x["left or right breast"], x["abnormality type"], x["abnormality id"])
            if k in out:
                continue
            t = "mass" if x["abnormality type"] == "mass" else "calcification"
            raw = {"source": "CBIS-DDSM", "source_id": "|".join(k), "type": t,
                   "density": (x.get("breast density") or x.get("breast_density") or "").strip().replace("0", ""),
                   "category": x["assessment"].strip()}
            if t == "mass":
                raw["mass_shape"], raw["mass_margins"] = x["mass shape"], x["mass margins"]
            else:
                raw["calc_type"], raw["calc_distribution"] = x["calc type"], x["calc distribution"]
            out[k] = {"split": split, "raw": raw, "pathology": x["pathology"]}
    return list(out.values())
