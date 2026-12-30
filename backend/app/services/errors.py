"""Problems that a client can act on. The API turns them into one error format."""

from dataclasses import dataclass


@dataclass(frozen=True)
class FieldProblem:
    field: str | None  # Path in the request, such as `case.goals`.
    message: str


class ServiceError(Exception):
    status = 400
    code = "bad_request"
    retry_after: int | None = None  # Seconds.

    def __init__(self, message: str, details: list[FieldProblem] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or []


class InvalidCase(ServiceError):
    status = 422
    code = "invalid_case"

    def __init__(self, details: list[FieldProblem]) -> None:
        super().__init__("The request does not fit the selected rules.", details)


class UnknownScenario(ServiceError):
    status = 404
    code = "unknown_scenario"


class Busy(ServiceError):
    status = 503
    code = "busy"
    retry_after = 5


class TooManyRequests(ServiceError):
    status = 429
    code = "too_many_requests"

    def __init__(self, retry_after: int) -> None:
        wait = f"{retry_after} seconds" if retry_after < 90 else f"{-(-retry_after // 60)} minutes"
        super().__init__(
            f"Too many requests came from your connection. Wait {wait}, then try again."
        )
        self.retry_after = retry_after
