"""Applications that are under way.

What is left of one is itself a route: it needs nothing more, and costs the days, fee and visits
that remain. Planning uses that route in place of the original. Two things follow without any
further rule: nothing is counted twice, and an application under way can never be part of a circle,
because no arrow leads into it.

An unknown remaining time counts 0 days, the least it can be, and the route is listed as open-ended
so that no plan presents its dates as an answer.
"""

from collections.abc import Collection, Mapping

from app.engine.case import Case, Ongoing
from app.engine.eligibility import Exclusion, why_excluded
from app.engine.reachability import requirements_met
from app.rules.models import Duration, Fee, Rule, RuleSet, Visits


def unsupported(rule_set: RuleSet, case: Case) -> frozenset[str]:
    """Applications under way although something they require is not held.

    Possible after an answer or a rule was changed. They stay on record, but no plan starts them
    again or relies on them.
    """
    held = case.available_at_start
    rules = [rule_set.rules[ongoing.route] for ongoing in case.in_progress]
    return frozenset(rule.id for rule in rules if not requirements_met(rule, held))


def dependable(
    rule_set: RuleSet, case: Case, exclusions: Mapping[str, Exclusion | None]
) -> dict[str, Ongoing]:
    """By document: the applications whose result a plan may wait for.

    `exclusions` says for every rule why it may not be used, for example because it is no longer
    verified. That holds for an application under way as well.
    """
    held = case.available_at_start
    return {
        rule_set.rules[ongoing.route].obtains: ongoing
        for ongoing in case.in_progress
        if exclusions[ongoing.route] is None and rule_set.rules[ongoing.route].obtains not in held
    }


def what_is_left(rule: Rule, ongoing: Ongoing) -> Rule:
    fee, visits = rule.fee, rule.visits
    if fee is not None and ongoing.fee_paid:
        fee = Fee(paise=0, basis=fee.basis)
    if visits is not None:
        count = max(0, visits.count - ongoing.visits_done)
        visits = Visits(count=count, basis=visits.basis)
    # Not validated: 0 days would claim an immediate result. Here it means "possibly today".
    duration = Duration.model_construct(
        days=ongoing.days_left or 0, immediate=False, post=None, basis="estimate", note=None
    )
    return rule.model_copy(
        update={"requires": (), "fee": fee, "visits": visits, "duration": duration}
    )


def why_not_startable(
    rule: Rule, case: Case, rule_set: RuleSet, *, is_verified: bool
) -> str | None:
    """None if the person can hand in this application now. The office may still refuse it."""
    for ongoing in case.in_progress:
        if ongoing.route == rule.id:
            return f"{rule.id} is already in progress"
        if rule_set.rules[ongoing.route].obtains == rule.obtains:
            return (
                f"{ongoing.route} is in progress for the same document; stop it or report its "
                "result first"
            )
    if rule.obtains in case.held:
        return f"{rule.obtains} is already held"
    match why_excluded(rule, case, is_verified):
        case None:
            pass
        case Exclusion.REFUSED:
            return f"{rule.id} was refused"
        case Exclusion.UNVERIFIED:
            return f"{rule.id} is not verified, so it is only a lead"
        case Exclusion.ELIGIBILITY_UNKNOWN:
            return f"a question that decides whether {rule.id} applies is not answered"
        case Exclusion.NOT_ELIGIBLE | Exclusion.OTHER_JURISDICTION:
            return f"{rule.id} does not apply to this person"
    if not requirements_met(rule, case.available_at_start):
        return f"{rule.id} needs something that is not there yet"
    return None


def open_ended(routes: Collection[str], case: Case) -> frozenset[str]:
    """Those of the routes that are under way for an unknown time."""
    return frozenset(o.route for o in case.in_progress if o.days_left is None) & set(routes)
