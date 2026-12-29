"""Google Gemini through the official SDK. The only file that knows about Google."""

import asyncio
import logging
from typing import Any

from app.extraction.provider import Failure, Prompt, ProviderError

logger = logging.getLogger("deadlock.ai")
# Extraction needs little reasoning. Every current Flash model accepts "low".
THINKING_LEVEL = "low"
MAX_OUTPUT_TOKENS = 8_192
SECONDS_BEFORE_RETRY = 1.0
TRANSIENT = (500, 502, 503)


class GeminiProvider:
    def __init__(self, api_key: str, model: str, timeout_seconds: float, attempts: int) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._attempts = attempts
        self._client: Any = None
        self._creating = asyncio.Lock()

    async def prepare(self) -> None:
        """Importing the SDK and creating a client block for seconds, so a thread does it."""
        async with self._creating:
            if self._client is None:
                self._client = await asyncio.to_thread(self._create_client)

    def _create_client(self) -> Any:
        from google import genai
        from google.genai import types

        options = types.HttpOptions(
            timeout=int(self._timeout * 1000),
            # Retries are ours, so that all of them together stay within one time limit.
            retry_options=types.HttpRetryOptions(attempts=1),
        )
        return genai.Client(api_key=self._api_key, http_options=options).aio

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def generate(self, prompt: Prompt) -> str:
        await self.prepare()
        try:
            async with asyncio.timeout(self._timeout):
                return await self._with_retries(prompt)
        except TimeoutError:
            raise ProviderError(Failure.TIMEOUT) from None

    async def _with_retries(self, prompt: Prompt) -> str:
        for attempt in range(1, self._attempts + 1):
            try:
                return await self._request(prompt)
            except ProviderError as error:
                if error.failure is not Failure.UNAVAILABLE or attempt == self._attempts:
                    raise
                logger.warning("Gemini attempt %d failed: %s", attempt, error)
            await asyncio.sleep(SECONDS_BEFORE_RETRY * attempt)
        raise AssertionError("unreachable")

    async def _request(self, prompt: Prompt) -> str:
        # The SDK does not export these errors anywhere public yet.
        from google.genai._interactions import (
            APIConnectionError,
            APIError,
            APITimeoutError,
        )

        try:
            answer = await self._client.interactions.create(
                model=self._model,
                system_instruction=prompt.instructions,
                input=prompt.content,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": prompt.schema,
                },
                generation_config={
                    "thinking_level": THINKING_LEVEL,
                    "max_output_tokens": MAX_OUTPUT_TOKENS,
                },
                # Stored by default. This does not switch off Google's abuse monitoring.
                store=False,
                automatic_continuation=False,
            )
        except APITimeoutError:
            raise ProviderError(Failure.TIMEOUT) from None
        except APIConnectionError:
            raise ProviderError(Failure.UNAVAILABLE, "no connection") from None
        except APIError as error:
            raise classify(error.status_code, error.body) from None
        return read_answer(answer.status, answer.output_text)


def classify(status: int | None, body: object) -> ProviderError:
    """Turns an HTTP error into one of our kinds, without keeping its text."""
    text = str(body).lower()
    hint = f"HTTP {status}"
    if status in (401, 403) or (status == 400 and "api key" in text):
        return ProviderError(Failure.MISCONFIGURED, f"{hint}: key not accepted")
    if status == 404:
        return ProviderError(Failure.MISCONFIGURED, f"{hint}: model not found")
    if status == 402:
        return ProviderError(Failure.QUOTA, hint)
    if status == 429:
        # A daily quota is not back in a minute, a rate limit is.
        daily = "quota_exceeded" in text or "perday" in text.replace(" ", "").replace("_", "")
        return ProviderError(Failure.QUOTA if daily else Failure.RATE_LIMITED, hint)
    if status in (408, 504):
        return ProviderError(Failure.TIMEOUT, hint)
    if status in TRANSIENT:
        return ProviderError(Failure.UNAVAILABLE, hint)
    if status is not None and 400 <= status < 500:
        blocked = ("safety", "prohibited_content", "blocklist", "content_blocked", "spii")
        if any(code in text for code in blocked):
            return ProviderError(Failure.REFUSED, hint)
        return ProviderError(Failure.MISCONFIGURED, f"{hint}: request not accepted")
    return ProviderError(Failure.UNAVAILABLE, hint)


def read_answer(status: str, text: str | None) -> str:
    if status == "failed":
        return _refuse(status)
    if status != "completed":  # For example `incomplete`: the JSON was cut off.
        raise ProviderError(Failure.INVALID_OUTPUT, f"status {status}")
    if not text or not text.strip():
        raise ProviderError(Failure.INVALID_OUTPUT, "empty answer")
    return text


def _refuse(status: str) -> str:
    raise ProviderError(Failure.REFUSED, f"status {status}")
