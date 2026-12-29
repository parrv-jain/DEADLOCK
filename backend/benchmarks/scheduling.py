"""How fast is planning, compared with the version before immediate steps?

    python -m benchmarks.scheduling                  (from `backend`, some minutes)
    python -m benchmarks.scheduling --only looped --repeat 1

Three planners get the same problems, the same time limit and one solver thread each:

    before    the commit given by --baseline, taken from Git. It counts one day for each immediate
              step, so its totals can differ. That is the point of the change.
    now       this folder.
    no order  this folder without the constraint that keeps circles out. Its plans can be wrong; it
              only shows what that constraint costs.
"""

import argparse
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path
from statistics import median

BACKEND = Path(__file__).resolve().parent.parent
BASELINE = "5a377f2"  # The last commit in which every step took at least one day.
DEMONSTRATIONS = (
    "flood", "plan_choices", "shared_prerequisite", "deadlock", "cycle_with_exit",
    "two_deadlocks", "refusal_with_alternative", "eligibility", "draft_only",
)  # fmt: skip
FACTS = {"ENROLLED_FOR_AADHAAR": True, "AADHAAR_ADDRESS_GETS_POST": True}
REAL = {
    "real: download only": {
        "held": ["AADHAAR_LINKED_MOBILE", "AADHAAR_NUMBER_KNOWN"], "facts": FACTS,
        "goals": ["E_AADHAAR"],
    },
    "real: phone only": {
        "held": ["WORKING_MOBILE"], "facts": FACTS,
        "goals": ["AADHAAR_CARD", "DIGILOCKER_ACCOUNT", "E_AADHAAR"],
    },
}  # fmt: skip
# Name: items, routes for each item, share of immediate routes, shape.
ARTIFICIAL = {
    "layered 30, none immediate": (10, 3, 0, "layered"),
    "layered 30, half immediate": (10, 3, 0.5, "layered"),
    "layered 60, none immediate": (20, 3, 0, "layered"),
    "layered 60, half immediate": (20, 3, 0.5, "layered"),
    "layered 60, all immediate": (20, 3, 1, "layered"),
    "layered 120, none immediate": (40, 3, 0, "layered"),
    "layered 120, half immediate": (40, 3, 0.5, "layered"),
    "layered 120, all immediate": (40, 3, 1, "layered"),
    "looped 30, none immediate": (10, 3, 0, "looped"),
    "looped 30, half immediate": (10, 3, 0.5, "looped"),
    "looped 30, all immediate": (10, 3, 1, "looped"),
    "looped 60, none immediate": (20, 3, 0, "looped"),
    "looped 60, half immediate": (20, 3, 0.5, "looped"),
    "looped 60, all immediate": (20, 3, 1, "looped"),
    "looped 120, half immediate": (40, 3, 0.5, "looped"),
    "looped 120, all immediate": (40, 3, 1, "looped"),
    "alternatives 10 x 12, half immediate": (10, 12, 0.5, "looped"),
}


def problems(seed: int) -> dict[str, dict]:
    return (
        {f"demo: {name}": {"kind": "demonstration", "name": name} for name in DEMONSTRATIONS}
        | {name: {"kind": "real", "case": case} for name, case in REAL.items()}
        | {name: {"kind": "artificial", "arguments": [*a, seed]} for name, a in ARTIFICIAL.items()}
    )


def unpack(commit: str, folder: str) -> Path:
    archive = subprocess.run(
        ["git", "archive", "--format=tar", commit, "backend", "rules"],
        cwd=BACKEND.parent, check=True, capture_output=True,
    ).stdout  # fmt: skip
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(folder, filter="data")
    return Path(folder) / "backend"


def measure(backend: Path, spec: dict) -> dict:
    run = subprocess.run(
        [sys.executable, str(BACKEND / "benchmarks" / "worker.py"), str(backend), json.dumps(spec)],
        cwd=backend, capture_output=True, text=True,
    )  # fmt: skip
    if run.returncode:
        raise RuntimeError(run.stderr)
    return json.loads(run.stdout)


def row(name: str, version: str, found: dict) -> str:
    statuses = Counter(found["statuses"])
    proven = f"{statuses['optimal']}/{len(found['statuses'])}" if statuses else "-"
    plans = f"{statuses['optimal'] + statuses['feasible']}/{len(found['statuses'])}"
    times = [median(run[key] for run in found["runs"]) for key in ("solver_seconds", "seconds")]
    best = "/".join(map(str, found["best"])) if found["best"] else "-"
    return (
        f"| {name} | {version} | {times[0]:.2f} | {times[1]:.2f} | {plans if statuses else '-'} "
        f"| {proven} | {found['outcome']} | {best} | {found['megabytes']:.0f} |"
    )


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m benchmarks.scheduling")
    parser.add_argument("--baseline", default=BASELINE, help="commit to compare with")
    parser.add_argument("--repeat", type=int, default=3, help="runs of each problem; median counts")
    parser.add_argument("--time-limit", type=float, default=10, help="as in the app: 10 seconds")
    parser.add_argument("--seed", type=int, default=1, help="other artificial graphs")
    parser.add_argument("--only", default="", help="only problems with this in their name")
    arguments = parser.parse_args()
    print(
        "| Problem | Version | Solver s | Total s | Plans | Proven | Outcome "
        "| Best days/paise/visits | MB |\n|---|---|---|---|---|---|---|---|---|"
    )
    with tempfile.TemporaryDirectory(prefix="deadlock-baseline-") as folder:
        before = unpack(arguments.baseline, folder)
        versions = {"before": (before, False), "now": (BACKEND, False), "no order": (BACKEND, True)}
        for name, problem in problems(arguments.seed).items():
            if arguments.only not in name:
                continue
            for version, (backend, without_order) in versions.items():
                if without_order and problem["kind"] != "artificial":
                    continue
                spec = problem | {
                    "repeat": arguments.repeat,
                    "time_limit": arguments.time_limit,
                    "without_order": without_order,
                }
                print(row(name, version, measure(backend, spec)), flush=True)


if __name__ == "__main__":
    main()
