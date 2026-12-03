#!/usr/bin/env bash
# Run inside a freshly built render image, before it is pushed: every tool the render job calls answers.
set -euo pipefail
ffmpeg -hide_banner -version | head -1
ffprobe -hide_banner -version | head -1
python -c "import sys; assert sys.version_info[:2] == (3, 12), sys.version; print(sys.version)"
python -c "import faster_whisper, playwright, yaml; print('packages ok')"
git --version
gh --version | head -1
zstd --version
fc-list | grep -ci "Noto.*Arabic" >/dev/null && echo "Arabic font ok"
families=$(fc-list : family)       # read once: grep -q on the pipe would end fc-list early and fail under pipefail
for family in "DejaVu Sans" "DejaVu Sans Mono" "Lato"; do grep -qx "$family" <<<"$families" || { echo "font missing: $family"; exit 1; }; done
[ "$(readlink -f /bin/sh)" = "$(readlink -f /bin/bash)" ] && echo "sh is bash"
python - <<'PY'
from playwright.sync_api import sync_playwright

with sync_playwright() as p:                       # a 4K card with Arabic on it, as the render draws them
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 3840, "height": 2160})
    page.set_content('<body style="background:#0b1020;color:#fff"><h1 dir="rtl" style="font-size:240px">أسبوع الذكاء الاصطناعي</h1>')
    shot = page.screenshot()
    browser.close()
assert len(shot) > 10_000, len(shot)
print("chromium ok,", len(shot), "bytes")
PY
echo "fonts: $(fc-list : family | sort -u | wc -l) families"
echo "fallbacks: $(fc-match sans-serif family) / $(fc-match monospace family) / $(fc-match serif family)"
