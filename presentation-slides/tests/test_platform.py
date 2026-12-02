"""Font folders and LibreOffice locations on macOS, Linux, and Windows."""

from pathlib import Path

from slides_tool.platform import homebrew_bins, soffice_candidates, system_font_dir, user_font_dir

ROOT = Path(__file__).resolve().parents[1]


def test_user_font_folders():
    home = Path("/Users/victor")
    assert user_font_dir("Darwin", home) == home / "Library" / "Fonts"
    assert system_font_dir("Darwin") == Path("/Library/Fonts")
    assert user_font_dir("Linux", Path("/home/victor")) == Path("/home/victor/.local/share/fonts")
    windows = user_font_dir("Windows", Path("/Users/victor"), "/Users/victor/AppData/Local")
    assert windows == Path("/Users/victor/AppData/Local/Microsoft/Windows/Fonts")


def test_soffice_candidates_cover_macos_homebrew_and_windows():
    mac = [str(path) for path in soffice_candidates("Darwin", {"PATH": ""})]
    assert "/Applications/LibreOffice.app/Contents/MacOS/soffice" in mac
    assert "/opt/homebrew/bin/soffice" in mac
    assert "/usr/local/bin/soffice" in mac
    windows = [str(path) for path in soffice_candidates("Windows", {"PATH": "", "ProgramFiles": "C:/Program Files"})]
    assert any(path.endswith("LibreOffice/program/soffice.exe") for path in windows)
    assert {Path("/opt/homebrew/bin"), Path("/usr/local/bin")} <= set(homebrew_bins())


def test_shell_scripts_avoid_gnu_only_flags():
    banned = ("grep -P", "sed -i", "cp --", "stat -c", "date -d", "readlink -f")
    for script in (ROOT / "scripts").glob("*.sh"):
        text = script.read_text(encoding="utf-8")
        for flag in banned:
            assert flag not in text, f"{script.name} uses {flag}"
    render = (ROOT / "scripts" / "render.sh").read_text(encoding="utf-8")
    assert "/opt/homebrew/bin" in render
    assert "python3" in render
    assert ".venv/Scripts/python.exe" in render
    fonts = (ROOT / "scripts" / "install-fonts.sh").read_text(encoding="utf-8")
    assert "Library/Fonts" in fonts
    assert ".local/share/fonts" in fonts
    windows = (ROOT / "scripts" / "install-fonts.ps1").read_text(encoding="utf-8")
    assert "LOCALAPPDATA" in windows
    assert "Windows\\Fonts" in windows or "Windows/Fonts" in windows
