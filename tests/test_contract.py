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
PROMPT_RE = r"(?s)You check one breast screening read"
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


def answer(outcome="CONSISTENT", lo="2", hi="3", reasons=("SHAPE", "MARGIN")):
    return json.dumps({"outcome": outcome, "expected_min": lo, "expected_max": hi, "reasons": list(reasons)})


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
    ({"category": "3", "tool_band": "HIGH"}, "NONE", []),
])
def test_rules_mass(kw, want, hits):
    c = C.normalise_case(json.loads(case(**kw)))
    r = C.rules(c)
    assert (r["outcome"], r["hits"]) == (want, hits)


@pytest.mark.parametrize("kw,want", [
    ({"calc_type": ["FINE_LINEAR_BRANCHING"], "calc_distribution": ["LINEAR"], "category": "3"}, "UNDER_CALL"),
    ({"calc_type": ["PUNCTATE"], "calc_distribution": ["CLUSTERED"], "category": "3"}, "NONE"),
    ({"calc_type": ["VASCULAR", "COARSE"], "calc_distribution": [], "category": "4"}, "OVER_CALL"),
    ({"calc_type": ["VASCULAR"], "calc_distribution": ["SEGMENTAL"], "category": "2"}, "UNDER_CALL"),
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
    ('{"outcome":"UNDER_CALL","expected_min":"4","expected_max":"5","reasons":["MARGIN","SHAPE","BOGUS"]}', ("UNDER_CALL", ["MARGIN", "SHAPE"], "")),
    ("not json", ("CANNOT_JUDGE", [], "M_SCHEMA")),
    ('{"outcome":"MALIGNANT"}', ("CANNOT_JUDGE", [], "M_SCHEMA")),
    ('```json\n{"outcome":"CONSISTENT","reasons":[]}\n```', ("CONSISTENT", [], "")),
])
def test_parse_answer(raw, want):
    a = C.parse_answer(raw)
    assert (a["outcome"], a["reasons"], a["code"]) == want


def test_prompt_has_codes_only():
    p = C.build_prompt(C.normalise_case(json.loads(case(category="4A", tool_band="LOW"))))
    assert "Reader's final BI-RADS category: 4A" in p and "Mass margin: circumscribed" in p and "T0001" not in p and "TEST" not in p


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


@pytest.mark.parametrize("outcome", ["UNDER_CALL", "OVER_CALL", "CANNOT_JUDGE"])
def test_review_flags_go_to_human(env, outcome):
    r = env.c.submit_case(case())
    say(env, answer(outcome, "2", "2") if outcome == "OVER_CALL" else answer(outcome, "4", "4"))
    assert env.c.review_case(r["case_id"])["status"] == "NEEDS_HUMAN"


def test_malformed_model_answer_is_cannot_judge(env):
    r = env.c.submit_case(case())
    say(env, "I think it is fine")
    out = env.c.review_case(r["case_id"])
    assert out["judgement"]["outcome"] == "CANNOT_JUDGE" and out["status"] == "NEEDS_HUMAN"


def test_validator_with_other_outcome_rejects(env):
    r = env.c.submit_case(case())
    say(env, answer("CONSISTENT"))
    env.c.review_case(r["case_id"])
    say(env, answer("UNDER_CALL", "4", "4"))
    assert env.vm.run_validator() is False


def test_validator_same_outcome_other_range_accepts(env):
    r = env.c.submit_case(case())
    say(env, answer("CONSISTENT", "3", "3", ["SHAPE"]))
    env.c.review_case(r["case_id"])
    say(env, answer("CONSISTENT", "2", "4", ["MARGIN", "DENSITY"]))
    assert env.vm.run_validator() is True


def test_review_only_open(env):
    r = env.c.submit_case(case(category="2", mass_margins=["SPICULATED"]))
    with pytest.raises(Exception, match="only an OPEN case"):
        env.c.review_case(r["case_id"])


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


def test_escalate_stale(env):
    r = env.c.submit_case(case())
    with pytest.raises(Exception, match="60 minutes"):
        env.c.escalate_stale(r["case_id"])
    warp(env, 3600)
    out = env.c.escalate_stale(r["case_id"])
    assert (out["status"], out["outcome"]) == ("NEEDS_HUMAN", "NO_CONSENSUS")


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


def test_stats_counts_false_alarm(env):
    r = env.c.submit_case(case(category="3", mass_margins=["ILL_DEFINED"]))
    env.c.record_outcome(r["case_id"], "BENIGN")
    s = env.c.get_stats()
    assert (s["benign_with_result"], s["benign_flagged"]) == (1, 1)


def test_list_and_events(env):
    for i in range(3):
        env.c.submit_case(case(i + 1))
    assert [c["case_id"] for c in env.c.list_cases(1, 5)] == ["GFC-000002", "GFC-000003"]
    assert env.c.get_events(0, 10)[0]["kind"] == "SUBMIT"
    assert env.c.rule_table()["version"].startswith("gen-fights-cancer")


def test_submit_cases_batch(env):
    out = env.c.submit_cases(json.dumps([json.loads(case(i)) for i in range(1, 4)]))
    assert [o["case_id"] for o in out] == ["GFC-000001", "GFC-000002", "GFC-000003"]
    with pytest.raises(Exception, match="already recorded"):
        env.c.submit_cases(json.dumps([json.loads(case(9)), json.loads(case(2))]))
    assert env.c.find_case("TEST", "T0009") == ""
    with pytest.raises(Exception, match="1 to 25"):
        env.c.submit_cases(json.dumps([json.loads(case(i)) for i in range(10, 36)]))


def test_under_call_on_biopsy_category_is_same_action(env):
    r = env.c.submit_case(case(category="4", mass_shape=["OVAL"], mass_margins=["OBSCURED"]))
    say(env, answer("UNDER_CALL", "5", "5"))
    out = env.c.review_case(r["case_id"])
    assert (out["judgement"]["outcome"], out["judgement"]["code"], out["status"]) == ("CONSISTENT", "A_SAME", "CLOSED")


def test_under_call_on_follow_up_category_stands(env):
    r = env.c.submit_case(case(category="3"))
    say(env, answer("UNDER_CALL", "4", "4"))
    assert env.c.review_case(r["case_id"])["status"] == "NEEDS_HUMAN"


def test_over_call_same_action_is_consistent():
    j = C.same_action({"outcome": "OVER_CALL", "expected_min": "4", "expected_max": "4", "reasons": [], "code": ""}, "5")
    assert j["outcome"] == "CONSISTENT"
    j = C.same_action({"outcome": "OVER_CALL", "expected_min": "2", "expected_max": "2", "reasons": [], "code": ""}, "4")
    assert j["outcome"] == "OVER_CALL"


def test_validator_leader_under_call_on_4_mine_consistent_accepts(env):
    r = env.c.submit_case(case(category="4B", mass_shape=["OVAL"], mass_margins=["OBSCURED"]))
    say(env, answer("UNDER_CALL", "5", "5"))
    env.c.review_case(r["case_id"])
    say(env, answer("CONSISTENT", "4", "4"))
    assert env.vm.run_validator() is True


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
    say(env, answer("UNDER_CALL", "4", "4"))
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
