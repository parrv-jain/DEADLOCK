"""The rule file format. Field order matters: a validator can only see the fields above it."""

from collections.abc import Container
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    ValidationInfo,
    field_validator,
    model_validator,
)

ItemId = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]*$")]
RuleId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
Text = Annotated[str, Field(min_length=1)]
# Strict, because YAML `yes` would otherwise be read as the number 1.
WholeNumber = Annotated[int, Field(strict=True, ge=0)]
PositiveNumber = Annotated[int, Field(strict=True, ge=1)]
Basis = Literal["official", "estimate"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class Dataset(StrEnum):
    """Every file declares one. The two are never loaded together."""

    OFFICIAL = "official"
    SYNTHETIC = "synthetic"


class ItemKind(StrEnum):
    DOCUMENT = "document"
    EVIDENCE = "evidence"
    FACT = "fact"
    BENEFIT = "benefit"  # A goal that is not a document, such as disaster relief.


class AnswerType(StrEnum):
    YES_NO = "yes_no"
    NUMBER = "number"


class DocumentForm(StrEnum):
    ORIGINAL = "original"
    PHOTOCOPY = "photocopy"
    DIGITAL_COPY = "digital_copy"


class Jurisdiction(StrEnum):
    NATIONAL = "national"
    DELHI = "delhi"


class RuleStatus(StrEnum):
    DRAFT = "draft"
    VERIFIED = "verified"
    STALE = "stale"


class Item(_Model):
    id: ItemId
    name: Text
    description: Text | None = None
    kind: ItemKind
    form: DocumentForm | None = Field(default=None, validate_default=True)
    answer: AnswerType | None = Field(default=None, validate_default=True)

    @field_validator("form")
    @classmethod
    def _form_matches_kind(
        cls, form: DocumentForm | None, info: ValidationInfo
    ) -> DocumentForm | None:
        if "kind" in info.data:
            is_document = info.data["kind"] is ItemKind.DOCUMENT
            if is_document and form is None:
                raise ValueError("a document needs a form: original, photocopy or digital_copy")
            if not is_document and form is not None:
                raise ValueError("only a document can have a form")
        return form

    @field_validator("answer")
    @classmethod
    def _answer_matches_kind(
        cls, answer: AnswerType | None, info: ValidationInfo
    ) -> AnswerType | None:
        if "kind" in info.data:
            is_fact = info.data["kind"] is ItemKind.FACT
            if is_fact and answer is None:
                raise ValueError("a fact needs an answer type: yes_no or number")
            if not is_fact and answer is not None:
                raise ValueError("only a fact can have an answer type")
        return answer


class EligibilityCondition(_Model):
    """Who a route is for. Use `equals` for a yes/no fact, or `minimum`/`maximum` for a number."""

    fact: ItemId
    equals: bool | None = Field(default=None, strict=True)
    minimum: WholeNumber | None = None
    maximum: WholeNumber | None = None

    @model_validator(mode="after")
    def _one_kind_of_test(self) -> Self:
        has_range = self.minimum is not None or self.maximum is not None
        if (self.equals is not None) == has_range:
            raise ValueError("use either 'equals', or 'minimum' and/or 'maximum'")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError(f"minimum {self.minimum} is above maximum {self.maximum}")
        return self

    @property
    def answer_type(self) -> AnswerType:
        return AnswerType.NUMBER if self.equals is None else AnswerType.YES_NO


class RequirementGroup(_Model):
    """At least `at_least` of `items`."""

    purpose: Text | None = None  # For example "Proof of address".
    items: tuple[ItemId, ...] = Field(min_length=1)
    at_least: PositiveNumber = 1

    @field_validator("items")
    @classmethod
    def _no_repeats(cls, items: tuple[str, ...]) -> tuple[str, ...]:
        repeated = sorted({item for item in items if items.count(item) > 1})
        if repeated:
            raise ValueError(f"listed more than once: {', '.join(repeated)}")
        return items

    @field_validator("at_least")
    @classmethod
    def _possible(cls, at_least: int, info: ValidationInfo) -> int:
        items = info.data.get("items")
        if items is not None and at_least > len(items):
            raise ValueError(f"asks for {at_least} items but the group lists only {len(items)}")
        return at_least


class Source(_Model):
    url: HttpUrl
    title: Text
    wording: Text  # The relevant passage, copied from the page.
    checked_on: date | None = None


class Fee(_Model):
    paise: WholeNumber
    basis: Basis


class Duration(_Model):
    days: PositiveNumber  # At least 1, so that two steps can never support each other.
    basis: Basis


class Visits(_Model):
    count: WholeNumber
    basis: Basis


class Rule(_Model):
    """One official way (route) to obtain one item. All `requires` groups must be met."""

    id: RuleId
    title: Text
    obtains: ItemId
    jurisdiction: Jurisdiction
    office: Text
    eligibility: tuple[EligibilityCondition, ...] = ()  # All must hold.
    one_item_per_group: bool = Field(default=False, strict=True)
    requires: tuple[RequirementGroup, ...]  # No default: "needs nothing" must be written as [].
    sources: tuple[Source, ...] = ()
    # No defaults: an unknown value must be written as null, and only a draft may have one.
    fee: Fee | None
    duration: Duration | None
    visits: Visits | None
    instructions: tuple[Text, ...] = ()
    limitations: tuple[Text, ...] = ()
    open_questions: tuple[Text, ...] = ()  # What the source leaves unclear. Blocks verification.
    verified_by: Text | None = None
    status: Literal["draft", "verified"]  # `stale` is worked out from dates, never written.

    @field_validator("eligibility")
    @classmethod
    def _one_condition_per_fact(
        cls, conditions: tuple[EligibilityCondition, ...]
    ) -> tuple[EligibilityCondition, ...]:
        facts = [condition.fact for condition in conditions]
        repeated = sorted({fact for fact in facts if facts.count(fact) > 1})
        if repeated:
            raise ValueError(f"more than one condition for: {', '.join(repeated)}")
        return conditions

    @field_validator("requires")
    @classmethod
    def _satisfiable(
        cls, groups: tuple[RequirementGroup, ...], info: ValidationInfo
    ) -> tuple[RequirementGroup, ...]:
        obtains = info.data.get("obtains")
        if any(obtains in group.items for group in groups):
            raise ValueError(f"{obtains} cannot be required to obtain itself")
        if info.data.get("one_item_per_group") and not can_fill_with_distinct_items(groups):
            raise ValueError("too few different items to fill every group using each item once")
        return groups

    @field_validator("fee", "duration", "visits")
    @classmethod
    def _official_needs_source[T: Fee | Duration | Visits | None](
        cls, value: T, info: ValidationInfo
    ) -> T:
        if value is not None and value.basis == "official" and info.data.get("sources") == ():
            raise ValueError("basis 'official' needs a source; otherwise use 'estimate'")
        return value

    @field_validator("status")
    @classmethod
    def _verified_needs_evidence(cls, status: str, info: ValidationInfo) -> str:
        # A missing key means that field already failed and has its own error.
        if status == "verified":
            sources = info.data.get("sources")
            if sources == ():
                raise ValueError("a verified rule needs at least one source")
            if sources and any(source.checked_on is None for source in sources):
                raise ValueError("a verified rule needs checked_on for every source")
            if "verified_by" in info.data and info.data["verified_by"] is None:
                raise ValueError("a verified rule needs verified_by, the person who checked it")
            unknown = [
                name
                for name in ("fee", "duration", "visits")
                if name in info.data and info.data[name] is None
            ]
            if unknown:
                raise ValueError(f"a verified rule needs a value for: {', '.join(unknown)}")
            if info.data.get("open_questions"):
                raise ValueError("a verified rule cannot have open_questions; resolve them first")
        return status


def effective_status(rule: Rule, today: date, max_age_days: int) -> RuleStatus:
    """Status to use for planning. The least recently checked source decides staleness."""
    if rule.status == "draft":
        return RuleStatus.DRAFT
    oldest = min(source.checked_on for source in rule.sources if source.checked_on)
    return RuleStatus.STALE if (today - oldest).days > max_age_days else RuleStatus.VERIFIED


@dataclass(frozen=True)
class RuleSet:
    dataset: Dataset
    items: dict[str, Item]
    rules: dict[str, Rule]


def verified_rules(rule_set: RuleSet, today: date, max_age_days: int) -> dict[str, Rule]:
    """The only rules a guaranteed plan may use. Planning must get its rules from here."""
    return {
        rule_id: rule
        for rule_id, rule in rule_set.rules.items()
        if effective_status(rule, today, max_age_days) is RuleStatus.VERIFIED
    }


def can_fill_with_distinct_items(
    groups: tuple[RequirementGroup, ...], available: Container[str] | None = None
) -> bool:
    """Whether every group can be filled without using any item twice."""
    return assign_distinct_items(groups, available) is not None


def assign_distinct_items(
    groups: tuple[RequirementGroup, ...], available: Container[str] | None = None
) -> tuple[tuple[str, ...], ...] | None:
    """The items to hand over for each group, using each item once. None if that is impossible.

    Bipartite matching between the slots to fill and the items that can fill them. `available`
    limits which items may be used. None means every listed item.
    """
    slots = [
        [item for item in group.items if available is None or item in available]
        for group in groups
        for _ in range(group.at_least)
    ]
    slot_of: dict[str, int] = {}

    def place(slot: int, tried: set[str]) -> bool:
        for item in slots[slot]:
            if item in tried:
                continue
            tried.add(item)
            if item not in slot_of or place(slot_of[item], tried):
                slot_of[item] = slot
                return True
        return False

    if not all(place(slot, set()) for slot in range(len(slots))):
        return None
    group_of_slot = [index for index, group in enumerate(groups) for _ in range(group.at_least)]
    chosen: list[list[str]] = [[] for _ in groups]
    for item in sorted(slot_of):
        chosen[group_of_slot[slot_of[item]]].append(item)
    return tuple(tuple(items) for items in chosen)
