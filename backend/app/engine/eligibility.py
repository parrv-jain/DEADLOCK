"""Which routes this person may use, and why the others are left out."""

from collections.abc import Mapping
from enum import StrEnum

from app.engine.case import Case
from app.rules.models import EligibilityCondition, Jurisdiction, Rule


class Answer(StrEnum):
    MET = "met"
    UNMET = "unmet"
    UNKNOWN = "unknown"


class Exclusion(StrEnum):
    OTHER_JURISDICTION = "other_jurisdiction"
    NOT_ELIGIBLE = "not_eligible"
    REFUSED = "refused"
    UNVERIFIED = "unverified"
    ELIGIBILITY_UNKNOWN = "eligibility_unknown"
    # Already handed in, although something it requires is not held. Starting it again would be
    # wrong, and so would waiting for it.
    UNSUPPORTED_APPLICATION = "unsupported_application"


def check_condition(condition: EligibilityCondition, facts: Mapping[str, bool | int]) -> Answer:
    if condition.fact not in facts:
        return Answer.UNKNOWN
    value = facts[condition.fact]
    if condition.equals is not None:
        met = value == condition.equals
    else:
        above = condition.minimum is None or value >= condition.minimum
        below = condition.maximum is None or value <= condition.maximum
        met = above and below
    return Answer.MET if met else Answer.UNMET


def why_excluded(rule: Rule, case: Case, is_verified: bool) -> Exclusion | None:
    """None if the route may be used.

    "Not for this person" comes first, so an unverified route is only ever shown as a lead to
    someone it could apply to.
    """
    if rule.jurisdiction not in (Jurisdiction.NATIONAL, case.jurisdiction):
        return Exclusion.OTHER_JURISDICTION
    answers = {check_condition(condition, case.facts) for condition in rule.eligibility}
    if Answer.UNMET in answers:
        return Exclusion.NOT_ELIGIBLE
    if rule.id in case.unavailable_rules:
        return Exclusion.REFUSED
    if not is_verified:
        return Exclusion.UNVERIFIED
    if Answer.UNKNOWN in answers:
        return Exclusion.ELIGIBILITY_UNKNOWN
    return None
