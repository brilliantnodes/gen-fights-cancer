"""Read the record contract back into docs/data/ (cases.json, contract.json, backtest.json) and eval/BACKTEST.md.

    python tools/readback.py /mnt/project-files/gfc/runs/record-heldout-412-v03.json

The contract is the source of truth: outcomes, statuses and results come from get_case, never from the run log.
The run log only adds transaction hashes. Rules-alone numbers are recomputed from the contract's own core block.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio as S  # noqa: E402
from cases import core  # noqa: E402

C = core()
FLAG = ("UNDER_CALL", "OVER_CALL", "CANNOT_JUDGE", "NO_CONSENSUS")


def main(run_path):
    run = json.loads(Path(run_path).read_text())
    S.load_account(run["tag"], "owner")
    addr, cases, start = run["contract"], [], 0
    while True:
        page = S.view(addr, "list_cases", [start, 100])
        cases += page
        if len(page) < 100:
            break
        start += 100
    stats = S.view(addr, "get_stats", [])
    by_sid = {v["case_id"]: (sid, v) for sid, v in run["submitted"].items()}
    rev_tx = {v["case_id"]: v["tx"] for v in run["reviews"].values() if v.get("status") in ("CLOSED", "NEEDS_HUMAN")}
    rows = []
    for c in cases:
        k = c["case"]
        sid, sub = by_sid[c["case_id"]]
        rows.append({"case_id": c["case_id"], "source_id": k["source_id"], "type": k["type"], "density": k["density"], "category": k["category"],
                     "findings": k["mass_shape"] + k["mass_margins"] + k["calc_type"] + k["calc_distribution"],
                     "rules_hits": c["rules"]["hits"], "rules_outcome": c["rules"]["outcome"], "status": c["status"], "outcome": c["outcome"],
                     "decided_by": c["decided_by"], "judgement": c["judgement"], "result": c["result"],
                     "submit_tx": sub["tx"], "review_tx": rev_tx.get(c["case_id"], ""), "case_sha256": c["case_sha256"]})
    data = ROOT / "docs" / "data"
    data.mkdir(parents=True, exist_ok=True)
    (data / "cases.json").write_text(json.dumps({"contract": addr, "rows": rows}, indent=0))
    (data / "contract.json").write_text(json.dumps({"address": addr, "network": "GenLayer Studio (studionet)", "version": stats["version"],
                                                     "code_sha256": run["code_sha256"], "deploy_tx": run["deploy_tx"],
                                                     "explorer": f"https://explorer-studio.genlayer.com/address/{addr}"}, indent=1))
    checked = [r for r in rows if r["outcome"] != "NOT_CHECKED"]
    low = [r for r in rows if r["result"] == "MALIGNANT" and r["category"] in ("1", "2", "3")]
    ben = [r for r in rows if r["result"] in ("BENIGN", "BENIGN_WITHOUT_CALLBACK")]
    rule_flag = lambda r: r["rules_outcome"] in ("UNDER_CALL", "OVER_CALL")
    net_flag = lambda r: r["outcome"] in FLAG
    hi = [r for r in rows if r["category"] in ("4", "4A", "4B", "4C", "5")]
    over = lambda f: {"flags": sum(map(f, hi)), "benign": sum(f(r) and r["result"] != "MALIGNANT" for r in hi),
                      "cancer": sum(f(r) and r["result"] == "MALIGNANT" for r in hi)}
    rule_over = lambda r: r["rules_outcome"] == "OVER_CALL"
    net_over = lambda r: r["outcome"] == "OVER_CALL"
    ben_low = lambda f: sum(f(r) and r["outcome"] != "OVER_CALL" and r["rules_outcome"] != "OVER_CALL" for r in ben)
    reviewed = [r for r in rows if r["decided_by"] in ("VALIDATORS", "TIMEOUT")]
    desc = lambda r: ", ".join(x.lower().replace("_", " ") for x in r["findings"])
    short = lambda r, f: {"id": r["case_id"], "cat": r["category"], "desc": desc(r), "rule": r["rules_outcome"] if r["outcome"] != "NOT_CHECKED" else "NOT_CHECKED",
                          "final": r["outcome"] or "PENDING"}
    bt = {"cases": len(rows), "cancers": sum(r["result"] == "MALIGNANT" for r in rows), "checked": len(checked), "low_cancers": len(low), "benign": len(ben),
          "rules": {"caught": sum(map(rule_flag, low)), "benign_flagged": sum(map(rule_flag, ben)), "benign_false_alarm": ben_low(rule_flag), "over": over(rule_over)},
          "network": {"caught": sum(map(net_flag, low)), "benign_flagged": sum(map(net_flag, ben)), "benign_false_alarm": ben_low(net_flag), "over": over(net_over), "closed": sum(r["status"] == "CLOSED" and r["outcome"] == "CONSISTENT" for r in rows)},
          "reviewed": len(reviewed), "agreed": sum(r["decided_by"] == "VALIDATORS" for r in reviewed), "split": sum(r["decided_by"] == "TIMEOUT" for r in reviewed),
          "outcomes": dict(Counter(r["outcome"] or "PENDING" for r in rows)), "deciders": dict(Counter(r["decided_by"] or "PENDING" for r in rows)),
          "contract_stats": stats, "low_rows": [short(r, 0) for r in low], "benign_rows": [short(r, 0) for r in ben if net_flag(r)],
          "failed_batches": len(run.get("failed_batches", [])), "run_started": run["started"], "run_finished": run.get("finished", "")}
    (data / "backtest.json").write_text(json.dumps(bt, indent=1))
    md = [f"# Gen Fights Cancer: held-out back-test\n",
          f"Contract [{addr}](https://explorer-studio.genlayer.com/address/{addr}) on GenLayer Studio, {stats['version']}, code sha256 `{run['code_sha256'][:16]}`. "
          f"Run {run['started']} to {run.get('finished', '?')} UTC. Read back from the contract by tools/readback.py.\n",
          f"Held-out set: the official CBIS-DDSM test split, {len(rows)} findings ({bt['cancers']} cancers), frozen before any validator run "
          f"(data/heldout-manifest.json). {len(rows) - len(checked)} findings at category 0 or 6 are not checked.\n",
          "| Measure | Rules alone | Full network |\n| --- | --- | --- |",
          f"| Cancers filed at category 1 to 3 that were flagged | {bt['rules']['caught']} of {len(low)} | {bt['network']['caught']} of {len(low)} |",
          f"| Benign findings flagged as under-called or unclear (false alarms) | {bt['rules']['benign_false_alarm']} of {len(ben)} | {bt['network']['benign_false_alarm']} of {len(ben)} |",
          f"| Category 4 or 5 reports flagged as too high (over-call) | {bt['rules']['over']['flags']} of {len(hi)} | {bt['network']['over']['flags']} of {len(hi)} |",
          f"| ... of which biopsy was benign (biopsy possibly avoidable) | {bt['rules']['over']['benign']} | {bt['network']['over']['benign']} |",
          f"| ... of which biopsy found cancer (wrong flag) | {bt['rules']['over']['cancer']} | {bt['network']['over']['cancer']} |",
          f"| Cases closed without a human | 0 | {bt['network']['closed']} of {len(checked)} |\n",
          f"Validator-decided cases: {bt['agreed']} by full agreement, {bt['split']} escalated after no agreement. Batches that did not reach agreement and were retried one case at a time: {bt['failed_batches']}.\n",
          "Outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(bt["outcomes"].items())) + ".\n",
          "## Every cancer filed at category 1 to 3\n\n| Case | Category | Findings | Rules | Final |\n| --- | --- | --- | --- | --- |"]
    md += [f"| {r['id']} | {r['cat']} | {r['desc']} | {r['rule']} | {r['final']} |" for r in bt["low_rows"]]
    md += ["\n## Every benign finding sent to a human\n\n| Case | Category | Findings | Rules | Final |\n| --- | --- | --- | --- | --- |"]
    md += [f"| {r['id']} | {r['cat']} | {r['desc']} | {r['rule']} | {r['final']} |" for r in bt["benign_rows"]]
    (ROOT / "eval" / "BACKTEST.md").write_text("\n".join(md) + "\n")
    print(json.dumps({k: bt[k] for k in ("cases", "low_cancers", "benign", "rules", "network", "reviewed", "agreed", "split", "outcomes")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
