"""Headers that tell browsers and caches how to treat every answer of this API."""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

ALWAYS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    # An answer can contain a whole case. No browser or proxy may keep a copy.
    "Cache-Control": "no-store",
}
# An answer is data. If a browser is made to open one as a page, nothing in it may run.
DATA_ONLY = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
}
# Only while HTTPS is certain. Browsers ignore it over HTTP.
HTTPS_ONLY = {"Strict-Transport-Security": "max-age=31536000"}
PAGES = ("/docs",)  # Swagger UI, which exists only on a developer's computer.


class SecurityHeaders:
    def __init__(self, app: ASGIApp, https: bool) -> None:
        self.app = app
        self.always = ALWAYS | (HTTPS_ONLY if https else {})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = self.always | ({} if scope["path"].startswith(PAGES) else DATA_ONLY)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                own = MutableHeaders(scope=message)
                for name, value in headers.items():
                    own[name] = value
            await send(message)

        await self.app(scope, receive, send_with_headers)
