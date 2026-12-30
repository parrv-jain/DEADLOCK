"""Compares the findings with each other and with what the user confirmed, and shapes the reply.

Plain comparisons only. Nothing here changes the case, and a conflict is never settled here.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from app.extraction.output import ItemStatus, Place
from app.extraction.validation import Answer, Findings
from app.extraction.wording import Text, message, translated_question
from app.rules.models import DocumentForm, Jurisdiction
from app.schemas.case import CaseState
from app.schemas.extraction import (
    ClarificationQuestion,
    Contradiction,
    ContradictionReason,
    ExtractionWarning,
    ExtractionWarningCode,
    ExtractResponse,
    FactSuggestion,
    GoalBasis,
    GoalSuggestion,
    IncidentSuggestion,
    ItemMention,
    ItemSuggestion,
    JurisdictionSuggestion,
    Language,
    PreferenceSuggestion,
)
from app.schemas.responses import Catalogue

# "No" to the question cannot be true for someone who has, or had, one of these. This is only
# used to ask again. It never answers the question.
NEEDS_YES = {
    "ENROLLED_FOR_AADHAAR": (
        "AADHAAR_CARD",
        "E_AADHAAR",
        "AADHAAR_CENTRE_PRINTOUT",
        "AADHAAR_CARD_COPY",
        "AADHAAR_NUMBER_KNOWN",
        "AADHAAR_ENROLMENT_ID",
    ),
    "HAS_PAN": ("PAN_CARD", "E_PAN", "PAN_CARD_COPY", "PAN_NUMBER_KNOWN"),
    "BIRTH_REGISTERED": ("BIRTH_CERTIFICATE", "BIRTH_CERTIFICATE_COPY"),
    "EX_BIRTH_REGISTERED": ("EX_BIRTH_RECORD",),
}
MAX_NAMED = 8


def suggest(
    found: Findings,
    case: CaseState,
    catalogue: Catalogue,
    facts_for_goals: Mapping[str, set[str]],
    removed: int,
) -> ExtractResponse:
    """`facts_for_goals` names the questions that the routes to each goal ask directly."""
    return _Suggester(found, case, catalogue, facts_for_goals, removed).run()


@dataclass
class _Suggester:
    found: Findings
    case: CaseState
    catalogue: Catalogue
    facts_for_goals: Mapping[str, set[str]]
    removed: int
    items: dict[str, ItemSuggestion] = field(default_factory=dict)
    facts: dict[str, FactSuggestion] = field(default_factory=dict)
    goals: dict[str, GoalSuggestion] = field(default_factory=dict)
    contradictions: list[Contradiction] = field(default_factory=list)

    def __post_init__(self) -> None:
        catalogue = self.catalogue
        self.things = {i.id: i for i in [*catalogue.documents, *catalogue.evidence]}
        self.questions = {i.id: i for i in catalogue.questions}
        self.goal_items = {i.id: i for i in [*catalogue.documents, *catalogue.benefits]}

    def run(self) -> ExtractResponse:
        self._items()
        self._facts()
        self._goals()
        self._answers_that_do_not_fit()
        found = self.found
        incident, preference = found.incident, found.preference
        response = ExtractResponse(
            mode=self.case.mode,
            scenario_id=self.case.scenario_id,
            language=found.language,
            incident=incident and IncidentSuggestion(value=incident[0], excerpt=incident[1]),
            jurisdiction=self._jurisdiction(),
            preference=preference
            and PreferenceSuggestion(value=preference[0], excerpt=preference[1]),
            items=list(self.items.values()),
            facts=list(self.facts.values()),
            goals=list(self.goals.values()),
            questions=self._open_questions(),
            ambiguities=found.ambiguities,
            contradictions=self.contradictions,
            warnings=[],
        )
        response.warnings = self._warnings(response)
        return response

    def _items(self) -> None:
        for item_id, item in self.things.items():
            mentions = self.found.items.get(item_id, {})
            if not mentions or ItemStatus.UNSURE in mentions:
                continue
            excerpts = list(dict.fromkeys(mentions.values()))
            held = item_id in self.case.held
            if ItemStatus.HAVE in mentions and len(mentions) > 1:
                self._conflict_about_item(
                    item_id, ContradictionReason.SAID_BOTH, Text.SAID_BOTH, excerpts, stated=None
                )
                continue
            has = ItemStatus.HAVE in mentions
            if held and not has:
                reason = ContradictionReason.DIFFERS_FROM_CONFIRMED
                self._conflict_about_item(
                    item_id, reason, Text.CONFIRMED_HAVE, excerpts, stated=False
                )
                continue
            lost = ItemStatus.LOST in mentions
            status = ItemStatus.HAVE if has else ItemStatus.LOST if lost else ItemStatus.DO_NOT_HAVE
            self.items[item_id] = ItemSuggestion(
                id=item_id,
                name=item.name,
                kind=item.kind,
                form=item.form,
                status=ItemMention(status),
                excerpt=mentions[status],
                already_confirmed=held,
            )

    def _conflict_about_item(
        self,
        item_id: str,
        reason: ContradictionReason,
        text: Text,
        excerpts: list[str],
        stated: bool | None,
    ) -> None:
        name = self.things[item_id].name
        self.contradictions.append(
            Contradiction(
                subject="item",
                id=item_id,
                name=name,
                reason=reason,
                message=message(text, self.found.language, name=name),
                excerpts=excerpts,
                confirmed=True if item_id in self.case.held else None,
                stated=stated,
            )
        )

    def _facts(self) -> None:
        for fact, question in self.questions.items():
            answers = self.found.answers.get(fact)
            if not answers:
                continue
            confirmed = self.case.facts.get(fact)
            excerpts = list(answers.values())
            value = next(iter(answers))
            if len(answers) > 1:
                reason, text = ContradictionReason.SAID_BOTH, Text.SAID_BOTH_FACT
                self._conflict_about_fact(fact, reason, text, excerpts, None)
            elif confirmed is not None and confirmed != value:
                reason, text = ContradictionReason.DIFFERS_FROM_CONFIRMED, Text.CONFIRMED_FACT
                self._conflict_about_fact(fact, reason, text, excerpts, value)
            else:
                self.facts[fact] = FactSuggestion(
                    id=fact,
                    question=question.name,
                    answer=question.answer,
                    value=value,
                    excerpt=excerpts[0],
                    already_confirmed=confirmed is not None,
                )

    def _conflict_about_fact(
        self,
        fact: str,
        reason: ContradictionReason,
        text: Text,
        excerpts: list[str],
        stated: Answer | None,
        **values: str,
    ) -> None:
        question = self.questions[fact].name
        shown = translated_question(fact, self.found.language) or question
        self.contradictions.append(
            Contradiction(
                subject="fact",
                id=fact,
                name=question,
                reason=reason,
                message=message(text, self.found.language, name=shown, **values),
                excerpts=excerpts,
                confirmed=self.case.facts.get(fact),
                stated=stated,
            )
        )

    def _goals(self) -> None:
        conflicts = {c.id for c in self.contradictions}
        stated = self.found.goals
        for goal, item in self.goal_items.items():
            mention = self.items.get(goal)
            has = goal in self.case.held or (mention and mention.status is ItemMention.HAVE)
            if goal in stated and has and goal not in conflicts:
                excerpts = [stated[goal]] + ([mention.excerpt] if mention else [])
                reason = ContradictionReason.GOAL_ALREADY_HELD
                self._conflict_about_item(
                    goal, reason, Text.GOAL_HELD, list(dict.fromkeys(excerpts)), stated=None
                )
                self.items.pop(goal, None)
            lost = mention is not None and mention.status is ItemMention.LOST
            if goal in stated or (lost and item.is_goal):
                self.goals[goal] = GoalSuggestion(
                    id=goal,
                    name=item.name,
                    basis=GoalBasis.STATED if goal in stated else GoalBasis.LOST,
                    excerpt=stated.get(goal) or mention.excerpt,
                    already_confirmed=goal in self.case.goals,
                )

    def _answers_that_do_not_fit(self) -> None:
        asked = {c.id for c in self.contradictions}
        for fact, items in NEEDS_YES.items():
            suggestion = self.facts.get(fact)
            answer = suggestion.value if suggestion else self.case.facts.get(fact)
            mention = next((self.items[i] for i in items if i in self.items), None)
            if fact not in self.questions or fact in asked or answer is not False or not mention:
                continue
            if mention.status is ItemMention.DO_NOT_HAVE:
                continue
            excerpts = ([suggestion.excerpt] if suggestion else []) + [mention.excerpt]
            self._conflict_about_fact(
                fact,
                ContradictionReason.DOES_NOT_FIT,
                Text.DOES_NOT_FIT,
                list(dict.fromkeys(excerpts)),
                False if suggestion else None,
                item=mention.name,
            )
            self.facts.pop(fact, None)

    def _jurisdiction(self) -> JurisdictionSuggestion | None:
        place = self.found.place
        if place is None or not self._real or place[0] is Place.OUTSIDE_INDIA:
            return None
        inside = place[0] is Place.DELHI
        value = Jurisdiction.DELHI if inside else Jurisdiction.NATIONAL
        return JurisdictionSuggestion(value=value, excerpt=place[1])

    @property
    def _real(self) -> bool:
        """Places only matter for the real rules. A demonstration has an invented country."""
        return self.case.scenario_id is None

    def _open_questions(self) -> list[ClarificationQuestion]:
        """Everything still unanswered, with what matters for the goals first."""
        settled = self.case.facts.keys() | self.facts.keys() | {c.id for c in self.contradictions}
        goals = [g for g in self.goal_items if g in self.goals or g in self.case.goals]
        questions = [
            ClarificationQuestion(
                id=fact,
                question=question.name,
                question_translated=translated_question(fact, self.found.language),
                description=question.description,
                answer=question.answer,
                for_goals=[
                    self.goal_items[g].name
                    for g in goals
                    if fact in self.facts_for_goals.get(g, ())
                ],
            )
            for fact, question in self.questions.items()
            if fact not in settled
        ]
        return sorted(questions, key=lambda question: -len(question.for_goals))

    def _warnings(self, response: ExtractResponse) -> list[ExtractionWarning]:
        warnings: list[ExtractionWarning] = []

        def warn(code: ExtractionWarningCode, text: str) -> None:
            warnings.append(ExtractionWarning(code=code, message=text))

        found = self.found
        if self.removed:
            warn(
                ExtractionWarningCode.REMOVED_BEFORE_SENDING,
                "Something looked like an ID number, contact detail or password, so we removed it "
                "before the description was sent. This does not catch everything.",
            )
        if found.language is Language.OTHER:
            warn(
                ExtractionWarningCode.LANGUAGE_NOT_TESTED,
                "Only English, Hindi and Hinglish were tested. Please check everything carefully.",
            )
        nothing = not any(
            [
                response.items,
                response.facts,
                response.goals,
                response.contradictions,
                response.ambiguities,
            ]
        )
        if nothing:
            warn(
                ExtractionWarningCode.NOTHING_FOUND,
                "We found no documents in your description. Name what you lost and what you still "
                "have, or enter the details manually.",
            )
        if self._real and found.place and found.place[0] is not Place.DELHI:
            warn(
                ExtractionWarningCode.OUTSIDE_COVERAGE,
                "Only Delhi and rules for all of India are covered. Rules of other states and "
                "countries are not.",
            )
        if found.not_listed:
            words = "; ".join(f"“{quote}”" for quote in found.not_listed[:MAX_NAMED])
            warn(
                ExtractionWarningCode.NOT_COVERED,
                f"You mentioned something that our list does not contain, so it is not used: "
                f"{words}",
            )
        without_route = dict.fromkeys(
            [
                *found.not_goals,
                *(
                    item.id
                    for item in response.items
                    if item.status is ItemMention.LOST
                    and item.form not in (None, DocumentForm.PHOTOCOPY)
                    and not self.goal_items[item.id].is_goal
                ),
            ]
        )
        if without_route:
            names = ", ".join(self.things[i].name for i in without_route)
            warn(
                ExtractionWarningCode.NO_ROUTE,
                f"Our data has no way to recover this yet, so it cannot be chosen as a goal: "
                f"{names}",
            )
        if found.left_out:
            warn(
                ExtractionWarningCode.LEFT_OUT,
                "The AI also returned something that did not pass our checks. We left it out.",
            )
        return warnings
