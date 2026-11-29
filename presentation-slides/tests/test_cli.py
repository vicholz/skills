import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "deck.json"


def test_cli_builds_selected_formats(tmp_path):
    completed = subprocess.run(
        [sys.executable, "-m", "slides_tool", str(EXAMPLE), "-o", str(tmp_path), "--formats", "png,show"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert "thanksgiving" in completed.stdout
    assert (tmp_path / "slides" / "01.png").is_file()
    assert (tmp_path / "seasonal-notes.show").is_file()
    assert not (tmp_path / "seasonal-notes.pptx").exists()


def test_missing_deck_exits_with_an_error():
    completed = subprocess.run(
        [sys.executable, "-m", "slides_tool", "missing-deck.json"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 1
    assert "not found" in completed.stderr.lower()
