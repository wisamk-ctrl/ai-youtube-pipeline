"""One Avatar 6 face clip in 2K, beside the 1080p clip already bought for the same line (founder 2026-12-28, about $1.20).
Branch only, never merged. The fixed Idempotency-Key means a re-run cannot buy it twice."""
import os
import sys
import time

import requests

B = "https://api.heygen.com"
H = {"X-Api-Key": os.environ["HEYGEN_API_KEY"], "Accept": "application/json"}


def wallet():
    d = requests.get(f"{B}/v3/users/me", headers=H, timeout=60).json().get("data") or {}
    return (d.get("wallet") or {}).get("remaining_balance")


before = wallet()
print("Wallet before:", before)
if before is None or float(before) < 3:
    sys.exit("wallet unreadable or too low: nothing started")
r = requests.post(f"{B}/v3/videos", timeout=120, headers={**H, "Content-Type": "application/json", "Idempotency-Key": "face-2k-test-2026-12-28-a"}, json={
    "type": "image",
    "image": {"type": "url", "url": "https://raw.githubusercontent.com/wisamk-ctrl/ai-youtube-pipeline/main/assets/brand/presenter/look_d_navy_blazer_rest_v4.png"},
    "audio_url": "https://github.com/wisamk-ctrl/ai-youtube-pipeline/releases/download/voice-shared/voice-ad7c86ac2a9faabbd282.wav",
    "resolution": "2k", "aspect_ratio": "auto", "title": "AI This Week 2K face test", "engine": {"type": "heygen-avatar-6"}})
if not r.ok:
    sys.exit(f"HTTP {r.status_code}: {r.text[:500]}")
made = r.json()["data"]
print("Created:", {k: made.get(k) for k in ("video_id", "status", "resolution", "resolution_note")})
d = {}
for _ in range(90):
    time.sleep(20)
    d = requests.get(f"{B}/v3/videos/{made['video_id']}", headers=H, timeout=60).json().get("data") or {}
    if d.get("status") in ("completed", "failed"):
        break
print("Result:", d.get("status"), d.get("duration"), d.get("failure_code"), d.get("failure_message"))
if d.get("status") == "completed":
    open("face_2k.mp4", "wb").write(requests.get(d["video_url"], timeout=600).content)
time.sleep(30)
after = wallet()
print("Wallet after:", after, "spent:", None if after is None else round(float(before) - float(after), 3))
sys.exit(0 if d.get("status") == "completed" else 1)
