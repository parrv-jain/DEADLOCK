"""TEST ONLY: a backend with a database of its own, for the walkthrough frontend/e2e/saved.mjs.

    python -m tests.saved_cases_stack        (from `backend`; stop it with Ctrl+C)

The walkthrough has to restart the backend, cut the database off and let time pass. None of that
may happen to the real ones. So this creates a disposable database, starts a backend that uses it,
and drops the database at the end. A second port takes the orders of the walkthrough. It listens
only on this computer, and its orders reach nothing but the two things created here.
"""

import json
import os
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.request import urlopen

from sqlalchemy import Engine, text

from app.config import get_settings
from app.db.base import Base
from app.db.session import build_engine
from tests.disposable import age, disposable_database, interrupt, migrate, wipe

HOST = "127.0.0.1"
PORT = int(os.environ.get("STACK_PORT", "8100"))
SITE = os.environ.get("SITE_URL", "http://localhost:3100")
BACKEND = Path(__file__).resolve().parent.parent
TABLES = ("session_owners", "recovery_sessions", "case_revisions", "plans", "replanning_events")


class Stack:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._server: subprocess.Popen | None = None

    def start(self, approved: bool = False) -> None:
        """`approved` simulates that somebody approved the real rules. See approved.py."""
        app = ["--factory", "tests.approved:server"] if approved else ["app.main:app"]
        address = self._engine.url.render_as_string(hide_password=False)
        self._server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", *app, "--host", HOST, "--port", str(PORT)],
            cwd=BACKEND,
            env=os.environ | {"DATABASE_URL": address, "CORS_ORIGINS": SITE},
        )
        for _ in range(150):
            try:
                with urlopen(f"http://{HOST}:{PORT}/api/v1/health", timeout=1):
                    return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("The backend did not start")

    def stop(self) -> None:
        """At once, as in a crash. What was reported as saved has to survive that."""
        if self._server:
            self._server.kill()
            self._server.wait()
            self._server = None

    def order(self, path: str) -> object:
        match path:
            case "/restart":
                self.stop()
                self.start()
            case "/restart-with-test-approval":
                self.stop()
                self.start(approved=True)
            case "/stop":
                self.stop()
            case "/database-off":
                interrupt(self._engine.url, True)
            case "/database-on":
                interrupt(self._engine.url, False)
            case "/empty":
                wipe(self._engine, list(Base.metadata.tables))
            case "/a-month-passes":
                age(self._engine, 31)
            case "/count":
                with self._engine.connect() as connection:
                    count = "SELECT count(*) FROM "
                    return {name: connection.scalar(text(count + name)) for name in TABLES}
            case _:
                raise KeyError(path)
        return {}


def main() -> None:
    with disposable_database() as url:
        engine = build_engine(url.render_as_string(hide_password=False), get_settings())
        migrate(engine, "head")
        stack = Stack(engine)

        class Orders(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                if self.path == "/end":  # Like Ctrl+C, for a script that started this.
                    self.send_response(204)
                    self.end_headers()
                    raise KeyboardInterrupt
                try:
                    status, reply = 200, stack.order(self.path)
                except KeyError:
                    status, reply = 404, {}
                self.send_response(status)
                self.end_headers()
                self.wfile.write(json.dumps(reply).encode())

            def log_message(self, *_: object) -> None:
                pass

        try:
            stack.start()
            print(f"Backend on {PORT} with a disposable database, orders on {PORT + 1}", flush=True)
            HTTPServer((HOST, PORT + 1), Orders).serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stack.stop()
            engine.dispose()


if __name__ == "__main__":
    main()
