"""Run Gen Fights Cancer v0.4 on GenLayer Studio (studionet), with the review protocol fixed after the v0.3 audit.

  python tools/live4.py pilot    -> a fresh contract, 24 development cases (12 cancers, 12 benign)
  python tools/live4.py record   -> a fresh contract, all 412 held-out findings (views merged)

Protocol (pre-registered in eval/PREREGISTRATION-v0.4.md):
  * The owner registers two operator lanes, then submits every finding the fixed rules settle (rule hit, or category 0/6).
  * Each lane submits up to 6 findings that need validators and sends ONE review transaction for them straight away.
  * A review transaction is sent once. Whatever its result (accepted, undetermined, error, timeout) it is never sent
    again. Only a send that never produced a transaction hash may be repeated, and only inside the review window.
  * After the last submission plus the 20-minute window, every case still OPEN is escalated to a human (NO_CONSENSUS).
  * Then each published pathology label is recorded. Every hash, status and validator vote is logged.
Every step is logged to /mnt/project-files/gfc/runs/<tag>.json as it happens. Only test GEN moves.
"""
import hashlib
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio as S  # noqa: E402
from cases import CONTRACT, core, load  # noqa: E402
from studio import log  # noqa: E402

C = core()
RUNS = Path("/mnt/project-files/gfc/runs")
CODE = CONTRACT.read_text()
LOCK = threading.Lock()
LANES = 2
SEND_TRIES = 3


class State:
    def __init__(self, tag):
        self.path = RUNS / f"{tag}.json"
        if self.path.exists():
            raise SystemExit(f"{self.path} exists: a v0.4 run is never resumed or repeated under the same tag")
        self.d = {"tag": tag, "network": "studionet", "version": C.VERSION, "protocol": "v0.4 (no review retries)",
                  "code_sha256": hashlib.sha256(CODE.encode()).hexdigest(), "contract": "", "deploy_tx": "",
                  "operators": {}, "submits": [], "submitted": {}, "reviews": [], "escalations": {}, "results": {},
                  "started": S.utc()}

    def save(self):
        with LOCK:
            RUNS.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            tmp.replace(self.path)


def pick(split, n_each=None):
    out = []
    for x in load():
        if x["split"] != split:
            continue
        c = C.normalise_case(x["raw"])
        x["case"] = c
        x["open"] = c["category"] not in ("0", "6") and C.rules(c)["outcome"] == "NONE"
        out.append(x)
    out.sort(key=lambda x: hashlib.sha256(x["raw"]["source_id"].encode()).hexdigest())
    if n_each:
        m = [x for x in out if x["open"] and x["pathology"] == "MALIGNANT"][:n_each]
        b = [x for x in out if x["open"] and x["pathology"] != "MALIGNANT"][:n_each]
        out = m + b
    return out


def once(st, role, fn, args, what):
    """Send once. Repeat only when no transaction hash came back. Then wait; never send again."""
    tx = None
    for i in range(SEND_TRIES):
        try:
            tx = S.send_tx(role, st.d["contract"], fn, args)
            break
        except Exception as e:
            log(f"{role} {what}: no transaction taken ({i + 1}/{SEND_TRIES}) {str(e)[:120]}")
            time.sleep(15 * (i + 1))
    if tx is None:
        return None, None
    for _ in range(3):
        try:
            return tx, S.wait_result(role, tx)
        except Exception as e:
            log(f"{role} {what}: still waiting on {tx} ({str(e)[:80]})")
    return tx, None


def submit(st, role, xs):
    tx, r = once(st, role, "submit_cases", [json.dumps([x["raw"] for x in xs])], f"submit {len(xs)}")
    ok = r is not None and r["execution"] == "SUCCESS" and isinstance(r["result"], list)
    st.d["submits"].append({"by": role, "tx": tx, "status": r["status"] if r else "NO_RESULT", "execution": r["execution"] if r else "",
                            "source_ids": [x["raw"]["source_id"] for x in xs], "at": S.utc()})
    if not ok:
        st.save()
        raise RuntimeError(f"submit failed: {tx} {r and r['status']} {r and r['execution']} {r and str(r['result'])[:200]}")
    for x, o in zip(xs, r["result"]):
        st.d["submitted"][x["raw"]["source_id"]] = {"case_id": o["case_id"], "status": o["status"], "outcome": o["outcome"], "tx": tx}
    st.save()
    return r["result"]


def lane(st, role, queue):
    while True:
        with LOCK:
            if not queue:
                return
            batch = [queue.pop(0) for _ in range(min(6, len(queue)))]
        res = submit(st, role, batch)
        ids = [o["case_id"] for o in res if o["status"] == "OPEN"]
        if not ids:
            continue
        t0 = time.time()
        tx, r = once(st, role, "review_cases", [",".join(ids)], f"review {ids[0]}+{len(ids) - 1}")
        rec = {"by": role, "case_ids": ids, "tx": tx, "status": r["status"] if r else ("NO_RESULT" if tx else "NOT_SENT"),
               "execution": r["execution"] if r else "", "votes": r["votes"] if r else {}, "seconds": round(time.time() - t0),
               "at": S.utc(), "judgements": {}}
        if r and r["execution"] == "SUCCESS" and r["status"] in ("ACCEPTED", "FINALIZED") and isinstance(r["result"], list):
            rec["judgements"] = {o["case_id"]: o["judgement"] for o in r["result"]}
            log(f"{role} {','.join(ids)}: {r['status']} " + " ".join(o["judgement"]["outcome"] for o in r["result"]) + f" ({rec['seconds']} s)")
        else:
            log(f"{role} {','.join(ids)}: NOT ACCEPTED ({rec['status']} {rec['execution']}) ({rec['seconds']} s); left for escalation")
        with LOCK:
            st.d["reviews"].append(rec)
        st.save()


def chain_cases(st) -> dict:
    out, start = {}, 0
    while True:
        page = S.view(st.d["contract"], "list_cases", [start, 100])
        for c in page:
            out[c["case_id"]] = c
        if len(page) < 100:
            return out
        start += 100


def main():
    mode = sys.argv[1]
    tag = {"pilot": "pilot4-dev-24", "record": "record-heldout-412-v04"}[mode]
    st = State(tag)
    sel = pick("dev", 12) if mode == "pilot" else pick("heldout")
    roles = ["owner"] + [f"lane{i}" for i in range(LANES)]
    S.make_accounts(tag, roles)
    tx, addr, res = S.deploy("owner", CODE, [])
    st.d.update({"contract": addr, "deploy_tx": tx})
    st.save()
    log(f"deployed {addr} ({res['status']})")
    for role in roles[1:]:
        a = S.ACCTS[role][1].address
        tx, r = once(st, "owner", "add_operator", [a], f"add_operator {role}")
        st.d["operators"][role] = {"address": a, "tx": tx, "status": r and r["status"]}
        if not r or r["execution"] != "SUCCESS":
            raise RuntimeError(f"add_operator failed for {role}")
    st.save()
    settled = [x for x in sel if not x["open"]]
    for i in range(0, len(settled), 20):
        submit(st, "owner", settled[i:i + 20])
        log(f"settled by rules: {min(i + 20, len(settled))}/{len(settled)}")
    queue = [x for x in sel if x["open"]]
    log(f"{len(queue)} findings for validators, up to 6 per transaction, {LANES} lanes")
    ts = [threading.Thread(target=lane, args=(st, f"lane{i}", queue)) for i in range(LANES)]
    for t in ts:
        t.start()
        time.sleep(5)
    for t in ts:
        t.join()
    cases = chain_cases(st)
    if mode == "pilot":  # development check of the blind prompt only: no escalation wait, no results on chain
        path = {v["case_id"]: next(x["pathology"] for x in sel if x["raw"]["source_id"] == sid) for sid, v in st.d["submitted"].items()}
        for cid, c in sorted(cases.items()):
            j = c["judgement"] or {}
            log(f"{cid} cat {c['case']['category']} {path[cid]:<24} {c['status']:<11} {c['outcome']:<12} range {j.get('expected_min', '')}-{j.get('expected_max', '')} {j.get('code', '')}")
        st.d["finished"] = S.utc()
        st.save()
        return
    last = max(int(c["submitted_at"]) for c in cases.values())
    log("waiting for the review window to close on the last submission")
    S.until(last * 60 + (C.REVIEW_WINDOW_MINUTES + 1) * 60)
    for cid, c in sorted(cases.items()):
        if c["status"] != "OPEN":
            continue
        tx, r = once(st, "owner", "escalate_stale", [cid], f"escalate {cid}")
        st.d["escalations"][cid] = {"tx": tx, "status": r and r["status"], "execution": r and r["execution"]}
        st.save()
        log(f"escalate {cid}: {r and r['execution']}")
    by_cid = {v["case_id"]: sid for sid, v in st.d["submitted"].items()}
    path = {x["raw"]["source_id"]: x["pathology"] for x in sel}
    todo = sorted(by_cid)
    for i in range(0, len(todo), 25):
        chunk = todo[i:i + 25]
        tx, r = once(st, "owner", "record_outcomes", [json.dumps([[cid, path[by_cid[cid]]] for cid in chunk])], f"results {i}")
        log(f"results {i + len(chunk)}/{len(todo)}: {r and r['execution']}")
        if r and r["execution"] == "SUCCESS":
            for cid in chunk:
                st.d["results"][cid] = {"tx": tx, "result": path[by_cid[cid]]}
            st.save()
    st.d["stats"] = S.view(st.d["contract"], "get_stats", [])
    st.d["finished"] = S.utc()
    st.save()
    log(json.dumps(st.d["stats"]))


if __name__ == "__main__":
    main()
