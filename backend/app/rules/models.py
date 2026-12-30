"""The rule file format. Field order matters: a validator can only see the fields above it."""

from collections.abc import Container, Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Annotated, Any, Literal, Self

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
    DRAFT = "draft"  # Something is unknown or unclear.
    REVIEW_READY = "review_ready"  # Complete, but no person has compared it with its sources.
    VERIFIED = "verified"  # A person has. The only status that planning accepts.
    STALE = "stale"  # Worked out from dates, never written in a file.
    REJECTED = "rejected"  # Checked and found not to be a route. Kept so nobody adds it again.


class ApplyBy(StrEnum):
    ONLINE = "online"
    PHONE = "phone"
    POST = "post"
    IN_PERSON = "in_person"


class Supports(StrEnum):
    """What a source is evidence for."""

    RESULT = "result"  # That this route gives the item.
    ELIGIBILITY = "eligibility"
    REQUIRES = "requires"
    FEE = "fee"
    DURATION = "duration"
    VISITS = "visits"
    PROCEDURE = "procedure"


class ApplicationPage(StrEnum):
    """What a person finds at `application_url`. An information page is never called a form."""

    FORM = "form"  # The page of the service itself.
    PORTAL = "portal"  # The start page of the official site. The service is found from there.
    INFORMATION = "information"  # Explains how to apply. Nothing can be handed in there.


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
    authority: Text | None = None  # Who publishes it.
    section: Text | None = None  # Where on the page, for example "Question 12" or "page 9".
    supports: tuple[Supports, ...] = ()
    published_on: date | None = None  # As stated by the source. None if it gives no date.
    accessed_on: date | None = None  # When the research read it. This is not a verification.
    checked_on: date | None = None  # When a person compared the rule with it.


class Fee(_Model):
    paise: WholeNumber  # What a plan counts. For a range, the most that the source states.
    lowest_paise: WholeNumber | None = None  # Only if the fee varies.
    basis: Basis
    note: Text | None = None  # What the fee depends on, or how an estimate was made.

    @model_validator(mode="after")
    def _range_goes_up(self) -> Self:
        if self.lowest_paise is not None and self.lowest_paise >= self.paise:
            raise ValueError("lowest_paise must be below paise, the highest fee")
        return self


class PostalTime(StrEnum):
    """How delivery by post relates to the stated days."""

    INCLUDED = "included"  # The days run until the post has arrived.
    EXTRA = "extra"  # The days end when it is posted. Nobody says how long the post takes.


class Duration(_Model):
    """Calendar days until the person has the result. An unknown time is null, never 0.

    0 days means that the result comes on the day of the application. It is a statement about the
    calendar, not a promise of seconds, and it needs an official source that says so.
    """

    days: WholeNumber
    immediate: bool = Field(default=False, strict=True)
    post: PostalTime | None = None  # Only if the source says that the result comes by post.
    basis: Basis
    note: Text | None = None

    @model_validator(mode="after")
    def _only_immediate_takes_no_days(self) -> Self:
        if self.immediate != (self.days == 0):
            raise ValueError(
                "days: 0 and immediate: true belong together; if the time is not known, "
                "the duration is null"
            )
        if self.immediate and self.basis != "official":
            raise ValueError("an immediate result needs an official source, not an estimate")
        if self.immediate and self.post is not None:
            raise ValueError("a result that comes by post is not immediate")
        return self


class Visits(_Model):
    count: WholeNumber
    basis: Basis
    note: Text | None = None


class Recommendation(_Model):
    """What the research advises the person who verifies. It is not an approval."""

    # A: ready for approval, nothing material is open. B: needs a further official confirmation.
    # C: cannot be approved at present.
    grade: Literal["A", "B", "C"]
    reason: Text


class Rule(_Model):
    """One official way (route) to obtain one item. All `requires` groups must be met."""

    id: RuleId
    title: Text
    obtains: ItemId
    jurisdiction: Jurisdiction
    office: Text
    apply_by: tuple[ApplyBy, ...] = ()  # Any of these ways works.
    application_url: HttpUrl | None = None  # Where to apply, or where that is explained.
    application_page: ApplicationPage | None = Field(default=None, validate_default=True)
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
    conflicts: tuple[Text, ...] = ()  # Where official sources disagree, and what the rule follows.
    review_notes: tuple[Text, ...] = ()  # Readings of the source that the reviewer should confirm.
    open_questions: tuple[Text, ...] = ()  # What the source leaves unclear. Blocks verification.
    recommendation: Recommendation | None = None
    verified_by: Text | None = None
    status_reason: Text | None = None  # Why a rule was rejected.
    status: Literal["draft", "review_ready", "verified", "rejected"]

    @field_validator("application_page")
    @classmethod
    def _page_belongs_to_url(
        cls, page: ApplicationPage | None, info: ValidationInfo
    ) -> ApplicationPage | None:
        if "application_url" in info.data and (info.data["application_url"] is None) != (
            page is None
        ):
            raise ValueError(
                "application_url and application_page belong together: say whether the address is "
                "a form, a portal or information"
            )
        return page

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
    def _status_needs_evidence(cls, status: str, info: ValidationInfo) -> str:
        # A missing key means that field already failed and has its own error.
        sources = info.data.get("sources")
        by_a_person = info.data.get("verified_by") or any(s.checked_on for s in sources or ())
        if status == "verified":
            if sources == ():
                raise ValueError("a verified rule needs at least one source")
            if sources and any(source.checked_on is None for source in sources):
                raise ValueError("a verified rule needs checked_on for every source")
            if "verified_by" in info.data and info.data["verified_by"] is None:
                raise ValueError("a verified rule needs verified_by, the person who checked it")
        elif status == "review_ready":
            if by_a_person:
                raise ValueError(
                    "verified_by and checked_on record a person's check; once every source is "
                    "checked, the status is 'verified'"
                )
            if gaps := evidence_gaps(info.data):
                raise ValueError(f"not ready for review: {'; '.join(gaps)}")
        if status in ("verified", "review_ready"):
            unknown = [name for name in METRICS if name in info.data and info.data[name] is None]
            if unknown:
                raise ValueError(f"a {status} rule needs a value for: {', '.join(unknown)}")
            if info.data.get("open_questions"):
                raise ValueError(f"a {status} rule cannot have open_questions; resolve them first")
            duration = info.data.get("duration")
            if duration is not None and duration.post is PostalTime.EXTRA:
                raise ValueError(f"a {status} rule needs a duration that includes the post")
        if "status_reason" in info.data:
            has_reason = info.data["status_reason"] is not None
            if has_reason != (status == "rejected"):
                raise ValueError("status_reason belongs to a rejected rule, which must have one")
        if status == "rejected" and sources == ():
            raise ValueError("a rejected rule needs the source that rules it out")
        if advice := info.data.get("recommendation"):
            _check_recommendation(advice.grade, status, info.data)
        return status


def _check_recommendation(grade: str, status: str, values: Mapping[str, Any]) -> None:
    if grade != "A":
        if grade == "C" and status not in ("draft", "rejected"):
            raise ValueError("a rule with grade C cannot be approved, so it must stay a draft")
        return
    if status not in ("review_ready", "verified"):
        raise ValueError("a rule with grade A must be ready for review")
    if values.get("review_notes"):
        raise ValueError("a rule with grade A cannot have review_notes; they are still open")
    for name in ("fee", "duration"):
        if (value := values.get(name)) is not None and value.basis != "official":
            raise ValueError(f"a rule with grade A needs an official {name}, not an estimate")


METRICS = ("fee", "duration", "visits")


def evidence_gaps(values: Mapping[str, Any]) -> list[str]:
    """What a reviewer would miss when comparing this rule with its sources.

    `values` are the fields of a rule. Fields that failed their own validation are left out.
    """
    sources: tuple[Source, ...] = values.get("sources", ())
    supported = {field for source in sources for field in source.supports}
    gaps = []
    if not sources:
        gaps.append("no source")
    if any(source.accessed_on is None for source in sources):
        gaps.append("accessed_on is missing for a source")
    if not values.get("apply_by"):
        gaps.append("apply_by is missing")
    needed = [Supports.RESULT, Supports.REQUIRES]
    if values.get("eligibility"):
        needed.append(Supports.ELIGIBILITY)
    for name in METRICS:
        value = values.get(name)
        if value is not None and value.basis == "official":
            needed.append(Supports(name))
        elif value is not None and value.note is None:
            gaps.append(f"{name} is an estimate without a note on how it was made")
    unsupported = [field for field in needed if field not in supported]
    if sources and unsupported:
        gaps.append(f"no source supports: {', '.join(unsupported)}")
    return gaps


def effective_status(rule: Rule, today: date, max_age_days: int) -> RuleStatus:
    """Status to use for planning. The least recently checked source decides staleness."""
    if rule.status != "verified":
        return RuleStatus(rule.status)
    oldest = min(source.checked_on for source in rule.sources if source.checked_on)
    return RuleStatus.STALE if (today - oldest).days > max_age_days else RuleStatus.VERIFIED


@dataclass(frozen=True)
class RuleSet:
    dataset: Dataset
    items: dict[str, Item]
    rules: dict[str, Rule]
    # Kept apart from `rules`, so that no part of the planner can ever offer one, even as a lead.
    rejected: dict[str, Rule] = field(default_factory=dict)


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
