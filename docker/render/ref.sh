#!/usr/bin/env bash
# The render image's name. The tag is the recipe and the package list, so a change to either is a new image and
# the old one stays for the commits that were built against it.
set -euo pipefail
cd "$(dirname "$0")/../.."
tag=$(cat docker/render/Dockerfile requirements.lock | sha256sum | cut -c1-16)
repo=$(printf '%s' "${GITHUB_REPOSITORY:?}" | tr '[:upper:]' '[:lower:]')
echo "ghcr.io/${repo}-render:${tag}"
