"""Command line: one deck in, the formats you ask for out."""

from __future__ import annotations

import argparse
import sys
from datetime import date

from .build import build, parse_formats
from .spec import DeckError, load_deck


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="slides",
        description="Build PNG slides, a FreeShow show, a PowerPoint file, and an ODP from a JSON, YAML, or Markdown deck.",
    )
    parser.add_argument("deck", help="Path to a .json, .yaml, .yml, or .md deck")
    parser.add_argument("-o", "--output", default="dist", help="Output directory (default: dist)")
    parser.add_argument(
        "--formats",
        default="png,freeshow,pptx,odp",
        help="Comma-separated list: png, freeshow, pptx, odp (default: all). Aliases: show, ppt, images.",
    )
    parser.add_argument("--date", help="Override the deck date (YYYY-MM-DD) used for the seasonal background")
    parser.add_argument("--hemisphere", choices=("north", "south"), help="Override the seasonal hemisphere")
    parser.add_argument("--width", type=int, help="Override canvas width in pixels")
    parser.add_argument("--height", type=int, help="Override canvas height in pixels")
    args = parser.parse_args(argv)
    try:
        spec = load_deck(args.deck)
        if args.date:
            spec.when = date.fromisoformat(args.date)
        if args.hemisphere:
            spec.hemisphere = args.hemisphere
        if args.width:
            spec.width = args.width
        if args.height:
            spec.height = args.height
        result = build(spec, args.output, parse_formats(args.formats))
    except (DeckError, FileNotFoundError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    title_px = result.plans[0].title_px if result.plans else 0
    body_px = result.plans[0].body_px if result.plans else 0
    print(f"Theme: {result.theme} ({result.when.isoformat()})")
    print(f"Slides: {len(result.plans)}  title {title_px}px  body {body_px}px")
    for key, path in result.files.items():
        if key.startswith("png:"):
            continue
        print(f"Wrote {path}")
    pngs = [path for key, path in result.files.items() if key.startswith("png:")]
    if pngs:
        print(f"Wrote {len(pngs)} PNG slides in {pngs[0].parent}")
    if result.prompts:
        print("No background image was provided for a prompted slide. Drew a seasonal background and saved PROMPTS.txt.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
