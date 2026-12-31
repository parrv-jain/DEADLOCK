"""The real rules in the real app: what they allow today, and what approval would change.

Approval is simulated in memory (see approved.py). No outcome here is a real recovery plan.
"""

import json
from collections.abc import Iterator
from datetime import date

import pytest
from approved import NOBODY, approved_catalogue, end_test_approval, use_test_approval
from fastapi.testclient import TestClient

from app.config import BACKEND_DIR, SCENARIOS_DIR
from app.engine.case import Mode
from app.extraction.wording import translated_question
from app.main import app
from app.rules.loader import load_rules
from app.rules.models import ItemKind, RuleSet, evidence_gaps
from app.rules.packet import OPEN_RULES, PACKET, write_open_rules, write_packet
from app.services.catalogue import get_catalogue

# Rules that the project owner has approved. Add an ID only when they have. It is a second lock:
# changing `status` in a rule file is not enough.
APPROVED = {"aadhaar_download", "aadhaar_order_pvc_card"}  # Parrv Jain, 31 December 2026
# The rules proposed for approval, with the advice of the final review.
GRADES = {
    "aadhaar_download": "A",
    "aadhaar_order_pvc_card": "A",
    "aadhaar_retrieve_number": "B",
    "aadhaar_retrieve_by_phone": "B",
    "aadhaar_print_at_centre": "B",
    "aadhaar_update_mobile": "B",
    "aadhaar_enrol_adult": "B",
    "aadhaar_enrol_child_under_5": "B",
    "aadhaar_enrol_child_5_to_17": "B",
    "digilocker_verified_account": "B",
    "driving_licence_duplicate_delhi": "C",
    "driving_licence_duplicate_delhi_transport": "C",
}
FACTS = {
    "AGE_YEARS": 41,
    "ENROLLED_FOR_AADHAAR": True,
    "AADHAAR_ADDRESS_GETS_POST": True,
    "HAS_PAN": True,
    "HAS_DELHI_LICENCE": True,
    "HAS_TRANSPORT_LICENCE": False,
    "DOCUMENTS_STOLEN": False,
    "LOST_IN_DELHI": True,
}
client = TestClient(app)
EXAMPLES = client.get("/api/v1/example-cases").json()["examples"]


@pytest.fixture(scope="module")
def rule_set() -> RuleSet:
    return load_rules(BACKEND_DIR.parent / "rules", date.today())


@pytest.fixture
def approved() -> Iterator[None]:
    use_test_approval()
    yield
    end_test_approval()


def real(held: str = "", goals: str = "", facts: dict | None = None, **more) -> dict:
    facts = FACTS if facts is None else facts
    return {"mode": "verified", "held": held.split(), "goals": goals.split(), "facts": facts} | more


def post(path: str, case: dict, objective: str = "fastest", **more) -> dict:
    body = {"case": case, **more}
    if path != "analyse":
        body["preferences"] = {"objective": objective}
    response = client.post(f"/api/v1/{path}", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def plan(case: dict, objective: str = "fastest") -> dict:
    return post("plan", case, objective)


def routes(response: dict) -> list[str]:
    return [step["route"] for step in response["result"]["plan"]["steps"]]


# Status and evidence


def test_only_rules_that_a_person_approved_are_verified(rule_set: RuleSet):
    verified = {rule.id for rule in rule_set.rules.values() if rule.status == "verified"}
    assert verified == APPROVED
    for rule in [*rule_set.rules.values(), *rule_set.rejected.values()]:
        if rule.id not in APPROVED:
            assert rule.verified_by is None, rule.id
            assert all(source.checked_on is None for source in rule.sources), rule.id


def test_every_rule_shows_where_its_evidence_comes_from(rule_set: RuleSet):
    for rule in [*rule_set.rules.values(), *rule_set.rejected.values()]:
        for source in rule.sources:
            assert source.authority and source.accessed_on and source.supports, rule.id


def test_a_draft_says_what_is_missing(rule_set: RuleSet):
    for rule in rule_set.rules.values():
        if rule.status == "draft":
            assert rule.open_questions, rule.id
        else:
            assert not rule.open_questions and evidence_gaps(dict(rule)) == [], rule.id


def test_unknown_metrics_stay_unknown(rule_set: RuleSet):
    for rule in rule_set.rules.values():
        if None in (rule.fee, rule.duration, rule.visits):
            assert rule.status == "draft", rule.id
        # Free only where a source says so, never because no fee is mentioned.
        if rule.fee and rule.fee.paise == 0:
            assert rule.fee.basis == "official", rule.id


def test_visits_to_an_office_are_never_left_out(rule_set: RuleSet):
    for rule in rule_set.rules.values():
        if list(rule.apply_by) == ["in_person"] and rule.visits:
            assert rule.visits.count >= 1, rule.id


def test_the_verification_documents_are_up_to_date(rule_set: RuleSet):
    proposed, others = write_packet(rule_set), write_open_rules(rule_set)
    for path, text in ((PACKET, proposed), (OPEN_RULES, others)):
        assert path.read_text(encoding="utf-8") == text, "Run: python -m app.rules.packet"
    for rule in [*rule_set.rules.values(), *rule_set.rejected.values()]:
        anchor = f'<a id="{rule.id}"></a>'
        # What is approved needs no decision any more, so it is in neither document.
        assert (anchor in proposed) == (rule.id in GRADES.keys() - APPROVED), rule.id
        assert (anchor in others) == (rule.id not in GRADES), rule.id


def test_each_proposed_rule_has_the_grade_of_the_final_review(rule_set: RuleSet):
    given = {r.id: r.recommendation.grade for r in rule_set.rules.values() if r.recommendation}
    assert given == GRADES
    for rule in rule_set.rules.values():
        if rule.status == "review_ready":
            assert rule.recommendation, rule.id
        if rule.recommendation and rule.recommendation.grade != "A":
            assert rule.review_notes or rule.open_questions, rule.id


# Modelling


def test_a_lost_report_replaces_an_fir_only_where_a_source_says_so(rule_set: RuleSet):
    both = {
        rule.id
        for rule in rule_set.rules.values()
        for group in rule.requires
        if {"POLICE_FIR", "POLICE_LOST_REPORT"} <= set(group.items)
    }
    wordings = {
        "voter_id_replacement": "FIR/Police report",
    }
    assert both == set(wordings)
    for rule_id, wording in wordings.items():
        rule = rule_set.rules[rule_id]
        assert any(wording in source.wording for source in rule.sources), rule_id
        assert any("Lost Report" in text for text in rule.review_notes), rule_id


def test_the_licence_does_not_take_a_lost_report_for_an_ncr(rule_set: RuleSet):
    """No Transport Department page mentions the online Lost Report. See the open questions."""
    for rule_id in ("driving_licence_duplicate_delhi", "driving_licence_duplicate_delhi_transport"):
        rule = rule_set.rules[rule_id]
        assert rule.status == "draft"
        assert rule.requires[0].items == ("POLICE_FIR", "POLICE_NCR")
    questions = rule_set.rules["driving_licence_duplicate_delhi"].open_questions
    assert any("Lost Report" in question for question in questions)


def test_a_centre_printout_is_not_the_full_number(rule_set: RuleSet):
    """No official page says whether it shows all 12 digits or a masked number."""
    assert rule_set.rules["aadhaar_print_at_centre"].obtains == "AADHAAR_CENTRE_PRINTOUT"
    accept_it = {
        rule.id
        for rule in rule_set.rules.values()
        for group in rule.requires
        if "AADHAAR_CENTRE_PRINTOUT" in group.items
    }
    assert accept_it == {"aadhaar_update_mobile"}  # There it only points to the record.
    for item in ("E_AADHAAR", "AADHAAR_CARD_COPY", "AADHAAR_NUMBER_KNOWN"):
        assert "12 digits" in rule_set.items[item].description


def test_enrolment_counts_the_letter_as_a_second_stage(rule_set: RuleSet):
    days = {"adult": 180 + 30, "child_under_5": 30 + 30, "child_5_to_17": 30 + 30}
    for name, expected in days.items():
        rule = rule_set.rules[f"aadhaar_enrol_{name}"]
        assert (rule.duration.days, rule.duration.basis) == (expected, "estimate"), rule.id
        assert any("Aadhaar letter" in source.wording for source in rule.sources), rule.id


def test_both_official_times_are_kept_where_uidai_contradicts_itself(rule_set: RuleSet):
    adult = rule_set.rules["aadhaar_enrol_adult"]
    assert any("180" in text and "90" in text for text in adult.conflicts)
    mobile = rule_set.rules["aadhaar_update_mobile"]
    assert mobile.duration.days == 30  # Longer than the 7 days that the charter names.
    assert any("7 days" in text and "90" in text for text in mobile.conflicts)


def test_paper_and_digital_forms_are_different_items(rule_set: RuleSet):
    pairs = {
        "AADHAAR_CARD": "E_AADHAAR",
        "PAN_CARD": "E_PAN",
        "VOTER_ID": "E_EPIC",
        "DRIVING_LICENCE": "E_DRIVING_LICENCE",
    }
    for paper, digital in pairs.items():
        assert rule_set.items[paper].form == "original"
        assert rule_set.items[digital].form == "digital_copy"


def test_losing_an_aadhaar_card_never_leads_to_a_second_enrolment(rule_set: RuleSet):
    for rule in rule_set.rules.values():
        if rule.id.startswith("aadhaar_enrol"):
            conditions = {condition.fact: condition.equals for condition in rule.eligibility}
            assert conditions["ENROLLED_FOR_AADHAAR"] is False, rule.id


def test_every_question_can_be_asked_in_hindi_and_hinglish(rule_set: RuleSet):
    questions = [item.id for item in rule_set.items.values() if item.kind is ItemKind.FACT]
    for language in ("hi", "hinglish"):
        assert [q for q in questions if not translated_question(q, language)] == []


# Today: a plan contains approved rules only


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda example: example["id"])
def test_example_cases_are_planned_with_approved_rules_only(example: dict):
    response = plan(example["case"], example["preferences"]["objective"])
    result = response["result"]
    assert result["dataset"] == "official"
    on_hold = {entry["item"] for entry in response["board"]["on_hold"]}
    if example["id"] == "fire_with_scans":  # A scan, and a phone that receives the passwords.
        assert result["outcome"] == "partial"
        assert set(routes(response)) == APPROVED
        totals = result["plan"]["totals"]
        assert (totals["elapsed_days"], totals["cost_paise"], totals["visits"]) == (30, 7500, 0)
        assert on_hold == {"DRIVING_LICENCE", "PAN_CARD"}
    else:
        assert (result["outcome"], result["plan"]) == ("blocked", None)
        assert on_hold >= set(example["case"]["goals"])


def test_the_approved_rules_need_exactly_what_their_pages_name():
    """A number, a slip or a copy with any phone gives the card, but not the download."""
    for known in ("AADHAAR_NUMBER_KNOWN", "AADHAAR_ENROLMENT_ID", "AADHAAR_CARD_COPY"):
        response = plan(real(f"{known} WORKING_MOBILE", "AADHAAR_CARD E_AADHAAR"))
        assert routes(response) == ["aadhaar_order_pvc_card"]
        assert [entry["item"] for entry in response["board"]["on_hold"]] == ["E_AADHAAR"]
    nothing_known = plan(real("WORKING_MOBILE", "AADHAAR_CARD"))
    assert nothing_known["result"]["plan"] is None
    never_enrolled = plan(
        real(
            "AADHAAR_NUMBER_KNOWN AADHAAR_LINKED_MOBILE",
            "E_AADHAAR",
            FACTS | {"ENROLLED_FOR_AADHAAR": False},
        )
    )
    assert never_enrolled["result"]["plan"] is None


def test_example_cases_are_real_rules_and_not_demonstrations():
    listing = client.get("/api/v1/example-cases").json()
    assert "invented" in listing["notice"] and len(listing["examples"]) >= 7
    demonstrations = {entry["id"] for entry in client.get("/api/v1/scenarios").json()["scenarios"]}
    for example in listing["examples"]:
        assert example["case"]["mode"] == "verified" and example["case"]["scenario_id"] is None
        assert example["id"] not in demonstrations
    assert {example["case"]["jurisdiction"] for example in EXAMPLES} == {"delhi", "national"}
    assert "Examplia" not in (SCENARIOS_DIR / "example_cases.yaml").read_text(encoding="utf-8")


def test_rules_awaiting_review_are_leads_and_never_steps():
    response = plan(real("WORKING_MOBILE", "AADHAAR_CENTRE_PRINTOUT"))
    assert response["result"]["plan"] is None
    (entry,) = response["board"]["on_hold"]
    assert entry["reason"] == "no_verified_route"
    assert entry["unverified_leads"] == ["aadhaar_print_at_centre"]


def test_rejected_rules_are_not_even_leads():
    listing = client.get("/api/v1/rules").json()
    rejected = {rule["id"] for rule in listing["rejected"]}
    assert rejected == {"aadhaar_enrol_again", "pan_instant_epan_for_lost_card"}
    assert all(
        rule["status_reason"] and not rule["usable_in_plans"] for rule in listing["rejected"]
    )
    everything = json.dumps([plan(real("", "AADHAAR_CARD E_PAN")), post("analyse", real())])
    assert not any(rule_id in everything for rule_id in rejected)


# TEST ONLY approval: the same rules, if a person had approved the ones that await review


def test_simulated_approval_changes_no_draft_and_names_nobody(rule_set: RuleSet):
    rules = approved_catalogue().load(Mode.VERIFIED, None).rule_set.rules
    assert {rule.status for rule in rules.values()} == {"verified", "draft"}
    for rule_id, rule in rules.items():
        assert (rule.status == "draft") == (rule_set.rules[rule_id].status == "draft")
        if rule_id in APPROVED:
            assert rule == rule_set.rules[rule_id]
        else:
            assert rule.verified_by in (None, NOBODY)
    assert get_catalogue().load(Mode.VERIFIED, None).rule_set.rules == rule_set.rules


def test_from_a_phone_alone_to_an_aadhaar_card(approved: None):
    response = plan(real("WORKING_MOBILE", "AADHAAR_CARD"))
    assert response["result"]["outcome"] == "complete"
    assert routes(response)[-1] == "aadhaar_order_pvc_card"
    assert "aadhaar_retrieve_by_phone" in routes(response)


def test_a_card_is_not_ordered_to_an_address_without_post(approved: None):
    """After a flood or fire the address in the record may be out of reach."""
    lost_home = FACTS | {"AADHAAR_ADDRESS_GETS_POST": False}
    case = real("WORKING_MOBILE AADHAAR_LINKED_MOBILE", "AADHAAR_CARD E_AADHAAR", lost_home)
    response = plan(case)
    assert response["result"]["outcome"] == "partial"
    assert routes(response)[-1] == "aadhaar_download"
    assert [entry["item"] for entry in response["board"]["on_hold"]] == ["AADHAAR_CARD"]


def test_an_immediate_download_is_planned_for_the_same_day(approved: None):
    response = plan(real("AADHAAR_LINKED_MOBILE AADHAAR_NUMBER_KNOWN", "E_AADHAAR"))
    (step,) = response["result"]["plan"]["steps"]
    assert (step["route"], step["is_immediate"]) == ("aadhaar_download", True)
    assert (step["start_day"], step["finish_day"], step["visits"]) == (0, 0, 0)
    assert "comes immediately, on the same day" in step["explanation"]
    assert response["result"]["plan"]["totals"]["elapsed_days"] == 0


def test_a_fee_range_is_shown_and_makes_the_total_an_estimate(approved: None):
    result = plan(real("", "AADHAAR_CENTRE_PRINTOUT"))["result"]
    (step,) = result["plan"]["steps"]
    assert (step["fee_lowest_paise"], step["fee_paise"]) == (3000, 4000)
    assert "cost_paise" in result["plan"]["estimated"]


def test_every_objective_gives_its_best_real_plan(approved: None):
    """The rules awaiting review hold no trade-off now. The demonstrations test real choices."""
    case = real("WORKING_MOBILE", "AADHAAR_CARD E_AADHAAR DIGILOCKER_ACCOUNT")
    totals = {}
    for objective in ("fastest", "cheapest", "fewest_visits", "balanced"):
        result = plan(case, objective)["result"]
        assert result["outcome"] == "complete"
        assert result["plan"]["solver"]["status"] == "optimal"
        totals[objective] = result["plan"]["totals"]
    least = {
        "fastest": "elapsed_days",
        "cheapest": "cost_paise",
        "fewest_visits": "visits",
    }
    for objective, measure in least.items():
        assert totals[objective][measure] == min(total[measure] for total in totals.values())


def test_a_partial_plan_explains_what_is_left(approved: None):
    response = plan(real("WORKING_MOBILE", "AADHAAR_CARD PAN_CARD"))
    assert response["result"]["outcome"] == "partial"
    assert [entry["item"] for entry in response["board"]["on_hold"]] == ["PAN_CARD"]


def test_drafts_stay_out_of_plans_after_approval(approved: None):
    """Even with every paper in hand, the licence rule is a draft and only a lead."""
    held = "WORKING_MOBILE AADHAAR_CARD DRIVING_LICENCE_COPY POLICE_NCR POLICE_LOST_REPORT"
    response = plan(real(held, "DRIVING_LICENCE"))
    assert response["result"]["plan"] is None
    (entry,) = response["board"]["on_hold"]
    assert entry["reason"] == "no_verified_route"
    assert "driving_licence_duplicate_delhi" in entry["unverified_leads"]


@pytest.mark.parametrize("refused", [None, "aadhaar_retrieve_by_phone"])
def test_no_real_rule_forms_a_deadlock(refused: str | None, approved: None):
    """Regression: without the helpline, the number and the linked mobile looked like a deadlock.

    A centre prints the Aadhaar without either, which is enough to link a mobile there. The number
    then comes by SMS. The printout itself never counts as the number. Real rules contain no
    genuine deadlock so far. The demonstrations that have one use invented rules.
    """
    case = real("WORKING_MOBILE", refused_routes=[refused] if refused else [])
    assert post("analyse", case)["analysis"]["deadlocks"] == []
    mobile = plan(case | {"goals": ["DIGILOCKER_ACCOUNT", "AADHAAR_CARD"]})
    assert mobile["result"]["outcome"] == "complete"


def test_a_copy_that_shows_the_number_counts_as_knowing_it(rule_set: RuleSet):
    shows = {
        "AADHAAR_NUMBER_KNOWN": "AADHAAR_CARD_COPY",
        "PAN_NUMBER_KNOWN": "PAN_CARD_COPY",
        "EPIC_NUMBER_KNOWN": "VOTER_ID_COPY",
        "DRIVING_LICENCE_NUMBER_KNOWN": "DRIVING_LICENCE_COPY",
    }
    for rule in rule_set.rules.values():
        for group in rule.requires:
            for number, copy in shows.items():
                assert number not in group.items or copy in group.items, rule.id


def test_a_refusal_and_new_evidence_replan_a_real_case(approved: None):
    case = real("WORKING_MOBILE", "AADHAAR_CARD")
    assert routes(plan(case)) == ["aadhaar_retrieve_by_phone", "aadhaar_order_pvc_card"]
    refused = {"type": "route_refused", "route": "aadhaar_retrieve_by_phone"}
    second = post("replan", case, event=refused)
    assert routes(second) == [
        "aadhaar_print_at_centre",
        "aadhaar_update_mobile",
        "aadhaar_retrieve_number",
        "aadhaar_order_pvc_card",
    ]
    found = {"type": "item_found", "item": "AADHAAR_CARD"}
    assert post("replan", case, event=found)["result"]["outcome"] == "nothing_to_do"


def test_only_national_rules_apply_outside_delhi(approved: None):
    leads = {}
    for area in ("delhi", "national"):
        response = plan(real("WORKING_MOBILE", "AADHAAR_CARD DRIVING_LICENCE", jurisdiction=area))
        assert response["result"]["outcome"] == "partial"
        assert routes(response)[-1] == "aadhaar_order_pvc_card"
        (entry,) = response["board"]["on_hold"]
        leads[area] = entry["unverified_leads"]
    assert "driving_licence_duplicate_delhi" in leads["delhi"]
    assert leads["national"] == []


def test_unanswered_questions_are_asked_and_never_assumed(approved: None):
    response = plan(real("WORKING_MOBILE", "AADHAAR_CARD", facts={}))
    assert response["result"]["plan"] is None
    assert response["board"]["on_hold"][0]["reason"] == "eligibility_unknown"


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda example: example["id"])
def test_every_example_case_is_answered_after_approval(example: dict, approved: None):
    response = plan(example["case"], example["preferences"]["objective"])
    assert response["result"]["outcome"] in ("complete", "partial", "blocked")
    assert "TEST ONLY" in client.get("/api/v1/rules").json()["notice"]
