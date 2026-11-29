from datetime import date

from PIL import Image

from slides_tool.background import seasonal_background
from slides_tool.palette import DEFAULT_PALETTE
from slides_tool.season import image_prompt, resolve_theme


def test_seasons_and_nearby_holidays():
    assert resolve_theme(date(2026, 7, 15)).name == "summer"
    assert resolve_theme(date(2026, 1, 15)).name == "winter"
    assert resolve_theme(date(2026, 7, 15), hemisphere="south").name == "winter"
    assert resolve_theme(date(2026, 12, 25)).name == "christmas"
    assert resolve_theme(date(2026, 11, 29)).name == "thanksgiving"
    assert resolve_theme(date(2026, 2, 14)).name == "valentine"
    assert resolve_theme(date(2026, 10, 31)).name == "halloween"
    easter = resolve_theme(date(2026, 4, 5))
    assert easter.name == "easter"
    assert resolve_theme(date(2026, 7, 15), override="spring").name == "spring"


def test_prompt_forbids_words_and_keeps_the_centre_clear():
    text = image_prompt(1920, 1080, "pine branches and candlelight")
    assert "1920x1080" in text
    assert "pine branches and candlelight" in text
    assert "Do not include any words" in text
    assert "edges and corners" in text
    assert "flat" in text


def test_seasonal_background_has_a_flat_centre_and_decorated_edges():
    theme = resolve_theme(date(2026, 11, 29))
    image = seasonal_background(960, 540, theme, seed=20261129)
    centre_color = DEFAULT_PALETTE.rgb(theme.center)
    palette = DEFAULT_PALETTE.values()
    assert image.getpixel((480, 270)) == centre_color
    centre = image.crop((280, 160, 680, 380))
    assert set(_pixels(centre)) == {centre_color}
    edge = image.crop((0, 0, 960, 40))
    edge_colors = set(_pixels(edge))
    assert len(edge_colors) > 1
    assert set(_pixels(image)) <= palette
    assert edge_colors <= palette
    # A second seed changes the edge but not the centre colour.
    other = seasonal_background(960, 540, theme, seed=99)
    assert other.getpixel((480, 270)) == centre_color
    assert _pixels(image.crop((0, 0, 80, 80))) != _pixels(other.crop((0, 0, 80, 80)))


def _pixels(image: Image.Image):
    reader = image.get_flattened_data if hasattr(image, "get_flattened_data") else image.getdata
    return list(reader())
