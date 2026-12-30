"""Checks on the real rules in rules/. These check completeness, not whether a rule is true."""

from datetime import date

import pytest

from app.config import BACKEND_DIR
from app.rules.loader import load_rules
from app.rules.models import Dataset, ItemKind, RuleSet

OFFICIAL_HOSTS = (
    ".gov.in",
    ".nic.in",
    "tinpan.proteantech.in",  # Appointed by the Income Tax Department for PAN services.
    "onlineservices.proteantech.in",  # Its application site.
    "www.pan.utiitsl.com",  # Appointed by the Income Tax Department for PAN services.
    "sbi.bank.in",
)
RECOVERY_TARGETS = [
    "AADHAAR_CARD",
    "BIRTH_CERTIFICATE",
    "PAN_CARD",
    "VOTER_ID",
    "E_RATION_CARD",
    "DRIVING_LICENCE",
    "BANK_PASSBOOK",
    "SCHOOL_CERTIFICATE",
    "DISASTER_RELIEF",
]


@pytest.fixture(scope="module")
def catalogue() -> RuleSet:
    return load_rules(BACKEND_DIR.parent / "rules", date.today())


def test_catalogue_is_official(catalogue: RuleSet):
    assert catalogue.dataset is Dataset.OFFICIAL


@pytest.mark.parametrize("target", RECOVERY_TARGETS)
def test_every_target_has_a_route(catalogue: RuleSet, target: str):
    assert any(rule.obtains == target for rule in catalogue.rules.values())


def test_aadhaar_covers_recovery_and_first_enrolment(catalogue: RuleSet):
    enrolled = {
        condition.equals
        for rule in catalogue.rules.values()
        if rule.obtains == "AADHAAR_CARD"
        for condition in rule.eligibility
        if condition.fact == "ENROLLED_FOR_AADHAAR"
    }
    assert enrolled == {True, False}


def test_disaster_relief_is_a_goal_not_a_document(catalogue: RuleSet):
    assert catalogue.items["DISASTER_RELIEF"].kind is ItemKind.BENEFIT


def test_every_rule_cites_an_official_site(catalogue: RuleSet):
    for rule in [*catalogue.rules.values(), *catalogue.rejected.values()]:
        assert rule.sources, rule.id
        for source in rule.sources:
            assert (source.url.host or "").endswith(OFFICIAL_HOSTS), f"{rule.id}: {source.url}"


def test_users_get_descriptions_and_instructions(catalogue: RuleSet):
    assert [item.id for item in catalogue.items.values() if not item.description] == []
    assert [rule.id for rule in catalogue.rules.values() if not rule.instructions] == []
