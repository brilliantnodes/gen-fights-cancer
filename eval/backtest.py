"""Held-out back-test report: rules alone versus the full Gen Fights Cancer network, read from a Studio run file.

    python eval/backtest.py /mnt/project-files/gfc/runs/record-heldout-412.json > eval/BACKTEST.md
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from cases import core, load  # noqa: E402

C = core()
FLAG = ("UNDER_CALL", "OVER_CALL", "CANNOT_JUDGE", "NO_CONSENSUS")


def main(path):
    run = json.loads(Path(path).read_text())
    rows = []
    for x in load():
        if x["split"] != "heldout":
            continue
        sid = x["raw"]["source_id"]
        c = C.normalise_case(x["raw"])
        r = C.rules(c)
        sub = run["submitted"][sid]
        rev = run["reviews"].get(sid, {})
        if sub["status"] != "OPEN":
            final = sub["outcome"]
        elif rev.get("status") in ("CLOSED", "NEEDS_HUMAN"):
            final = rev["outcome"]
        elif sid in run["escalations"]:
            final = "NO_CONSENSUS"
        else:
            final = "PENDING"
        rows.append({"id": sub["case_id"], "sid": sid, "cat": c["category"], "malig": x["pathology"] == "MALIGNANT",
                     "rule": r["outcome"] if c["category"] not in ("0", "6") else "NOT_CHECKED", "final": final,
                     "desc": ", ".join(c["mass_shape"] + c["mass_margins"] + c["calc_type"] + c["calc_distribution"]).lower()})
    low = [r for r in rows if r["malig"] and r["cat"] in ("1", "2", "3")]
    ben = [r for r in rows if not r["malig"]]
    checked = [r for r in rows if r["rule"] != "NOT_CHECKED"]
    rule_flag = lambda r: r["rule"] in ("UNDER_CALL", "OVER_CALL")
    net_flag = lambda r: r["final"] in FLAG
    out = []
    out.append(f"# Gen Fights Cancer: held-out back-test\n\nContract {run['contract']} on GenLayer Studio (studionet), "
               f"{run['version']}, code sha256 {run['code_sha256'][:16]}. Run {run['started']} to {run.get('finished', 'not finished')} UTC.\n")
    out.append(f"Held-out set: the official CBIS-DDSM test split, {len(rows)} findings ({sum(r['malig'] for r in rows)} cancers), "
               "frozen before any validator run (data/heldout-manifest.json). Categories 0 and 6 are not checked "
               f"({len(rows) - len(checked)} findings).\n")
    out.append("| Measure | Rules alone | Full network (rules, then validators) |\n| --- | --- | --- |")
    out.append(f"| Cancers recorded at category 1 to 3 that were flagged | {sum(map(rule_flag, low))} of {len(low)} | {sum(map(net_flag, low))} of {len(low)} |")
    out.append(f"| Benign findings flagged (false alarms) | {sum(map(rule_flag, ben))} of {len(ben)} | {sum(map(net_flag, ben))} of {len(ben)} |")
    rev = [r for r in rows if r["sid"] in run["reviews"] and "tx" in run["reviews"][r["sid"]]]
    agreed = [r for r in rev if run["reviews"][r["sid"]].get("status") in ("CLOSED", "NEEDS_HUMAN")]
    out.append(f"\nValidator reviews: {len(rev)} transactions; {len(agreed)} reached agreement; "
               f"{len(rev) - len(agreed)} did not (left open, escalated to a human after 60 minutes).\n")
    from collections import Counter
    out.append("Final outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(r["final"] for r in rows).items())) + ".\n")
    out.append("## Every cancer recorded at category 1 to 3\n\n| Case | Category | Findings | Rules | Final |\n| --- | --- | --- | --- | --- |")
    for r in sorted(low, key=lambda r: r["id"]):
        out.append(f"| {r['id']} | {r['cat']} | {r['desc']} | {r['rule']} | {r['final']} |")
    out.append("\n## Every benign finding flagged by the network\n\n| Case | Category | Findings | Rules | Final |\n| --- | --- | --- | --- | --- |")
    for r in sorted([r for r in ben if net_flag(r)], key=lambda r: r["id"]):
        out.append(f"| {r['id']} | {r['cat']} | {r['desc']} | {r['rule']} | {r['final']} |")
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1])
