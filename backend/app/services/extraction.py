"""Reads a description: redact, ask the model, check the answer, compare it with the case.

It returns suggestions and stops there. This module must never call the planner.
"""

import logging
import time
from dataclasses import dataclass
from enum import StrEnum
from functools import lru_cache

from app.config import Settings, get_settings
from app.engine.case import Mode
from app.extraction.limits import Limits, TooManyAtOnce, TooManyPerMinute
from app.extraction.prompt import build_prompt
from app.extraction.provider import ExtractionProvider, Failure, ProviderError
from app.extraction.redaction import redact
from app.extraction.suggestions import suggest
from app.extraction.validation import check_output, read_output
from app.rules.models import RuleSet
from app.schemas.case import CaseState
from app.schemas.extraction import AiStatus, ExtractRequest, ExtractResponse, Language
from app.services.catalogue import RuleCatalogue
from app.services.errors import Busy, FieldProblem, InvalidCase, ServiceError
from app.services.information import describe_catalogue

logger = logging.getLogger("deadlock.ai")
TESTED_LANGUAGES = [Language.ENGLISH, Language.HINDI, Language.HINGLISH]
MANUALLY = "Your text is still here. You can also enter the details manually."


FAILURE_COUNTS_FOR = 300  # Seconds. Long enough to be seen, short enough to be about now.
# A text that was refused or an answer that made no sense says nothing about the service.
OUT_OF_ORDER = {Failure.UNAVAILABLE, Failure.TIMEOUT, Failure.QUOTA, Failure.MISCONFIGURED}


class AiState(StrEnum):
    OFF = "off"
    NOT_CONFIGURED = "not_configured"
    CONFIGURED = "configured"
    FAILING = "failing"  # The last answer, a short while ago, was a failure of the service.


class AiError(ServiceError):
    def __init__(
        self, status: int, code: str, message: str, retry_after: int | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.retry_after = retry_after


@dataclass
class Assistant:
    """AI help as configured on this server. `provider` is None without a key and a model."""

    enabled: bool
    provider: ExtractionProvider | None
    limits: Limits
    max_characters: int
    real_cases: bool = False  # Off unless the operator has reviewed the provider's terms.
    failed_at: float | None = None

    def state(self) -> AiState:
        """From what happened last. It never asks the service, because that costs quota."""
        if not self.enabled:
            return AiState.OFF
        if self.provider is None:
            return AiState.NOT_CONFIGURED
        recently = time.monotonic() - FAILURE_COUNTS_FOR
        failing = self.failed_at is not None and self.failed_at > recently
        return AiState.FAILING if failing else AiState.CONFIGURED

    def status(self) -> AiStatus:
        return AiStatus(
            enabled=self.enabled,
            configured=self.provider is not None,
            available=self.enabled and self.provider is not None,
            real_cases=self.real_cases,
            provider="Google Gemini",
            max_description_characters=self.max_characters,
            languages=TESTED_LANGUAGES,
        )

    async def extract(self, request: ExtractRequest, source: RuleCatalogue) -> ExtractResponse:
        if not self.enabled or self.provider is None:
            message = "AI help is not available here. Please enter the details manually."
            raise AiError(503, "ai_not_available", message)
        if request.case.mode is not Mode.DEMO and not self.real_cases:
            message = (
                "AI help is limited to the fictional demonstrations for now. Please enter the "
                "details of a real case manually."
            )
            raise AiError(403, "ai_demonstration_only", message)
        if len(request.description) > self.max_characters:
            limit = f"use at most {self.max_characters} characters"
            raise InvalidCase([FieldProblem("description", limit)])
        rules = source.load(request.case.mode, request.case.scenario_id)
        _check_ids(request.case, rules.rule_set)
        catalogue = describe_catalogue(rules)
        redacted = redact(request.description)
        prompt = build_prompt(catalogue, redacted.text)
        try:
            with self.limits.slot():
                raw = await self.provider.generate(prompt)
            self.failed_at = None
            found = check_output(read_output(raw), catalogue, redacted.text)
        except TooManyAtOnce:
            raise Busy("Several descriptions are being read. Try again shortly.") from None
        except TooManyPerMinute as limit:
            raise _rate_limited(limit.retry_after) from None
        except ProviderError as error:
            # Only our own short hint is logged, never the text or the provider's message.
            logger.warning("Reading a description failed: %s", error)
            if error.failure in OUT_OF_ORDER:
                self.failed_at = time.monotonic()
            raise _for_client(error.failure) from None
        return suggest(
            found, request.case, catalogue, _facts_for_goals(rules.rule_set), redacted.removed
        )

    async def close(self) -> None:
        if self.provider is not None:
            await self.provider.close()


def build_assistant(settings: Settings) -> Assistant:
    provider = None
    key = settings.gemini_api_key.get_secret_value().strip() if settings.gemini_api_key else ""
    if key and settings.gemini_model:
        from app.extraction.gemini import GeminiProvider

        provider = GeminiProvider(
            api_key=key,
            model=settings.gemini_model,
            timeout_seconds=settings.ai_timeout_seconds,
            attempts=settings.ai_max_attempts,
        )
    return Assistant(
        enabled=settings.ai_enabled,
        provider=provider,
        limits=Limits(settings.ai_requests_per_minute, settings.ai_max_concurrent),
        max_characters=settings.ai_max_description_characters,
        real_cases=settings.ai_real_cases,
    )


@lru_cache
def get_assistant() -> Assistant:
    return build_assistant(get_settings())


def _rate_limited(retry_after: int) -> AiError:
    message = f"Too many descriptions were sent. Wait a minute, then try again. {MANUALLY}"
    return AiError(429, "ai_rate_limited", message, retry_after)


def _for_client(failure: Failure) -> AiError:
    match failure:
        case Failure.TIMEOUT:
            message = f"The AI service took too long to answer. Try again. {MANUALLY}"
            return AiError(504, "ai_timeout", message)
        case Failure.RATE_LIMITED:
            return _rate_limited(60)
        case Failure.QUOTA:
            message = f"AI help has reached its limit for now. {MANUALLY}"
            return AiError(429, "ai_quota_reached", message)
        case Failure.REFUSED:
            message = f"The AI service did not accept this text. Try other words. {MANUALLY}"
            return AiError(422, "ai_refused", message)
        case Failure.INVALID_OUTPUT:
            message = f"The AI service gave an answer that we cannot use. Try again. {MANUALLY}"
            return AiError(502, "ai_invalid_answer", message)
        case Failure.MISCONFIGURED:
            message = f"AI help is not set up correctly on this server. {MANUALLY}"
            return AiError(503, "ai_not_available", message)
        case Failure.UNAVAILABLE:
            message = f"The AI service cannot be reached right now. Try again. {MANUALLY}"
            return AiError(503, "ai_unavailable", message, 5)


def _check_ids(case: CaseState, rule_set: RuleSet) -> None:
    named = {"case.held": case.held, "case.goals": case.goals, "case.facts": case.facts}
    problems = [
        FieldProblem(field, f"unknown item {item}")
        for field, items in named.items()
        for item in items
        if item not in rule_set.items
    ]
    if problems:
        raise InvalidCase(problems)


def _facts_for_goals(rule_set: RuleSet) -> dict[str, set[str]]:
    """Which questions the routes to an item ask. Used only to sort questions, so drafts count."""
    facts: dict[str, set[str]] = {}
    for rule in rule_set.rules.values():
        facts.setdefault(rule.obtains, set()).update(c.fact for c in rule.eligibility)
    return facts
