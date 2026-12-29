"""What the engine is told about one person."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from app.rules.models import AnswerType, Dataset, ItemKind, Jurisdiction, RuleSet


class Mode(StrEnum):
    VERIFIED = "verified"  # Real rules only.
    DEMO = "demo"  # Synthetic rules only.


DATASET_OF_MODE = {Mode.VERIFIED: Dataset.OFFICIAL, Mode.DEMO: Dataset.SYNTHETIC}


@dataclass(frozen=True)
class Ongoing:
    """An application that was handed in and has no result yet. Its document is not held."""

    route: str
    days_left: int | None = None  # None: nobody knows. Never read as 0, and never as finished.
    fee_paid: bool = False
    visits_done: int = 0


@dataclass(frozen=True)
class Case:
    held: frozenset[str] = frozenset()
    goals: frozenset[str] = frozenset()
    # Confirmed answers only. A fact that is missing here is unknown, never assumed.
    facts: Mapping[str, bool | int] = field(default_factory=dict)
    jurisdiction: Jurisdiction = Jurisdiction.DELHI
    unavailable_rules: frozenset[str] = frozenset()  # Refused or rejected for this person.
    in_progress: tuple[Ongoing, ...] = ()  # At most one for each document.

    @property
    def available_at_start(self) -> frozenset[str]:
        """Items held, plus yes/no facts with a confirmed yes, since those may be requirements."""
        return self.held | {fact for fact, value in self.facts.items() if value is True}


class CaseError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        self.problems = problems
        super().__init__("; ".join(problems))


def check_case(case: Case, rule_set: RuleSet, mode: Mode) -> None:
    """Reject input the engine would otherwise ignore or misread. Raises CaseError."""
    problems = []
    if rule_set.dataset is not DATASET_OF_MODE[mode]:
        problems.append(f"{mode} mode cannot use the {rule_set.dataset} dataset")

    for field_name, item_ids in (("held", case.held), ("goals", case.goals)):
        for item_id in sorted(item_ids):
            item = rule_set.items.get(item_id)
            if item is None:
                problems.append(f"{field_name}: unknown item {item_id}")
            elif item.kind is ItemKind.FACT:
                problems.append(f"{field_name}: {item_id} is a fact; answer it under 'facts'")

    for fact_id, value in sorted(case.facts.items()):
        item = rule_set.items.get(fact_id)
        if item is None or item.kind is not ItemKind.FACT:
            problems.append(f"facts: {fact_id} is not a known fact")
        elif item.answer is AnswerType.YES_NO and not isinstance(value, bool):
            problems.append(f"facts: {fact_id} needs true or false")
        elif item.answer is AnswerType.NUMBER and (isinstance(value, bool) or value < 0):
            problems.append(f"facts: {fact_id} needs a whole number of at least 0")

    for rule_id in sorted(case.unavailable_rules - rule_set.rules.keys()):
        problems.append(f"unavailable_rules: unknown rule {rule_id}")
    problems += _check_progress(case, rule_set)
    if problems:
        raise CaseError(problems)


def _check_progress(case: Case, rule_set: RuleSet) -> list[str]:
    problems = []
    applied_for: dict[str, str] = {}
    for ongoing in case.in_progress:
        rule = rule_set.rules.get(ongoing.route)
        if rule is None:
            problems.append(f"in_progress: unknown rule {ongoing.route}")
            continue
        if ongoing.route in case.unavailable_rules:
            problems.append(f"in_progress: {ongoing.route} was refused, so it is not in progress")
        if rule.obtains in applied_for:
            problems.append(
                f"in_progress: {applied_for[rule.obtains]} and {ongoing.route} both obtain "
                f"{rule.obtains}; only one application for a document can be followed at a time"
            )
        applied_for[rule.obtains] = ongoing.route
        if ongoing.visits_done < 0 or (ongoing.days_left is not None and ongoing.days_left < 0):
            problems.append(f"in_progress: {ongoing.route} has a negative number")
    return problems
