# The render job's tools, installed once (2026-12-03): ffmpeg, the Arabic font, Chromium and the Python packages.
# No project code and no secrets. Built by .github/workflows/render-image.yml, named by docker/render/ref.sh.
FROM ghcr.io/astral-sh/uv@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb AS uv

# GitHub's runner is Ubuntu 26.04: the same release gives the same ffmpeg the renders have used.
FROM ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8 \
    PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright \
    UV_PYTHON_INSTALL_DIR=/opt/python \
    PATH=/opt/venv/bin:$PATH

# ffmpeg and the font as the render job installed them (apt's defaults); then what the job's steps and actions call.
# DejaVu and Lato are on GitHub's machine already: with them the font list is the same, so a card's fallback
# (sans-serif, monospace) picks the same font here as there.
# A container job runs its steps with sh, and the job's steps are written for bash.
RUN apt-get update -qq \
    && apt-get install -y -qq ffmpeg fonts-noto-core \
    && apt-get install -y -qq --no-install-recommends fonts-dejavu-core fonts-dejavu-extra fonts-dejavu-mono fonts-lato \
    && apt-get install -y -qq --no-install-recommends ca-certificates curl fontconfig git gh sudo tzdata unzip xz-utils zstd \
    && ln -sf bash /bin/sh \
    && rm -rf /var/lib/apt/lists/*

COPY --from=uv /uv /usr/local/bin/uv
COPY requirements.lock /tmp/requirements.lock
RUN uv python install 3.12 \
    && uv venv --seed --python 3.12 /opt/venv \
    && uv pip install --python /opt/venv/bin/python --no-cache -r /tmp/requirements.lock \
    && apt-get update -qq \
    && python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/* \
    && chmod -R a+rX /opt
