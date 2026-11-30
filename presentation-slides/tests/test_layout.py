from datetime import date

from PIL import Image, ImageDraw

from slides_tool.background import seasonal_background
from slides_tool.fit import _WRAP_RATIO, _body_size, _wrap_item, layout_deck, text_blocks
from slides_tool.fonts import body_weight, load_font, tracked_width
from slides_tool.model import DeckSpec, Rect, SlideSpec
from slides_tool.palette import DEFAULT_PALETTE
from slides_tool.region import choose_text_style, contrast_ratio, find_region, safe_margins, sample_colors
from slides_tool.render import render_text_layer
from slides_tool.season import resolve_theme


def _deck(slides, width=1280, height=720):
    return DeckSpec(title="Layout", slides=slides, width=width, height=height, when=date(2026, 11, 29))


def test_text_fits_the_safe_area_and_sizes_match_across_slides():
    slides = [
        SlideSpec(title="Short", points=["One line"]),
        SlideSpec(
            title="A much longer title that has to wrap onto more than one line in the calm part of the slide",
            points=[
                "This body is long enough that the shared body size has to come down so every line still fits.",
                "Second point with a few extra words so the wrap is real.",
                "Third point keeps the block tall.",
                "Fourth point adds another row.",
                "Fifth point is here so a max-size body cannot possibly fit.",
                "Sixth point continues the list.",
                "Seventh point is still part of the same deck.",
                "Eighth point should force the body size below the cap.",
            ],
        ),
        SlideSpec(title="End", paragraphs=["A single closing sentence."]),
    ]
    spec = _deck(slides)
    theme = resolve_theme(spec.when)
    images = [seasonal_background(spec.width, spec.height, theme, seed=index) for index in range(len(slides))]
    margin_x, margin_y = safe_margins(spec.width, spec.height)
    regions = [find_region(image, margin_x, margin_y) for image in images]
    plans = layout_deck(spec, images, regions)

    assert len({plan.title_px for plan in plans}) == 1
    assert len({plan.body_px for plan in plans}) == 1
    assert plans[0].title_px > plans[0].body_px > 0
    # The long slide is what constrains the body; the short slide uses that same size.
    assert plans[1].body_px < int(spec.height * 0.055)

    for plan in plans:
        layer = render_text_layer(plan, (spec.width, spec.height))
        bbox = layer.getbbox()
        assert bbox is not None
        assert bbox[0] >= margin_x
        assert bbox[1] >= margin_y
        assert bbox[2] <= spec.width - margin_x
        assert bbox[3] <= spec.height - margin_y
        for line in plan.lines:
            assert line.x >= plan.box.x
            assert line.y >= plan.box.y
            assert line.x + line.width <= plan.box.right + 1
            assert line.bottom <= plan.box.bottom + 1


def test_text_sits_in_the_calm_region_and_aligns_to_it():
    width, height = 1280, 720
    image = Image.new("RGB", (width, height), (20, 20, 24))
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, 0, int(width * 0.58), height], fill=(236, 232, 220))
    for x in range(int(width * 0.62), width, 7):
        for y in range(0, height, 5):
            draw.point((x, y), fill=((x * 3) % 255, (y * 5) % 255, 80))
    margin_x, margin_y = safe_margins(width, height)
    region = find_region(image, margin_x, margin_y)
    assert region.right <= int(width * 0.62)
    spec = _deck([SlideSpec(title="Quiet side", points=["Words stay on the flat colour"])], width, height)
    plan = layout_deck(spec, [image], [region])[0]
    assert plan.align == "left"
    assert plan.style.color == DEFAULT_PALETTE.dark_grey
    assert plan.style.contrast >= 4.5
    _assert_palette(plan)
    centre = (
        plan.region.x + plan.region.w // 2,
        plan.region.y + plan.region.h // 2,
    )
    assert image.getpixel(centre) == (236, 232, 220)


def test_contrast_picks_the_readable_colour_and_never_adds_a_shadow():
    light = choose_text_style([(250, 248, 242)] * 4)
    dark = choose_text_style([(18, 22, 32)] * 4)
    mid = choose_text_style([(128, 128, 128)] * 4)
    assert light.color == DEFAULT_PALETTE.dark_grey and light.contrast >= 7 and light.shadow == "none"
    assert light.bullet == DEFAULT_PALETTE.red
    assert dark.color == DEFAULT_PALETTE.white and dark.contrast >= 7 and dark.shadow == "none"
    assert dark.bullet == DEFAULT_PALETTE.red
    assert mid.color in DEFAULT_PALETTE.values()
    assert mid.contrast == contrast_ratio(mid.color, (128, 128, 128))
    assert mid.shadow == "none"
    for style in (light, dark, mid):
        assert style.bullet != style.color
        assert style.rule != style.color
        assert style.emphasis != style.color
        assert {style.color, style.bullet, style.rule, style.emphasis, style.support} <= DEFAULT_PALETTE.values()
    samples = sample_colors(Image.new("RGB", (400, 300), (250, 248, 242)), find_region(Image.new("RGB", (400, 300), (250, 248, 242)), 24, 20))
    assert choose_text_style(samples).shadow == "none"


def test_palette_override_changes_accents_and_emphasis_is_marked():
    spec = _deck([SlideSpec(title="Hello", points=["Words stay *clear*"])])
    spec.palette = DEFAULT_PALETTE.override({"red": "00AA00"})
    image = Image.new("RGB", (spec.width, spec.height), (255, 255, 255))
    margin_x, margin_y = safe_margins(spec.width, spec.height)
    region = find_region(image, margin_x, margin_y)
    plan = layout_deck(spec, [image], [region])[0]
    assert plan.style.color == DEFAULT_PALETTE.dark_grey
    assert plan.style.bullet == (0x00, 0xAA, 0x00)
    kinds = [kind for line in plan.lines for _part, kind in line.runs]
    assert "emphasis" in kinds
    assert "bullet" in kinds
    assert plan.rule is not None
    _assert_palette(plan, spec.palette.values())


def test_text_box_spans_the_full_calm_region():
    slides = [SlideSpec(title="Seasonal Notes", points=["No background was supplied", "The edges carry the season"])]
    spec = _deck(slides, width=1920, height=1080)
    image = Image.new("RGB", (spec.width, spec.height), (255, 255, 255))
    margin_x, margin_y = safe_margins(spec.width, spec.height)
    region = find_region(image, margin_x, margin_y)
    plan = layout_deck(spec, [image], [region])[0]
    assert plan.box.w == plan.region.w
    assert plan.box.x == plan.region.x
    assert plan.align == "center"
    for _role, rect, align in text_blocks(plan):
        assert rect.w == plan.region.w
        assert rect.x == plan.region.x
        assert align == "center"
    for line in plan.lines:
        assert line.x >= plan.box.x
        assert line.x + line.width <= plan.box.right + 1


def test_bulleted_phrase_includes_the_marker_and_stays_on_one_line():
    """'The service begins shortly' was wrapped at the size where the bullet left it about 5px over."""
    phrase = "The service begins shortly"
    full = tracked_width(load_font(body_weight(), 48), "•  " + phrase)
    box_w = (full - 5) / _WRAP_RATIO
    spec = _deck([SlideSpec(title="Welcome", points=[phrase, "A second short line"])], width=1920, height=1080)
    box = Rect(0, 0, box_w, 900)
    size = _body_size(spec, [box], title_px=60)
    font = load_font(body_weight(), size)
    wrapped = _wrap_item(phrase, font, box_w * _WRAP_RATIO, True)
    assert wrapped is not None
    assert len(wrapped) == 1
    assert phrase in wrapped[0][0]
    assert tracked_width(font, wrapped[0][0]) <= box_w * _WRAP_RATIO + 0.5


def test_long_words_stay_whole_and_close_body_lines_do_not_wrap():
    word = "Announcements"
    phrase = "Bring a plate to share"
    slides = [
        SlideSpec(title=f"Town {word}", points=[phrase]),
        SlideSpec(title="Hi", points=["One"]),
    ]
    spec = _deck(slides, width=860, height=480)
    theme = resolve_theme(spec.when)
    images = [seasonal_background(spec.width, spec.height, theme, seed=index) for index in range(len(slides))]
    margin_x, margin_y = safe_margins(spec.width, spec.height)
    regions = [find_region(image, margin_x, margin_y) for image in images]
    plans = layout_deck(spec, images, regions)

    assert len({plan.title_px for plan in plans}) == 1
    title_lines = [line.text for line in plans[0].lines if line.role == "title"]
    assert any(word in line for line in title_lines)
    for line in title_lines:
        for token in line.split():
            assert token in {word, "Town"}
    body_lines = [line.text for line in plans[0].lines if line.role == "body"]
    assert len(body_lines) == 1
    assert phrase in body_lines[0]


def _assert_palette(plan, allowed=None):
    allowed = DEFAULT_PALETTE.values() if allowed is None else allowed
    assert plan.style.color in allowed
    assert plan.style.bullet in allowed
    assert plan.style.rule in allowed
    assert plan.style.emphasis in allowed
    assert plan.style.support in allowed
