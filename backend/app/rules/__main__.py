"""Check rule files: python -m app.rules [file or folder]"""

import sys
from collections import Counter
from datetime import date
from pathlib import Path

from app.config import BACKEND_DIR, get_settings
from app.rules.loader import RuleLoadError, load_rules
from app.rules.models import effective_status


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else BACKEND_DIR.parent / "rules"
    today = date.today()
    try:
        rule_set = load_rules(path, today)
    except RuleLoadError as error:
        print(f"{len(error.problems)} problem(s) found:\n{error}")
        return 1
    limit = get_settings().rule_max_age_days
    counts = Counter(effective_status(rule, today, limit) for rule in rule_set.rules.values())
    summary = ", ".join(f"{count} {status}" for status, count in sorted(counts.items())) or "none"
    totals = f"{len(rule_set.items)} items, {len(rule_set.rules)} rules ({summary})"
    if rule_set.rejected:
        totals += f", {len(rule_set.rejected)} ruled out"
    print(f"OK, {rule_set.dataset} dataset: {totals}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
