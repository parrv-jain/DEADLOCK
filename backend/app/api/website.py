"""For hosting where this server has a public address of its own, apart from the website.

The server of the website proves with a secret that a request came through it, and says which
visitor it answers. Everybody else is refused, so nobody can pass by the website's protections or
invent addresses to escape the limits. Without a secret, this does nothing.
"""

import logging
from hmac import compare_digest

from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.errors import error_response

logger = logging.getLogger("deadlock.website")
SECRET, VISITOR = b"x-deadlock-proxy", b"x-deadlock-visitor"
# Asked by the platform, which has no secret. The answer says only that the process runs.
PUBLIC = "/health/live"
REPLACED = {SECRET, VISITOR, b"x-forwarded-for"}


class OnlyThroughWebsite:
    def __init__(self, app: ASGIApp, secret: str) -> None:
        self.app = app
        self._secret = secret.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == PUBLIC:
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        if not compare_digest(headers.get(SECRET, b""), self._secret):
            logger.warning("refused: without the secret of the website")
            message = "This address answers only the DEADLOCK website."
            refusal = error_response(403, "origin_not_allowed", message)
            await refusal(scope, receive, send)
            return
        # From here on, the visitor counts as the one who is connected. The secret goes no further.
        visitor = headers.get(VISITOR, b"").decode("latin-1").strip()
        others = [(name, value) for name, value in scope["headers"] if name not in REPLACED]
        await self.app(scope | {"client": (visitor, 0), "headers": others}, receive, send)
