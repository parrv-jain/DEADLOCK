"""Where rules come from: the YAML files, never the database."""

from dataclasses import dataclass, replace
from datetime import date
from functools import cache, lru_cache

import yaml
from pydantic import TypeAdapter

from app.config import RULES_DIR, SCENARIOS_DIR, TEST_SCENARIOS_DIR
from app.engine.case import Mode
from app.engine.objectives import Objective
from app.rules.loader import load_rules
from app.rules.models import Jurisdiction, RuleSet
from app.schemas.case import CaseState, FactAnswer, Preferences, RequestModel
from app.schemas.extraction import IncidentType
from app.schemas.responses import SuggestedEvent
from app.services.errors import FieldProblem, InvalidCase, UnknownScenario

# Synthetic rules carry a fixed check date, so they are judged on a fixed day.
SYNTHETIC_TODAY = date(2026, 1, 31)
NOTICES = {
    Mode.DEMO: "Synthetic demonstration data. These are not real procedures.",
    Mode.VERIFIED: "Only verified rules enter a plan. All others are unconfirmed leads.",
}


class Scenario(RequestModel):
    id: str
    title: str
    description: str
    rules: str
    held: list[str] = []
    goals: list[str]
    facts: dict[str, FactAnswer] = {}
    suggested_events: list[SuggestedEvent] = []
    # Names for people, by item and rule ID. Engine test scenarios only have neutral ones.
    names: dict[str, str] = {}
    titles: dict[str, str] = {}
    offices: dict[str, str] = {}

    def case(self) -> CaseState:
        return CaseState(
            mode=Mode.DEMO,
            scenario_id=self.id,
            held=self.held,
            goals=self.goals,
            facts=self.facts,
        )

    def preferences(self) -> Preferences:
        return Preferences()


class ExampleCase(RequestModel):
    """An invented person whose documents are recovered under the real rules."""

    id: str
    title: str
    description: str
    incident: IncidentType
    jurisdiction: Jurisdiction = Jurisdiction.DELHI
    held: list[str] = []
    goals: list[str]
    facts: dict[str, FactAnswer] = {}
    objective: Objective = Objective.FASTEST

    def case(self) -> CaseState:
        return CaseState(
            mode=Mode.VERIFIED,
            jurisdiction=self.jurisdiction,
            held=self.held,
            goals=self.goals,
            facts=self.facts,
        )

    def preferences(self) -> Preferences:
        return Preferences(objective=self.objective)


@dataclass(frozen=True)
class LoadedRules:
    """One dataset, with the day its rules are judged on."""

    rule_set: RuleSet
    mode: Mode
    scenario_id: str | None
    today: date

    @property
    def notice(self) -> str:
        return NOTICES[self.mode]


class RuleCatalogue:
    def __init__(self) -> None:
        text = (SCENARIOS_DIR / "scenarios.yaml").read_text(encoding="utf-8")
        entries = TypeAdapter(list[Scenario]).validate_python(yaml.safe_load(text))
        self._scenarios = {entry.id: entry for entry in entries}
        self._named = {entry.id: _named(entry) for entry in entries}
        text = (SCENARIOS_DIR / "example_cases.yaml").read_text(encoding="utf-8")
        self._examples = TypeAdapter(list[ExampleCase]).validate_python(yaml.safe_load(text))

    def examples(self) -> list[ExampleCase]:
        return self._examples

    def scenarios(self) -> list[Scenario]:
        return list(self._scenarios.values())

    def scenario(self, scenario_id: str) -> Scenario:
        if scenario_id not in self._scenarios:
            known = ", ".join(self._scenarios)
            raise UnknownScenario(f"There is no such scenario. Available: {known}.")
        return self._scenarios[scenario_id]

    def load(self, mode: Mode, scenario_id: str | None) -> LoadedRules:
        """The only way to get rules, so the two datasets can never be combined."""
        if mode is Mode.VERIFIED:
            if scenario_id is not None:
                message = "verified mode uses the real rules, so leave scenario_id out"
                raise InvalidCase([FieldProblem("scenario_id", message)])
            today = date.today()
            return LoadedRules(_official(today), mode, None, today)
        if scenario_id is None:
            raise InvalidCase([FieldProblem("scenario_id", "demo mode needs a scenario_id")])
        self.scenario(scenario_id)  # Refuses an unknown one.
        return LoadedRules(self._named[scenario_id], mode, scenario_id, SYNTHETIC_TODAY)


@lru_cache(maxsize=1)
def _official(today: date) -> RuleSet:
    return load_rules(RULES_DIR, today)


@cache
def _synthetic(file_name: str) -> RuleSet:
    own = SCENARIOS_DIR / file_name
    return load_rules(own if own.exists() else TEST_SCENARIOS_DIR / file_name, SYNTHETIC_TODAY)


def _named(scenario: Scenario) -> RuleSet:
    """The rules of a scenario with its own names. Requirements, values and IDs stay the same."""
    rule_set = _synthetic(scenario.rules)
    unknown = {*scenario.names} - {*rule_set.items}
    unknown |= {*scenario.titles, *scenario.offices} - {*rule_set.rules}
    if unknown:
        raise ValueError(f"Scenario {scenario.id} names unknown entries: {sorted(unknown)}")
    return replace(
        rule_set,
        items={
            key: item.model_copy(update={"name": scenario.names.get(key, item.name)})
            for key, item in rule_set.items.items()
        },
        rules={
            key: rule.model_copy(
                update={
                    "title": scenario.titles.get(key, rule.title),
                    "office": scenario.offices.get(key, rule.office),
                }
            )
            for key, rule in rule_set.rules.items()
        },
    )


@lru_cache
def get_catalogue() -> RuleCatalogue:
    return RuleCatalogue()
