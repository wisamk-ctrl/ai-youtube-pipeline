

import pytest as _pytest


@_pytest.fixture(autouse=True)
def _no_eleven_budget_calls(monkeypatch, request):
    """The ElevenLabs budget check reads the account over the network; tests of the voice step skip it
    (tests/test_eleven_budget.py tests it with a fake)."""
    if request.module.__name__.endswith("test_eleven_budget"):
        return
    from pipeline.video import eleven_tts
    monkeypatch.setattr(eleven_tts, "budget_check", lambda *a, **k: None)
