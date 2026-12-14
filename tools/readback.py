"""Read a record contract back into docs/data/<name>/ (cases.json, contract.json, backtest.json) and eval/BACKTEST-<name>.md.

    python tools/readback.py /mnt/project-files/gfc/runs/record-heldout-412-v03.json v03
    python tools/readback.py /mnt/project-files/gfc/runs/record-heldout-412-v04.json v04

The contract is the source of truth for outcomes, statuses and results (get_case). The run log adds transaction
hashes, transaction statuses and validator votes. Measures follow the pre-registered definitions (eval/backtest.py at
commit 58b6d2a for v0.3, eval/PREREGISTRATION-v0.4.md for v0.4): a finding is flagged when its outcome is UNDER_CALL,
OVER_CALL, CANNOT_JUDGE or NO_CONSENSUS.

v0.3 correction (audit, 14 Dec 2026): 3 review transactions in the v0.3 run were not accepted (UNDETERMINED) and their
18 cases were reviewed again until accepted. The stated method sends such cases to a human, so the primary v0.3 figures
count them as NO_CONSENSUS; the figures as recorded on chain are reported beside them.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio as S  # noqa: E402
from cases import load  # noqa: E402

FLAG = ("UNDER_CALL", "OVER_CALL", "CANNOT_JUDGE", "NO_CONSENSUS")
HI = ("4", "4A", "4B", "4C", "5")


def chain(addr):
    out, start = [], 0
    while True:
        page = S.view(addr, "list_cases", [start, 100])
        out += page
        if len(page) < 100:
            return out
        start += 100


def review_index(run):
    """case_id -> (accepted review tx, its votes) and case_id -> [review txs that were not accepted]."""
    ok, bad = {}, {}
    if isinstance(run.get("reviews"), list):  # v0.4 runner
        for r in run["reviews"]:
            for cid in r["case_ids"]:
                if r["judgements"]:
                    ok[cid] = (r["tx"], r["votes"])
                else:
                    bad.setdefault(cid, []).append({"tx": r["tx"], "status": r["status"], "execution": r["execution"]})
        return ok, bad
    for v in run["reviews"].values():  # v0.3 runner
        if v.get("status") in ("CLOSED", "NEEDS_HUMAN") and v.get("tx_status") in ("ACCEPTED", "FINALIZED"):
            ok[v["case_id"]] = (v["tx"], {})
    for v in run.get("dropped_reviews", []):
        if v.get("tx_status") == "UNDETERMINED":
            bad.setdefault(v["case_id"], []).append({"tx": v["tx"], "status": "UNDETERMINED", "execution": v.get("execution", "")})
    for f in run.get("failed_batches", []):
        if f["status"] == "UNDETERMINED":
            for cid in f["case_ids"]:
                bad.setdefault(cid, []).append({"tx": f["tx"], "status": "UNDETERMINED", "execution": ""})
    return ok, bad


def measures(rows, final):
    checked = [r for r in rows if r["outcome"] != "NOT_CHECKED"]
    low = [r for r in rows if r["result"] == "MALIGNANT" and r["category"] in ("1", "2", "3")]
    ben = [r for r in rows if r["result"] in ("BENIGN", "BENIGN_WITHOUT_CALLBACK")]
    flag = lambda r: final(r) in FLAG
    hi = [r for r in rows if r["category"] in HI]
    return {"caught": sum(map(flag, low)), "benign_flagged": sum(map(flag, ben)),
            "benign_biopsied_flagged": sum(flag(r) for r in ben if r["result"] == "BENIGN"),
            "benign_nocallback_flagged": sum(flag(r) for r in ben if r["result"] == "BENIGN_WITHOUT_CALLBACK"),
            "closed": sum(final(r) == "CONSISTENT" for r in checked),
            "over_flags": sum(final(r) == "OVER_CALL" for r in hi), "over_on_cancer": sum(final(r) == "OVER_CALL" and r["result"] == "MALIGNANT" for r in hi),
            "cannot_judge": sum(final(r) == "CANNOT_JUDGE" for r in rows), "no_consensus": sum(final(r) == "NO_CONSENSUS" for r in rows)}


def main(run_path, name):
    run = json.loads(Path(run_path).read_text())
    S.load_account(run["tag"], "owner")
    addr = run["contract"]
    cases, stats = chain(addr), S.view(addr, "get_stats", [])
    meta = {x["raw"]["source_id"]: x for x in load(merge=True)}  # views and view conflicts come from all views
    ok, bad = review_index(run)
    sub_tx = {v["case_id"]: v["tx"] for v in run["submitted"].values()}
    rows = []
    for c in cases:
        k, cid = c["case"], c["case_id"]
        retried = name == "v03" and cid in bad and c["decided_by"] == "VALIDATORS"
        m = meta[k["source_id"]]
        rows.append({"case_id": cid, "source_id": k["source_id"], "type": k["type"], "density": k["density"], "category": k["category"],
                     "findings": k["mass_shape"] + k["mass_margins"] + k["calc_type"] + k["calc_distribution"],
                     "rules_hits": c["rules"]["hits"], "rules_outcome": c["rules"]["outcome"] if c["outcome"] != "NOT_CHECKED" else "NOT_CHECKED",
                     "status": c["status"], "outcome": c["outcome"], "decided_by": c["decided_by"], "judgement": c["judgement"],
                     "result": c["result"], "submit_tx": sub_tx.get(cid, ""), "review_tx": ok.get(cid, ("", {}))[0],
                     "votes": ok.get(cid, ("", {}))[1], "not_accepted": bad.get(cid, []), "retried": retried,
                     "final": "NO_CONSENSUS" if retried else c["outcome"], "case_sha256": c["case_sha256"],
                     "views": m["views"], "view_conflict": m["view_conflict"]})
    data = ROOT / "docs" / "data" / name
    data.mkdir(parents=True, exist_ok=True)
    contract = {"address": addr, "network": "GenLayer Studio (studionet)", "version": stats["version"], "code_sha256": run["code_sha256"],
                "deploy_tx": run["deploy_tx"], "explorer": f"https://explorer-studio.genlayer.com/address/{addr}", "run": name,
                "started": run["started"], "finished": run.get("finished", "")}
    (data / "contract.json").write_text(json.dumps(contract, indent=1))
    rules_policy = lambda r: ("UNDER_CALL" if r["rules_outcome"] in ("UNDER_CALL", "OVER_CALL") else "CONSISTENT") if r["outcome"] != "NOT_CHECKED" else "NOT_CHECKED"
    low = [r for r in rows if r["result"] == "MALIGNANT" and r["category"] in ("1", "2", "3")]
    ben = [r for r in rows if r["result"] in ("BENIGN", "BENIGN_WITHOUT_CALLBACK")]
    txs = {}
    for r in rows:
        for b in r["not_accepted"]:
            txs.setdefault(b["tx"], b["status"])
    fetched = {}
    for r in rows:  # v0.3 did not keep votes: read them from the transaction itself
        if r["review_tx"] and not r["votes"]:
            if r["review_tx"] not in fetched:
                fetched[r["review_tx"]] = S.wait_result("owner", r["review_tx"], seconds=120)["votes"]
            r["votes"] = fetched[r["review_tx"]]
    votes = Counter()  # per accepted review transaction: how the validators voted
    for t, v in {r["review_tx"]: r["votes"] for r in rows if r["review_tx"]}.items():
        if v:
            tally = Counter(v.values())
            votes[", ".join(f"{tally[k]} {k}" for k in ("agree", "disagree", "timeout", "idle") if tally[k])] += 1
    (data / "cases.json").write_text(json.dumps({"contract": addr, "rows": rows}, indent=0))
    bt = {"run": name, "version": stats["version"], "cases": len(rows), "cancers": sum(r["result"] == "MALIGNANT" for r in rows),
          "checked": sum(r["outcome"] != "NOT_CHECKED" for r in rows), "low_cancers": len(low), "benign": len(ben),
          "benign_biopsied": sum(r["result"] == "BENIGN" for r in ben), "benign_nocallback": sum(r["result"] == "BENIGN_WITHOUT_CALLBACK" for r in ben),
          "hi": sum(r["category"] in HI for r in rows),
          "rules": measures(rows, rules_policy), "network": measures(rows, lambda r: r["final"]),
          "network_as_recorded": measures(rows, lambda r: r["outcome"]),
          "reviewed": sum(r["decided_by"] == "VALIDATORS" for r in rows), "retried": sum(r["retried"] for r in rows),
          "not_accepted_txs": len(txs), "not_accepted_cases": sum(bool(r["not_accepted"]) for r in rows),
          "escalated": sum(r["decided_by"] == "TIMEOUT" for r in rows), "votes": dict(votes),
          "view_conflicts": sum(r["view_conflict"] for r in rows),
          "outcomes": dict(Counter(r["final"] or "PENDING" for r in rows)), "contract_stats": stats,
          "low_rows": [short(r) for r in low], "benign_rows": [short(r) for r in ben if r["final"] in FLAG],
          "retried_rows": [short(r) for r in rows if r["retried"]], "started": run["started"], "finished": run.get("finished", "")}
    (data / "backtest.json").write_text(json.dumps(bt, indent=1))
    (ROOT / "eval" / f"BACKTEST-{name}.md").write_text(report(bt, contract))
    print(json.dumps({k: bt[k] for k in ("run", "cases", "low_cancers", "benign", "rules", "network", "network_as_recorded", "retried",
                                         "not_accepted_txs", "escalated", "votes")}, indent=1))


def short(r):
    return {"id": r["case_id"], "cat": r["category"], "desc": ", ".join(x.lower().replace("_", " ") for x in r["findings"]),
            "rule": r["rules_outcome"], "final": r["final"] or "PENDING", "result": r["result"], "retried": r["retried"]}


def report(bt, k):
    R, N, A = bt["rules"], bt["network"], bt["network_as_recorded"]
    v03 = bt["run"] == "v03"
    md = [f"# Gen Fights Cancer: held-out back-test, {bt['version']}\n",
          f"Contract [{k['address']}]({k['explorer']}) on GenLayer Studio, code sha256 `{k['code_sha256'][:16]}`. Run {k['started']} to {k['finished']} UTC. "
          "Read back from the contract by tools/readback.py.\n",
          f"Held-out set: the official CBIS-DDSM test split, {bt['cases']} findings ({bt['cancers']} cancers, {bt['benign_biopsied']} benign after biopsy, "
          f"{bt['benign_nocallback']} benign without callback, which were not biopsied). {bt['cases'] - bt['checked']} findings at category 0 or 6 are not checked.\n"]
    if v03:
        md.append("**Correction (independent audit, 14 Dec 2026).** In this run 3 review transactions were not accepted (UNDETERMINED) and the runner "
                  f"reviewed their {bt['retried']} cases again until they were accepted. The stated method sends such cases to a human, so the main column "
                  "counts them as no consensus. The false-alarm measure is the one set before the run (any flag on a benign finding); a narrower measure first "
                  "published after the run has been withdrawn. This run kept only the first view of each finding (CC or MLO); "
                  f"{bt['view_conflicts']} findings have views that disagree on category or pathology. v0.4 fixes all of these.\n")
    else:
        md.append("Pre-registered in eval/PREREGISTRATION-v0.4.md before the run. Not a blind test: v0.4 was written after the v0.3 results and audit.\n")
    head = "| Measure | Rules-only policy | Full network |" + (" Full network as recorded on chain |" if v03 else "")
    md += [head, "| --- | --- | --- |" + (" --- |" if v03 else "")]
    def row(label, key, of=None):
        o = f" of {of}" if of is not None else ""
        return f"| {label} | {R[key]}{o} | {N[key]}{o} |" + (f" {A[key]}{o} |" if v03 else "")
    md += [row("Cancers filed at category 1 to 3 that were flagged", "caught", bt["low_cancers"]),
           row("Benign findings flagged (false alarms)", "benign_flagged", bt["benign"]),
           row("... of which benign after biopsy", "benign_biopsied_flagged", bt["benign_biopsied"]),
           row("... of which benign without callback", "benign_nocallback_flagged", bt["benign_nocallback"]),
           row("Checked cases closed without a human", "closed", bt["checked"]),
           row("Category 4 or 5 reports flagged as too high", "over_flags", bt["hi"]),
           row("... of which were cancers", "over_on_cancer"),
           row("Cannot judge", "cannot_judge"), row("No consensus (sent to a human)", "no_consensus"), ""]
    md.append(f"Validator-decided cases: {bt['reviewed']}. Review transactions not accepted: {bt['not_accepted_txs']} ({bt['not_accepted_cases']} cases). "
              f"Cases escalated to a human after the review window: {bt['escalated']}. GenLayer accepts a transaction on a majority of validator votes"
              + ("; votes in the accepted review transactions (each line: how many transactions had that vote): " +
                 "; ".join(f"{k}: {n}" for k, n in sorted(bt["votes"].items(), key=lambda kv: -kv[1])) if bt["votes"] else "") + ".\n")
    md.append("Outcomes: " + ", ".join(f"{k} {v}" for k, v in sorted(bt["outcomes"].items())) + ".\n")
    t = lambda rs: ["| Case | Category | Findings | Rules | Final | Result |", "| --- | --- | --- | --- | --- | --- |"] + \
        [f"| {r['id']} | {r['cat']} | {r['desc']} | {r['rule']} | {r['final']}{' (retried)' if r['retried'] else ''} | {r['result'].lower()} |" for r in rs]
    md += ["## Every cancer filed at category 1 to 3\n"] + t(bt["low_rows"])
    md += ["\n## Every benign finding sent to a human\n"] + t(bt["benign_rows"])
    if v03:
        md += ["\n## Cases from review transactions that were not accepted, then retried\n"] + t(bt["retried_rows"])
    return "\n".join(md) + "\n"


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
