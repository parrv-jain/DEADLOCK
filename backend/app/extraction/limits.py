"""Protects the quota. Counted per server process: several instances each get their own limit."""

import time
from collections import deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager

WINDOW_SECONDS = 60


class TooManyAtOnce(Exception):
    pass


class TooManyPerMinute(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__(retry_after)
        self.retry_after = retry_after


class Limits:
    """Used only from the event loop, so it needs no lock."""

    def __init__(
        self, per_minute: int, at_once: int, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._per_minute = per_minute
        self._at_once = at_once
        self._clock = clock
        self._started: deque[float] = deque()
        self._running = 0

    @contextmanager
    def slot(self) -> Iterator[None]:
        now = self._clock()
        while self._started and now - self._started[0] >= WINDOW_SECONDS:
            self._started.popleft()
        if self._running >= self._at_once:
            raise TooManyAtOnce
        if len(self._started) >= self._per_minute:
            raise TooManyPerMinute(int(WINDOW_SECONDS - (now - self._started[0])) + 1)
        self._started.append(now)
        self._running += 1
        try:
            yield
        finally:
            self._running -= 1
