#!/bin/bash
# The Linux half of LinuxE2e.py, which has just put the checkout in ~/manager-ci/source. Everything it needs is kept in
# ~/manager-ci, so nothing is installed system-wide. The arguments go to Playwright.
set -euo pipefail
root=~/manager-ci
export PATH="$root/node/bin:$root/uv:/usr/local/bin:/usr/bin:/bin"
export PLAYWRIGHT_BROWSERS_PATH="$root/browsers"
# the system CI runs on: Playwright ships no Chromium for newer ones yet
export PLAYWRIGHT_HOST_PLATFORM_OVERRIDE=ubuntu24.04-x64

unpack() {
  local folder=$1 compression=$2 url=$3
  [ -d "$root/$folder" ] && return
  rm -rf "$root/$folder.new"
  mkdir "$root/$folder.new"
  curl -fsSL "$url" | tar -x "$compression" --strip-components=1 -C "$root/$folder.new"
  mv "$root/$folder.new" "$root/$folder"
}

if [ ! -d "$root/node" ]; then
  nodes=https://nodejs.org/dist/latest-v24.x
  unpack node -J "$nodes/$(curl -fsSL $nodes/SHASUMS256.txt | grep -oE 'node-v[0-9.]+-linux-x64\.tar\.xz')"
fi
unpack uv -z https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz

cd "$root/source"
uv sync --quiet --locked --python 3.14
cd web
pnpm=$(node -p "require('./package.json').packageManager")
if [ "pnpm@$(pnpm --version 2>/dev/null || true)" != "$pnpm" ]; then
  npm install --global --silent "$pnpm"
fi
pnpm install --frozen-lockfile --silent
pnpm exec playwright install chromium
if ! pnpm exec playwright test "$@"; then
  echo "Traces: $(wslpath -w "$PWD/test-results")"
  exit 1
fi
