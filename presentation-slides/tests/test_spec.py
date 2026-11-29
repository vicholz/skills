from pathlib import Path

from slides_tool.spec import load_deck

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_json_yaml_and_markdown_match():
    decks = [load_deck(EXAMPLES / name) for name in ("deck.json", "deck.yaml", "deck.md")]
    titles = [[slide.title for slide in deck.slides] for deck in decks]
    points = [[slide.points for slide in deck.slides] for deck in decks]
    notes = [[slide.notes for slide in deck.slides] for deck in decks]
    assert titles[0] == titles[1] == titles[2]
    assert points[0] == points[1] == points[2]
    assert notes[0] == notes[1] == notes[2]
    assert decks[0].when.isoformat() == "2026-11-29"
    assert decks[0].width == 1920 and decks[0].height == 1080
    assert len(decks[0].slides) == 3
