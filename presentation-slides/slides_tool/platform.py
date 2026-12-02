"""Paths and tools for macOS, Linux, and Windows.

macOS is the first target. Homebrew lives in ``/opt/homebrew`` (Apple silicon)
or ``/usr/local`` (Intel). LibreOffice is an app bundle, not a PATH entry.
User fonts go in ``~/Library/Fonts``; ``/Library/Fonts`` is the system folder
and needs an administrator. Windows user fonts are under
``%LOCALAPPDATA%\\Microsoft\\Windows\\Fonts``. Linux user fonts are
``~/.local/share/fonts``.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def user_font_dir(system: str, home: Path, localappdata: str | None = None) -> Path:
    """Per-user font folder. No administrator rights."""
    if system == "Darwin":
        return home / "Library" / "Fonts"
    if system == "Windows":
        root = Path(localappdata) if localappdata else home / "AppData" / "Local"
        return root / "Microsoft" / "Windows" / "Fonts"
    return home / ".local" / "share" / "fonts"


def system_font_dir(system: str) -> Path | None:
    """Machine-wide font folder, when there is one that needs extra rights."""
    if system == "Darwin":
        return Path("/Library/Fonts")
    if system == "Windows":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        return Path(windir) / "Fonts"
    return Path("/usr/share/fonts")


def homebrew_bins() -> tuple[Path, ...]:
    return (Path("/opt/homebrew/bin"), Path("/usr/local/bin"))


def soffice_candidates(system: str | None = None, environ: dict[str, str] | None = None) -> list[Path]:
    """Places LibreOffice's ``soffice`` binary is installed, before PATH."""
    env = environ if environ is not None else os.environ
    system = system or _system()
    found: list[Path] = []
    for name in ("soffice", "soffice.exe", "soffice.bin"):
        located = shutil.which(name, path=env.get("PATH"))
        if located:
            found.append(Path(located))
    extras = [
        Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
        Path("/opt/homebrew/bin/soffice"),
        Path("/usr/local/bin/soffice"),
        Path("/usr/bin/soffice"),
        Path("/usr/lib/libreoffice/program/soffice"),
    ]
    if system == "Windows":
        for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            root = env.get(key)
            if root:
                extras.append(Path(root) / "LibreOffice" / "program" / "soffice.exe")
    for path in extras:
        if path not in found:
            found.append(path)
    return found


def find_soffice() -> Path | None:
    for path in soffice_candidates():
        if path.is_file():
            return path
    return None


def _system() -> str:
    import platform

    return platform.system()
