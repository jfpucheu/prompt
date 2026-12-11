#!/bin/bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "→ Build PromptingLive.app"
.venv/bin/pip install --quiet pyinstaller
.venv/bin/pyinstaller promptinglive.spec --clean --noconfirm

echo ""
echo "✓ App générée : dist/PromptingLive.app"
