"""A script edited after the score run is voiced in its new words (W53, 2027-01-01)."""
import json

import pytest

import run_pipeline


def test_a_pack_without_a_stamp_is_cut_again(tmp_path, monkeypatch):
    out = tmp_path / "2026-W99"
    out.mkdir()
    (out / "script.md").write_text("new words", encoding="utf-8")
    (out / "voice_pack.json").write_text(json.dumps({"chunks": [{"id": "01-voice", "text": "old words"}]}))
    calls = []
    monkeypatch.setattr(run_pipeline, "_face_words_from_style", lambda *a: None)
    monkeypatch.setattr(run_pipeline, "phase_voicepack", lambda cfg, o: calls.append(o))

    class Stop(Exception):
        pass

    def stop(*a):
        raise Stop

    monkeypatch.setattr(run_pipeline, "_sources_gate", stop)
    for _ in range(2):   # the second run finds the stamp of the same script and keeps the pack
        with pytest.raises(Stop):
            run_pipeline.phase_assemble({}, out, listen_only=True)
    assert calls == [out]
