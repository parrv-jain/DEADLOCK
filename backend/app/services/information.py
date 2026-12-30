"""Read-only views of the rules: what exists, what can be recovered, what was verified."""

from collections import Counter

from app.config import get_settings
from app.engine.objectives import Objective
from app.rules.models import ItemKind, Jurisdiction, Rule, RuleStatus, effective_status
from app.schemas.responses import (
    Catalogue,
    CatalogueItem,
    ExampleCaseInfo,
    ExampleCaseList,
    RuleCounts,
    RuleInfo,
    RuleList,
    ScenarioDetail,
)
from app.services.catalogue import LoadedRules, RuleCatalogue


def describe_catalogue(rules: LoadedRules) -> Catalogue:
    statuses = {rule.id: _status(rule, rules) for rule in rules.rule_set.rules.values()}
    verified = Counter(
        rule.obtains
        for rule in rules.rule_set.rules.values()
        if statuses[rule.id] is RuleStatus.VERIFIED
    )
    every = Counter(rule.obtains for rule in rules.rule_set.rules.values())
    items = [
        CatalogueItem(
            **item.model_dump(),
            is_goal=item.kind in (ItemKind.DOCUMENT, ItemKind.BENEFIT) and every[item.id] > 0,
            verified_routes=verified[item.id],
            unverified_routes=every[item.id] - verified[item.id],
        )
        for item in rules.rule_set.items.values()
    ]

    def of(kind: ItemKind) -> list[CatalogueItem]:
        return [item for item in items if item.kind is kind]

    return Catalogue(
        mode=rules.mode,
        dataset=rules.rule_set.dataset,
        scenario_id=rules.scenario_id,
        as_of=rules.today,
        notice=rules.notice,
        documents=of(ItemKind.DOCUMENT),
        evidence=of(ItemKind.EVIDENCE),
        questions=of(ItemKind.FACT),
        benefits=of(ItemKind.BENEFIT),
        goals=[item.id for item in items if item.is_goal],
        jurisdictions=list(Jurisdiction),
        objectives=list(Objective),
    )


def list_rules(
    rules: LoadedRules, obtains: str | None = None, status: RuleStatus | None = None
) -> RuleList:
    """`counts` covers the whole dataset, whatever the filters."""

    def shown(group: dict[str, Rule]) -> list[RuleInfo]:
        infos = [_rule_info(rule, rules) for rule in group.values()]
        return [
            info
            for info in infos
            if (obtains is None or info.obtains == obtains)
            and (status is None or info.status is status)
        ]

    return RuleList(
        mode=rules.mode,
        dataset=rules.rule_set.dataset,
        scenario_id=rules.scenario_id,
        as_of=rules.today,
        notice=rules.notice,
        counts=count_rules(rules),
        rules=shown(rules.rule_set.rules),
        rejected=shown(rules.rule_set.rejected),
    )


def count_rules(rules: LoadedRules) -> RuleCounts:
    counts = Counter(_status(rule, rules) for rule in rules.rule_set.rules.values())
    return RuleCounts(
        total=counts.total(),
        verified=counts[RuleStatus.VERIFIED],
        draft=counts[RuleStatus.DRAFT],
        review_ready=counts[RuleStatus.REVIEW_READY],
        stale=counts[RuleStatus.STALE],
        rejected=len(rules.rule_set.rejected),
    )


def describe_scenario(scenario_id: str, catalogue: RuleCatalogue) -> ScenarioDetail:
    scenario = catalogue.scenario(scenario_id)
    case = scenario.case()
    rules = catalogue.load(case.mode, scenario_id)
    return ScenarioDetail(
        id=scenario.id,
        title=scenario.title,
        description=scenario.description,
        held=case.held,
        goals=case.goals,
        case=case,
        preferences=scenario.preferences(),
        suggested_events=scenario.suggested_events,
        catalogue=describe_catalogue(rules),
        rules=list_rules(rules).rules,
    )


def list_examples(catalogue: RuleCatalogue) -> ExampleCaseList:
    return ExampleCaseList(
        notice="These people are invented. The rules are the real ones, with their real status.",
        examples=[
            ExampleCaseInfo(
                id=example.id,
                title=example.title,
                description=example.description,
                incident=example.incident,
                case=example.case(),
                preferences=example.preferences(),
            )
            for example in catalogue.examples()
        ],
    )


def _status(rule: Rule, rules: LoadedRules) -> RuleStatus:
    return effective_status(rule, rules.today, get_settings().rule_max_age_days)


def _rule_info(rule: Rule, rules: LoadedRules) -> RuleInfo:
    """Leaves out `verified_by`, which names a person."""
    status = _status(rule, rules)
    checked = [source.checked_on for source in rule.sources]
    known = {name: getattr(rule, name) for name in RuleInfo.model_fields if hasattr(rule, name)}
    return RuleInfo(
        **known
        | {
            "obtains_name": rules.rule_set.items[rule.obtains].name,
            "status": status,
            "usable_in_plans": status is RuleStatus.VERIFIED,
            "verified_on": min(checked) if checked and None not in checked else None,
        }
    )
