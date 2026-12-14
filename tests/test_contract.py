"""Gen Fights Cancer in direct mode. Every case here is made up from BI-RADS codes; none is a patient."""
import copy
import json
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = str(ROOT / "contracts" / "gen_fights_cancer.py")
BEGIN, END = "# ==== gfc_core: begin", "# ==== gfc_core: end ===="
PROMPT_RE = r"(?s)You read one written mammography finding"
DEPLOY = "2026-12-14T12:00:00.000000Z"


def core():
    src = Path(CONTRACT).read_text()
    ns = {"__name__": "gfc_core_block"}
    exec(compile(src[src.index(BEGIN):src.index(END) + len(END)], CONTRACT + ":core", "exec"), ns)
    return types.SimpleNamespace(**ns)


C = core()


def addr(ch: str):
    from genlayer.py.types import Address
    return Address(bytes.fromhex(ch * 40))


class Env:
    pass


@pytest.fixture
def env(direct_vm, direct_deploy):
    direct_vm.warp(DEPLOY)
    e = Env()
    e.vm, e.c = direct_vm, direct_deploy(CONTRACT)
    e.now = int(datetime.fromisoformat(DEPLOY.replace("Z", "+00:00")).timestamp())
    return e


def warp(e, seconds):
    e.now += seconds
    e.vm.warp(datetime.fromtimestamp(e.now, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000000Z"))


def case(i=1, **kw):
    c = {"source": "TEST", "source_id": f"T{i:04d}", "type": "mass", "density": "2", "category": "3",
         "mass_shape": ["OVAL"], "mass_margins": ["CIRCUMSCRIBED"]}
    c.update(kw)
    return json.dumps(c)


def answer(lo="3", hi="4", reasons=("SHAPE", "MARGIN"), judgeable=True):
    """The model's blind answer: a range, never an outcome. Code turns it into the outcome."""
    return json.dumps({"judgeable": judgeable, "expected_min": lo, "expected_max": hi, "reasons": list(reasons)})


UNDER = ("4", "5")     # on the default category 3 case: under-call
OVER = ("2", "2")      # on a category 4 case: over-call


def say(e, text):
    e.vm.clear_mocks()
    e.vm.mock_llm(PROMPT_RE, text)


def leader(e):
    return copy.deepcopy(json.loads(json.dumps(e.vm._captured_validators[-1][0])))


# ------------------------------------------------------------------ core rules


@pytest.mark.parametrize("kw,want,hits", [
    ({"category": "3", "mass_shape": ["IRREGULAR"], "mass_margins": ["SPICULATED"]}, "UNDER_CALL", ["R1", "R3"]),
    ({"category": "2", "mass_margins": ["ILL_DEFINED"]}, "UNDER_CALL", ["R5"]),
    ({"category": "4", "mass_shape": ["IRREGULAR"], "mass_margins": ["SPICULATED"]}, "NONE", ["R1", "R3"]),
    ({"category": "3"}, "NONE", []),
    ({"category": "4", "mass_shape": ["LYMPH_NODE"], "mass_margins": []}, "OVER_CALL", ["B1"]),
    ({"category": "0", "mass_shape": ["IRREGULAR"]}, "NONE", ["R1"]),
    ({"category": "2", "tool_band": "HIGH"}, "UNDER_CALL", ["R11"]),
    ({"category": "3", "tool_band": "HIGH"}, "UNDER_CALL", ["R11"]),   # v0.4: floor 4, so 3 is below it
    ({"category": "4", "tool_band": "HIGH"}, "NONE", []),
])
def test_rules_mass(kw, want, hits):
    c = C.normalise_case(json.loads(case(**kw)))
    r = C.rules(c)
    assert (r["outcome"], r["hits"]) == (want, hits)


@pytest.mark.parametrize("kw,want", [
    ({"calc_type": ["FINE_LINEAR_BRANCHING"], "calc_distribution": ["LINEAR"], "category": "3"}, "UNDER_CALL"),
    ({"calc_type": ["PUNCTATE"], "calc_distribution": ["CLUSTERED"], "category": "3"}, "NONE"),
    ({"calc_type": ["VASCULAR", "LARGE_RODLIKE"], "calc_distribution": [], "category": "4"}, "OVER_CALL"),
    # v0.4: COARSE is not on the benign list (CBIS mixes popcorn-like with coarse heterogeneous)
    ({"calc_type": ["COARSE"], "calc_distribution": ["CLUSTERED"], "category": "4"}, "NONE"),
    # v0.4: a linear or segmental distribution of benign forms is not suspicious
    ({"calc_type": ["VASCULAR"], "calc_distribution": ["SEGMENTAL"], "category": "2"}, "NONE"),
    ({"calc_type": ["LARGE_RODLIKE"], "calc_distribution": ["LINEAR"], "category": "2"}, "NONE"),
    ({"calc_type": [], "calc_distribution": ["SEGMENTAL"], "category": "2"}, "UNDER_CALL"),
    ({"calc_type": ["PUNCTATE"], "calc_distribution": ["SEGMENTAL"], "category": "2"}, "UNDER_CALL"),
    # v0.4: amorphous in a diffuse distribution is usually benign; amorphous grouped stays suspicious
    ({"calc_type": ["AMORPHOUS"], "calc_distribution": ["DIFFUSELY_SCATTERED"], "category": "2"}, "NONE"),
    ({"calc_type": ["AMORPHOUS"], "calc_distribution": ["CLUSTERED"], "category": "3"}, "UNDER_CALL"),
    ({"calc_type": ["PLEOMORPHIC"], "calc_distribution": ["CLUSTERED"], "category": "4B"}, "NONE"),
])
def test_rules_calc(kw, want):
    raw = {"source": "TEST", "source_id": "C1", "type": "calcification", "density": "B"}
    raw.update(kw)
    assert C.rules(C.normalise_case(raw))["outcome"] == want


@pytest.mark.parametrize("patch,msg", [
    ({"note": "left breast, 62 year old"}, "unknown field"),
    ({"mass_shape": ["STAR_SHAPED"]}, "unknown code"),
    ({"category": "7"}, "category"),
    ({"type": "mri"}, "type"),
    ({"source_id": "Jane Doe 1960-01-01"}, "source_id"),
    ({"calc_type": ["PUNCTATE"]}, "mass descriptors only"),
    ({"density": "E"}, "density"),
    ({"tool_band": "97%"}, "tool_band"),
])
def test_normalise_refuses_anything_but_codes(patch, msg):
    raw = json.loads(case())
    raw.update(patch)
    with pytest.raises(ValueError, match=msg):
        C.normalise_case(raw)


def test_cbis_style_strings_accepted():
    c = C.normalise_case({"source": "CBIS-DDSM", "source_id": "P_00001|LEFT|mass|1", "type": "mass", "density": "3",
                          "category": "4", "mass_shape": "IRREGULAR-ARCHITECTURAL_DISTORTION", "mass_margins": "N/A"})
    assert c["mass_shape"] == ["ARCHITECTURAL_DISTORTION", "IRREGULAR"] and c["mass_margins"] == []


@pytest.mark.parametrize("raw,want", [
    ('{"judgeable":true,"expected_min":"4","expected_max":"5","reasons":["MARGIN","SHAPE","BOGUS"]}', ("", "4", "5", ["MARGIN", "SHAPE"], "")),
    ("not json", ("CANNOT_JUDGE", "", "", [], "M_SCHEMA")),
    ('{"outcome":"CONSISTENT"}', ("CANNOT_JUDGE", "", "", [], "M_SCHEMA")),
    ('{"judgeable":true,"expected_min":"5","expected_max":"3","reasons":[]}', ("CANNOT_JUDGE", "", "", [], "M_RANGE")),
    ('{"judgeable":true,"expected_min":"1","expected_max":"3","reasons":[]}', ("CANNOT_JUDGE", "", "", [], "M_SCHEMA")),
    ('{"judgeable":false,"reasons":["MISSING_DESCRIPTORS"]}', ("CANNOT_JUDGE", "", "", ["MISSING_DESCRIPTORS"], "")),
    ('```json\n{"judgeable":true,"expected_min":"3","expected_max":"4","reasons":[]}\n```', ("", "3", "4", [], "")),
])
def test_parse_answer(raw, want):
    a = C.parse_answer(raw)
    assert (a["outcome"], a["expected_min"], a["expected_max"], a["reasons"], a["code"]) == want


@pytest.mark.parametrize("cat,lo,hi,want,code", [
    ("3", "3", "4", "CONSISTENT", ""),
    ("4", "3", "4", "CONSISTENT", ""),
    ("2", "3", "4", "UNDER_CALL", ""),       # routine screening where the findings call for follow-up
    ("3", "4", "5", "UNDER_CALL", ""),
    ("4", "2", "2", "OVER_CALL", ""),        # biopsy on findings that support routine screening only
    ("4", "2", "3", "CONSISTENT", "A_C3"),   # biopsy where 3 is the top: category 3 needs work-up facts codes cannot show
    ("5", "4", "4", "CONSISTENT", "A_SAME"), # same next step
    ("1", "2", "2", "CONSISTENT", "A_SAME"),
    ("4B", "4", "5", "CONSISTENT", ""),
])
def test_decide(cat, lo, hi, want, code):
    j = C.decide({"outcome": "", "expected_min": lo, "expected_max": hi, "reasons": [], "code": ""}, cat)
    assert (j["outcome"], j["code"]) == (want, code)
    assert C.judgement_ok(j, cat)


def test_judgement_ok_refuses_inconsistent_or_extra():
    good = C.decide({"outcome": "", "expected_min": "2", "expected_max": "2", "reasons": [], "code": ""}, "4")
    assert C.judgement_ok(good, "4")
    assert not C.judgement_ok(dict(good, outcome="CONSISTENT"), "4")          # outcome must compute from the range
    assert not C.judgement_ok(dict(good, note="x"), "4")                       # no extra keys
    assert not C.judgement_ok(dict(good, code="BOGUS"), "4")
    assert not C.judgement_ok(dict(good, expected_min="3", expected_max="2"), "4")


def test_prompt_is_blind_and_codes_only():
    p = C.build_prompt(C.normalise_case(json.loads(case(category="4A", tool_band="LOW", mass_margins=["ILL_DEFINED"]))))
    assert "4A" not in p.split("THE FINDING:")[1] and "Reader" not in p and "density" not in p.split("THE FINDING:")[1].lower()
    assert "Mass margin: indistinct" in p and "T0001" not in p and "TEST" not in p
    q = C.build_prompt(C.normalise_case(json.loads(case(mass_shape=["ARCHITECTURAL_DISTORTION"], mass_margins=[]))))
    assert "Other finding: architectural distortion" in q and "Mass shape: not given" in q


def test_tx_minute():
    assert C.tx_minute("1970-01-01T00:01:00Z") == 1
    assert C.tx_minute("2026-12-14T12:00:00.000000Z") == int(datetime(2026, 12, 14, 12, tzinfo=timezone.utc).timestamp()) // 60


# ------------------------------------------------------------------ contract


def test_rule_hit_goes_straight_to_human(env):
    r = env.c.submit_case(case(category="3", mass_shape=["IRREGULAR"], mass_margins=["SPICULATED"]))
    assert (r["status"], r["outcome"]) == ("NEEDS_HUMAN", "UNDER_CALL")
    got = env.c.get_case(r["case_id"])
    assert got["decided_by"] == "RULE" and got["rules"]["hits"] == ["R1", "R3"]


def test_category_0_and_6_not_checked(env):
    assert env.c.submit_case(case(1, category="0"))["outcome"] == "NOT_CHECKED"
    assert env.c.submit_case(case(2, category="6"))["status"] == "CLOSED"


def test_review_consistent_closes(env):
    r = env.c.submit_case(case())
    assert r["status"] == "OPEN"
    say(env, answer())
    out = env.c.review_case(r["case_id"])
    assert out["status"] == "CLOSED" and out["judgement"]["outcome"] == "CONSISTENT"
    assert env.vm.run_validator() is True


@pytest.mark.parametrize("kw,ans,outcome", [
    ({}, answer(*UNDER), "UNDER_CALL"),
    ({"category": "4"}, answer(*OVER), "OVER_CALL"),
    ({}, answer("", "", judgeable=False), "CANNOT_JUDGE"),
])
def test_review_flags_go_to_human(env, kw, ans, outcome):
    r = env.c.submit_case(case(**kw))
    say(env, ans)
    out = env.c.review_case(r["case_id"])
    assert (out["status"], out["judgement"]["outcome"]) == ("NEEDS_HUMAN", outcome)


def test_malformed_model_answer_is_cannot_judge(env):
    r = env.c.submit_case(case())
    say(env, "I think it is fine")
    out = env.c.review_case(r["case_id"])
    assert out["judgement"]["outcome"] == "CANNOT_JUDGE" and out["status"] == "NEEDS_HUMAN"


def test_validator_with_other_outcome_rejects(env):
    r = env.c.submit_case(case())
    say(env, answer())
    env.c.review_case(r["case_id"])
    say(env, answer(*UNDER))
    assert env.vm.run_validator() is False


def test_validator_same_outcome_other_range_accepts(env):
    r = env.c.submit_case(case())
    say(env, answer("3", "4", ["SHAPE"]))
    env.c.review_case(r["case_id"])
    say(env, answer("2", "3", ["MARGIN"]))
    assert env.vm.run_validator() is True


def test_review_only_open(env):
    r = env.c.submit_case(case(category="2", mass_margins=["SPICULATED"]))
    with pytest.raises(Exception, match="only an OPEN case"):
        env.c.review_case(r["case_id"])


def test_review_window_closes_then_only_escalation(env):
    """v0.4: a split leaves the case OPEN; after the window it cannot be reviewed again, only sent to a human."""
    r = env.c.submit_case(case())
    with pytest.raises(Exception, match="20 minutes"):
        env.c.escalate_stale(r["case_id"])
    warp(env, 20 * 60)
    say(env, answer())
    with pytest.raises(Exception, match="review window"):
        env.c.review_case(r["case_id"])
    with env.vm.prank(addr("e")):  # anyone may escalate: it only adds a human read
        out = env.c.escalate_stale(r["case_id"])
    assert (out["status"], out["outcome"]) == ("NEEDS_HUMAN", "NO_CONSENSUS")
    assert env.c.get_case(r["case_id"])["decided_by"] == "TIMEOUT"


def test_review_inside_window(env):
    r = env.c.submit_case(case())
    warp(env, 19 * 60)
    say(env, answer())
    assert env.c.review_case(r["case_id"])["status"] == "CLOSED"


def test_only_operators_submit_and_review(env):
    with env.vm.prank(addr("c")):
        with pytest.raises(Exception, match="registered operator"):
            env.c.submit_case(case())
    r = env.c.submit_case(case())
    say(env, answer())
    with env.vm.prank(addr("c")):
        with pytest.raises(Exception, match="registered operator"):
            env.c.review_case(r["case_id"])
    with env.vm.prank(addr("c")):
        with pytest.raises(Exception, match="only the owner"):
            env.c.add_operator("0x" + "c" * 40)
    env.c.add_operator("0x" + "c" * 40)
    with env.vm.prank(addr("c")):
        assert env.c.review_case(r["case_id"])["status"] == "CLOSED"
    assert any(e["kind"] == "ADD_OPERATOR" for e in env.c.get_events(0, 50))


def test_duplicate_case_refused(env):
    env.c.submit_case(case(1))
    with pytest.raises(Exception, match="already recorded"):
        env.c.submit_case(case(1, category="4"))
    assert env.c.find_case("TEST", "T0001") == "GFC-000001"


def test_bad_case_refused(env):
    with pytest.raises(Exception, match="unknown field"):
        env.c.submit_case(json.dumps({**json.loads(case()), "name": "x"}))
    with pytest.raises(Exception):
        env.c.submit_case("{not json")


def test_arbitration_and_outcome(env):
    r = env.c.submit_case(case(category="3", mass_margins=["SPICULATED"]))
    with env.vm.prank(addr("b")):
        with pytest.raises(Exception, match="registered arbiter"):
            env.c.record_arbitration(r["case_id"], "4C", "a" * 64)
    with pytest.raises(Exception, match="hash"):
        env.c.record_arbitration(r["case_id"], "4C", "Dr Smith")
    env.c.record_arbitration(r["case_id"], "4C", "a" * 64)
    env.c.record_outcome(r["case_id"], "MALIGNANT")
    with pytest.raises(Exception, match="already recorded"):
        env.c.record_outcome(r["case_id"], "BENIGN")
    s = env.c.get_stats()
    assert (s["cancers"], s["cancers_recorded_1_to_3"], s["caught"]) == (1, 1, 1)


def test_no_arbitration_after_result(env):
    """v0.4: an arbiter must never see the pathology first."""
    r = env.c.submit_case(case(category="3", mass_margins=["SPICULATED"]))
    env.c.record_outcome(r["case_id"], "BENIGN")
    with pytest.raises(Exception, match="no longer be arbitrated"):
        env.c.record_arbitration(r["case_id"], "2", "a" * 64)


def test_outcome_only_after_decision(env):
    r = env.c.submit_case(case())
    with pytest.raises(Exception, match="after the case is decided"):
        env.c.record_outcome(r["case_id"], "BENIGN")


def test_owner_adds_arbiter(env):
    b = "0x" + "b" * 40
    with env.vm.prank(addr("c")):
        with pytest.raises(Exception, match="only the owner"):
            env.c.add_arbiter(b)
    env.c.add_arbiter(b)
    r = env.c.submit_case(case(category="2", mass_margins=["SPICULATED"]))
    with env.vm.prank(addr("b")):
        env.c.record_outcome(r["case_id"], "MALIGNANT")
    assert any(e["kind"] == "ADD_ARBITER" for e in env.c.get_events(0, 50))


def test_stats_counts_false_alarm_and_over_calls(env):
    r = env.c.submit_case(case(category="3", mass_margins=["ILL_DEFINED"]))
    env.c.record_outcome(r["case_id"], "BENIGN")
    o = env.c.submit_case(case(2, category="4"))
    say(env, answer(*OVER))
    env.c.review_case(o["case_id"])
    env.c.record_outcome(o["case_id"], "MALIGNANT")
    s = env.c.get_stats()
    assert (s["benign_with_result"], s["benign_flagged"], s["over_call_flags"], s["over_call_on_cancer"]) == (1, 1, 1, 1)


def test_list_and_events(env):
    for i in range(3):
        env.c.submit_case(case(i + 1))
    assert [c["case_id"] for c in env.c.list_cases(1, 5)] == ["GFC-000002", "GFC-000003"]
    assert env.c.get_events(0, 10)[0]["kind"] == "SUBMIT"
    t = env.c.rule_table()
    assert t["version"].startswith("gen-fights-cancer v0.4") and t["review_window_minutes"] == 20


def test_submit_cases_batch(env):
    out = env.c.submit_cases(json.dumps([json.loads(case(i)) for i in range(1, 4)]))
    assert [o["case_id"] for o in out] == ["GFC-000001", "GFC-000002", "GFC-000003"]
    with pytest.raises(Exception, match="already recorded"):
        env.c.submit_cases(json.dumps([json.loads(case(9)), json.loads(case(2))]))
    assert env.c.find_case("TEST", "T0009") == ""
    with pytest.raises(Exception, match="1 to 25"):
        env.c.submit_cases(json.dumps([json.loads(case(i)) for i in range(10, 36)]))


def test_biopsy_category_with_top_of_range_3_is_consistent(env):
    r = env.c.submit_case(case(category="4", mass_shape=["OVAL"], mass_margins=["OBSCURED"]))
    say(env, answer("3", "3"))
    out = env.c.review_case(r["case_id"])
    assert (out["judgement"]["outcome"], out["judgement"]["code"], out["status"]) == ("CONSISTENT", "A_C3", "CLOSED")


def test_record_outcomes_batch(env):
    ids = [env.c.submit_case(case(i, category="2", mass_margins=["SPICULATED"]))["case_id"] for i in (1, 2)]
    assert env.c.record_outcomes(json.dumps([[ids[0], "MALIGNANT"], [ids[1], "BENIGN"]])) == 2
    with pytest.raises(Exception, match="no result yet"):
        env.c.record_outcomes(json.dumps([[ids[0], "BENIGN"]]))
    with env.vm.prank(addr("d")):
        with pytest.raises(Exception, match="registered arbiter"):
            env.c.record_outcomes(json.dumps([[ids[0], "BENIGN"]]))


def test_review_cases_batch(env):
    ids = [env.c.submit_case(case(i))["case_id"] for i in (1, 2, 3)]
    say(env, answer())
    out = env.c.review_cases(",".join(ids))
    assert [o["status"] for o in out] == ["CLOSED"] * 3
    assert env.vm.run_validator() is True


def test_review_cases_one_disagreement_rejects_all(env):
    ids = [env.c.submit_case(case(i))["case_id"] for i in (1, 2)]
    say(env, answer())
    env.c.review_cases(",".join(ids))
    say(env, answer(*UNDER))
    assert env.vm.run_validator() is False


def test_review_cases_limits(env):
    ids = [env.c.submit_case(case(i))["case_id"] for i in range(1, 8)]
    with pytest.raises(Exception, match="1 to 6"):
        env.c.review_cases(",".join(ids))
    with pytest.raises(Exception, match="different"):
        env.c.review_cases(ids[0] + "," + ids[0])
    r = env.c.submit_case(case(9, category="2", mass_margins=["SPICULATED"]))
    with pytest.raises(Exception, match="only an OPEN"):
        env.c.review_cases(ids[0] + "," + r["case_id"])
