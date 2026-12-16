"""CI and run machinery: the workflow invariants from the 2026-11-07 engineering review."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
sys.path.insert(0, str(ROOT / "scripts"))


def _wf(name):
    return yaml.safe_load((WF / name).read_text(encoding="utf-8"))


def test_every_workflow_parses():
    for f in WF.glob("*.yml"):
        assert isinstance(yaml.safe_load(f.read_text(encoding="utf-8")), dict), f


def test_every_channel_schedule_picks_a_check():
    """2026-11-20: Friday's cron was 41 11 * * 5 but the step still matched the old Saturday slot (* * 6), so the
    Friday script-watch would have run with no check name."""
    text = (WF / "channel.yml").read_text(encoding="utf-8")
    crons = re.findall(r"cron:\s*['\"]([^'\"]+)['\"]", text)
    assert crons
    for c in crons:
        assert f'"{c}") c=' in text, f"schedule {c} has no matching case in the Run step"


def test_weekly_runs_one_at_a_time_per_week_and_never_cancels():
    c = _wf("weekly.yml")["concurrency"]
    assert "inputs.week" in c["group"] and "scheduled" in c["group"]
    assert c["cancel-in-progress"] is False
    assert _wf("preview.yml")["concurrency"]["cancel-in-progress"] is False


def test_week_artifacts_kept_90_days_and_partial_work_uploaded_apart():
    text = (WF / "weekly.yml").read_text(encoding="utf-8")
    assert "retention-days: 30" not in text
    steps = _wf("weekly.yml")["jobs"]["render"]["steps"]
    partial = [s for s in steps if s.get("with", {}).get("name", "").endswith("partial-week-${{ inputs.week }}")]
    assert partial and partial[0]["if"] == "failure()"
    # The finder asks the API for the exact name, so partial-week-* is never taken for the week.
    assert "`week-${{ inputs.week }}`]" in text and "listArtifactsForRepo" in text and "name: n," in text


def test_partial_work_is_kept_14_days_and_3_for_a_timing_test():
    """2026-12-11 (storage savings): partial-week-* 14 days, test-partial-week-* 3. Every reader (preview, publish-pack,
    week-files) skips expired artifacts, so an expired partial falls back to week-<week>, never to an error mid-run."""
    steps = _wf("weekly.yml")["jobs"]["render"]["steps"]
    partial = [s for s in steps if s.get("with", {}).get("name", "").endswith("partial-week-${{ inputs.week }}")]
    assert partial[0]["with"]["retention-days"] == "${{ inputs.test_run && 3 || 14 }}"
    for f in ("preview.yml", "publish-pack.yml", "week-files.yml"):
        text = (WF / f).read_text(encoding="utf-8")
        assert "partial-week-" in text and ("!a.expired" in text or "expired|not" in text), f


def test_every_job_has_a_timeout():
    """2026-12-01: three preview runs hung 360 minutes each (GitHub's default). Every job sets its own
    timeout-minutes, about three times its 95th-percentile duration and at least 10 (2026-12-11)."""
    missing = []
    for f in sorted(WF.glob("*.yml")):
        for name, job in (yaml.safe_load(f.read_text(encoding="utf-8")).get("jobs") or {}).items():
            t = job.get("timeout-minutes")
            if not isinstance(t, int) or not 0 < t < 360:
                missing.append(f"{f.name}:{name}")
    assert not missing, f"jobs without a timeout-minutes under 360: {missing}"


def test_a_timing_test_run_never_touches_the_weeks_artifact_or_the_founder():
    """2026-11-21: a render run to measure speed (test_run) saves as test-week-<week>, and reports, chains,
    previews, alerts and issue closing are all off for it."""
    wf = _wf("weekly.yml")
    assert wf[True]["workflow_dispatch"]["inputs"]["test_run"]["type"] == "boolean"
    steps = wf["jobs"]["render"]["steps"]
    uploads = [s for s in steps if "upload-artifact" in str(s.get("uses", "")) and "week-" in s.get("with", {}).get("name", "")
               and "-en" not in s["with"]["name"]]
    assert uploads and all("inputs.test_run && 'test-'" in s["with"]["name"] for s in uploads)
    gated = [s for s in steps if s.get("name", "").startswith(("Chain", "Breaking", "Report the edit", "Close run-failed"))]
    assert len(gated) == 6 and all("!inputs.test_run" in str(s.get("if", "")) for s in gated)
    assert "!inputs.test_run" in wf["jobs"]["alert"]["if"]


def test_the_render_job_makes_the_preview_itself():
    wf = _wf("weekly.yml")
    chain = [s for s in wf["jobs"]["render"]["steps"] if s.get("name", "").startswith("Chain — rendered")][0]
    assert "scripts/preview.sh all" in chain["run"] and "gh workflow run preview.yml" not in chain["run"]
    assert "scripts/preview.sh" in str(_wf("preview.yml")["jobs"]["preview"]["steps"])


def test_script_run_refuses_to_shadow_a_rendered_week():
    wf = _wf("weekly.yml")
    assert wf[True]["workflow_dispatch"]["inputs"]["force"]["type"] == "boolean"
    guard = [s for s in wf["jobs"]["script"]["steps"] if s.get("name") == "Refuse to shadow a rendered week"]
    assert guard and "!inputs.force" in guard[0]["if"] and "talking_head" in guard[0]["run"]


def test_workflows_install_from_the_lock():
    for f in WF.glob("*.yml"):
        assert "pip install -r requirements.txt" not in f.read_text(encoding="utf-8"), f
    lock = (ROOT / "requirements.lock").read_text(encoding="utf-8")
    pins = dict(re.findall(r"^([A-Za-z0-9_.\-]+)==(\S+)", lock, re.M))
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^([A-Za-z0-9_.\-]+)", line.strip())
        if m and not line.strip().startswith("#"):
            name = m.group(1).lower().replace("_", "-")
            assert name in {k.lower().replace("_", "-") for k in pins}, f"{name} missing from requirements.lock"


def test_caches_for_whisper_and_chromium():
    uses = [s for s in _wf("weekly.yml")["jobs"]["render"]["steps"] if s.get("uses", "").startswith("actions/cache")]
    paths = {s["with"]["path"] for s in uses}
    assert {"~/.cache/huggingface", "~/.cache/ms-playwright"} <= paths
    assert any("WHISPER_MODEL" in s["with"]["key"] for s in uses)


def test_failures_carry_the_error_and_close_per_job_type():
    wf = _wf("weekly.yml")
    for job in ("script", "render"):
        assert wf["jobs"][job]["outputs"]["error"] == "${{ steps.fail.outputs.error }}"
        fail = [s for s in wf["jobs"][job]["steps"] if s.get("id") == "fail"][0]
        assert fail["if"] == "failure()" and "error.txt" in fail["run"] and "openssl rand" in fail["run"]
        close = [s for s in wf["jobs"][job]["steps"] if str(s.get("name", "")).startswith("Close run-failed")][0]
        assert f"Run failed: {job} job" in close["with"]["script"] or f"which: '{job}'" in close["with"]["script"]
    alert = wf["jobs"]["alert"]["steps"][-1]
    assert "needs.render.outputs.error" in alert["env"]["RENDER_ERROR"]
    assert "script-review" in alert["with"]["script"]           # render failures reach the review issue
    assert "outputs.error }}" not in alert["with"]["script"]     # never spliced into the JS


def test_radar_decide_has_no_eval_and_no_spliced_outputs():
    text = (WF / "radar-decide.yml").read_text(encoding="utf-8")
    assert "eval " not in text
    for step in _wf("radar-decide.yml")["jobs"]["decide"]["steps"]:
        body = step.get("run", "") + step.get("with", {}).get("script", "")
        assert "steps.apply.outputs" not in body, step.get("name")


def test_radar_comment_parsing():
    import radar_comment as rc
    kind, name, flags = rc.parse("/promote Reflection AI --track models --group us --ar ريفلكشن --alias Beam\nthanks")
    assert (kind, name) == ("promote", "Reflection AI")
    assert flags == ["--track", "models", "--group", "us", "--ar", "ريفلكشن", "--alias", "Beam"]
    assert rc.parse("/ignore Some Startup") == ("ignore", "Some Startup", [])
    # Shell syntax stays text: no command runs, it is one argument value.
    assert rc.parse("/promote X --track models --group us --ar $(touch pwned)")[2][-2:] == ["$(touch", "pwned)"]
    for bad in ("/promote X --track models --evil 1", "/promote X --ar 'open", "hello", "/ignore  "):
        with pytest.raises(ValueError):
            rc.parse(bad)
    assert rc.branch_for("Reflection AI!") == "watchlist/reflection-ai"


def test_radar_comment_outputs_use_heredocs(tmp_path):
    import radar_comment as rc
    out = tmp_path / "out"
    rc.write_outputs(str(out), {"name": "A\nkind=evil", "result": "line1\nline2"})
    text = out.read_text(encoding="utf-8")
    assert re.search(r"^name<<EOF_[0-9a-f]{24}$", text, re.M)
    assert "\nkind=evil\n" in text            # inside the heredoc, so only data
    assert text.count("<<EOF_") == 2


def test_run_pipeline_writes_error_txt(tmp_path):
    import run_pipeline
    try:
        raise RuntimeError("HeyGen said no")
    except RuntimeError as e:
        p = run_pipeline.write_error(tmp_path, e)
    assert "RuntimeError: HeyGen said no" in p.read_text(encoding="utf-8") and "Traceback" in p.read_text(encoding="utf-8")
    p = run_pipeline.write_error(tmp_path, SystemExit("phase video: 2 unsourced claims"))
    assert p.read_text(encoding="utf-8").strip() == "phase video: 2 unsourced claims"
    assert run_pipeline.write_error(None, RuntimeError()) is None


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_clip_never_leaves_details_or_fence_open():
    clip = ROOT / ".github" / "scripts" / "clip.js"
    body = "head\n<details><summary>s</summary>\n\n```\n" + "سطر طويل\n" * 20000 + "```\n</details>\ntail"
    js = f"const c=require({json.dumps(str(clip))});const b=require('fs').readFileSync(0,'utf8');" \
         "const r=c(b);process.stdout.write(JSON.stringify({r, short: c('short')}))"
    res = json.loads(subprocess.run(["node", "-e", js], input=body, capture_output=True, text=True,
                                    check=True, env={**os.environ}).stdout)
    r = res["r"]
    assert len(r) <= 64000 and res["short"] == "short"
    assert len(re.findall(r"^```", r, re.M)) % 2 == 0
    assert r.count("<details") == r.count("</details>")
    assert r.rstrip().endswith("artifact._")


def test_scripts_that_import_the_scripts_package_put_the_repo_on_the_path():
    """2026-11-20: `python scripts/breaking_issue.py` failed on `from scripts.notify import whatsapp` (the repo root
    was not on sys.path), failing two breaking-Short runs after the founder had already been told."""
    for f in (ROOT / "scripts").glob("*.py"):
        text = f.read_text(encoding="utf-8")
        if "from scripts." in text or "from pipeline" in text:
            assert "sys.path.insert(0, str(" in text, f"{f.name} imports a repo package without the repo root on sys.path"


def test_every_action_is_pinned_to_a_commit():
    """Founder 2026-11-20 (account security): a moved tag on a third-party action would run new code with our
    secrets. Each `uses:` names a 40-character commit, with the tag kept as a comment."""
    for f in WF.glob("*.yml"):
        for ref in re.findall(r"uses:\s*([^\s#]+)", f.read_text(encoding="utf-8")):
            if ref.startswith("./"):
                continue
            assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", ref), f"{f.name}: {ref} is not pinned to a commit"


def test_a_timing_test_run_has_its_own_queue():
    assert "inputs.test_run && 'test-'" in _wf("weekly.yml")["concurrency"]["group"]


def test_the_chain_makes_one_preview_with_video_and_files():
    """2026-11-21: the chain started two preview runs (video, then the Shorts); GitHub keeps one waiting run per
    concurrency group, so the second replaced the first (#52 linked last night's video). Now the render job
    pushes one preview with both, and preview.yml's `all` does the same."""
    text = (WF / "weekly.yml").read_text(encoding="utf-8")
    assert not re.findall(r"gh workflow run preview\.yml[^\n]*-f what=video", text)
    assert 'scripts/preview.sh all "$WEEK"' in text
    assert "all" in _wf("preview.yml")[True]["workflow_dispatch"]["inputs"]["what"]["options"]
    sh = (ROOT / "scripts" / "preview.sh").read_text(encoding="utf-8")
    assert '"$what" = "all"' in sh


def test_only_the_published_version_is_rendered_in_4k():
    """Founder 2026-11-29: true 4K, only for the final version; `publish` renders it, and that run publishes."""
    wf = _wf("weekly.yml")
    assert wf[True]["workflow_dispatch"]["inputs"]["final4k"]["type"] == "boolean"
    steps = wf["jobs"]["render"]["steps"]
    final = [s for s in steps if s.get("name", "").startswith("Chain — final 4K")][0]
    assert "inputs.final4k" in final["if"] and "phase=publish" in final["run"]
    preview = [s for s in steps if s.get("name", "").startswith("Chain — rendered")][0]
    assert "!inputs.final4k" in preview["if"]
    approve = str(_wf("approve.yml"))
    assert "final4k=true" in approve and "-f phase=publish" not in approve
    import yaml
    from pathlib import Path
    assert yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))["post"]["upload_height"] == 0


def test_a_draft_render_is_an_input_and_reaches_the_pipeline():
    """Founder 2026-11-29: a first listen at 720p with no paid presenter clips, before the full render."""
    import yaml
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    wf = yaml.safe_load((root / ".github/workflows/weekly.yml").read_text(encoding="utf-8"))
    assert wf[True]["workflow_dispatch"]["inputs"]["draft"]["type"] == "boolean"
    assert "DRAFT: ${{ inputs.draft" in (root / ".github/workflows/weekly.yml").read_text(encoding="utf-8")
    src = (root / "run_pipeline.py").read_text(encoding="utf-8")
    assert 'os.environ.get("DRAFT")' in src and '"auto_faces"] = False' in src and "require_face=False" in src


def test_a_test_run_continues_from_the_last_test_run_of_the_week():
    """2026-12-08 (segment render): a second test render reads the first one's final, so it shows what is kept;
    a real render only ever reads the week's own artifact."""
    steps = _wf("weekly.yml")["jobs"]["render"]["steps"]
    find = next(s for s in steps if s.get("id") == "art")["with"]["script"]
    assert "inputs.test_run && 'true' || 'false'" in find and "[`test-week-${{ inputs.week }}`, `week-${{ inputs.week }}`]" in find
    assert ": [`week-${{ inputs.week }}`]" in find
    download = next(s for s in steps if s.get("name") == "Download the week's artifact")
    assert download["with"]["name"] == "${{ steps.art.outputs.name }}"


@pytest.mark.parametrize("vid", ["-JWxjh1YUh8", "c-H3qR36iUI", "https://youtu.be/-JWxjh1YUh8"])
def test_a_video_id_starting_with_a_dash_reaches_the_pipeline(vid):
    """2026-12-12: the GITEX wrap's announce died in argparse because its YouTube id began with '-'
    (`--video-url -JWx…` reads as a new option). The render step's own line must hand any id through whole."""
    import argparse
    run = next(s["run"] for s in _wf("weekly.yml")["jobs"]["render"]["steps"] if "VURL=" in (s.get("run") or ""))
    line = next(l.strip() for l in run.splitlines() if l.strip().startswith("VURL="))
    out = subprocess.run(["bash", "-c", line + '\nprintf "%s\\0" "${VURL[@]}"'], env={**os.environ, "VIDEO_URL": vid},
                         capture_output=True, text=True, check=True).stdout
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-url")
    assert ap.parse_args([a for a in out.split("\0") if a]).video_url == vid


def test_the_failure_alert_does_not_claim_the_pipeline_never_ran():
    """2026-12-12: GitHub withheld the render's error text (it held a secret's value) and the alert said the job
    'failed before the pipeline ran', which sent the reader the wrong way. The fallback names both causes."""
    text = (WF / "weekly.yml").read_text(encoding="utf-8")
    assert "the job failed before the pipeline ran); see the run log" not in text
    assert "may contain secret" in text


def test_the_video_tests_run_on_github_and_may_not_skip():
    """2026-12-16: the bare `tests` job has no ffmpeg or browser, so about 100 tests were skipped on every pull request
    and no job ran them. `video-tests` runs the suite in the render image and fails when a video test skips."""
    jobs = _wf("tests.yml")["jobs"]
    bare = str(jobs["tests"]["steps"])
    assert "container" not in jobs["tests"] and "ffmpeg fonts" not in bare        # the posting job's machine, as before
    job = jobs["video-tests"]
    assert job["container"]["image"] == "${{ needs.image.outputs.ref }}" and "!cancelled()" in job["if"]
    assert job["permissions"] == {"contents": "read", "packages": "read"}
    run = next(s["run"] for s in job["steps"] if "pytest" in str(s.get("run", "")))
    skips = re.search(r'grep -E "(\^SKIPPED[^"]+)"', run)[1]
    for line in ("SKIPPED [3] tests/a.py:1: needs ffmpeg with libass", "SKIPPED [1] tests/a.py:1: needs Chromium",
                 "SKIPPED [1] tests/a.py:1: ffmpeg not installed", "SKIPPED [1] tests/a.py:1: no renderer: x",
                 "SKIPPED [1] tests/a.py:1: could not import 'PIL.Image': No module named 'PIL'"):
        assert re.search(skips, line), line
    assert not re.search(skips, "SKIPPED [1] tests/a.py:1: node not installed")
    installs = " ".join(str(s.get("run", "")) for s in job["steps"] if "outputs.ref == ''" in str(s.get("if", "")))
    for part in ("requirements.lock", "ffmpeg fonts-noto-core", "playwright install --with-deps chromium"):
        assert part in installs, part                                             # no image: the same tools, installed
