import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
os.environ["DATABASE_URL"] = ":memory:"


@pytest.fixture(autouse=True)
def disable_real_llm(monkeypatch):
    """Keep the test suite deterministic and offline unless a test enables a mock."""
    from app.services import llm

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    llm.reset_quota_state()
    yield
    llm.reset_quota_state()
