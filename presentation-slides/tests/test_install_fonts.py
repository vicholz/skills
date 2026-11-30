"""The font installer is per-user and does not need an administrator account."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_install_fonts_dry_run_names_the_user_font_folder():
    script = ROOT / "scripts" / "install-fonts.sh"
    assert os.access(script, os.X_OK)
    completed = subprocess.run(
        ["bash", str(script), "--dry-run"],
        check=True,
        capture_output=True,
        text=True,
    )
    text = completed.stdout
    assert "Would copy" in text
    assert str(ROOT / "fonts") in text
    if os.uname().sysname == "Darwin":
        assert "Library/Fonts" in text
    else:
        assert ".local/share/fonts" in text
    windows = (ROOT / "scripts" / "install-fonts.ps1").read_text(encoding="utf-8")
    assert "LOCALAPPDATA" in windows
    assert "HKCU:" in windows
    assert "Montserrat Light (TrueType)" in windows
    assert "Caveat Brush (TrueType)" in windows
