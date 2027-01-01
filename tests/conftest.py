

import pytest as _pytest


@_pytest.fixture(autouse=True)
def _no_eleven_budget_calls(monkeypatch, request):
    """The ElevenLabs budget check reads the account over the network; tests of the voice step skip it
    (tests/test_eleven_budget.py tests it with a fake)."""
    if request.module.__name__.endswith("test_eleven_budget"):
        return
    from pipeline.video import eleven_tts
    monkeypatch.setattr(eleven_tts, "budget_check", lambda *a, **k: None)


@_pytest.fixture(autouse=True)
def _no_release_or_ledger(monkeypatch, tmp_path_factory, request):
    """The voice and face stores read and write the week's GitHub release, and the spend guards write a ledger under
    data/spend: in tests nothing leaves the machine and nothing lands in the repository (tests/test_spend_guards.py
    tests both with fakes)."""
    from pipeline import budget
    from pipeline.video import faces, store
    monkeypatch.setattr(store, "remote", lambda tag, name: None)
    monkeypatch.setattr(store, "upload", lambda files, tag: {f.name: f"https://release/{tag}/{f.name}" for f in files})
    if not request.module.__name__.endswith("test_spend_guards"):
        monkeypatch.setattr(faces, "keep_clip", lambda url, dest, tag: None)
    monkeypatch.setenv("SPEND_LEDGER_DIR", str(tmp_path_factory.mktemp("spend")))
    for var in ("ANTHROPIC_APPROVED_USD", "HEYGEN_APPROVED_USD", "FACE_APPROVED_CREDITS", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    budget.reset()
    yield
    budget.reset()


@_pytest.fixture(autouse=True)
def _no_council_calls(monkeypatch, request):
    """The review panel calls Claude and the outside models; only its own tests (test_council*) run it."""
    if request.module.__name__.split(".")[-1].startswith("test_council"):
        return
    from pipeline.scripting import council
    monkeypatch.setattr(council, "run", lambda *a, **k: None)


@_pytest.fixture(autouse=True)
def _tests_run_as_if_on_main(monkeypatch):
    """scripts/push_main.sh reads the branch a run started on; a pull request's own test run is on one."""
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)
