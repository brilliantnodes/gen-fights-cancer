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


def lane(st, role, queue):
    while True:
        with LOCK:
            if not queue:
                return
            sid = queue.pop(0)
        cid = st.d["submitted"][sid]["case_id"]
        t0 = time.time()
        tx = r = None
        for attempt in range(5):  # safe to retry: a second review of a decided case is refused by the contract
            try:
                tx, r = S.send(role, st.d["contract"], "review_case", [cid])
                break
            except Exception as e:
                log(f"{role} {cid}: send failed ({attempt + 1}/5) {str(e)[:120]}")
                time.sleep(20 * (attempt + 1))
        if r is None:
            st.d["reviews"][sid] = {"case_id": cid, "error": "send failed 5 times"}
            st.save()
            continue
        res = r["result"] if isinstance(r["result"], dict) else {}
        j = res.get("judgement") or {}
        st.d["reviews"][sid] = {"case_id": cid, "tx": tx, "tx_status": r["status"], "execution": r["execution"],
                                "outcome": j.get("outcome", ""), "status": res.get("status", ""), "judgement": j,
                                "seconds": round(time.time() - t0), "raw": "" if j else str(r["result"])[:300]}
        st.save()
        log(f"{role} {cid}: {r['status']} {r['execution']} {j.get('outcome', '')} ({round(time.time() - t0)} s)")


def review_all(st, sel, lanes):
    queue = [x["raw"]["source_id"] for x in sel
             if st.d["submitted"][x["raw"]["source_id"]]["status"] == "OPEN" and "tx" not in st.d["reviews"].get(x["raw"]["source_id"], {})]
    log(f"reviewing {len(queue)} OPEN cases on {lanes} lanes")
    ts = [threading.Thread(target=lane, args=(st, f"lane{i}", queue)) for i in range(lanes)]
    for t in ts:
        t.start()
        time.sleep(3)
    for t in ts:
        t.join()


def escalate_and_results(st, sel):
    for x in sel:
        sid = x["raw"]["source_id"]
        cid = st.d["submitted"][sid]["case_id"]
        c = S.view(st.d["contract"], "get_case", [cid])
        if c["status"] == "OPEN" and sid not in st.d["escalations"]:
            tx, r = S.send("owner", st.d["contract"], "escalate_stale", [cid])
            st.d["escalations"][sid] = {"case_id": cid, "tx": tx, "execution": r["execution"]}
            st.save()
            log(f"escalate {cid}: {r['execution']}")
        if sid not in st.d["results"]:
            tx, r = S.send("owner", st.d["contract"], "record_outcome", [cid, x["pathology"]])
            st.d["results"][sid] = {"case_id": cid, "tx": tx, "execution": r["execution"], "result": x["pathology"]}
            st.save()
            log(f"result {cid} {x['pathology']}: {r['execution']}")


def main():
    mode, resume = sys.argv[1], "--resume" in sys.argv
    tag = {"pilot": "pilot-dev-24", "record": "record-heldout-412"}[mode]
    lanes = 3 if mode == "pilot" else 6
    st = State(tag, resume)
    sel = pick("dev", 12) if mode == "pilot" else pick("heldout")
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
        wait_until = max(v["submitted_at"] for v in [S.view(st.d["contract"], "get_case", [st.d["submitted"][sel[0]["raw"]["source_id"]]["case_id"]])]) * 60 + 3660
        S.until(wait_until)
    escalate = mode == "record"
    if escalate:
        escalate_and_results(st, sel)
    else:
        for x in sel:  # pilot: results only for decided cases
            sid = x["raw"]["source_id"]
            if st.d["reviews"].get(sid, {}).get("status") in ("CLOSED", "NEEDS_HUMAN") and sid not in st.d["results"]:
                cid = st.d["submitted"][sid]["case_id"]
                tx, r = S.send("owner", st.d["contract"], "record_outcome", [cid, x["pathology"]])
                st.d["results"][sid] = {"case_id": cid, "tx": tx, "execution": r["execution"], "result": x["pathology"]}
                st.save()
    st.d["stats"] = S.view(st.d["contract"], "get_stats", [])
    st.d["finished"] = S.utc()
    st.save()
    log(json.dumps(st.d["stats"]))


if __name__ == "__main__":
    main()
