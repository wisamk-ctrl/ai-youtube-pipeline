"""One overlay carries every label (2026-12-01). The final pass laid each label with its own overlay filter, so
every frame of the episode went through seventeen of them, on one thread, though a label is on screen about a
tenth of the time. The labels now arrive as one stream of still frames, each timed to sit under its own window,
and one overlay lays them. Each label must be on screen exactly inside its window and on no other frame."""
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.post import overlays
from pipeline.script_format import Cue

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
CUE = Cue(kind="onscreen", text="x", at_word=0, at_seconds=0.0)


def _run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def _frames(cut: Path, graph: tuple[list[str], str, str]) -> list[str]:
    inputs, chain, last = graph
    out = subprocess.run(["ffmpeg", "-v", "error", "-reinit_filter", "0", "-i", str(cut), *inputs, "-filter_complex", chain,
                          "-map", last, "-f", "framemd5", "-"], capture_output=True, text=True, check=True).stdout
    return [line.rsplit(",", 1)[1].strip() for line in out.splitlines() if line and not line.startswith("#")]


def _expected(cut: Path, cards: list, got: list[str]) -> list[str]:
    """Where the picture must differ from the bare cut: on a frame inside a label's window (as the window prints,
    to the hundredth, ends included) and on no other. Checked against the bare cut, not against the old chain of
    overlays: on Ubuntu's ffmpeg 6.1 (the render runners') that chain put a label up a frame or half a second off its
    window (2026-12-02), so it is no reference; the windows are."""
    plain = _frames(cut, ([], "[0:v]null[v]", "[v]"))
    wins = [(round(c.at, 2), round(c.at + c.seconds, 2)) for c in cards]
    bad = []
    for n, (g, p) in enumerate(zip(got, plain)):
        on = any(a <= round(n / 30, 4) <= b for a, b in wins)
        if on == (g == p):
            bad.append(f"frame {n} ({n / 30:.3f} s): label {'missing' if on else 'outside its window'}")
    return bad


def _joined_cut(tmp_path: Path) -> Path:
    """Six seconds joined without re-encoding from two parts with different colour tags, as a real cut is."""
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    for dest, tags in ((a, []), (b, ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"])):
        _run("-f", "lavfi", "-i", "testsrc2=size=480x270:rate=30", "-t", "3", "-c:v", "libx264", "-preset", "ultrafast",
             "-pix_fmt", "yuv420p", *tags, str(dest))
    (tmp_path / "list.txt").write_text(f"file '{a}'\nfile '{b}'\n")
    cut = tmp_path / "cut.mp4"
    _run("-f", "concat", "-safe", "0", "-i", str(tmp_path / "list.txt"), "-c", "copy", str(cut))
    return cut


def _label(tmp_path: Path, colour: str, box: str) -> Path:
    """A see-through picture with one half-solid box, as a label is."""
    png = tmp_path / f"{colour}.png"
    _run("-f", "lavfi", "-i", "color=c=black@0.0:s=480x270,format=rgba", "-vf", f"drawbox={box}:color={colour}@0.7:t=fill:replace=1",
         "-frames:v", "1", str(png))
    return png


def _cards(tmp_path: Path, times: list[tuple[float, float]]) -> list:
    looks = [("red", "20:20:200:60"), ("blue", "260:20:200:60"), ("green", "20:190:200:60"), ("yellow", "260:190:200:60"),
             ("white", "140:100:200:60")]
    return [overlays.Card(CUE, at, secs, _label(tmp_path, *looks[k % len(looks)])) for k, (at, secs) in enumerate(times)]


def test_one_overlay_lays_every_label_and_each_image_is_read_once(tmp_path):
    cards = [overlays.Card(CUE, 0.5 + 3 * k, 2.0, tmp_path / f"{k}.png") for k in range(17)]
    inputs, chain, last = overlays.card_graph(cards)
    assert chain.count("overlay=") == 1 and "loop" not in chain and "-loop" not in inputs
    assert inputs == [x for c in cards for x in ("-i", str(c.png))]
    assert "shortest" not in chain            # the labels end before the picture does; the picture must not end with them
    assert last == "[v1]"


@needs_ffmpeg
def test_every_label_is_on_screen_exactly_in_its_window(tmp_path):
    """Frame for frame, over a join, with a label before it, one across it, two close together and one that
    runs to the last frame."""
    cut = _joined_cut(tmp_path)
    cards = _cards(tmp_path, [(0.2, 0.9), (2.5, 1.0), (3.6, 0.4), (4.1, 0.5), (5.2, 2.0)])
    new = overlays.card_graph(cards)
    assert new[1].count("overlay=") == 1
    got = _frames(cut, new)
    assert len(got) == 180 and _expected(cut, cards, got) == []


@needs_ffmpeg
def test_labels_out_of_order_are_laid_at_their_own_times(tmp_path):
    cut = _joined_cut(tmp_path)
    cards = _cards(tmp_path, [(4.0, 1.0), (0.5, 1.0), (2.2, 1.0)])
    assert _expected(cut, cards, _frames(cut, overlays.card_graph(cards))) == []


@needs_ffmpeg
def test_labels_on_screen_together_get_an_overlay_each(tmp_path):
    cut = _joined_cut(tmp_path)
    cards = _cards(tmp_path, [(0.5, 2.0), (1.5, 2.0), (4.0, 1.0)])     # the first two share a second
    new = overlays.card_graph(cards)
    assert new[1].count("overlay=") == 2
    got = _frames(cut, new)
    assert _expected(cut, cards, got) == []


@needs_ffmpeg
def test_one_label_alone(tmp_path):
    cut = _joined_cut(tmp_path)
    cards = _cards(tmp_path, [(1.0, 1.5)])
    assert _expected(cut, cards, _frames(cut, overlays.card_graph(cards))) == []
