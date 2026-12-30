"""TEST ONLY: what the app would do if a person had approved the rules that await review.

The approval exists in memory, for tests and the browser walkthrough. Nobody has given it, and no
rule file changes. Start a server that uses it, from `backend`:

    python -m uvicorn --factory tests.approved:server --port 8200
"""

from dataclasses import dataclass, replace
from datetime import date
from functools import cache

from fastapi import FastAPI

from app.engine.case import Mode
from app.main import app
from app.rules.models import Rule, RuleSet
from app.services.catalogue import LoadedRules, RuleCatalogue, get_catalogue

NOBODY = "TEST ONLY, no real approval"
NOTICE = "TEST ONLY: rules that await review count as verified here. No person has approved them."


def approve(rule_set: RuleSet, today: date) -> RuleSet:
    def approved(rule: Rule) -> Rule:
        if rule.status != "review_ready":
            return rule
        sources = [dict(source) | {"checked_on": today} for source in rule.sources]
        changes = {"status": "verified", "verified_by": NOBODY, "sources": sources}
        return Rule.model_validate(dict(rule) | changes)  # Validated, like a rule from a file.

    return replace(rule_set, rules={key: approved(rule) for key, rule in rule_set.rules.items()})


@dataclass(frozen=True)
class ApprovedRules(LoadedRules):
    @property
    def notice(self) -> str:
        return NOTICE


class ApprovedCatalogue(RuleCatalogue):
    def load(self, mode: Mode, scenario_id: str | None) -> LoadedRules:
        loaded = super().load(mode, scenario_id)
        if mode is not Mode.VERIFIED:
            return loaded
        rules = approve(loaded.rule_set, loaded.today)
        return ApprovedRules(rules, loaded.mode, None, loaded.today)


@cache
def approved_catalogue() -> ApprovedCatalogue:
    return ApprovedCatalogue()


def use_test_approval() -> None:
    app.dependency_overrides[get_catalogue] = approved_catalogue


def end_test_approval() -> None:
    app.dependency_overrides.pop(get_catalogue, None)


def server() -> FastAPI:
    use_test_approval()
    return app
