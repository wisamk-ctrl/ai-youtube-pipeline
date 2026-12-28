"""Read-only: can the API key open clips made with plan credits? Spends nothing. Branch only."""
import os, requests
H = {"X-Api-Key": os.environ["HEYGEN_API_KEY"], "Accept": "application/json"}
for v in ("2892c88ce32c6308df28b994e82efe68", "25a2e29f5ab9c00a777bf93cbb0655a1"):
    r = requests.get(f"https://api.heygen.com/v3/videos/{v}", headers=H, timeout=60)
    d = (r.json() or {}).get("data") or {}
    n = len(requests.get(d["video_url"], timeout=300).content) if d.get("video_url") else 0
    print("PLANCLIP", v[:8], r.status_code, d.get("status"), d.get("duration"), "bytes", n)
open("face_2k.mp4", "wb").write(b"x")
