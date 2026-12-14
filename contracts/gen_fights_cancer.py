# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""Gen Fights Cancer: does a breast screening category fit the findings the reader wrote down?

Brilliant Nodes, December 2026. Research record on public, historical cases. Not medical advice, not a medical
device, not for clinical use. Test GEN only; no money moves.

  v0.4 (after an independent audit of the v0.3 held-out run, 14 Dec 2026): operators only may submit and review;
    a case can be reviewed only within REVIEW_WINDOW_MINUTES of its submission, after which it can only be escalated
    to a human; validators no longer see the reader's category (blind range, outcome computed in code); an
    over-call is raised only when the findings support routine screening; a result can be recorded before
    arbitration only if no arbitration follows; R8, R9, R10, R11 and the benign list corrected.

  * submit_case(case_json): a de-identified case as BI-RADS vocabulary codes only (no free text, no images, no
    dates): finding type, density, mass shape and margin, calcification type and distribution, the reader's category,
    optionally a cleared tool's score band. Fixed rules run in code on every node. A rule hit sends the case straight
    to a human (NEEDS_HUMAN); category 0 (recalled) and 6 (known cancer) are closed with no check; anything else
    stays OPEN for the validators.
  * review_case(case_id): each validator's own Artificial Intelligence Agent, without seeing the reader's category,
    gives the range of categories the written findings support; code compares the reader's category with that range
    (CONSISTENT, UNDER_CALL, OVER_CALL or CANNOT_JUDGE). One gl.vm.run_nondet_unsafe: a validator votes for the
    leader's result only if it reaches the same outcome itself; GenLayer accepts on a majority. CONSISTENT closes the
    case; every other outcome sends it to a human. A split network leaves the case OPEN, and the review window closes
    REVIEW_WINDOW_MINUTES after submission, so a split cannot be retried later.
  * escalate_stale(case_id): a case still OPEN after the review window goes to a human (NO_CONSENSUS). Anyone may call
    it. Disagreement can add a human read, never remove one.
  * record_arbitration / record_outcome: a registered arbiter adds the human category and, later, the biopsy result.
  * get_stats(): catches (cancers recorded at 1 to 3 that were flagged), false alarms, splits.
"""
from genlayer import *

# ==== gfc_core: begin (pure Python, no GenLayer imports; tests and tools execute this block directly) ====
import hashlib
import json
import re

VERSION = "gen-fights-cancer v0.4 (rules v0.2, 14 Dec 2026)"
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
REVIEW_WINDOW_MINUTES = 20   # v0.4: review only within this many minutes of submission; afterwards only escalation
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
    "calc_type": ("SKIN", "VASCULAR", "LARGE_RODLIKE", "ROUND_AND_REGULAR", "EGGSHELL", "DYSTROPHIC",
                  "LUCENT_CENTER", "LUCENT_CENTERED", "MILK_OF_CALCIUM", "SUTURE"),
}
DESC_FIELDS = ("mass_shape", "mass_margins", "calc_type", "calc_distribution")
CODES = ("", "A_SAME", "A_C3", "M_SCHEMA", "M_ERROR", "M_RANGE")
JUDGEMENT_KEYS = {"outcome", "expected_min", "expected_max", "reasons", "code"}
# v0.4: the model sees 5th-edition words for CBIS-DDSM's older codes.
TERMS = {"ILL_DEFINED": "indistinct", "LOBULATED": "lobulated (older term; oval with gentle undulations)",
         "LUCENT_CENTER": "rim (lucent-centred)", "LUCENT_CENTERED": "rim (lucent-centred)", "CLUSTERED": "grouped (clustered)",
         "PLEOMORPHIC": "fine pleomorphic", "COARSE": "coarse (popcorn-like or coarse heterogeneous, not specified)",
         "ROUND_AND_REGULAR": "round", "DIFFUSELY_SCATTERED": "diffuse", "FOCAL_ASYMMETRIC_DENSITY": "focal asymmetry",
         "ASYMMETRIC_BREAST_TISSUE": "global asymmetry", "LARGE_RODLIKE": "large rod-like",
         "FINE_LINEAR_BRANCHING": "fine linear or fine linear branching", "LYMPH_NODE": "intramammary lymph node"}
NOT_SHAPES = ("ARCHITECTURAL_DISTORTION", "FOCAL_ASYMMETRIC_DENSITY", "ASYMMETRIC_BREAST_TISSUE", "LYMPH_NODE")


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
    benign_morph = bool(c["calc_type"]) and all(x in BENIGN["calc_type"] for x in c["calc_type"])
    if benign_morph:  # v0.4: a linear or segmental distribution of benign forms (vascular, rod-like, suture) is not suspicious
        hits = [h for h in hits if h not in ("R9", "R10")]
    if c["calc_distribution"] == ["DIFFUSELY_SCATTERED"]:  # v0.4: diffuse amorphous calcifications are usually benign
        hits = [h for h in hits if h != "R8"]
    r = rank(c["category"])
    if c["tool_band"] == "HIGH" and r is not None and r <= 3:  # v0.4: floor 4, so 3 is below it too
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
    w = lambda xs: ", ".join(TERMS.get(x, x.lower().replace("_", " ")) for x in xs) or "not given"
    if c["type"] == "mass":
        shapes = [x for x in c["mass_shape"] if x not in NOT_SHAPES]
        other = [x for x in c["mass_shape"] if x in NOT_SHAPES]
        lines = ["Finding type: mass or other soft-tissue finding", f"Mass shape: {w(shapes)}", f"Mass margin: {w(c['mass_margins'])}"]
        if other:
            lines.append(f"Other finding: {w(other)}")
    else:
        lines = ["Finding type: calcifications", f"Calcification morphology: {w(c['calc_type'])}",
                 f"Calcification distribution: {w(c['calc_distribution'])}"]
    if c["tool_band"]:
        lines.append(f"Cleared detection tool score band: {c['tool_band'].lower()}")
    return "\n".join(lines)  # v0.4: no density (it does not set the category) and no reader's category (blind)


PROMPT_HEAD = """You read one written mammography finding and give the range of BI-RADS assessment categories it supports. You are not diagnosing a patient, you see no image, and you are not told what the reader decided.
Use the ACR BI-RADS Atlas (5th edition) meaning of each descriptor:
- Category 2 (benign): e.g. intramammary lymph node; skin, vascular, popcorn-like, large rod-like, round, rim (lucent-centred), dystrophic, milk of calcium or suture calcifications; amorphous calcifications in a diffuse distribution.
- Category 3 (probably benign, 2% or less): e.g. a circumscribed oval or round mass, a focal asymmetry, a single group of punctate calcifications. Category 3 also needs a completed diagnostic work-up and a finding that is not palpable, new or growing. Written codes cannot show that, so where the findings fit category 3, the range also includes 4.
- Category 4 (suspicious, more than 2% and less than 95%): e.g. irregular shape; microlobulated, indistinct or spiculated margin; architectural distortion; amorphous, coarse heterogeneous, fine pleomorphic or fine linear branching calcifications; linear or segmental distribution of suspicious forms.
- Category 5 (95% or more): findings highly suggestive of cancer, e.g. an irregular spiculated mass, or fine linear branching calcifications in a linear or segmental distribution.
- Obscured margins and older terms such as lobulated are not decisive on their own.
Give expected_min and expected_max: the lowest and highest category a careful breast radiologist could reasonably assign from these written findings alone. If the findings are missing or contradict each other, set judgeable to false.
Reply with JSON only, exactly this shape:
{"judgeable": true, "expected_min": "2|3|4|5", "expected_max": "2|3|4|5", "reasons": ["SHAPE", "MARGIN", "CALC_MORPHOLOGY", "CALC_DISTRIBUTION", "DISTORTION", "ASYMMETRY", "LYMPH_NODE", "TOOL_SCORE", "MISSING_DESCRIPTORS", "CONTRADICTORY_DESCRIPTORS"]}
Use only the listed reason codes, at most three.

THE FINDING:
"""


def build_prompt(c: dict) -> str:
    return PROMPT_HEAD + describe(c) + "\n"


def _cj(code: str) -> dict:
    return {"outcome": "CANNOT_JUDGE", "expected_min": "", "expected_max": "", "reasons": [], "code": code}


def parse_answer(raw) -> dict:
    """Model output to a range. Anything outside the fixed shape is CANNOT_JUDGE (code M_SCHEMA); a reversed range is M_RANGE."""
    try:
        a = raw if isinstance(raw, dict) else json.loads(str(raw).strip().strip("`").removeprefix("json").strip())
    except Exception:
        return _cj("M_SCHEMA")
    if not isinstance(a, dict) or a.get("judgeable") not in (True, False):
        return _cj("M_SCHEMA")
    rs = a.get("reasons", [])
    rs = sorted(set(str(x).upper() for x in rs if str(x).upper() in REASONS))[:3] if isinstance(rs, list) else []
    if a["judgeable"] is False:
        return {"outcome": "CANNOT_JUDGE", "expected_min": "", "expected_max": "", "reasons": rs, "code": ""}
    lo, hi = str(a.get("expected_min", "")), str(a.get("expected_max", ""))
    if lo not in ("2", "3", "4", "5") or hi not in ("2", "3", "4", "5"):
        return _cj("M_SCHEMA")
    if int(lo) > int(hi):
        return _cj("M_RANGE")
    return {"outcome": "", "expected_min": lo, "expected_max": hi, "reasons": rs, "code": ""}


def action(cat) -> str:
    r = rank(str(cat))
    return {None: "RECALL", 1: "ROUTINE", 2: "ROUTINE", 3: "FOLLOW_UP", 4: "BIOPSY", 5: "BIOPSY", 6: "TREATMENT"}[r]


STEP = {"ROUTINE": 0, "FOLLOW_UP": 1, "BIOPSY": 2}


def decide(j: dict, category: str) -> dict:
    """v0.4: code, not the model, compares the reader's category with the blind range, by next step.
    Below the range's next step: UNDER_CALL. Above it: OVER_CALL only if the range stops at routine screening (2);
    a biopsy category on findings whose range stops at 3 is CONSISTENT (code A_C3: category 3 needs work-up facts codes
    cannot show). The same next step (4 against 5) is CONSISTENT (A_SAME)."""
    j = dict(j)
    if j["outcome"] == "CANNOT_JUDGE":
        return j
    me, lo, hi = STEP[action(category)], STEP[action(j["expected_min"])], STEP[action(j["expected_max"])]
    if me < lo:
        j.update({"outcome": "UNDER_CALL", "code": ""})
    elif me > hi and hi == 0:
        j.update({"outcome": "OVER_CALL", "code": ""})
    elif me > hi:
        j.update({"outcome": "CONSISTENT", "code": "A_C3"})
    else:
        in_range = int(j["expected_min"]) <= int(rank(category)) <= int(j["expected_max"])
        j.update({"outcome": "CONSISTENT", "code": "" if in_range else "A_SAME"})
    return j


def judgement_ok(j, category: str) -> bool:
    """A stored judgement has exactly the fixed keys, fixed codes, and the outcome code computes from its range."""
    if not (isinstance(j, dict) and set(j) == JUDGEMENT_KEYS and j.get("outcome") in OUTCOMES and j.get("code") in CODES
            and isinstance(j.get("reasons"), list) and all(r in REASONS for r in j["reasons"]) and len(j["reasons"]) <= 3
            and j.get("expected_min") in ("", "2", "3", "4", "5") and j.get("expected_max") in ("", "2", "3", "4", "5")):
        return False
    if j["outcome"] == "CANNOT_JUDGE":
        return j["expected_min"] == "" and j["expected_max"] == ""
    if not j["expected_min"] or not j["expected_max"] or int(j["expected_min"]) > int(j["expected_max"]):
        return False
    return decide(dict(j, outcome="", code=""), category) == j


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
    """One transaction judges 1 to MAX_REVIEW cases, one model call per case (v0.4: blind range, outcome in code).
    A validator accepts only if it reaches the same outcome on every case; otherwise all of them stay OPEN."""
    prompts = [(build_prompt(c), c["category"]) for c in cs]

    def judge(p, cat) -> dict:
        try:
            return decide(parse_answer(gl.nondet.exec_prompt(p, response_format="json")), cat)
        except Exception:
            return _cj("M_ERROR")

    def leader_fn() -> list:
        return [judge(p, cat) for p, cat in prompts]

    def validator_fn(leader_result) -> bool:
        if not isinstance(leader_result, gl.vm.Return):
            return False
        lead = leader_result.calldata
        if not isinstance(lead, list) or len(lead) != len(prompts) or not all(judgement_ok(j, cat) for (p, cat), j in zip(prompts, lead)):
            return False
        return all(agree(judge(p, cat), j) for (p, cat), j in zip(prompts, lead))

    out = gl.vm.run_nondet_unsafe(leader_fn, validator_fn)
    if not isinstance(out, list) or len(out) != len(prompts) or not all(judgement_ok(j, cat) for (p, cat), j in zip(prompts, out)):
        raise gl.vm.UserError("malformed judgement")
    return out


class GenFightsCancer(gl.Contract):
    owner: str
    clock: u256
    cases: TreeMap[str, str]
    order: DynArray[str]
    keys: TreeMap[str, str]
    arbiters: TreeMap[str, u256]
    operators: TreeMap[str, u256]
    events: DynArray[str]

    def __init__(self):
        self.owner = gl.message.sender_address.as_hex.lower()
        self.arbiters[self.owner] = u256(1)
        self.operators[self.owner] = u256(1)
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

    def _operator(self):
        if self.operators.get(self._me(), u256(0)) != u256(1):
            raise gl.vm.UserError("only a registered operator can submit or review cases")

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
        self._log("", "ADD_ARBITER", self._now(), {"address": a})

    @gl.public.write
    def add_operator(self, address: str):
        """v0.4: only operators submit and review, so nobody can add made-up cases or block a real one."""
        if self._me() != self.owner:
            raise gl.vm.UserError("only the owner adds operators")
        a = str(address).lower()
        if not re.match(r"^0x[0-9a-f]{40}$", a):
            raise gl.vm.UserError("address is 0x and 40 hex digits")
        self.operators[a] = u256(1)
        self._log("", "ADD_OPERATOR", self._now(), {"address": a})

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
        self._operator()
        try:
            raw = json.loads(case_json)
        except Exception:
            raise gl.vm.UserError("case_json must be JSON")
        return self._submit(raw, self._now())

    @gl.public.write
    def submit_cases(self, cases_json: str) -> list:
        """1 to MAX_BATCH cases in one transaction; all or nothing."""
        self._operator()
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
        self._operator()
        cases = [self._get(i) for i in ids]
        now = self._now()
        for case in cases:
            if case["status"] != "OPEN":
                raise gl.vm.UserError("only an OPEN case can be reviewed: " + case["case_id"])
            if now - int(case["submitted_at"]) >= REVIEW_WINDOW_MINUTES:  # v0.4: one window, so a split cannot be retried later
                raise gl.vm.UserError(f"the review window ({REVIEW_WINDOW_MINUTES} minutes) has closed; escalate: " + case["case_id"])
        js = consensus([case["case"] for case in cases])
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
        if case["status"] != "OPEN" or now - int(case["submitted_at"]) < REVIEW_WINDOW_MINUTES:
            raise gl.vm.UserError(f"only a case OPEN for {REVIEW_WINDOW_MINUTES} minutes or more can be escalated")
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
        if case["result"]:  # v0.4: an arbiter must never see the pathology result first
            raise gl.vm.UserError("the result is already recorded, so this case can no longer be arbitrated blind")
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
             "cancers": 0, "cancers_recorded_1_to_3": 0, "caught": 0, "benign_flagged": 0, "benign_with_result": 0,
             "over_call_flags": 0, "over_call_on_cancer": 0}
        for cid in self.order:
            c = json.loads(self.cases[cid])
            for k, v in (("by_status", c["status"]), ("by_outcome", c["outcome"] or "PENDING"), ("by_decider", c["decided_by"] or "PENDING")):
                s[k][v] = s[k].get(v, 0) + 1
            flagged = c["outcome"] in ("UNDER_CALL", "NO_CONSENSUS", "CANNOT_JUDGE", "OVER_CALL")
            r = rank(c["case"]["category"])
            if c["outcome"] == "OVER_CALL":
                s["over_call_flags"] += 1
                s["over_call_on_cancer"] += c["result"] == "MALIGNANT"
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
        return {"version": VERSION, "suspicious": SUSPICIOUS, "benign": BENIGN, "text": RULE_TEXT, "prompt_head": PROMPT_HEAD,
                "review_window_minutes": REVIEW_WINDOW_MINUTES}
