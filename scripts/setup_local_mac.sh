#!/usr/bin/env bash
# Sets up the founder's Mac (Apple silicon, current macOS) for the 4K render (scripts/render_local.py, docs/LOCAL_RENDER.md).
# Safe to run again: each step is skipped when it is already done. No API key is asked for or stored.
#
#   bash scripts/setup_local_mac.sh
#
# What it does: Homebrew packages (Python 3.12, ffmpeg with the subtitle and text filters the render uses, fontconfig,
# gh), the fonts the captions and cards fall back on (the same families as GitHub's render image), a Python environment
# in .venv with the exact package versions (requirements.lock), Chromium for the cards, the two Whisper models the
# captions use, the GitHub sign-in, and at the end a self-check with a 6-second test render, so a problem shows up now
# and not two hours into a render.
set -euo pipefail
cd "$(dirname "$0")/.."
say() { printf '\n==> %s\n' "$*"; }

if [ "$(uname -s)" != "Darwin" ]; then echo "This is for macOS."; exit 1; fi
[ "$(uname -m)" = "arm64" ] || echo "Note: this Mac is not Apple silicon ($(uname -m)); the setup was written for arm64."

if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$b" ] && eval "$("$b" shellenv)" && break; done
fi
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is not installed. Paste this line from docs/LOCAL_RENDER.md (step 1), then run this script again:"
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
  exit 1
fi

say "Homebrew packages"
for f in python@3.12 ffmpeg fontconfig gh git; do
  brew list --formula "$f" >/dev/null 2>&1 || brew install "$f"
done

say "ffmpeg: the encoders and filters the render uses"
need_full=0
# read once: `grep -q` on the pipe would end it early and fail under pipefail (docs/LESSONS.md, 2026-12-09)
filters=$(ffmpeg -hide_banner -filters 2>/dev/null | awk '{print $2}' || true)
for f in ass subtitles drawtext; do grep -qx "$f" <<<"$filters" || need_full=1; done
if [ "$need_full" = 1 ]; then
  echo "Homebrew's plain ffmpeg lacks the subtitle (libass) or text (drawtext) filter: installing ffmpeg-full beside it"
  brew list --formula ffmpeg-full >/dev/null 2>&1 || brew install ffmpeg-full
fi

say "Fonts (Noto Naskh/Sans/Kufi Arabic, Noto Sans, Lato, DejaVu) into ~/Library/Fonts"
FONTS="$HOME/Library/Fonts"; mkdir -p "$FONTS"
G="https://raw.githubusercontent.com/google/fonts/main/ofl"
get_font() {  # <file name in ~/Library/Fonts> <url>
  [ -s "$FONTS/$1" ] && return 0
  curl -fsSL --retry 3 -o "$FONTS/$1.part" "$2" && mv "$FONTS/$1.part" "$FONTS/$1" && echo "  $1"
}
get_font "NotoNaskhArabic[wght].ttf" "$G/notonaskharabic/NotoNaskhArabic%5Bwght%5D.ttf"
get_font "NotoSansArabic[wdth,wght].ttf" "$G/notosansarabic/NotoSansArabic%5Bwdth,wght%5D.ttf"
get_font "NotoKufiArabic[wght].ttf" "$G/notokufiarabic/NotoKufiArabic%5Bwght%5D.ttf"
get_font "NotoSans[wdth,wght].ttf" "$G/notosans/NotoSans%5Bwdth,wght%5D.ttf"
for w in Regular Bold Italic BoldItalic Light Black; do get_font "Lato-$w.ttf" "$G/lato/Lato-$w.ttf"; done
if ! ls "$FONTS"/DejaVuSans*.ttf >/dev/null 2>&1; then
  tmp=$(mktemp -d)
  if curl -fsSL --retry 3 -o "$tmp/dv.tar.bz2" \
       https://github.com/dejavu-fonts/dejavu-fonts/releases/download/version_2_37/dejavu-fonts-ttf-2.37.tar.bz2; then
    tar -xjf "$tmp/dv.tar.bz2" -C "$tmp" && cp "$tmp"/dejavu-fonts-ttf-2.37/ttf/*.ttf "$FONTS"/ && echo "  DejaVu"
  else
    echo "  DejaVu could not be downloaded (only a fallback family; the self-check does not need it)"
  fi
  rm -rf "$tmp"
fi
fc-cache -f >/dev/null 2>&1 || true

say "Python environment (.venv, Python 3.12, requirements.lock)"
PY="$(brew --prefix python@3.12)/bin/python3.12"
[ -x .venv/bin/python ] && .venv/bin/python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' || { rm -rf .venv; "$PY" -m venv .venv; }
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r requirements.lock

say "Chromium for the cards (Playwright's own build, the version requirements.lock pins)"
.venv/bin/python -m playwright install chromium

say "Whisper models for the captions (medium for Arabic, small.en for English; about 2 GB once)"
.venv/bin/python - <<'PY'
from faster_whisper import WhisperModel
for size in ("medium", "small.en"):
    try:
        WhisperModel(size, device="auto", compute_type="int8", local_files_only=True)
        print(f"  {size}: already here")
    except Exception:
        WhisperModel(size, device="auto", compute_type="int8")
        print(f"  {size}: downloaded")
PY

say "GitHub sign-in"
if ! gh auth status -h github.com >/dev/null 2>&1; then
  gh auth login -h github.com -p https -w
fi
gh auth setup-git -h github.com >/dev/null 2>&1 || true
gh api user --jq '"  signed in as " + .login'

say "Self-check: tools, fonts, and a 6-second test render"
.venv/bin/python scripts/render_local.py --self-check
say "Ready. To render a week (after GitHub's prepare run): .venv/bin/python scripts/render_local.py <week>"
