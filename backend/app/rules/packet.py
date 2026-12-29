"""Writes what a person needs to verify the real rules: python -m app.rules.packet

The packet covers the rules proposed for approval, OPEN_RULES.md all others. Both are generated
from the rule files, so they cannot say anything that those do not.
"""

import sys
from collections.abc import Iterable, Iterator
from datetime import date

from app.config import BACKEND_DIR, DOCS_DIR
from app.engine.explain import Explainer
from app.rules.loader import load_rules
from app.rules.models import (
    Duration,
    Fee,
    PostalTime,
    RequirementGroup,
    Rule,
    RuleSet,
    Source,
    Visits,
)

PACKET = DOCS_DIR / "VERIFICATION_PACKET.md"
OPEN_RULES = DOCS_DIR / "OPEN_RULES.md"
GRADES = {
    "A": ("Ready for your approval", "No material question is open."),
    "B": ("Confirm first", "Almost complete. The named points need an official answer."),
    "C": ("Cannot be approved now", "Too much is unconfirmed. These rules are drafts."),
}
SECTIONS = {
    "review_ready": ("Complete", "Only a person's check is missing."),
    "draft": (
        "Not ready",
        "Something is unknown. Each rule names it. An answer from the office is enough, if you "
        "note who gave it and when.",
    ),
    "rejected": (
        "Ruled out",
        "Looked into and found not to be a way to recover the document. Never offered to users.",
    ),
}
UNVERIFIED = (
    "**Nobody has verified a rule listed here.** The pages were read and quoted by an AI "
    "assistant. A rule enters a plan only after a person has compared it with its sources."
)
GENERATED = "Generated from the rule files by `python -m app.rules.packet`. Do not edit it by hand."


def write_packet(rule_set: RuleSet) -> str:
    """The rules that the research proposes, with its advice on each."""
    proposed = [r for r in _unverified(rule_set) if r.recommendation]
    lines = [
        "# Verification packet",
        "",
        GENERATED,
        "",
        UNVERIFIED,
        "",
        "## What the grades mean",
        "",
        *(f"- **{grade}, {title.lower()}.** {text}" for grade, (title, text) in GRADES.items()),
        "",
        "The questions to ask each office are in the "
        "[research report](RULE_RESEARCH.md#questions-to-ask). All other rules are in "
        "[OPEN_RULES.md](OPEN_RULES.md).",
        "",
        "## How to verify a rule",
        "",
        "1. Open each source and find the quoted passage. `[...]` marks text left out.",
        "2. Compare every line of the table. Read what is uncertain as well.",
        "3. In the rule file, set `checked_on` for every source, put your name in `verified_by` "
        "and change `status` to `verified`.",
        "4. Add the rule's ID to `APPROVED` in `backend/tests/test_real_rules.py`. This second "
        "step keeps a rule from being verified by accident.",
        "5. Run `python -m app.rules`, then this command again.",
        "",
        "If a source has changed, correct the rule or set it back to `draft`.",
        "",
        "## Overview",
        "",
        "| Grade | Rule | Gives | Fee | Time | Visits |",
        "|---|---|---|---|---|---|",
    ]
    for grade in GRADES:
        for rule in _graded(proposed, grade):
            cells = (
                f"**{grade}**",
                f"[`{rule.id}`](#{rule.id})",
                rule_set.items[rule.obtains].name,
                _fee(rule.fee, short=True),
                _duration(rule.duration, short=True),
                _visits(rule.visits, short=True),
            )
            lines.append(f"| {' | '.join(cells)} |")
    lines += ["", "\\* our estimate, not stated by a source"]
    for grade, (title, text) in GRADES.items():
        chosen = _graded(proposed, grade)
        lines += ["", f"## {grade}: {title} ({len(chosen)})", "", text]
        for rule in chosen:
            lines += ["", *_card(rule, rule_set)]
    return "\n".join(lines) + "\n"


def write_open_rules(rule_set: RuleSet) -> str:
    """Every rule without a recommendation, with its open questions."""
    others = [rule for rule in _unverified(rule_set) if not rule.recommendation]
    lines = [
        "# Rules that are not proposed for approval",
        "",
        GENERATED,
        "",
        UNVERIFIED,
        "",
        "The proposed rules are in the [verification packet](VERIFICATION_PACKET.md).",
    ]
    for status, (title, text) in SECTIONS.items():
        chosen = [rule for rule in others if rule.status == status]
        if not chosen:
            continue
        lines += ["", f"## {title} ({len(chosen)})", "", text]
        # In the order of the files, one heading for each document.
        for obtained in dict.fromkeys(rule.obtains for rule in chosen):
            lines += ["", f"### {rule_set.items[obtained].name}"]
            for rule in (rule for rule in chosen if rule.obtains == obtained):
                lines += ["", *_rule(rule, rule_set)]
    return "\n".join(lines) + "\n"


def _unverified(rule_set: RuleSet) -> list[Rule]:
    rules = [*rule_set.rules.values(), *rule_set.rejected.values()]
    return [rule for rule in rules if rule.status != "verified"]


def _graded(rules: Iterable[Rule], grade: str) -> list[Rule]:
    return [rule for rule in rules if rule.recommendation and rule.recommendation.grade == grade]


def _card(rule: Rule, rule_set: RuleSet) -> Iterator[str]:
    explain = Explainer(rule_set.items, rule_set.rules)

    def named(group: RequirementGroup) -> str:
        names = " / ".join(rule_set.items[item].name for item in group.items)
        return f"{group.purpose or 'Requirement'}: {names}"

    must = [named(group) for group in rule.requires if len(group.items) == group.at_least]
    choice = [
        f"{named(group)} (any {group.at_least})"
        for group in rule.requires
        if len(group.items) > group.at_least
    ]
    ways = ", ".join(way.replace("_", " ") for way in rule.apply_by)
    where = f" at <{rule.application_url}>" if rule.application_url else ""
    rows = {
        "Gives": [rule_set.items[rule.obtains].name],
        "Authority": [_authority(rule)],
        "Office": [f"{rule.office}. How: {ways}{where}"],
        "Area": ["All of India" if rule.jurisdiction == "national" else "Delhi (NCT)"],
        "Who it is for": [explain.condition(c) for c in rule.eligibility] or ["Everyone"],
        "Must have": must or ["Nothing" if not choice else "No single item"],
        "One of each": choice or ["No choice"],
        "Fee": [_fee(rule.fee)],
        "Time": [_duration(rule.duration)],
        "Visits": [_visits(rule.visits)],
        "Sources disagree": list(rule.conflicts) or ["No"],
        "Still uncertain": [*rule.review_notes, *rule.open_questions] or ["Nothing material"],
        "Limits": list(rule.limitations) or ["None noted"],
        "Unverified rules that give what is needed, if the person does not have it": _dependencies(
            rule, rule_set
        )
        or ["None"],
    }
    yield f'<a id="{rule.id}"></a>'
    yield ""
    yield f"### {rule.title}"
    yield ""
    yield f"| `{rule.id}` | |"
    yield "|---|---|"
    for label, texts in rows.items():
        yield f"| {label} | {'<br>'.join(texts).replace('|', chr(92) + '|')} |"
    yield ""
    yield from _sources(rule)
    yield ""
    yield f"**Recommendation: {rule.recommendation.grade}.** {rule.recommendation.reason}"
    yield ""
    yield DECISION


DECISION = "Your decision: ____________ Name: ____________ Date: ____________"


def _dependencies(rule: Rule, rule_set: RuleSet) -> list[str]:
    """Rules that produce what this one asks for. They matter if the person does not have it."""
    texts = []
    for group in rule.requires:
        producers = [
            f"`{other.id}` ({other.recommendation.grade if other.recommendation else 'draft'})"
            for other in rule_set.rules.values()
            if other.obtains in group.items and other.status != "verified"
        ]
        if producers:
            texts.append(f"{group.purpose or 'Requirement'}: {', '.join(producers)}")
    return texts


def _authority(rule: Rule) -> str:
    return next((source.authority for source in rule.sources if source.authority), rule.office)


def _rule(rule: Rule, rule_set: RuleSet) -> Iterator[str]:
    explain = Explainer(rule_set.items, rule_set.rules)

    def named(items: Iterable[str]) -> str:
        return " / ".join(rule_set.items[item].name for item in items)

    yield f'<a id="{rule.id}"></a>'
    yield ""
    yield f"#### {rule.title}"
    yield ""
    yield f"Rule `{rule.id}`, {rule.jurisdiction}. Office: {rule.office}"
    yield ""
    if rule.status_reason:
        yield f"- [ ] **Why it is ruled out:** {rule.status_reason}"
    else:
        ways = ", ".join(way.replace("_", " ") for way in rule.apply_by)
        where = f" at <{rule.application_url}>" if rule.application_url else ""
        yield f"- [ ] **How to apply:** {ways}{where}"
        for condition in rule.eligibility:
            yield f"- [ ] **Who it is for:** {explain.condition(condition)}"
        for group in rule.requires:
            count = f"{group.at_least} of: " if len(group.items) > 1 else ""
            yield f"- [ ] **{group.purpose or 'Requirement'}:** {count}{named(group.items)}"
        if not rule.requires:
            yield "- [ ] **Documents needed:** none"
        yield f"- [ ] **Fee:** {_fee(rule.fee)}"
        yield f"- [ ] **Time:** {_duration(rule.duration)}"
        yield f"- [ ] **Visits:** {_visits(rule.visits)}"
    for label, texts in (
        ("Limitation", rule.limitations),
        ("Sources disagree", rule.conflicts),
        ("Point to check", rule.review_notes),
        ("Open question", rule.open_questions),
    ):
        for text in texts:
            yield f"- [ ] **{label}:** {text}"
    yield ""
    yield from _sources(rule)


def _sources(rule: Rule) -> Iterator[str]:
    yield "Sources:"
    yield ""
    for number, source in enumerate(rule.sources, start=1):
        yield from _source(number, source)


def _source(number: int, source: Source) -> Iterator[str]:
    details = [f"supports {', '.join(source.supports)}"] if source.supports else []
    details += [f"published {source.published_on}"] if source.published_on else []
    details += [f"read {source.accessed_on}"] if source.accessed_on else []
    section = f", {source.section}" if source.section else ""
    yield f"{number}. [{source.title}]({source.url}){section} ({'; '.join(details)})"
    yield f"   > {source.wording}"


def _note(value: Fee | Duration | Visits, short: bool) -> str:
    if short:
        return "" if value.basis == "official" else "\\*"
    label = "stated by the source" if value.basis == "official" else "our estimate"
    return f" ({label}){f'. {value.note}' if value.note else ''}"


def _fee(fee: Fee | None, *, short: bool = False) -> str:
    if fee is None:
        return "**unknown**. This does not mean free."
    amount = f"Rs {fee.paise / 100:g}" if fee.paise else "free"
    if fee.lowest_paise is not None:
        amount = f"Rs {fee.lowest_paise / 100:g} to Rs {fee.paise / 100:g}"
    return amount + _note(fee, short)


def _duration(duration: Duration | None, *, short: bool = False) -> str:
    if duration is None:
        return "**unknown**"
    if duration.immediate:
        text = "immediate" + _note(duration, short)
        return text if short else text + ". A plan counts it as the same day."
    unit = "day" if duration.days == 1 else "days"
    post = {
        PostalTime.INCLUDED: " including the post",
        PostalTime.EXTRA: " plus the post, whose time is **unknown**",
        None: "",
    }[duration.post]
    return f"{duration.days} {unit}{post}" + _note(duration, short)


def _visits(visits: Visits | None, *, short: bool = False) -> str:
    return "**unknown**" if visits is None else str(visits.count) + _note(visits, short)


def main() -> int:
    DOCS_DIR.mkdir(exist_ok=True)
    rule_set = load_rules(BACKEND_DIR.parent / "rules", date.today())
    for path, write in ((PACKET, write_packet), (OPEN_RULES, write_open_rules)):
        path.write_text(write(rule_set), encoding="utf-8", newline="\n")
        print(f"Written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
