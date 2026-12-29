"""Show what the engine finds: python -m app.demo [scenario] [options]

Synthetic scenarios by default. `--official` uses the real rules instead, never both.
"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from app.config import BACKEND_DIR, get_settings
from app.engine.analysis import analyse
from app.engine.case import Case, CaseError, Mode
from app.engine.results import Analysis, to_json_dict
from app.engine.view import graph_view
from app.rules.loader import RuleLoadError, load_rules
from app.rules.models import RuleSet

SCENARIOS = BACKEND_DIR / "tests" / "fixtures" / "rules"
OFFICIAL_RULES = BACKEND_DIR.parent / "rules"
# Synthetic rules carry a fixed check date, so they are judged on a fixed day.
SYNTHETIC_TODAY = date(2026, 1, 31)
TOUR = (
    ("A simple chain", ["chain"]),
    ("Two documents that need each other", ["deadlock"]),
    ("The same loop, but one document survived", ["deadlock", "--have", "DOC_A"]),
    ("A loop with a way out", ["cycle_with_exit", "--have", "EVIDENCE_A"]),
    ("A loop whose only way out is unverified", ["deadlock_with_unverified_exit"]),
    ("Two separate deadlocks", ["two_deadlocks"]),
    ("A route that depends on unanswered questions", ["eligibility"]),
    ("An office refuses, and another route remains", ["refusal_with_alternative"]
     + ["--refuse", "c_fast"]),
    ("Every route refused", ["refusal_with_alternative", "--refuse", "c_fast", "c_slow"]),
)  # fmt: skip


def main(arguments: list[str] | None = None) -> int:
    parser = _parser()
    options = parser.parse_args(arguments)
    if options.tour:
        for title, tour_arguments in TOUR:
            print(f"\n##### {title}\n$ python -m app.demo {' '.join(tour_arguments)}\n")
            main(tour_arguments)
        return 0
    if not options.scenario and not options.official:
        print("Scenarios:", *(f"  {file.stem}" for file in _scenario_files()), sep="\n")
        print("\nTry: python -m app.demo --tour")
        return 0
    try:
        rule_set, mode, today = _load(options)
        case = Case(
            held=frozenset(options.have),
            goals=frozenset(options.goal) or _default_goals(rule_set, options.have),
            facts=dict(options.fact),
            unavailable_rules=frozenset(options.refuse),
        )
        max_age = get_settings().rule_max_age_days
        analysis = analyse(rule_set, case, mode=mode, today=today, max_age_days=max_age)
    except (RuleLoadError, CaseError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    if options.json:
        view = graph_view(rule_set, analysis)
        print(
            json.dumps({"analysis": to_json_dict(analysis), "graph": to_json_dict(view)}, indent=2)
        )
    else:
        print(report(rule_set, analysis))
    return 0


def report(rule_set: RuleSet, analysis: Analysis) -> str:
    routes = {route.id: route for route in analysis.routes}
    items = {item.id: item for item in analysis.items}
    lines = [
        f"Mode: {analysis.mode} ({analysis.dataset} dataset), as of {analysis.as_of}",
        *(f"Note: {notice}" for notice in analysis.notices),
    ]

    def section(title: str, entries: list[str]) -> None:
        lines.extend(["", title, *(f"  - {entry}" for entry in entries or ["none"])])

    section("Initial documents and evidence", list(analysis.held))
    section(
        "Routes that can be used right now",
        [f"{r}: {routes[r].title} -> {routes[r].obtains}" for r in analysis.ready_routes],
    )
    section(
        "Recoverable, in order",
        [f"step {items[i].round}: {i}. {items[i].explanation}" for i in analysis.recoverable],
    )
    section(
        "Dependency cycles",
        [f"{', '.join(c.items)} [{c.status}] {c.explanation}" for c in analysis.cycles],
    )
    section(
        "Genuine deadlocks",
        [f"{', '.join(d.items)}: {d.explanation}" for d in analysis.deadlocks],
    )
    section(
        "Escape routes and alternatives",
        [f"out of {c.id}: {', '.join(c.escape_routes)}" for c in analysis.cycles if c.escape_routes]
        + [f"{i}: {' or '.join(items[i].routes)}" for i in items if len(items[i].routes) > 1]
        + [
            f"{d.id}, NOT USABLE YET: {', '.join(d.possible_escapes)}"
            for d in analysis.deadlocks
            if d.possible_escapes
        ],
    )
    section("Questions still to answer", list(analysis.unanswered_facts))
    section(
        "Goals",
        [
            f"{goal.item}: {goal.status.upper()}"
            + (f" ({goal.reason}). {goal.explanation}" if goal.reason else "")
            for goal in analysis.goals
        ],
    )
    verdict = {True: "every goal can be reached", False: "not every goal can be reached yet"}
    lines += ["", f"Result: {verdict.get(analysis.all_goals_achievable, 'no goal was given')}"]
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.demo", description=__doc__)
    parser.add_argument("scenario", nargs="?", help="name of a synthetic scenario")
    parser.add_argument("--tour", action="store_true", help="run a selection of scenarios")
    parser.add_argument("--official", action="store_true", help="use the real rules")
    parser.add_argument("--have", nargs="+", default=[], metavar="ITEM", help="items still held")
    parser.add_argument("--goal", nargs="+", default=[], metavar="ITEM", help="default: all")
    parser.add_argument("--refuse", nargs="+", default=[], metavar="ROUTE", help="refused routes")
    parser.add_argument(
        "--fact", nargs="+", default=[], type=_fact, metavar="FACT=VALUE", help="yes, no or number"
    )
    parser.add_argument("--json", action="store_true", help="print the analysis and graph as JSON")
    return parser


def _fact(text: str) -> tuple[str, bool | int]:
    name, _, value = text.partition("=")
    if value in ("yes", "no"):
        return name, value == "yes"
    if value.isascii() and value.isdigit():
        return name, int(value)
    raise argparse.ArgumentTypeError(f"{text}: use FACT=yes, FACT=no or FACT=number")


def _load(options: argparse.Namespace) -> tuple[RuleSet, Mode, date]:
    if options.official:
        if options.scenario:
            raise CaseError(["choose a synthetic scenario or --official, not both"])
        return load_rules(OFFICIAL_RULES, date.today()), Mode.VERIFIED, date.today()
    known = {file.stem: file for file in _scenario_files()}
    if options.scenario not in known:
        raise CaseError([f"unknown scenario {options.scenario}; choose from {', '.join(known)}"])
    return load_rules(known[options.scenario], SYNTHETIC_TODAY), Mode.DEMO, SYNTHETIC_TODAY


def _scenario_files() -> list[Path]:
    return sorted(SCENARIOS.glob("*.yaml"))


def _default_goals(rule_set: RuleSet, held: list[str]) -> frozenset[str]:
    return frozenset(rule.obtains for rule in rule_set.rules.values()) - set(held)


if __name__ == "__main__":
    sys.exit(main())
