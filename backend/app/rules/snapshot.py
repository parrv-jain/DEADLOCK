"""A copy of a rule set as plain data, with a hash that identifies its exact content.

The YAML files stay the only source of rules. A copy only explains an older plan. There is no way
back from a copy to a RuleSet, so it can never decide which rules are verified.
"""

import json
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from pydantic import ValidationError

from app.rules.models import Dataset, Item, Rule, RuleSet


@dataclass(frozen=True)
class CatalogueCopy:
    hash: str
    dataset: Dataset
    content: dict[str, Any]


def copy_rules(rule_set: RuleSet) -> CatalogueCopy:
    def plain(entries: dict[str, Item] | dict[str, Rule]) -> dict[str, Any]:
        return {key: entries[key].model_dump(mode="json") for key in sorted(entries)}

    content = {
        "dataset": rule_set.dataset.value,
        "items": plain(rule_set.items),
        "rules": plain(rule_set.rules),
        "rejected": plain(rule_set.rejected),
    }
    text = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return CatalogueCopy(sha256(text.encode()).hexdigest(), rule_set.dataset, content)


def is_same_rule(copied: dict[str, Any] | None, rule: Rule | None) -> bool:
    if copied is None or rule is None:
        return False
    try:
        return Rule.model_validate(copied) == rule
    except ValidationError:  # The format of rules has changed since.
        return False
