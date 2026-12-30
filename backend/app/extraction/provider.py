"""What the rest of the app knows about a language model. Another provider only needs this."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol


@dataclass(frozen=True)
class Prompt:
    instructions: str
    content: str  # Holds the user's text. Never mixed into the instructions.
    schema: dict[str, Any]


class Failure(StrEnum):
    MISCONFIGURED = "misconfigured"  # The key or the model is not accepted.
    UNAVAILABLE = "unavailable"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    QUOTA = "quota"
    REFUSED = "refused"
    INVALID_OUTPUT = "invalid_output"


class ProviderError(Exception):
    """Carries only a kind and a short technical hint. The provider's own message can repeat the
    user's text, so it is never kept."""

    def __init__(self, failure: Failure, hint: str = "") -> None:
        super().__init__(f"{failure} {hint}".strip())
        self.failure = failure
        self.hint = hint


class ExtractionProvider(Protocol):
    async def prepare(self) -> None:
        """Slow set-up, done once at start instead of during the first request."""

    async def generate(self, prompt: Prompt) -> str:
        """The model's answer as JSON text, not yet checked. Raises only ProviderError."""

    async def close(self) -> None: ...
