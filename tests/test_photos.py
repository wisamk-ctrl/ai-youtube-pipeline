"""Real photos and generated clips (founder 2026-11-20: "use real photos of individuals related to the companies…
and more animations… digital, then real, then digital"). Photos come only from Wikimedia Commons under a licence
that allows reuse with credit; generated clips never show a real person."""
import shutil
import pytest
from pipeline.post import photos
from pipeline.publish.description import credits_line
from pipeline.script_format import extract_shots, parse_shot


class R:
    def __init__(self, data):
        self._d = data
        self.status_code = 200

    def json(self):
        return self._d

    def raise_for_status(self):
        pass


def page(title, lic, width=2000, artist='<a href="x">Jane Doe</a>'):
    return {"title": title, "imageinfo": [{"url": f"https://upload.wikimedia.org/{title}.jpg", "width": width,
            "thumburl": f"https://upload.wikimedia.org/thumb/{title}.jpg", "descriptionurl": f"https://commons.wikimedia.org/wiki/{title}",
            "extmetadata": {"LicenseShortName": {"value": lic}, "Artist": {"value": artist}}}]}


class Http:
    def __init__(self, pages):
        self.pages, self.params = pages, None

    def get(self, url, params=None, headers=None, timeout=None):
        self.params = params
        return R({"query": {"pages": {str(n): p for n, p in enumerate(self.pages)}}})


def test_shot_kinds_include_photo_and_generated():
    assert parse_shot("Visual: photo Dario Amodei") == ("visual", "photo", "Dario Amodei")
    assert parse_shot("Visual: generated glowing server hall at night, slow dolly") == \
        ("visual", "generated", "glowing server hall at night, slow dolly")


def test_only_reusable_licences_are_picked_and_credited():
    http = Http([page("File:Dario Amodei A.jpg", "CC BY-NC 2.0"), page("File:Dario Amodei B.jpg", "Fair use"),
                 page("File:Dario Amodei small.jpg", "CC BY 4.0", width=400), page("File:Dario Amodei C.jpg", "CC BY-SA 4.0")])
    got = photos.commons_search("Dario Amodei", http=http)
    assert got and got["title"] == "File:Dario Amodei C.jpg"
    assert got["license"] == "CC BY-SA 4.0" and got["author"] == "Jane Doe"
    assert got["provider"] == "Wikimedia Commons" and got["url"].startswith("https://commons.wikimedia.org/")
    assert "Dario Amodei" in http.params["gsrsearch"]


def test_no_reusable_photo_returns_none():
    assert photos.commons_search("Someone", http=Http([page("File:Someone A.jpg", "All rights reserved")])) is None


def test_photo_credits_name_author_and_licence():
    line = credits_line([{"provider": "Wikimedia Commons", "author": "Jane Doe", "license": "CC BY-SA 4.0"},
                         {"provider": "pixabay", "author": "Bob"}], lang="en")
    assert "Wikimedia Commons (Jane Doe, CC BY-SA 4.0)" in line and "Pixabay (Bob)" in line


def test_generation_pack_lists_generated_shots_without_a_clip():
    script = "[Visual: generated city of light at dawn, aerial]\nجملة.\n[Visual: generated server hall, dolly]\nجملة تانية.\n"
    pack = photos.generation_pack(extract_shots(script), own={"server hall, dolly": ["https://x/1.mp4"]})
    assert "city of light at dawn, aerial" in pack and "server hall" not in pack
    assert "visuals.yaml" in pack and "no real person" in pack.lower()


def test_repeated_stock_searches_are_reported():
    script = "".join(f"[Visual: stock neural network animation]\nجملة {n}.\n" for n in range(3)) + \
             "[Visual: photo Satya Nadella]\nجملة.\n"
    assert photos.variety_notes(extract_shots(script)) == [
        "stock search «neural network animation» used 3 times",
        "3 digital shots in a row before a real one (aim for no more than 2)"]


def test_a_photo_must_name_its_subject_in_the_file_title():
    """2026-11-21: "OpenAI headquarters" matched the European Southern Observatory and "Brad Gerstner" a Trump event."""
    http = Http([page("File:Welcome to ESO Headquarters.jpg", "CC BY 4.0"), page("File:OpenAI office in San Francisco.jpg", "CC BY 4.0")])
    assert photos.commons_search("OpenAI headquarters", http=http) is None     # buildings only from photo_pins.yaml (W48)
    assert photos.commons_search("Brad Gerstner", http=Http([page("File:P2025 President Donald Trump.jpg", "Public domain")])) is None


def test_an_exact_commons_file_can_be_named():
    http = Http([page("File:Alibaba Center in Binjiang Hangzhou2021.jpg", "CC BY-SA 4.0")])
    got = photos.commons_search("File:Alibaba Center in Binjiang Hangzhou2021.jpg", http=http)
    assert got["title"] == "File:Alibaba Center in Binjiang Hangzhou2021.jpg" and http.params["titles"].startswith("File:Alibaba")


def test_photos_already_used_in_past_episodes_are_skipped():
    """Founder 2026-11-21: keep changing the head-office photos (different angles) from video to video."""
    http = Http([page("File:Googleplex A.jpg", "CC BY 4.0"), page("File:Googleplex B.jpg", "CC BY 4.0")])
    assert photos.commons_search("Googleplex", http=http, avoid={"File:Googleplex A.jpg"})["title"] == "File:Googleplex B.jpg"


def test_used_photos_are_recorded_per_week_and_avoided_elsewhere(tmp_path):
    """Founder 2026-11-21: vary the head-office and people photos from video to video."""
    f = tmp_path / "photos_used.json"
    photos.record_used(f, "2026-W47-en", ["File:Googleplex HQ (cropped).jpg"])
    photos.record_used(f, "2026-W48-en", ["File:NVIDIA Headquarters.jpg"])
    assert photos.used_elsewhere(f, "2026-W48-en") == {"File:Googleplex HQ (cropped).jpg"}
    assert photos.used_elsewhere(tmp_path / "missing.json", "W") == set()


def test_the_director_asks_for_people_and_head_office_photos():
    from pipeline.scripting import director
    assert "headquarters" in director.SYSTEM and "names a person" in director.SYSTEM


def test_a_father_s_name_inside_a_son_s_does_not_match():
    """W48-en: "Hamdan bin Mohammed bin Rashid Al Maktoum" went out as Sheikh Mohammed bin Rashid."""
    need = photos._name_words("Mohammed bin Rashid Al Maktoum")
    assert not photos.names_person("File:Hamdan bin Mohammed bin Rashid Al Maktoum at WEF.jpg", need)
    assert photos.names_person("File:Mohammed bin Rashid Al Maktoum 2019.jpg", need)
    assert not photos.names_person("File:Rashid Al Maktoum, Mohammed bin.jpg", need)    # words out of order


def test_a_building_comes_only_from_the_pins(tmp_path, monkeypatch):
    pins = tmp_path / "pins.yaml"
    pins.write_text('"NVIDIA headquarters": "File:Nvidia Endeavor.jpg"\n', encoding="utf-8")
    assert photos.pinned("nvidia  Headquarters", pins) == "File:Nvidia Endeavor.jpg"
    assert photos.pinned("HUMAIN headquarters", pins) is None
    assert photos.is_place("HUMAIN headquarters") and not photos.is_place("Jensen Huang")


def test_photo_shots_carry_a_name_label_after_a_bar():
    """Founder 2026-11-21: a person's photo shows their name (and role) — the audience is the general public."""
    from pipeline.post import visual_assets as va
    assert va.photo_parts("File:Dario Amodei in 2023.jpg | Dario Amodei, CEO of Anthropic") == \
        ("File:Dario Amodei in 2023.jpg", "Dario Amodei", "CEO of Anthropic")
    assert va.photo_parts("Googleplex") == ("Googleplex", "", "")
    html = va.name_html("Dario Amodei", "CEO of Anthropic", 1920, 1080)
    assert "Dario Amodei" in html and "CEO of Anthropic" in html and "background:transparent" in html


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")   # the bare tests run has none (tests.yml)
def test_photo_clip_overlays_the_label(tmp_path):
    import subprocess
    import numpy as np
    from pipeline.post import visual_assets as va
    img, lab = tmp_path / "p.png", tmp_path / "l.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=640x360", "-frames:v", "1", str(img)], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=320x180,format=rgba",
                    "-vf", "geq=r='255':g='0':b='0':a='if(gt(Y,120),255,0)'", "-frames:v", "1", str(lab)], check=True)
    out = va.photo_clip(img, 1.0, tmp_path / "o.mp4", 320, 180, 10, label=lab)
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-sseof", "-0.2", "-i", str(out), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(180, 320, 3)
    assert px[170, 160, 0] > 150 and px[170, 160, 1] < 100       # the label's red at the bottom
    assert abs(int(px[40, 160, 0]) - int(px[40, 160, 1])) < 30     # the photo's grey above it


def test_the_director_asks_for_a_name_under_every_person_photo():
    from pipeline.scripting import director
    assert "| Name, role" in director.SYSTEM



def test_heads_of_state_and_royals_need_a_hand_checked_pin():
    from pipeline.post.photos import needs_pin
    for who in ("Sheikh Mohamed bin Zayed Al Nahyan", "Sheikh Tahnoon bin Zayed", "Mohammed bin Salman",
                "Crown Prince Mohammed bin Salman", "Sheikh Hamdan bin Mohammed"):
        assert needs_pin(who), who


def test_every_person_needs_a_hand_checked_photo():
    """2026-12-23: «photo Melvin Johnson» showed two men in a vintage press photo as Google's Gemini lead."""
    from pipeline.post.photos import needs_pin
    for who in ("Melvin Johnson", "Jensen Huang", "Dario Amodei", "Sam Altman"):
        assert needs_pin(who), who
    for other in ("NVIDIA headquarters", "File:Brad Smith 2023.jpg", "Local:wissam.jpg", ""):
        assert not needs_pin(other), other


def test_a_pin_matches_the_name_however_it_is_styled(tmp_path):
    """2026-11-30: leaders are shown only from pins, and the director may write 'His Highness Sheikh …'."""
    from pipeline.post.photos import pinned
    pins = tmp_path / "pins.yaml"
    pins.write_text('"Mohamed bin Zayed Al Nahyan": "File:X.jpg"\n"Omar Sultan Al Olama": "File:Y.jpg"\n', encoding="utf-8")
    assert pinned("His Highness Sheikh Mohamed bin Zayed Al Nahyan", pins) == "File:X.jpg"
    assert pinned("H.E. Omar Sultan Al Olama", pins) == "File:Y.jpg"
    assert pinned("Sheikh Tahnoon bin Zayed Al Nahyan", pins) is None


def test_the_real_pin_file_parses_and_every_pin_names_a_file():
    import yaml
    from pathlib import Path
    pins = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/photo_pins.yaml").read_text(encoding="utf-8")) or {}
    assert pins and all(str(v).startswith("File:") for v in pins.values())


def test_a_local_photo_comes_from_the_episode_folder_with_its_own_credit(tmp_path):
    """Founder 2026-12-12: the GITEX wrap-up shows the organiser's own media-centre photos (the Joby air taxi, the
    boxing robots), kept in reviewed/<week>/photos/ and credited from photos/credits.yaml."""
    d = tmp_path / "photos"
    d.mkdir()
    (d / "joby.jpg").write_bytes(b"jpg")
    (d / "credits.yaml").write_text("joby.jpg: {provider: GITEX GLOBAL, author: GITEX GLOBAL media centre, "
                                    "license: press photo, url: 'https://www.gitex.com/media/photo-gallery'}\n")
    path, credit = photos.local_photo("Local:joby.jpg", d)
    assert path == d / "joby.jpg"
    assert credit["provider"] == "GITEX GLOBAL" and credit["title"] == "joby.jpg"
    assert "GITEX GLOBAL (GITEX GLOBAL media centre, press photo)" in credits_line([credit], "en")


def test_a_local_photo_without_its_file_or_credit_is_not_shown(tmp_path):
    d = tmp_path / "photos"
    d.mkdir()
    assert photos.local_photo("Local:missing.jpg", d) is None
    (d / "nocredit.jpg").write_bytes(b"jpg")
    assert photos.local_photo("Local:nocredit.jpg", d) is None   # never on screen without a credit
    assert photos.local_photo("Local:../escape.jpg", d) is None


def test_a_replaced_local_photo_is_not_served_from_the_shot_cache(tmp_path):
    # GITEX 2026-12-12: the My View photo file was swapped under the same name; the cache must not replay the old one
    from pipeline.post.visual_assets import shot_cache_key
    (tmp_path / "hall.jpg").write_bytes(b"robot head")
    first = shot_cache_key("photo", "Local:hall.jpg", 1, 1920, 1080, 30, "house", tmp_path)
    assert first == shot_cache_key("photo", "Local:hall.jpg", 1, 1920, 1080, 30, "house", tmp_path)
    (tmp_path / "hall.jpg").write_bytes(b"government hall")
    assert shot_cache_key("photo", "Local:hall.jpg", 1, 1920, 1080, 30, "house", tmp_path) != first
    # other shots keep their key whatever the folder holds
    assert shot_cache_key("stock", "server racks", 1, 1920, 1080, 30, "house", tmp_path) == \
        shot_cache_key("stock", "server racks", 1, 1920, 1080, 30, "house", tmp_path / "nowhere")


def test_stock_clips_come_back_after_four_weeks(tmp_path):
    """Founder 2026-12-15: a clip shown in an episode may be used again once that episode is 4 weeks old."""
    import json
    from datetime import date
    from pipeline.post import photos
    f = tmp_path / "stock_used.json"
    photos.record_used(f, "2026-W45", ["pixabay_1"])                       # its date comes from its name (8 Nov)
    photos.record_used(f, "2026-W50", ["pixabay_2"])                       # 13 Dec
    photos.record_used(f, "2026-s2e04-sovereign-ai", ["pixabay_3"], on="2026-12-17")
    photos.record_used(f, "2026-s1e01-gpu", ["pixabay_4"])                 # no date known: counts as recent
    today = date(2026, 12, 20)
    assert photos.used_elsewhere(f, "2026-W51") == {"pixabay_1", "pixabay_2", "pixabay_3", "pixabay_4"}
    assert photos.used_elsewhere(f, "2026-W51", 28, today) == {"pixabay_2", "pixabay_3", "pixabay_4"}
    assert json.loads((tmp_path / "stock_used.dates.json").read_text())["2026-s2e04-sovereign-ai"] == "2026-12-17"
