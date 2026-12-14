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

RANK = {"0": 0, "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}


def _codes(v):
    return [x for x in (v or "").upper().split("-") if x and x != "N/A"]


def load(merge=True):
    """One case per finding (patient, breast, type, abnormality id). CBIS-DDSM lists each finding once per view (CC, MLO).
    merge=True (v0.4): union of the views' descriptors, the highest category, MALIGNANT if any view says so.
    merge=False (v0.3, kept to reproduce that run): the first row only."""
    views = {}
    for f in sorted(glob.glob(str(DATA / "*_case_description_*_set.csv"))):
        split = "heldout" if "_test_" in f else "dev"
        for x in csv.DictReader(open(f)):
            k = (x["patient_id"], x["left or right breast"], x["abnormality type"], x["abnormality id"])
            views.setdefault(k, (split, []))[1].append(x)
    out = []
    for k, (split, xs) in views.items():
        xs = xs if merge else xs[:1]
        t = "mass" if k[2] == "mass" else "calcification"
        cats = [x["assessment"].strip() for x in xs]
        paths = [x["pathology"] for x in xs]
        cat = max(cats, key=lambda c: RANK.get(c, -1))
        path = "MALIGNANT" if "MALIGNANT" in paths else ("BENIGN" if "BENIGN" in paths else paths[0])
        x0 = xs[0]
        raw = {"source": "CBIS-DDSM", "source_id": "|".join(k), "type": t,
               "density": (x0.get("breast density") or x0.get("breast_density") or "").strip().replace("0", ""),
               "category": cat}
        fields = (("mass_shape", "mass shape"), ("mass_margins", "mass margins")) if t == "mass" else \
                 (("calc_type", "calc type"), ("calc_distribution", "calc distribution"))
        for key, col in fields:
            u = []
            for x in xs:
                for c in _codes(x[col]):
                    if c not in u:
                        u.append(c)
            raw[key] = "-".join(u)
        out.append({"split": split, "raw": raw, "pathology": path, "views": len(xs),
                    "view_conflict": len(set(cats)) > 1 or len(set(paths)) > 1})
    return out
