#!/usr/bin/env bash
# Install Montserrat and Caveat Brush for the current user. No administrator account.
# FreeShow, PowerPoint, and LibreOffice only see these faces after they are installed.
# Quit and reopen FreeShow, then import the show again.
set -euo pipefail
# Homebrew bins on macOS; fc-cache on Linux is often there too.
export PATH="/opt/homebrew/bin:/usr/local/bin:${PATH:-/usr/bin:/bin}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FONTDIR="$ROOT/fonts"
DRY=0
if [[ "${1:-}" == "--dry-run" ]]; then
  DRY=1
fi
if [[ ! -d "$FONTDIR" ]]; then
  echo "No fonts directory at $FONTDIR" >&2
  exit 1
fi

copy_fonts() {
  local dest="$1"
  if [[ "$DRY" -eq 1 ]]; then
    echo "Would copy $FONTDIR/*.ttf to $dest"
    return
  fi
  mkdir -p "$dest"
  cp -f "$FONTDIR"/*.ttf "$dest"/
  cp -f "$FONTDIR"/OFL-*.txt "$dest"/ 2>/dev/null || true
  echo "Installed fonts in $dest"
  echo "Quit and reopen FreeShow, then import the show again."
}

case "$(uname -s)" in
  Darwin)
    # ~/Library/Fonts is the current user. /Library/Fonts is the system folder.
    copy_fonts "$HOME/Library/Fonts"
    ;;
  Linux)
    copy_fonts "$HOME/.local/share/fonts"
    if [[ "$DRY" -eq 0 ]] && command -v fc-cache >/dev/null 2>&1; then
      fc-cache -f "$HOME/.local/share/fonts"
    fi
    ;;
  *)
    echo "On Windows run scripts\\install-fonts.cmd or .\\scripts\\install-fonts.ps1" >&2
    exit 1
    ;;
esac
