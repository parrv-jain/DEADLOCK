"""Checks the model's answer. Only catalogue IDs, valid values and quotes that really occur in the
text get through. Whatever fails is reported to the user, never repaired."""

import re
import unicodedata
from dataclasses import dataclass, field
from enum import StrEnum

from pydantic import ValidationError

from app.engine.objectives import Objective
from app.extraction.output import ChoiceFinding, ItemStatus, ModelOutput, Place
from app.extraction.provider import Failure, ProviderError
from app.extraction.wording import Text, message
from app.rules.models import AnswerType
from app.schemas.extraction import Ambiguity, AmbiguityReason, IncidentType, Language
from app.schemas.responses import Catalogue, CatalogueItem

MAX_EXCERPT = 160
Answer = bool | int


@dataclass
class Findings:
    """What the text really says, by catalogue ID. Contradictions are still inside."""

    language: Language
    incident: tuple[IncidentType, str] | None = None
    place: tuple[Place, str] | None = None
    preference: tuple[Objective, str] | None = None
    items: dict[str, dict[ItemStatus, str]] = field(default_factory=dict)
    answers: dict[str, dict[Answer, str]] = field(default_factory=dict)
    goals: dict[str, str] = field(default_factory=dict)
    not_goals: list[str] = field(default_factory=list)
    ambiguities: list[Ambiguity] = field(default_factory=list)
    not_listed: list[str] = field(default_factory=list)
    left_out: int = 0


def read_output(raw: str) -> ModelOutput:
    try:
        return ModelOutput.model_validate_json(raw)
    except ValidationError as error:
        # Pydantic's message repeats the input, so only the places are kept.
        places = sorted({".".join(map(str, e["loc"][:1])) for e in error.errors()})
        raise ProviderError(Failure.INVALID_OUTPUT, f"at {places}"[:200]) from None


def check_output(output: ModelOutput, catalogue: Catalogue, text: str) -> Findings:
    return _Checker(output, catalogue, text).run()


class _Checker:
    def __init__(self, output: ModelOutput, catalogue: Catalogue, text: str) -> None:
        self.output = output
        self.text = _comparable(text)
        self.things = {i.id: i for i in [*catalogue.documents, *catalogue.evidence]}
        self.questions = {i.id: i for i in catalogue.questions}
        self.possible_goals = {
            i.id: i for i in [*catalogue.documents, *catalogue.benefits] if i.is_goal
        }
        self.found = Findings(output.language)

    def run(self) -> Findings:
        self._choices()
        self._items()
        self._answers()
        self._goals()
        self._unclear()
        for quote in dict.fromkeys(self.output.not_listed):
            if excerpt := self._excerpt(quote):
                self.found.not_listed.append(excerpt)
        return self.found

    def _choices(self) -> None:
        self.found.incident = self._choice(self.output.incident, IncidentType)
        self.found.place = self._choice(self.output.place, Place)
        self.found.preference = self._choice(self.output.preference, Objective)

    def _choice[T: StrEnum](self, finding: ChoiceFinding, values: type[T]) -> tuple[T, str] | None:
        if finding.value not in set(values):
            return None
        excerpt = self._excerpt(finding.quote)
        if excerpt is None:
            self.found.left_out += 1
            return None
        return values(finding.value), excerpt

    def _items(self) -> None:
        for finding in self.output.items:
            item = self.things.get(finding.id)
            if item is None:
                self.found.left_out += 1
            elif (excerpt := self._excerpt(finding.quote)) is None:
                self._doubt(AmbiguityReason.NO_EXCERPT, Text.NO_EXCERPT, item)
            else:
                self.found.items.setdefault(item.id, {}).setdefault(finding.status, excerpt)
                if finding.status is ItemStatus.UNSURE:
                    self._doubt(AmbiguityReason.UNSURE, Text.UNSURE, item, excerpt)

    def _answers(self) -> None:
        for finding in self.output.answers:
            question = self.questions.get(finding.id)
            if question is None:
                self.found.left_out += 1
                continue
            excerpt = self._excerpt(finding.quote)
            if excerpt is None:
                self._doubt(AmbiguityReason.NO_EXCERPT, Text.NO_EXCERPT, question)
                continue
            if finding.answer.strip().lower() == "unsure":
                self._doubt(AmbiguityReason.UNSURE, Text.UNSURE, question, excerpt)
                continue
            value = _parse(finding.answer, question.answer)
            if value is None:
                self.found.left_out += 1
            elif question.answer is AnswerType.NUMBER and not _number_fits(value, excerpt):
                self._doubt(AmbiguityReason.NUMBER_DIFFERS, Text.NUMBER_DIFFERS, question, excerpt)
            else:
                self.found.answers.setdefault(question.id, {}).setdefault(value, excerpt)

    def _goals(self) -> None:
        for finding in self.output.goals:
            excerpt = self._excerpt(finding.quote)
            if finding.id in self.possible_goals and excerpt:
                self.found.goals.setdefault(finding.id, excerpt)
            elif finding.id in self.possible_goals:
                goal = self.possible_goals[finding.id]
                self._doubt(AmbiguityReason.NO_EXCERPT, Text.NO_EXCERPT, goal)
            elif finding.id in self.things:
                self.found.not_goals.append(finding.id)
            else:
                self.found.left_out += 1

    def _unclear(self) -> None:
        for finding in self.output.unclear:
            excerpt = self._excerpt(finding.quote)
            ids = dict.fromkeys(finding.possible_ids)
            settled = self.found.items.keys() | self.found.answers.keys()
            items = [i for i in ids if i in self.things and i not in settled]
            facts = [i for i in ids if i in self.questions and i not in settled]
            if excerpt is None:
                self.found.left_out += 1
            elif items or facts:
                self._add(AmbiguityReason.UNCLEAR, Text.UNCLEAR, excerpt, items, facts)
            elif not ids:
                self._add(AmbiguityReason.UNCLEAR, Text.UNCLEAR_OPEN, excerpt, [], [])

    def _doubt(
        self,
        reason: AmbiguityReason,
        text: Text,
        item: CatalogueItem,
        excerpt: str | None = None,
    ) -> None:
        is_fact = item.id in self.questions
        items = [item.id] if item.id in self.things else []
        self._add(reason, text, excerpt, items, [item.id] if is_fact else [], name=item.name)

    def _add(
        self,
        reason: AmbiguityReason,
        text: Text,
        excerpt: str | None,
        items: list[str],
        facts: list[str],
        **values: str,
    ) -> None:
        entry = Ambiguity(
            reason=reason,
            message=message(text, self.found.language, **values),
            excerpt=excerpt,
            items=items,
            facts=facts,
        )
        if entry not in self.found.ambiguities:
            self.found.ambiguities.append(entry)

    def _excerpt(self, quote: str) -> str | None:
        """The quote, if all of it occurs in the text. Models sometimes skip words with dots."""
        pieces = [_comparable(piece) for piece in re.split(r"\.{3}|…", quote)]
        pieces = [piece for piece in pieces if piece]
        if not pieces or any(piece not in self.text for piece in pieces):
            return None
        shown = " ".join(quote.split())
        return shown if len(shown) <= MAX_EXCERPT else shown[: MAX_EXCERPT - 1].rstrip() + "…"


def _comparable(text: str) -> str:
    """Ignores case, spacing and punctuation at the ends, but no letters."""
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split()).strip(" .,;:!?\"'“”।")


def _parse(answer: str, kind: AnswerType | None) -> Answer | None:
    answer = answer.strip().lower()
    if kind is AnswerType.YES_NO:
        return {"yes": True, "no": False}.get(answer)
    # Three digits at most, like `NumberAnswer`, so no ID number fits.
    return int(answer) if re.fullmatch(r"\d{1,3}", answer) else None


def _number_fits(value: int, excerpt: str) -> bool:
    """Numbers written as words cannot be checked. The user sees the words beside the number."""
    written = [int(number) for number in re.findall(r"\d+", excerpt)]
    return not written or value in written
