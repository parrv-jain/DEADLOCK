"""No test may reach the AI service, even if this computer has a key in backend/.env."""

import pytest

from app.extraction.limits import Limits
from app.main import app
from app.services.extraction import Assistant, get_assistant


@pytest.fixture(autouse=True)
def no_ai_service():
    without_key = Assistant(True, None, Limits(per_minute=1000, at_once=10), 2_000)
    app.dependency_overrides[get_assistant] = lambda: without_key
    yield
    app.dependency_overrides.pop(get_assistant, None)
