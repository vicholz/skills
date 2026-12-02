#!/usr/bin/env bash
# macOS, Linux, and Git Bash. Windows cmd/PowerShell use render.cmd and render.ps1.
# Homebrew (Apple silicon and Intel) and the LibreOffice app are not always on PATH.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/Applications/LibreOffice.app/Contents/MacOS:${PATH:-/usr/bin:/bin}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
elif [[ -x "$ROOT/.venv/Scripts/python.exe" ]]; then
  PY="$ROOT/.venv/Scripts/python.exe"
else
  if command -v python3 >/dev/null 2>&1; then
    PYTHON="$(command -v python3)"
  elif command -v python >/dev/null 2>&1; then
    PYTHON="$(command -v python)"
  else
    echo "python3 is required" >&2
    exit 1
  fi
  "$PYTHON" -m venv "$ROOT/.venv"
  if [[ -x "$ROOT/.venv/bin/python" ]]; then
    PY="$ROOT/.venv/bin/python"
  else
    PY="$ROOT/.venv/Scripts/python.exe"
  fi
  "$PY" -m pip install --upgrade pip
  "$PY" -m pip install -r "$ROOT/requirements.txt"
fi
exec "$PY" -m slides_tool "$@"
