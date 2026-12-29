from copy import deepcopy
from datetime import date, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from app.rules.models import (
    EligibilityCondition,
    Item,
    RequirementGroup,
    Rule,
    RuleStatus,
    effective_status,
    evidence_gaps,
)

TODAY = date(2026, 6, 1)
SOURCE = {
    "url": "https://example.invalid/synthetic",
    "title": "Synthetic source",
    "wording": "Synthetic wording",
    "checked_on": TODAY,
}
VERIFIED: dict[str, Any] = {
    "id": "a",
    "title": "Synthetic a",
    "obtains": "DOC_A",
    "jurisdiction": "national",
    "office": "Office A",
    "requires": [{"items": ["DOC_B"]}],
    "sources": [SOURCE],
    "fee": {"paise": 1000, "basis": "official"},
    "duration": {"days": 3, "basis": "estimate"},
    "visits": {"count": 1, "basis": "estimate"},
    "verified_by": "Test",
    "status": "verified",
}
DRAFT = {**VERIFIED, "status": "draft", "verified_by": None}


def rule(base: dict[str, Any] = VERIFIED, **changes: Any) -> Rule:
    return Rule.model_validate(deepcopy(base) | changes)


def rejects(message: str):
    return pytest.raises(ValidationError, match=message)


# Evidence, and the steps from a draft to a verified rule

READY: dict[str, Any] = {
    **VERIFIED,
    "verified_by": None,
    "status": "review_ready",
    "apply_by": ["online"],
    "sources": [
        {
            **SOURCE,
            "checked_on": None,
            "accessed_on": TODAY,
            "authority": "Synthetic office",
            "supports": ["result", "requires", "fee"],
        }
    ],
    "duration": {"days": 3, "basis": "estimate", "note": "Synthetic reason"},
    "visits": {"count": 1, "basis": "estimate", "note": "Synthetic reason"},
}


def ready_source(**changes: Any) -> dict[str, Any]:
    return {"sources": [READY["sources"][0] | changes]}


def test_a_rule_awaiting_review_is_not_verified():
    waiting = rule(READY)
    assert effective_status(waiting, TODAY, 90) is RuleStatus.REVIEW_READY
    assert evidence_gaps(dict(waiting)) == []


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"verified_by": "Test"}, "record a person's check"),
        (ready_source(checked_on=TODAY), "record a person's check"),
        ({"open_questions": ["Which form?"]}, "cannot have open_questions"),
        ({"fee": None}, "needs a value for: fee"),
        ({"duration": None}, "needs a value for: duration"),
        ({"visits": None}, "needs a value for: visits"),
        ({"apply_by": []}, "apply_by is missing"),
        (ready_source(accessed_on=None), "accessed_on is missing"),
        (ready_source(supports=["result", "requires"]), "no source supports: fee"),
        (ready_source(supports=["requires", "fee"]), "no source supports: result"),
        ({"visits": {"count": 1, "basis": "estimate"}}, "visits is an estimate without a note"),
        (
            {"eligibility": [{"fact": "FACT_A", "equals": True}]},
            "no source supports: eligibility",
        ),
        ({"sources": []}, "no source"),
        ({"status_reason": "Not a route"}, "status_reason belongs to a rejected rule"),
    ],
)
def test_nothing_incomplete_can_be_put_forward_for_review(changes: dict[str, Any], message: str):
    with rejects(message):
        rule(READY, **changes)


def test_a_rejected_rule_needs_a_reason_and_a_source():
    ruled_out = {"status": "rejected", "status_reason": "The office says that it is no route."}
    assert rule(DRAFT, **ruled_out).status == "rejected"
    with rejects("must have one"):
        rule(DRAFT, status="rejected")
    with rejects("needs the source that rules it out"):
        rule(DRAFT, **ruled_out, sources=[])


# Fees that vary and results that come at once


def test_a_fee_range_plans_with_the_highest_fee():
    fee = rule(VERIFIED, fee={"paise": 4000, "lowest_paise": 3000, "basis": "official"}).fee
    assert fee and (fee.paise, fee.lowest_paise) == (4000, 3000)
    for lowest in (4000, 5000):
        with rejects("lowest_paise must be below paise"):
            rule(VERIFIED, fee={"paise": 4000, "lowest_paise": lowest, "basis": "official"})


def test_an_immediate_result_takes_no_days():
    duration = rule(VERIFIED, duration={"days": 0, "immediate": True, "basis": "official"}).duration
    assert duration and duration.immediate and duration.days == 0


@pytest.mark.parametrize(
    ("duration", "message"),
    [
        # Nought days is never written by accident, nor taken for an unknown time.
        ({"days": 0}, "belong together; if the time is not known, the duration is null"),
        ({"days": 0, "immediate": False}, "belong together"),
        ({"days": 1, "immediate": True}, "belong together"),
        ({"days": 2, "immediate": True}, "belong together"),
        ({"days": -1}, "greater than or equal to 0"),
        ({"days": None}, "valid integer"),
        ({"days": 0.5}, "valid integer"),
        ({"days": 0, "immediate": "yes"}, "valid boolean"),
        ({"immediate": True}, "Field required"),
        ({"days": 0, "immediate": True, "basis": "estimate"}, "needs an official source"),
        ({"days": 0, "immediate": True, "post": "extra"}, "by post is not immediate"),
        ({"days": 0, "immediate": True, "post": "included"}, "by post is not immediate"),
        ({"days": 3, "post": "maybe"}, "'included' or 'extra'"),
    ],
)
def test_durations_that_say_two_things(duration: dict[str, Any], message: str):
    with rejects(message):
        rule(DRAFT, duration={"basis": "official"} | duration)


def test_a_time_without_the_post_is_not_yet_known():
    """The days until posting are kept, but nobody knows when the person has the document."""
    posted = {"days": 14, "post": "extra", "basis": "estimate", "note": "Synthetic reason"}
    assert rule(DRAFT, duration=posted).duration.post == "extra"
    for ready in (READY, VERIFIED):
        with rejects("needs a duration that includes the post"):
            rule(ready, duration=posted)
        assert rule(ready, duration=posted | {"post": "included"}).duration.days == 14


def test_an_unknown_time_stays_unknown():
    assert rule(DRAFT, duration=None).duration is None
    with rejects("needs a value for: duration"):
        rule(VERIFIED, duration=None)


# Items


@pytest.mark.parametrize("form", ["original", "photocopy", "digital_copy"])
def test_document_forms(form: str):
    item = Item(id="DOC_A", name="A", description="About A", kind="document", form=form)
    assert (item.form, item.description) == (form, "About A")


@pytest.mark.parametrize("kind", ["evidence", "benefit"])
def test_items_that_need_only_a_kind(kind: str):
    assert Item(id="ITEM_A", name="A", kind=kind).kind == kind


@pytest.mark.parametrize("answer", ["yes_no", "number"])
def test_facts_declare_their_answer(answer: str):
    assert Item(id="FACT_A", name="A", kind="fact", answer=answer).answer == answer


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"kind": "document"}, "a document needs a form"),
        ({"kind": "evidence", "form": "original"}, "only a document can have a form"),
        ({"kind": "fact"}, "a fact needs an answer type"),
        ({"kind": "evidence", "answer": "yes_no"}, "only a fact can have an answer type"),
        ({"kind": "other"}, "Input should be"),
        ({"kind": "evidence", "id": "lower_case"}, "should match pattern"),
        ({"kind": "evidence", "name": "  "}, "at least 1 character"),
        ({"kind": "evidence", "colour": "red"}, "Extra inputs are not permitted"),
    ],
)
def test_invalid_items(changes: dict[str, Any], message: str):
    with rejects(message):
        Item.model_validate({"id": "ITEM_A", "name": "A"} | changes)


# Eligibility


@pytest.mark.parametrize(
    "test", [{"equals": True}, {"equals": False}, {"minimum": 0}, {"minimum": 5, "maximum": 5}]
)
def test_valid_eligibility(test: dict[str, Any]):
    EligibilityCondition.model_validate({"fact": "FACT_A"} | test)


@pytest.mark.parametrize(
    ("test", "message"),
    [
        ({}, "use either"),
        ({"equals": True, "minimum": 1}, "use either"),
        ({"minimum": 18, "maximum": 17}, "minimum 18 is above maximum 17"),
        ({"minimum": -1}, "greater than or equal to 0"),
        ({"minimum": 17.5}, "valid integer"),
        ({"minimum": True}, "valid integer"),
        ({"equals": 1}, "valid boolean"),
        ({"equals": "maybe"}, "valid boolean"),
        ({"above": 18}, "Extra inputs are not permitted"),
    ],
)
def test_invalid_eligibility(test: dict[str, Any], message: str):
    with rejects(message):
        EligibilityCondition.model_validate({"fact": "FACT_A"} | test)


def test_one_condition_per_fact():
    with rejects("more than one condition for: FACT_A"):
        rule(eligibility=[{"fact": "FACT_A", "minimum": 5}, {"fact": "FACT_A", "maximum": 9}])


# Requirements


def test_groups_express_and_of_or():
    groups = rule(
        requires=[
            {"purpose": "Proof of identity", "items": ["DOC_B", "DOC_C"]},
            {"items": ["EVIDENCE_A", "EVIDENCE_B", "EVIDENCE_C"], "at_least": 2},
        ]
    ).requires
    assert [(len(group.items), group.at_least) for group in groups] == [(2, 1), (3, 2)]


def test_one_item_may_fill_several_groups_by_default():
    parsed = rule(requires=[{"items": ["DOC_B"]}, {"items": ["DOC_B"]}])
    assert parsed.one_item_per_group is False


def test_one_item_per_group_needs_enough_different_items():
    with rejects("too few different items"):
        rule(one_item_per_group=True, requires=[{"items": ["DOC_B"]}, {"items": ["DOC_B"]}])


def test_one_item_per_group_finds_a_non_obvious_assignment():
    # The first group must give up B, and then C, before everything fits.
    groups = [{"items": ["B", "C"]}, {"items": ["B", "D"]}, {"items": ["B"]}]
    assert rule(one_item_per_group=True, requires=groups).one_item_per_group


@pytest.mark.parametrize(
    ("group", "message"),
    [
        ({"items": []}, "at least 1 item"),
        ({"items": ["DOC_B", "DOC_B"]}, "listed more than once: DOC_B"),
        ({"items": ["DOC_B"], "at_least": 2}, "asks for 2 items but the group lists only 1"),
        ({"items": ["DOC_B"], "at_least": 0}, "greater than or equal to 1"),
        ({"items": ["DOC_B"], "at_least": True}, "valid integer"),
        ({"items": "DOC_B"}, "valid tuple"),
        ({"at_least": 1}, "Field required"),
    ],
)
def test_invalid_groups(group: dict[str, Any], message: str):
    with rejects(message):
        RequirementGroup.model_validate(group)


def test_item_cannot_be_required_to_obtain_itself():
    with rejects("DOC_A cannot be required to obtain itself"):
        rule(requires=[{"items": ["DOC_B", "DOC_A"]}])


# Rules


@pytest.mark.parametrize(
    "field",
    ["id", "title", "obtains", "jurisdiction", "office", "requires", "status"]
    + ["fee", "duration", "visits"],
)
def test_mandatory_fields(field: str):
    data = deepcopy(VERIFIED)
    del data[field]
    with pytest.raises(ValidationError) as error:
        Rule.model_validate(data)
    assert ((field,), "missing") in [(e["loc"], e["type"]) for e in error.value.errors()]


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"id": "Has Spaces"}, "should match pattern"),
        ({"jurisdiction": "mumbai"}, "'national' or 'delhi'"),
        ({"fee": {"paise": -1, "basis": "estimate"}}, "greater than or equal to 0"),
        ({"fee": {"paise": 10.5, "basis": "estimate"}}, "valid integer"),
        ({"fee": {"paise": 10, "basis": "guess"}}, "'official' or 'estimate'"),
        ({"duration": {"days": -1, "basis": "estimate"}}, "greater than or equal to 0"),
        ({"duration": {"days": 0, "basis": "estimate"}}, "days: 0 and immediate: true belong"),
        ({"visits": {"count": -1, "basis": "estimate"}}, "greater than or equal to 0"),
        ({"visits": {"count": True, "basis": "estimate"}}, "valid integer"),
        ({"instructions": [""]}, "at least 1 character"),
        ({"status": "stale"}, "'draft', 'review_ready', 'verified' or 'rejected'"),
        ({"prerequisites": []}, "Extra inputs are not permitted"),
        ({"sources": [SOURCE | {"url": "not a url"}]}, "valid URL"),
        ({"sources": [SOURCE | {"wording": ""}]}, "at least 1 character"),
    ],
)
def test_invalid_rules(changes: dict[str, Any], message: str):
    with rejects(message):
        rule(**changes)


def test_free_online_route_is_valid():
    parsed = rule(
        fee={"paise": 0, "basis": "official"}, visits={"count": 0, "basis": "official"}, requires=[]
    )
    assert (parsed.fee.paise, parsed.visits.count, parsed.requires) == (0, 0, ())


def test_official_value_needs_a_source():
    with rejects("basis 'official' needs a source"):
        rule(DRAFT, sources=[])


# Verification


def test_draft_may_be_incomplete():
    estimate = {"days": 3, "basis": "estimate"}
    parsed = rule(
        DRAFT, sources=[], fee=None, duration=estimate, visits=None, open_questions=["Is it free?"]
    )
    assert parsed.fee is None and parsed.open_questions == ("Is it free?",)


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"sources": [], "fee": {"paise": 0, "basis": "estimate"}}, "at least one source"),
        ({"sources": [SOURCE, SOURCE | {"checked_on": None}]}, "checked_on for every source"),
        ({"verified_by": None}, "needs verified_by"),
        ({"fee": None}, "needs a value for: fee"),
        ({"duration": None, "visits": None}, "needs a value for: duration, visits"),
        ({"open_questions": ["Is it free?"]}, "cannot have open_questions"),
    ],
)
def test_verified_rule_needs_complete_evidence(changes: dict[str, Any], message: str):
    with rejects(message):
        rule(**changes)


@pytest.mark.parametrize(
    ("age", "expected"), [(0, "verified"), (90, "verified"), (91, "stale"), (4000, "stale")]
)
def test_verified_rule_becomes_stale(age: int, expected: str):
    source = SOURCE | {"checked_on": TODAY - timedelta(days=age)}
    assert effective_status(rule(sources=[source]), TODAY, 90) == expected


def test_oldest_source_decides_staleness():
    old = SOURCE | {"checked_on": TODAY - timedelta(days=91)}
    assert effective_status(rule(sources=[SOURCE, old]), TODAY, 90) is RuleStatus.STALE


def test_draft_is_never_verified_or_stale():
    old = SOURCE | {"checked_on": date(2000, 1, 1)}
    assert effective_status(rule(DRAFT, sources=[SOURCE]), TODAY, 90) is RuleStatus.DRAFT
    assert effective_status(rule(DRAFT, sources=[old]), TODAY, 90) is RuleStatus.DRAFT


# The advice of the research, which is never an approval

GRADE_A = {"recommendation": {"grade": "A", "reason": "Synthetic reason"}}
OFFICIAL_TIME = {
    **ready_source(supports=["result", "requires", "fee", "duration"]),
    "duration": {"days": 3, "basis": "official"},
}


def test_grade_a_needs_official_fee_and_time_and_nothing_open():
    advised = rule(READY, **OFFICIAL_TIME, **GRADE_A)
    assert effective_status(advised, TODAY, 90) is RuleStatus.REVIEW_READY
    with rejects("needs an official duration"):
        rule(READY, **GRADE_A)
    with rejects("cannot have review_notes"):
        rule(READY, **OFFICIAL_TIME, **GRADE_A, review_notes=["Is this right?"])
    with rejects("must be ready for review"):
        rule(DRAFT, **GRADE_A)


def test_grade_c_keeps_a_rule_a_draft():
    grade_c = {"recommendation": {"grade": "C", "reason": "Synthetic reason"}}
    assert rule(DRAFT, **grade_c).status == "draft"
    with rejects("must stay a draft"):
        rule(READY, **grade_c)
    with rejects("must stay a draft"):
        rule(**grade_c)
