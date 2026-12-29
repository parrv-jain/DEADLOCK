"""What "best" means. Days, rupees and visits are never added together directly."""

from dataclasses import astuple, dataclass
from enum import StrEnum
from math import gcd


class Objective(StrEnum):
    FASTEST = "fastest"
    CHEAPEST = "cheapest"
    FEWEST_VISITS = "fewest_visits"
    BALANCED = "balanced"


@dataclass(frozen=True)
class Totals:
    elapsed_days: int
    cost_paise: int
    visits: int


# The first entry is the objective. The others only choose between plans that are equal so far.
PRIORITIES = {
    Objective.FASTEST: ("elapsed_days", "cost_paise", "visits"),
    Objective.CHEAPEST: ("cost_paise", "elapsed_days", "visits"),
    Objective.FEWEST_VISITS: ("visits", "elapsed_days", "cost_paise"),
}
SINGLE_OBJECTIVES = tuple(PRIORITIES)


@dataclass(frozen=True)
class Weights:
    """How much each measure counts in a balanced plan. Only the proportions matter."""

    time: int = 1
    cost: int = 1
    visits: int = 1

    def __post_init__(self) -> None:
        values = astuple(self)
        if any(not 0 <= value <= 100 for value in values) or not any(values):
            raise ValueError("weights must be from 0 to 100, and at least one must be above 0")


@dataclass(frozen=True)
class BalanceScale:
    """Turns each measure into "how far from its best", so that different units compare fairly.

        score = sum over measures of  weight * (value - best) / spread

    `best` is the lowest value any plan can have. `spread` is the distance from there to the
    highest value among the fastest, cheapest and fewest-visits plans, and at least 1.
    """

    best: Totals
    spread: Totals
    weights: Weights
    proven: bool  # False if a time limit left one of the three plans unproven.

    @classmethod
    def from_plans(cls, plans: list[Totals], weights: Weights, proven: bool) -> "BalanceScale":
        columns = list(zip(*(astuple(plan) for plan in plans), strict=True))
        best = Totals(*(min(column) for column in columns))
        spread = Totals(*(max(1, max(column) - min(column)) for column in columns))
        return cls(best, spread, weights, proven)

    def coefficients(self) -> tuple[int, int, int]:
        """The score multiplied by all three spreads. Whole numbers, so nothing is rounded."""
        time, cost, visits = astuple(self.spread)
        raw = (
            self.weights.time * cost * visits,
            self.weights.cost * time * visits,
            self.weights.visits * time * cost,
        )
        divisor = gcd(*raw)
        return raw[0] // divisor, raw[1] // divisor, raw[2] // divisor

    def score(self, totals: Totals) -> int:
        values = zip(self.coefficients(), astuple(totals), strict=True)
        return sum(coefficient * value for coefficient, value in values)
