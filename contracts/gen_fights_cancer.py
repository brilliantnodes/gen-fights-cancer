# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""Gen Fights Cancer: does a breast screening category fit the findings the reader wrote down?

Brilliant Nodes, December 2026. Research record on public, historical cases. Not medical advice, not a medical
device, not for clinical use. Test GEN only; no money moves.

  * submit_case(case_json): a de-identified case as BI-RADS vocabulary codes only (no free text, no images, no
    dates): finding type, density, mass shape and margin, calcification type and distribution, the reader's category,
    optionally a cleared tool's score band. Fixed rules run in code on every node. A rule hit sends the case straight
    to a human (NEEDS_HUMAN); category 0 (recalled) and 6 (known cancer) are closed with no check; anything else
    stays OPEN for the validators.
  * review_case(case_id): each validator's own Artificial Intelligence Agent judges whether the category fits the
    findings and returns CONSISTENT, UNDER_CALL, OVER_CALL or CANNOT_JUDGE. One gl.vm.run_nondet_unsafe: a validator
    accepts the leader's result only if it reaches the same outcome itself. CONSISTENT closes the case; every other
    outcome sends it to a human. A split network leaves the case OPEN.
  * escalate_stale(case_id): a case still OPEN STALE_MINUTES after it was submitted goes to a human (NO_CONSENSUS).
    Disagreement can add a human read, never remove one.
  * record_arbitration / record_outcome: a registered arbiter adds the human category and, later, the biopsy result.
  * get_stats(): catches (cancers recorded at 1 to 3 that were flagged), false alarms, splits.
"""
from genlayer import *

# ==== gfc_core: begin (pure Python, no GenLayer imports; tests and tools execute this block directly) ====
import hashlib
import json
import re

VERSION = "gen-fights-cancer v0.3 (rules v0.1, 14 Dec 2026)"
OUTCOMES = ("CONSISTENT", "UNDER_CALL", "OVER_CALL", "CANNOT_JUDGE")
STATUSES = ("OPEN", "CLOSED", "NEEDS_HUMAN", "ARBITRATED")
CATEGORIES = ("0", "1", "2", "3", "4", "4A", "4B", "4C", "5", "6")
TYPES = ("mass", "calcification")
VOCAB = {
    "mass_shape": ("ROUND", "OVAL", "LOBULATED", "IRREGULAR", "ARCHITECTURAL_DISTORTION", "LYMPH_NODE",
                   "FOCAL_ASYMMETRIC_DENSITY", "ASYMMETRIC_BREAST_TISSUE"),
    "mass_margins": ("CIRCUMSCRIBED", "OBSCURED", "MICROLOBULATED", "ILL_DEFINED", "SPICULATED"),
    "calc_type": ("AMORPHOUS", "COARSE", "DYSTROPHIC", "EGGSHELL", "FINE_LINEAR_BRANCHING", "LARGE_RODLIKE",
                  "LUCENT_CENTER", "LUCENT_CENTERED", "MILK_OF_CALCIUM", "PLEOMORPHIC", "PUNCTATE",
                  "ROUND_AND_REGULAR", "SKIN", "VASCULAR", "SUTURE"),
    "calc_distribution": ("CLUSTERED", "DIFFUSELY_SCATTERED", "LINEAR", "REGIONAL", "SEGMENTAL"),
}
DENSITY = ("1", "2", "3", "4", "A", "B", "C", "D")
TOOL_BANDS = ("LOW", "INTERMEDIATE", "HIGH")
REASONS = ("SHAPE", "MARGIN", "CALC_MORPHOLOGY", "CALC_DISTRIBUTION", "DISTORTION", "ASYMMETRY", "LYMPH_NODE",
           "DENSITY", "TOOL_SCORE", "MISSING_DESCRIPTORS", "CONTRADICTORY_DESCRIPTORS")
RESULTS = ("MALIGNANT", "BENIGN", "BENIGN_WITHOUT_CALLBACK", "NONE")
SOURCE_ID_RE = re.compile(r"^[A-Za-z0-9_|.-]{1,48}$")
SOURCE_RE = re.compile(r"^[A-Za-z0-9_.-]{1,24}$")
STALE_MINUTES = 60
MAX_CASES = 5000
MAX_BATCH = 25
MAX_REVIEW = 6     # v0.3: cases per review transaction (Studio runs one transaction per contract at a time)

# Fixed rules, written a priori from the meaning of each BI-RADS Atlas (5th ed.) descriptor.
SUSPICIOUS = {
    "mass_shape": {"IRREGULAR": "R1", "ARCHITECTURAL_DISTORTION": "R2"},
    "mass_margins": {"SPICULATED": "R3", "MICROLOBULATED": "R4", "ILL_DEFINED": "R5"},
    "calc_type": {"FINE_LINEAR_BRANCHING": "R6", "PLEOMORPHIC": "R7", "AMORPHOUS": "R8"},
    "calc_distribution": {"LINEAR": "R9", "SEGMENTAL": "R10"},
}
RULE_TEXT = {
    "R1": "irregular mass shape", "R2": "architectural distortion", "R3": "spiculated margin",
    "R4": "microlobulated margin", "R5": "indistinct margin", "R6": "fine linear branching calcifications",
    "R7": "fine pleomorphic calcifications", "R8": "amorphous calcifications", "R9": "linear distribution",
    "R10": "segmental distribution", "R11": "cleared tool scored the exam high",
    "B1": "only typically benign descriptors",
}
BENIGN = {
    "mass_shape": ("LYMPH_NODE",),
    "calc_type": ("SKIN", "VASCULAR", "COARSE", "LARGE_RODLIKE", "ROUND_AND_REGULAR", "EGGSHELL", "DYSTROPHIC",
                  "LUCENT_CENTER", "LUCENT_CENTERED", "MILK_OF_CALCIUM", "SUTURE"),
}
DESC_FIELDS = ("mass_shape", "mass_margins", "calc_type", "calc_distribution")


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def canon_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def rank(cat: str):
    return {"0": None, "1": 1, "2": 2, "3": 3, "4": 4, "4A": 4, "4B": 4, "4C": 4, "5": 5, "6": 6}[cat]


def _codes(v) -> list:
    if v is None or v == "":
        return []
    if isinstance(v, str):
        v = [x for x in v.upper().split("-") if x and x != "N/A"]
    if not isinstance(v, list):
        raise ValueError("descriptor lists are lists of codes")
    out = []
    for x in v:
        x = str(x).strip().upper()
        if x and x != "N/A" and x not in out:
            out.append(x)  # a repeated code (CBIS "REGIONAL-REGIONAL") counts once
    return out


def normalise_case(raw) -> dict:
    """The only shape a case may take on chain: codes from fixed lists, nothing else. Raises ValueError."""
    if not isinstance(raw, dict):
        raise ValueError("case is a JSON object")
    allowed = {"source", "source_id", "type", "density", "category", "tool_band"} | set(DESC_FIELDS)
    extra = set(raw) - allowed
    if extra:
        raise ValueError("unknown field: " + sorted(extra)[0][:24])
    c = {}
    c["source"] = str(raw.get("source", ""))
    c["source_id"] = str(raw.get("source_id", ""))
    if not SOURCE_RE.match(c["source"]) or not SOURCE_ID_RE.match(c["source_id"]):
        raise ValueError("source and source_id: short codes (letters, digits, _ | . -)")
    c["type"] = str(raw.get("type", "")).lower()
    if c["type"] not in TYPES:
        raise ValueError("type is mass or calcification")
    c["density"] = str(raw.get("density", "")).upper()
    if c["density"] not in DENSITY + ("",):
        raise ValueError("density is 1 to 4 or A to D")
    c["category"] = str(raw.get("category", "")).upper()
    if c["category"] not in CATEGORIES:
        raise ValueError("category is a BI-RADS category 0 to 6 (4A, 4B, 4C allowed)")
    for f in DESC_FIELDS:
        codes = _codes(raw.get(f))
        for x in codes:
            if x not in VOCAB[f]:
                raise ValueError(f + ": unknown code " + x[:32])
        if len(codes) > 6:
            raise ValueError(f + ": at most 6 codes")
        c[f] = sorted(codes)
    if c["type"] == "mass" and (c["calc_type"] or c["calc_distribution"]):
        raise ValueError("a mass finding carries mass descriptors only")
    if c["type"] == "calcification" and (c["mass_shape"] or c["mass_margins"]):
        raise ValueError("a calcification finding carries calcification descriptors only")
    tb = str(raw.get("tool_band", "")).upper()
    if tb not in TOOL_BANDS + ("",):
        raise ValueError("tool_band is LOW, INTERMEDIATE or HIGH")
    c["tool_band"] = tb
    return c


def rules(c: dict) -> dict:
    """Deterministic check. outcome is UNDER_CALL, OVER_CALL or NONE (no rule settles it)."""
    hits = []
    for f, table in SUSPICIOUS.items():
        for x in c[f]:
            if x in table:
                hits.append(table[x])
    r = rank(c["category"])
    if c["tool_band"] == "HIGH" and r is not None and r <= 2:
        hits.append("R11")
    desc = [x for f in ("mass_shape", "mass_margins", "calc_type") for x in c[f]]
    benign_only = bool(desc) and all(x in BENIGN.get(f, ()) for f in ("mass_shape", "mass_margins", "calc_type") for x in c[f])
    hits = sorted(set(hits), key=lambda h: int(h[1:]))
    if r is None or r == 6:
        return {"outcome": "NONE", "hits": hits, "floor": 4 if hits else 0}
    if hits and r < 4:
        return {"outcome": "UNDER_CALL", "hits": hits, "floor": 4}
    if benign_only and not hits and r >= 4:
        return {"outcome": "OVER_CALL", "hits": ["B1"], "floor": 0}
    return {"outcome": "NONE", "hits": hits, "floor": 4 if hits else 0}


def describe(c: dict) -> str:
    """The case as the model sees it: codes only, in fixed order."""
    lines = [f"Finding type: {c['type']}", f"Breast density: {c['density'] or 'not given'}"]
    for f, label in (("mass_shape", "Mass shape"), ("mass_margins", "Mass margin"), ("calc_type", "Calcification morphology"),
                     ("calc_distribution", "Calcification distribution")):
        if (c["type"] == "mass") == f.startswith("mass"):
            lines.append(f"{label}: {', '.join(x.lower().replace('_', ' ') for x in c[f]) or 'not given'}")
    if c["tool_band"]:
        lines.append(f"Cleared detection tool score band: {c['tool_band'].lower()}")
    lines.append(f"Reader's final BI-RADS category: {c['category']}")
    return "\n".join(lines)


PROMPT_HEAD = """You check one breast screening read for internal consistency. You are not diagnosing a patient and you see no image.
Decide only whether the reader's final BI-RADS category is consistent with the findings the reader described, using the ACR BI-RADS Atlas (5th edition) meaning of each descriptor:
- Category 2 (benign): e.g. intramammary lymph node; skin, vascular, coarse or popcorn-like, large rod-like, round, rim or eggshell, dystrophic, milk of calcium or suture calcifications.
- Category 3 (probably benign, 2% or less): e.g. a circumscribed oval or round mass, a focal asymmetry, a single group of punctate calcifications.
- Category 4 (suspicious, more than 2% and less than 95%): e.g. irregular shape; microlobulated, indistinct or spiculated margin; architectural distortion; amorphous, coarse heterogeneous, fine pleomorphic or fine linear branching calcifications; linear or segmental distribution.
- Category 5 (95% or more): findings highly suggestive of cancer, e.g. an irregular spiculated mass, or fine linear branching calcifications in a linear or segmental distribution.
- Obscured margins and lobulated shapes are not decisive on their own.
What matters is the next step: categories 1 and 2 mean routine screening, 3 means short-term follow-up, 4 and 5 mean biopsy. A 4 where you would give 5 is CONSISTENT, because the next step is the same.
Answer UNDER_CALL if the findings call for a category with a more urgent next step than the reader gave, OVER_CALL if they clearly call for a lower one (a category 4 or 5 on findings that are all typically benign), CONSISTENT if the category is within what the findings support, CANNOT_JUDGE if the findings are missing or contradict each other.
Reply with JSON only, exactly this shape:
{"outcome": "CONSISTENT|UNDER_CALL|OVER_CALL|CANNOT_JUDGE", "expected_min": "2|3|4|5", "expected_max": "2|3|4|5", "reasons": ["SHAPE", "MARGIN", "CALC_MORPHOLOGY", "CALC_DISTRIBUTION", "DISTORTION", "ASYMMETRY", "LYMPH_NODE", "DENSITY", "TOOL_SCORE", "MISSING_DESCRIPTORS", "CONTRADICTORY_DESCRIPTORS"]}
Use only the listed reason codes, at most three.

THE READ:
"""


def build_prompt(c: dict) -> str:
    return PROMPT_HEAD + describe(c) + "\n"


def parse_answer(raw) -> dict:
    """Model output to a well-formed judgement. Anything outside the fixed shape is CANNOT_JUDGE (code M_SCHEMA)."""
    try:
        a = raw if isinstance(raw, dict) else json.loads(str(raw).strip().strip("`").removeprefix("json").strip())
    except Exception:
        return {"outcome": "CANNOT_JUDGE", "expected_min": "", "expected_max": "", "reasons": [], "code": "M_SCHEMA"}
    if not isinstance(a, dict) or a.get("outcome") not in OUTCOMES:
        return {"outcome": "CANNOT_JUDGE", "expected_min": "", "expected_max": "", "reasons": [], "code": "M_SCHEMA"}
    lo, hi = str(a.get("expected_min", "")), str(a.get("expected_max", ""))
    lo = lo if lo in ("2", "3", "4", "5") else ""
    hi = hi if hi in ("2", "3", "4", "5") else ""
    rs = a.get("reasons", [])
    rs = [str(x).upper() for x in rs if str(x).upper() in REASONS][:3] if isinstance(rs, list) else []
    return {"outcome": a["outcome"], "expected_min": lo, "expected_max": hi, "reasons": sorted(set(rs)), "code": ""}


def action(cat) -> str:
    r = rank(str(cat))
    return {None: "RECALL", 1: "ROUTINE", 2: "ROUTINE", 3: "FOLLOW_UP", 4: "BIOPSY", 5: "BIOPSY", 6: "TREATMENT"}[r]


def same_action(j: dict, category: str) -> dict:
    """v0.2 (pilot, 14 Dec): an UNDER_CALL on a category that already leads to biopsy changes nothing for the patient,
    so code turns it into CONSISTENT (code A_SAME). The same for an OVER_CALL whose expected range keeps the same next step."""
    j = dict(j)
    if j["outcome"] == "UNDER_CALL" and action(category) == "BIOPSY":
        j.update({"outcome": "CONSISTENT", "code": "A_SAME"})
    elif j["outcome"] == "OVER_CALL" and j.get("expected_max") and action(j["expected_max"]) == action(category):
        j.update({"outcome": "CONSISTENT", "code": "A_SAME"})
    return j


def judgement_ok(j) -> bool:
    return (isinstance(j, dict) and j.get("outcome") in OUTCOMES and isinstance(j.get("reasons"), list)
            and all(r in REASONS for r in j["reasons"]) and len(j["reasons"]) <= 3
            and j.get("expected_min", "") in ("", "2", "3", "4", "5") and j.get("expected_max", "") in ("", "2", "3", "4", "5"))


def agree(mine: dict, leader: dict) -> bool:
    """A validator accepts only the same outcome. Range and reasons are kept for the record, not compared."""
    return mine["outcome"] == leader["outcome"]


def status_after(outcome: str) -> str:
    return "CLOSED" if outcome == "CONSISTENT" else "NEEDS_HUMAN"


def tx_minute(dt) -> int:
    """'2026-12-14T11:40:00.000000Z' to minutes since the epoch, by arithmetic (no clock, no time zone)."""
    s = str(dt)
    y, mo, d, h, mi = int(s[0:4]), int(s[5:7]), int(s[8:10]), int(s[11:13]), int(s[14:16])
    a = (14 - mo) // 12
    yy, mm = y + 4800 - a, mo + 12 * a - 3
    jdn = d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045
    return (jdn - 2440588) * 1440 + h * 60 + mi
# ==== gfc_core: end ====


def consensus(cs: list) -> list:
    """v0.3: one transaction judges 1 to MAX_REVIEW cases, one model call per case with the same prompt as v0.2.
    A validator accepts only if it reaches the same outcome on every case; otherwise all of them stay OPEN."""
    prompts = [(build_prompt(c), c["category"]) for c in cs]

    def judge(p, cat) -> dict:
        try:
            return same_action(parse_answer(gl.nondet.exec_prompt(p, response_format="json")), cat)
        except Exception:
            return {"outcome": "CANNOT_JUDGE", "expected_min": "", "expected_max": "", "reasons": [], "code": "M_ERROR"}

    def leader_fn() -> list:
        return [judge(p, cat) for p, cat in prompts]

    def validator_fn(leader_result) -> bool:
        if not isinstance(leader_result, gl.vm.Return):
            return False
        lead = leader_result.calldata
        if not isinstance(lead, list) or len(lead) != len(prompts) or not all(judgement_ok(j) for j in lead):
            return False
        return all(agree(judge(p, cat), j) for (p, cat), j in zip(prompts, lead))

    out = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
    if not isinstance(out, list) or len(out) != len(prompts) or not all(judgement_ok(j) for j in out):
        raise gl.vm.UserError("malformed judgement")
    return out


class GenFightsCancer(gl.Contract):
    owner: str
    clock: u256
    cases: TreeMap[str, str]
    order: DynArray[str]
    keys: TreeMap[str, str]
    arbiters: TreeMap[str, u256]
    events: DynArray[str]

    def __init__(self):
        self.owner = gl.message.sender_address.as_hex.lower()
        self.arbiters[self.owner] = u256(1)
        self.clock = u256(tx_minute(gl.message_raw["datetime"]))

    # ---------------------------------------------------------------- helpers
    def _now(self) -> int:
        now = max(int(self.clock), tx_minute(gl.message_raw["datetime"]))
        self.clock = u256(now)
        return now

    def _me(self) -> str:
        return gl.message.sender_address.as_hex.lower()

    def _get(self, case_id: str) -> dict:
        s = self.cases.get(str(case_id))
        if s is None:
            raise gl.vm.UserError("no such case")
        return json.loads(s)

    def _put(self, case: dict):
        self.cases[case["case_id"]] = canon_json(case)

    def _log(self, case_id: str, kind: str, now: int, data: dict):
        self.events.append(canon_json({"seq": len(self.events), "case_id": case_id, "kind": kind, "at": now, "by": self._me(), **data}))

    def _arbiter(self):
        if self.arbiters.get(self._me(), u256(0)) != u256(1):
            raise gl.vm.UserError("only a registered arbiter can do this")

    # ---------------------------------------------------------------- writes
    @gl.public.write
    def add_arbiter(self, address: str):
        if self._me() != self.owner:
            raise gl.vm.UserError("only the owner adds arbiters")
        a = str(address).lower()
        if not re.match(r"^0x[0-9a-f]{40}$", a):
            raise gl.vm.UserError("address is 0x and 40 hex digits")
        self.arbiters[a] = u256(1)

    def _submit(self, raw, now: int) -> dict:
        if len(self.order) >= MAX_CASES:
            raise gl.vm.UserError("this record is full: deploy your own instance")
        try:
            c = normalise_case(raw)
        except Exception as e:
            raise gl.vm.UserError(str(e)[:160])
        key = sha(c["source"] + ":" + c["source_id"])
        if self.keys.get(key) is not None:
            raise gl.vm.UserError("this case is already recorded: " + c["source_id"][:48])
        case_id = "GFC-%06d" % (len(self.order) + 1)
        r = rules(c)
        if c["category"] in ("0", "6"):
            status, outcome, by = "CLOSED", "NOT_CHECKED", "RULE"
        elif r["outcome"] in ("UNDER_CALL", "OVER_CALL"):
            status, outcome, by = "NEEDS_HUMAN", r["outcome"], "RULE"
        else:
            status, outcome, by = "OPEN", "", ""
        case = {"case_id": case_id, "case": c, "case_sha256": sha(canon_json(c)), "submitted_at": now, "submitted_by": self._me(),
                "rules": r, "status": status, "outcome": outcome, "decided_by": by, "judgement": None, "reviewed_at": 0,
                "arbiter_category": "", "arbitrated_at": 0, "result": "", "result_at": 0, "version": VERSION}
        self._put(case)
        self.keys[key] = case_id
        self.order.append(case_id)
        self._log(case_id, "SUBMIT", now, {"status": status, "outcome": outcome})
        return {"case_id": case_id, "status": status, "outcome": outcome, "rules": r}

    @gl.public.write
    def submit_case(self, case_json: str) -> dict:
        try:
            raw = json.loads(case_json)
        except Exception:
            raise gl.vm.UserError("case_json must be JSON")
        return self._submit(raw, self._now())

    @gl.public.write
    def submit_cases(self, cases_json: str) -> list:
        """1 to MAX_BATCH cases in one transaction; all or nothing."""
        try:
            raws = json.loads(cases_json)
        except Exception:
            raise gl.vm.UserError("cases_json must be a JSON list")
        if not isinstance(raws, list) or not 1 <= len(raws) <= MAX_BATCH:
            raise gl.vm.UserError(f"send 1 to {MAX_BATCH} cases")
        seen = set()
        for r in raws:  # check every case before writing any
            try:
                c = normalise_case(r)
            except Exception as e:
                raise gl.vm.UserError(str(e)[:160])
            key = sha(c["source"] + ":" + c["source_id"])
            if key in seen or self.keys.get(key) is not None:
                raise gl.vm.UserError("this case is already recorded: " + c["source_id"][:48])
            seen.add(key)
        if len(self.order) + len(raws) > MAX_CASES:
            raise gl.vm.UserError("this record is full: deploy your own instance")
        now = self._now()
        return [self._submit(r, now) for r in raws]

    @gl.public.write
    def review_case(self, case_id: str) -> dict:
        return self._review([str(case_id)])[0]

    @gl.public.write
    def review_cases(self, case_ids: str) -> list:
        """A comma list of 1 to MAX_REVIEW OPEN case numbers, judged in one transaction."""
        ids = [x.strip().upper() for x in str(case_ids).split(",") if x.strip()]
        if not 1 <= len(ids) <= MAX_REVIEW or len(set(ids)) != len(ids):
            raise gl.vm.UserError(f"send 1 to {MAX_REVIEW} different case numbers")
        return self._review(ids)

    def _review(self, ids: list) -> list:
        cases = [self._get(i) for i in ids]
        for case in cases:
            if case["status"] != "OPEN":
                raise gl.vm.UserError("only an OPEN case can be reviewed: " + case["case_id"])
        js = consensus([case["case"] for case in cases])
        now = self._now()
        out = []
        for case, j in zip(cases, js):
            case.update({"judgement": j, "outcome": j["outcome"], "decided_by": "VALIDATORS", "status": status_after(j["outcome"]), "reviewed_at": now})
            self._put(case)
            self._log(case["case_id"], "REVIEW", now, {"outcome": j["outcome"], "status": case["status"]})
            out.append({"case_id": case["case_id"], "status": case["status"], "judgement": j})
        return out

    @gl.public.write
    def escalate_stale(self, case_id: str) -> dict:
        case = self._get(case_id)
        now = self._now()
        if case["status"] != "OPEN" or now - int(case["submitted_at"]) < STALE_MINUTES:
            raise gl.vm.UserError(f"only a case OPEN for {STALE_MINUTES} minutes or more can be escalated")
        case.update({"status": "NEEDS_HUMAN", "outcome": "NO_CONSENSUS", "decided_by": "TIMEOUT", "reviewed_at": now})
        self._put(case)
        self._log(case_id, "ESCALATE", now, {})
        return {"case_id": case_id, "status": "NEEDS_HUMAN", "outcome": "NO_CONSENSUS"}

    @gl.public.write
    def record_arbitration(self, case_id: str, category: str, reader_ref_sha256: str) -> dict:
        self._arbiter()
        case = self._get(case_id)
        cat = str(category).upper()
        if case["status"] != "NEEDS_HUMAN":
            raise gl.vm.UserError("only a case sent to a human can be arbitrated")
        if cat not in CATEGORIES:
            raise gl.vm.UserError("category is a BI-RADS category")
        if not re.match(r"^[0-9a-f]{64}$", str(reader_ref_sha256)):
            raise gl.vm.UserError("reader_ref_sha256 is 64 hex digits (a hash, never a name)")
        now = self._now()
        case.update({"status": "ARBITRATED", "arbiter_category": cat, "arbiter_ref": reader_ref_sha256, "arbitrated_at": now})
        self._put(case)
        self._log(case_id, "ARBITRATE", now, {"category": cat})
        return {"case_id": case_id, "status": "ARBITRATED"}

    @gl.public.write
    def record_outcome(self, case_id: str, result: str) -> dict:
        self._arbiter()
        case = self._get(case_id)
        res = str(result).upper()
        if res not in RESULTS:
            raise gl.vm.UserError("result is one of " + ", ".join(RESULTS))
        if case["status"] == "OPEN":
            raise gl.vm.UserError("record the result after the case is decided")
        if case["result"]:
            raise gl.vm.UserError("the result is already recorded")
        now = self._now()
        case.update({"result": res, "result_at": now})
        self._put(case)
        self._log(case_id, "OUTCOME", now, {"result": res})
        return {"case_id": case_id, "result": res}

    @gl.public.write
    def record_outcomes(self, items_json: str) -> int:
        """[[case_id, result], ...], 1 to MAX_BATCH items; every item is checked before any is written."""
        self._arbiter()
        try:
            items = json.loads(items_json)
        except Exception:
            raise gl.vm.UserError("items_json must be a JSON list")
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_BATCH:
            raise gl.vm.UserError(f"send 1 to {MAX_BATCH} items")
        cases = []
        for it in items:
            if not isinstance(it, list) or len(it) != 2:
                raise gl.vm.UserError("each item is [case_id, result]")
            case, res = self._get(str(it[0])), str(it[1]).upper()
            if res not in RESULTS:
                raise gl.vm.UserError("result is one of " + ", ".join(RESULTS))
            if case["status"] == "OPEN" or case["result"] or any(c["case_id"] == case["case_id"] for c, _ in cases):
                raise gl.vm.UserError("each case must be decided, listed once and have no result yet: " + case["case_id"])
            cases.append((case, res))
        now = self._now()
        for case, res in cases:
            case.update({"result": res, "result_at": now})
            self._put(case)
            self._log(case["case_id"], "OUTCOME", now, {"result": res})
        return len(cases)

    # ---------------------------------------------------------------- views
    @gl.public.view
    def get_case(self, case_id: str) -> dict:
        return self._get(case_id)

    @gl.public.view
    def find_case(self, source: str, source_id: str) -> str:
        v = self.keys.get(sha(str(source) + ":" + str(source_id)))
        return v if v is not None else ""

    @gl.public.view
    def list_cases(self, start: int, count: int) -> list:
        if start < 0 or not 1 <= count <= 100:
            raise gl.vm.UserError("start >= 0 and count 1 to 100")
        return [json.loads(self.cases[self.order[i]]) for i in range(start, min(start + count, len(self.order)))]

    @gl.public.view
    def get_events(self, start: int, count: int) -> list:
        if start < 0 or not 1 <= count <= 100:
            raise gl.vm.UserError("start >= 0 and count 1 to 100")
        return [json.loads(self.events[i]) for i in range(start, min(start + count, len(self.events)))]

    @gl.public.view
    def get_stats(self) -> dict:
        s = {"cases": len(self.order), "version": VERSION, "by_status": {}, "by_outcome": {}, "by_decider": {},
             "cancers": 0, "cancers_recorded_1_to_3": 0, "caught": 0, "benign_flagged": 0, "benign_with_result": 0}
        for cid in self.order:
            c = json.loads(self.cases[cid])
            for k, v in (("by_status", c["status"]), ("by_outcome", c["outcome"] or "PENDING"), ("by_decider", c["decided_by"] or "PENDING")):
                s[k][v] = s[k].get(v, 0) + 1
            flagged = c["outcome"] in ("UNDER_CALL", "NO_CONSENSUS", "CANNOT_JUDGE", "OVER_CALL")
            r = rank(c["case"]["category"])
            if c["result"] == "MALIGNANT":
                s["cancers"] += 1
                if r is not None and r <= 3:
                    s["cancers_recorded_1_to_3"] += 1
                    if c["outcome"] in ("UNDER_CALL", "NO_CONSENSUS", "CANNOT_JUDGE"):
                        s["caught"] += 1
            elif c["result"] in ("BENIGN", "BENIGN_WITHOUT_CALLBACK"):
                s["benign_with_result"] += 1
                if flagged:
                    s["benign_flagged"] += 1
        return s

    @gl.public.view
    def rule_table(self) -> dict:
        return {"version": VERSION, "suspicious": SUSPICIOUS, "benign": BENIGN, "text": RULE_TEXT, "prompt_head": PROMPT_HEAD}
