"""Run Gen Fights Cancer on GenLayer Studio (studionet).

  python tools/live.py pilot   -> a fresh contract, 24 development cases (12 cancers, 12 benign) reviewed by validators
  python tools/live.py record  -> a fresh contract with all 412 held-out cases: submit, review every OPEN case,
                                  escalate the ones left OPEN, then add each published biopsy result

Every step is logged to /mnt/project-files/gfc/runs/<tag>.json as it happens, so a run cut short can be resumed
(python tools/live.py record --resume). Only test GEN moves.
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
ST = None


class State:
    def __init__(self, tag, resume):
        self.path = RUNS / f"{tag}.json"
        if resume and self.path.exists():
            self.d = json.loads(self.path.read_text())
        else:
            self.d = {"tag": tag, "network": "studionet", "version": C.VERSION,
                      "code_sha256": hashlib.sha256(CODE.encode()).hexdigest(), "contract": "", "deploy_tx": "",
                      "submitted": {}, "reviews": {}, "escalations": {}, "results": {}, "started": S.utc()}

    def save(self):
        with LOCK:
            RUNS.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.d, indent=1))
            tmp.replace(self.path)


def pick_low(split):
    """pilot 2: every OPEN development cancer recorded at 1 to 3, plus 16 OPEN benign findings at 2 or 3."""
    xs = pick(split)
    m = [x for x in xs if x["open"] and x["pathology"] == "MALIGNANT" and x["case"]["category"] in ("1", "2", "3")]
    b = [x for x in xs if x["open"] and x["pathology"] != "MALIGNANT" and x["case"]["category"] in ("2", "3")][:16]
    return m + b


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


def submit_all(st, sel):
    todo = [x for x in sel if x["raw"]["source_id"] not in st.d["submitted"]]
    for i in range(0, len(todo), 20):
        chunk = todo[i:i + 20]
        tx, r = S.send("owner", st.d["contract"], "submit_cases", [json.dumps([x["raw"] for x in chunk])])
        log(f"submit {i + len(chunk)}/{len(todo)}: {r['status']} {r['execution']}")
        if r["execution"] != "SUCCESS" or not isinstance(r["result"], list):
            raise RuntimeError(f"submit failed: {r}")
        for x, o in zip(chunk, r["result"]):
            st.d["submitted"][x["raw"]["source_id"]] = {"case_id": o["case_id"], "status": o["status"], "outcome": o["outcome"], "tx": tx}
        st.save()


def record_review(st, sid, cid, tx, r, j, res, secs):
    st.d["reviews"][sid] = {"case_id": cid, "tx": tx, "tx_status": r["status"], "execution": r["execution"],
                            "outcome": j.get("outcome", ""), "status": res.get("status", ""), "judgement": j, "seconds": secs,
                            "batch": len(st.d["reviews"])}


def lane(st, role, queue, singles):
    """Takes up to 6 cases per transaction; a batch that does not reach agreement is retried one case at a time."""
    while True:
        with LOCK:
            if queue:
                batch, single = [queue.pop(0) for _ in range(min(6, len(queue)))], False
            elif singles:
                batch, single = [singles.pop(0)], True
            else:
                return
        cids = [st.d["submitted"][sid]["case_id"] for sid in batch]
        t0, tx, r = time.time(), None, None
        for attempt in range(5):  # safe to retry: a second review of a decided case is refused by the contract
            try:
                tx, r = S.send(role, st.d["contract"], "review_cases", [",".join(cids)])
                break
            except Exception as e:
                log(f"{role} {cids[0]}+{len(cids) - 1}: send failed ({attempt + 1}/5) {str(e)[:120]}")
                time.sleep(20 * (attempt + 1))
        secs = round(time.time() - t0)
        res = r["result"] if r and isinstance(r["result"], list) else None
        if res and r["execution"] == "SUCCESS" and r["status"] in ("ACCEPTED", "FINALIZED"):
            for sid, cid, o in zip(batch, cids, res):
                record_review(st, sid, cid, tx, r, o.get("judgement") or {}, o, secs)
            st.save()
            log(f"{role} {','.join(cids)}: {r['status']} " + " ".join(o["judgement"]["outcome"] for o in res) + f" ({secs} s)")
            continue
        log(f"{role} {','.join(cids)}: no agreement ({r['status'] if r else 'send failed'} {r['execution'] if r else ''}) ({secs} s)")
        st.d.setdefault("failed_batches", []).append({"case_ids": cids, "tx": tx, "status": r["status"] if r else "SEND_FAILED", "single": single})
        if single:
            st.d["reviews"][batch[0]] = {"case_id": cids[0], "tx": tx, "tx_status": r["status"] if r else "SEND_FAILED", "status": "OPEN", "outcome": ""}
        else:
            with LOCK:
                singles.extend(batch)
        st.save()


def chain_status(st) -> dict:
    """Case status as the contract holds it (the source of truth), by case number."""
    out, start = {}, 0
    while True:
        page = S.view(st.d["contract"], "list_cases", [start, 100])
        for c in page:
            out[c["case_id"]] = c
        if len(page) < 100:
            return out
        start += 100


def review_all(st, sel, lanes):
    onchain = chain_status(st)
    for sid, v in list(st.d["reviews"].items()):  # a logged review the contract does not hold (e.g. UNDETERMINED) is dropped
        if onchain[v["case_id"]]["status"] == "OPEN":
            st.d.setdefault("dropped_reviews", []).append(v)
            del st.d["reviews"][sid]
    st.save()
    queue = [x["raw"]["source_id"] for x in sel
             if onchain[st.d["submitted"][x["raw"]["source_id"]]["case_id"]]["status"] == "OPEN"]
    log(f"reviewing {len(queue)} OPEN cases, 6 per transaction, on {lanes} lanes")
    singles = []
    ts = [threading.Thread(target=lane, args=(st, f"lane{i}", queue, singles)) for i in range(lanes)]
    for t in ts:
        t.start()
        time.sleep(3)
    for t in ts:
        t.join()


def retry_send(role, fn, args):
    for attempt in range(5):
        try:
            return S.send(role, ST.d["contract"], fn, args)
        except Exception as e:
            log(f"{fn}: send failed ({attempt + 1}/5) {str(e)[:120]}")
            time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"{fn} failed 5 times")


def escalate_and_results(st, sel, only_decided=False):
    for x in sel:
        sid = x["raw"]["source_id"]
        cid = st.d["submitted"][sid]["case_id"]
        if only_decided or sid in st.d["escalations"] or sid in st.d["results"]:
            continue
        c = S.view(st.d["contract"], "get_case", [cid])
        if c["status"] == "OPEN":
            tx, r = retry_send("owner", "escalate_stale", [cid])
            st.d["escalations"][sid] = {"case_id": cid, "tx": tx, "execution": r["execution"]}
            st.save()
            log(f"escalate {cid}: {r['execution']}")
    todo = []
    for x in sel:
        sid = x["raw"]["source_id"]
        if sid in st.d["results"]:
            continue
        if only_decided and st.d["submitted"][sid]["status"] == "OPEN" and st.d["reviews"].get(sid, {}).get("status") not in ("CLOSED", "NEEDS_HUMAN"):
            continue
        todo.append((sid, st.d["submitted"][sid]["case_id"], x["pathology"]))
    for i in range(0, len(todo), 25):
        chunk = todo[i:i + 25]
        tx, r = retry_send("owner", "record_outcomes", [json.dumps([[cid, p] for _, cid, p in chunk])])
        log(f"results {i + len(chunk)}/{len(todo)}: {r['execution']}")
        if r["execution"] == "SUCCESS":
            for sid, cid, p in chunk:
                st.d["results"][sid] = {"case_id": cid, "tx": tx, "result": p}
            st.save()


def main():
    global ST
    mode, resume = sys.argv[1], "--resume" in sys.argv
    tag = {"pilot": "pilot-dev-24", "pilot2": "pilot2-dev-low", "record": "record-heldout-412-v03"}[mode]
    lanes = 2
    st = ST = State(tag, resume)
    sel = {"pilot": lambda: pick("dev", 12), "pilot2": lambda: pick_low("dev"), "record": lambda: pick("heldout")}[mode]()
    roles = ["owner"] + [f"lane{i}" for i in range(lanes)]
    if resume and st.d["contract"]:
        for r in roles:
            S.load_account(tag, r)
    else:
        S.make_accounts(tag, roles)
        tx, addr, res = S.deploy("owner", CODE, [])
        st.d.update({"contract": addr, "deploy_tx": tx})
        st.save()
        log(f"deployed {addr} ({res['status']})")
    submit_all(st, sel)
    review_all(st, sel, lanes)
    if mode == "record":
        last = max(st.d["submitted"][x["raw"]["source_id"]]["case_id"] for x in sel)
        wait_until = int(S.view(st.d["contract"], "get_case", [last])["submitted_at"]) * 60 + 3660
        S.until(wait_until)
    escalate_and_results(st, sel, only_decided=mode != "record")
    st.d["stats"] = S.view(st.d["contract"], "get_stats", [])
    st.d["finished"] = S.utc()
    st.save()
    log(json.dumps(st.d["stats"]))


if __name__ == "__main__":
    main()
