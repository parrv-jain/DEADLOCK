"""Do the tests notice when the planner is broken? Breaks one line at a time and runs them.

    python -m tests.mutations             (from `backend`, a few minutes)
    python -m tests.mutations schedule    only those with this text in their file or name

Every change is made in a temporary copy. A change that no test notices is printed as MISSED.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
# The one test left out compares the source with this file, so it would "notice" anything.
TESTS = (
    "tests/test_same_day_plans.py",
    "tests/test_in_progress.py",
    "tests/test_random_plans.py",
    "-k",
    "not still_applies",
)


@dataclass(frozen=True)
class Mutation:
    what: str
    file: str
    old: str
    new: str


def _in(file: str, *changes: tuple[str, str, str]) -> list[Mutation]:
    return [Mutation(what, f"app/engine/{file}", old, new) for what, old, new in changes]


MUTATIONS = [
    *_in(
        "optimizer.py",
        ("no order at all, only time", "if rule.duration.days == 0 and same_loop:", "if False:"),
        ("ranks may stay equal", "before + 1 <= after", "before <= after"),
        (
            "routes that are not chosen impose an order",
            "self.model.add(before + 1 <= after).only_enforce_if(pick)",
            "self.model.add(before + 1 <= after)",
        ),
        ("one rank too few", "new_int_var(1, len(loop),", "new_int_var(1, max(1, len(loop) - 1),"),
        ("only circles of two", "if len(loop) > 1 or", "if len(loop) == 2 or"),
        ("a route may use its own result", " or graph.has_edge(i, i)", ""),
        (
            "loops are looked for among routes that take a day",
            "        if rule.duration.days == 0\n        for group",
            "        if rule.duration.days == 1\n        for group",
        ),
        (
            "nothing has to be ready before it is used",
            "self.model.add(self.finish[item] <= start).only_enforce_if(pick)",
            "pass",
        ),
        (
            "actions do not count towards the total time",
            "self.model.add(end <= self.elapsed).only_enforce_if(use)",
            "pass",
        ),
        (
            "too few days to plan in",
            "            max(rule.duration.days",
            "            min(rule.duration.days",
        ),
        (
            "an unused option may be picked",
            "self.model.add(self.delivered[item] == 1).only_enforce_if(pick)",
            "pass",
        ),
    ),
    *_in(
        "optimizer.py",
        ("unknown times do not come first", "        if self.unknown_times:", "        if False:"),
        (
            "unknown times come last",
            "ordered.insert(time_first, ",
            "ordered.insert(len(ordered), ",
        ),
    ),
    *_in(
        "analysis.py",
        (
            "a second application may be started",
            "RouteStatus.IN_PROGRESS if is_this else RouteStatus.OTHER_IN_PROGRESS",
            "RouteStatus.IN_PROGRESS if is_this else RouteStatus.READY",
        ),
    ),
    *_in(
        "schedule.py",
        (
            "an unknown time seems to save time",
            "rule_id not in unknown_times and rest",
            "rest",
        ),
        ("same-day results can be used at once", "else (day, order + 1)", "else (day, order)"),
        ("an immediate result takes a day", "else (day, order + 1)", "else (day + 1, 1)"),
        (
            "the order does not start again each day",
            "(day + rule.duration.days, 1)",
            "(day + rule.duration.days, order)",
        ),
        ("jumps to the last result instead of the next", "now = min(later", "now = max(later"),
        ("uses results of later the same day", "if place <= start}", "if place[0] <= start[0]}"),
        (
            "keeps actions that no goal needs",
            "            if not is_needed(",
            "            if False and not is_needed(",
        ),
    ),
    *_in(
        "plan_check.py",
        (
            "steps of one place may use each other",
            "made_at[item] < place",
            "made_at[item] <= place",
        ),
        ("the order within a day is ignored", "made_at[item] < place", "True"),
        ("days are ignored", "if day <= step.start_day and (", "if ("),
        ("late starts are accepted", "if starts[step.route] < _place(step):", "if False:"),
        ("any listing order is accepted", "if places != sorted(places):", "if False:"),
        (
            "any numbers are accepted",
            "if [step.number for step in plan.steps] !=",
            "if False and [] !=",
        ),
        ("any order number is accepted", "if step.order_in_day < 1", "if False"),
        ("any stages are accepted", "    if stages != [", "    if False and stages != ["),
        (
            "wrong waiting steps are accepted",
            "    if set(step.after) !=",
            "    if False and set(step.after) !=",
        ),
        (
            "a wrong do now is accepted",
            "    if step.bucket is not expected:",
            "    if False:",
        ),
        (
            "extra actions are accepted",
            "        if goals <= without.keys() and",
            "        if False and",
        ),
        (
            "an immediate result takes a day",
            "(day, order + 1) if rule.ends_same_day",
            "(day + 1, 1) if rule.ends_same_day",
        ),
        ("a paid fee counts again", "0 if ongoing.fee_paid else rule.fee.paise", "rule.fee.paise"),
        (
            "a second application is accepted",
            "!= rule.id:\n            problems",
            "is None:\n            problems",
        ),
        (
            "any progress is accepted",
            "    if (shown.days_left, shown.fee_paid",
            "    if False and (shown.days_left, shown.fee_paid",
        ),
        ("missing support is accepted", "if rule.id in ongoing and not", "if False and not"),
        (
            "unnamed unknown times are accepted",
            "    if set(plan.open_ended) != unknown:",
            "    if False:",
        ),
        (
            "open dates need no label",
            "        if step.dates_open != waits(step.route)",
            "        if False",
        ),
    ),
    *_in(
        "progress.py",
        ("a paid fee is asked for again", "ongoing.fee_paid:", "False:"),
        ("visits already made count again", "visits.count - ongoing.visits_done", "visits.count"),
        ("the full time counts again", "days=ongoing.days_left or 0", "days=rule.duration.days"),
        ("what is handed in still needs papers", 'update={"requires": (), ', "update={"),
        ("an unknown time counts as known", "if o.days_left is None)", "if False)"),
        ("missing papers do not matter", "if not requirements_met(rule, held))", "if False)"),
    ),
    *_in(
        "planner.py",
        ("do now means day 0", "Bucket.DO_NEXT if waited_for else", "Bucket.DO_NEXT if start else"),
        (
            "steps of one day are listed in any order",
            "(schedule.starts[rule.id], schedule.ready[rule.obtains], rule.id)",
            "(schedule.starts[rule.id][0], rule.id)",
        ),
        (
            "one stage for each day",
            "steps, key=lambda step: (step.start_day, step.order_in_day)",
            "steps, key=lambda step: (step.start_day, 1)",
        ),
    ),
    *_in(
        "compare.py",
        (
            "moves within a day are not reported",
            "    return step.start_day, step.order_in_day",
            "    return step.start_day, 1",
        ),
    ),
]


def is_noticed(mutation: Mutation) -> str | None:
    """Runs the tests in a copy that has this one mistake. The answer is the first test to fail."""
    with tempfile.TemporaryDirectory(prefix="deadlock-mutation-") as folder:
        root = Path(folder)
        for name in ("app", "tests", "scenarios"):
            shutil.copytree(
                BACKEND / name, root / "backend" / name,
                ignore=shutil.ignore_patterns("__pycache__"),
            )  # fmt: skip
        shutil.copy(BACKEND / "pyproject.toml", root / "backend")
        shutil.copytree(BACKEND.parent / "rules", root / "rules")
        target = root / "backend" / mutation.file
        source = target.read_text(encoding="utf-8")
        target.write_text(source.replace(mutation.old, mutation.new), encoding="utf-8")
        run = subprocess.run(
            [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *TESTS],
            cwd=root / "backend",
            env=os.environ | {"RANDOM_PLANS": "480", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
        )
        if run.returncode not in (0, 1):  # Neither passed nor failed: the run itself broke.
            raise RuntimeError(f"{mutation.what}: pytest ended with {run.returncode}\n{run.stdout}")
        failed = [line for line in run.stdout.splitlines() if line.startswith("FAILED")]
        return failed[0].split("::")[-1].split(" - ")[0] if failed else None


def main() -> int:
    unchanged = Mutation("nothing changed", "app/engine/optimizer.py", "", "")
    if is_noticed(unchanged):
        print("The tests fail without any change, so this says nothing.")
        return 1
    chosen = [m for m in MUTATIONS if " ".join(sys.argv[1:]) in f"{m.file} {m.what}"]
    noticed = []
    with ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) // 2)) as pool:
        for mutation, by in zip(chosen, pool.map(is_noticed, chosen), strict=True):
            noticed.append(by is not None)
            print(f"{'noticed' if by else 'MISSED '}  {Path(mutation.file).name:<13} "
                  f"{mutation.what} [{by}]", flush=True)  # fmt: skip
    print(f"{sum(noticed)} of {len(noticed)} mistakes noticed")
    return 0 if all(noticed) else 1


if __name__ == "__main__":
    sys.exit(main())
