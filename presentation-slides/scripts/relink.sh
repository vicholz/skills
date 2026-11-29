#!/usr/bin/env bash
# Point a FreeShow show at background files on this computer.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
exec "$ROOT/scripts/render.sh" relink "$@"
