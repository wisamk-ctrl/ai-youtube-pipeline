"""No-spend guard. A test run (weekly.yml `test_run`, env NO_SPEND) may not buy voice, face clips or sound:
2026-12-08 two W49-en timing tests re-voiced three changed chunks and emptied the HeyGen API wallet."""
import os


class NoSpend(RuntimeError):
    pass


def guard(what: str) -> None:
    """Call right before a paid request is sent."""
    if os.environ.get("NO_SPEND"):
        raise NoSpend(f"{what}: this is a test run (NO_SPEND), which buys nothing. Test on a week whose voice and "
                      "face clips are already made, or run it as a real render.")
