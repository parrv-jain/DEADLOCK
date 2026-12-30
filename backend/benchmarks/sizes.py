"""How large may a problem be? Artificial graphs of growing size, several random ones of each.

    python -m benchmarks.sizes                   (from `backend`, about ten minutes)
    python -m benchmarks.sizes --only 30

Two problems run at a time, like in the app (MAX_CONCURRENT_PLANS), each with the time limit of the
app for all its objectives together. "Proven" means that no better plan exists. "Only found" means
that the plan is correct and checked, but a better one may exist. "No plan" means that the time was
up before any was found; the app then says so and does not call the documents impossible to recover.
"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from statistics import median

from benchmarks.scheduling import ARTIFICIAL, BACKEND, measure


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m benchmarks.sizes")
    parser.add_argument("--seeds", type=int, default=5, help="random graphs of each size")
    parser.add_argument("--time-limit", type=float, default=10, help="as in the app: 10 seconds")
    parser.add_argument("--only", default="", help="only problems with this in their name")
    arguments = parser.parse_args()
    print(
        "| Problem | Graphs | Median s | Slowest s | Searches proven | Only found | No plan "
        "| Peak MB |\n|---|---|---|---|---|---|---|---|"
    )

    def run(shape: tuple, seed: int) -> dict:
        spec = {"kind": "artificial", "arguments": [*shape, seed], "repeat": 1}
        limits = {"time_limit": arguments.time_limit, "without_order": False}
        return measure(BACKEND, spec | limits)

    with ThreadPoolExecutor(2) as pool:
        for name, shape in ARTIFICIAL.items():
            if arguments.only not in name:
                continue
            seeds = range(1, arguments.seeds + 1)
            found = list(pool.map(lambda seed, shape=shape: run(shape, seed), seeds))
            seconds = [result["runs"][0]["seconds"] for result in found]
            statuses = Counter(status for result in found for status in result["statuses"])
            total = statuses.total()
            none = total - statuses["optimal"] - statuses["feasible"]
            megabytes = max(result["megabytes"] for result in found)
            print(
                f"| {name} | {len(found)} | {median(seconds):.1f} | {max(seconds):.1f} "
                f"| {statuses['optimal']}/{total} | {statuses['feasible']}/{total} "
                f"| {none}/{total} | {megabytes:.0f} |",
                flush=True,
            )


if __name__ == "__main__":
    main()
