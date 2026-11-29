---
name: presentation-slides
description: >
  Build a slide deck as a FreeShow .show file, one PNG per slide, a PowerPoint
  .pptx, and an ODP for LibreOffice. Use when someone wants slides, a
  presentation, a FreeShow show, PowerPoint, Google Slides, or an ODP, with
  large readable type, one title size and one body size for the whole deck,
  and a background that keeps the words on a single calm colour. Draws a
  word-free seasonal background when no image is given.
---

# Presentation slides

Build the deck by running the tool in this folder. Do not draw the slides by hand and do not pick font sizes yourself. The tool fits the type, places it on the calm part of the background, and writes every format.

## When to use this

Use it for a talk, a lesson, lyrics-style slides, or any deck that should open in FreeShow first, and also as PNGs, PowerPoint, Google Slides, or LibreOffice.

## What to collect

Ask only for what the user has not already given.

- A title and the points (or a short paragraph) for each slide.
- Optionally one background for the whole deck, or a different one per slide. That can be an image file, or a short description of what to create.
- Optionally the canvas size. The default is 1920×1080 (16:9).
- Optionally which formats. The default is all of them: PNG, FreeShow, PPTX, ODP.
- Optionally a date, hemisphere (`north` or `south`), or a theme name, when the user wants a season other than today.

If they give neither an image nor a description, do not ask again. The tool paints a seasonal background.

## Design rules the tool enforces

- Graphics stay on the sides and edges. The centre is one flat colour so the words sit on a single field.
- A generated background has no words, letters, numbers, or logos.
- Type is as large as it can be without overflowing, being clipped, or crowding the edges. Safe margins are 6% of the canvas (at least 64×48 px).
- One title size and one body size are used for every slide. Each is the largest size that still fits the tightest slide.
- The text block is placed in the calmest part of the background (a low-detail rectangle). Alignment follows that region: left, centre, or right, and top, middle, or bottom.
- Text colour is the palette colour with the best contrast against that region. That is almost always white or dark grey. At a contrast ratio of 7 or more there is no shadow. Between 4.5 and 7 there is a subtle shadow. Below 4.5 there is an outline. The shadow or outline uses the other neutral from the palette.
- Words are never broken. Title size shrinks until the longest single word fits the text column. A body line stays on one line when a slightly smaller shared size would fit the whole phrase. Otherwise body text wraps only on spaces.
- Bullets are red. The short rule under the title is blue. Words wrapped in `*asterisks*` are red as well. If one of those colours was already chosen for the text, the next palette colour is used instead.

## Backgrounds

Priority:

1. An image path the user supplied (`background` on the deck or on a slide). The tool scales it to cover the canvas.
2. A description. Generate an image with the prompt below, save the PNG, and put that path in `background`. Then run the tool.
3. No image and no description. Run the tool as-is. It draws a seasonal edge decoration from the date (or from `theme`) and leaves the centre flat. No image model is required.

If an image generator is not available, still run the tool. It writes `PROMPTS.txt` with the prompt it would have used and draws the seasonal background so the deck is not blocked.

### Prompt template

Fill the subject in. Keep the rest word for word so the centre stays empty.

```
Create a 1920x1080 pixel 16:9 presentation background. Subject: <what the user described, or "a <season> theme">. Paint one large perfectly flat single-colour field across the centre, about 70 percent of the width and height, with no texture, no gradient, no vignette, and no objects. Keep every illustration, pattern, and decoration in the outer edges and corners only. Do not include any words, letters, numbers, logos, or watermarks. The centre must stay empty so slide text can sit on one colour. Use only these colours: white #FFFFFF, yellow #FDE430, tan #CEB893, red #F3483E, blue #42A0D9, and dark grey #4F4E4E. The flat centre is one of those colours, with nothing else mixed into it.
```

Change `1920x1080` when the canvas is not the default. The same text is what the tool writes into `PROMPTS.txt`.

Themes, if you set `theme` instead of guessing: `winter`, `spring`, `summer`, `autumn`, `christmas`, `new_year`, `valentine`, `st_patrick`, `easter`, `halloween`, `thanksgiving`. Holidays win over the season when the date is close. `hemisphere: south` flips the seasons and leaves the holidays on the calendar date.

## Palette

Defined once, in `slides_tool/palette.py`, and used everywhere unless the deck overrides it. Do not invent other colours for type, bullets, rules, emphasis, or the drawn seasonal decorations.

| Name | Hex |
| --- | --- |
| white | `FFFFFF` |
| yellow | `FDE430` |
| tan | `CEB893` |
| red | `F3483E` |
| blue | `42A0D9` |
| dark grey | `4F4E4E` |

The tool picks the text colour by contrast. Bullets are red, the title rule is blue, and `*emphasised words*` are red, skipping a colour when it was already chosen for the text. Seasonal art uses the same list: the edge band is dark grey, the centre is one flat palette colour (white, or tan for autumn, Thanksgiving, and Halloween), and the motifs are yellow, tan, red, blue, or white. Nothing is mixed into a seventh colour.

Override any entry in the deck. Omitted names keep the default.

```json
"palette": { "yellow": "E6C200", "blue": "1D6FA5" }
```

## Workflow

1. Write a deck file next to where you want the output. JSON, YAML, or Markdown all work. JSON is the easiest to get right.
2. If the user described a background, generate it with the prompt and set `background` to the saved file. Skip this when they supplied a file, and skip it when they said nothing about a background.
3. Run one command from this skill folder. It creates a virtualenv on first use and installs Pillow, python-pptx, PyYAML, and odfpy.

```bash
./scripts/render.sh examples/deck.json -o dist
```

Windows, from this folder:

```bat
scripts\render.cmd examples\deck.json -o dist
```

```powershell
.\scripts\render.ps1 examples\deck.json -o dist
```

Or, if the dependencies are already installed:

```bash
python3 -m slides_tool examples/deck.json -o dist
```

4. Read `dist/layout.json`. Check the checklist below against the PNGs.
5. Give the user the output paths and the import notes for the formats they asked for.

Useful flags: `--formats png,freeshow` (aliases `images`, `show`, `ppt`), `--date 2026-11-29`, `--hemisphere south`, `--width`, `--height`.

## Deck file

```json
{
  "title": "Seasonal Notes",
  "date": "2026-11-29",
  "width": 1920,
  "height": 1080,
  "hemisphere": "north",
  "slides": [
    {
      "title": "Seasonal Notes",
      "points": ["No background was supplied", "The middle stays *clear*"],
      "notes": "Optional speaker note"
    }
  ]
}
```

`points` become bullets. `body` or `paragraphs` are plain lines. `background` or `background_prompt` may sit on the deck or on one slide. `author` is optional.

Markdown uses a `# Slide title` heading per slide, `-` bullets, and `notes:` / `background:` / `background_prompt:` lines. YAML front matter can hold the deck fields. See `examples/deck.md` and `examples/deck.yaml`.

## What the command writes

Inside the output directory:

- `slides/01.png`, `slides/02.png`, … full slides, one PNG each.
- `media/slide-01.png`, … the background only, no words.
- `<deck-title>.show` FreeShow show.
- `<deck-title>.pptx` PowerPoint, also the file to import into Google Slides.
- `<deck-title>.odp` LibreOffice / OpenOffice.
- `layout.json` sizes, contrast, alignment, and the text box for each slide.
- `GOOGLE-SLIDES.txt` when a PPTX was written.
- `PROMPTS.txt` only when a description had no image and the seasonal art was used instead.

## FreeShow

The `.show` file is UTF-8 JSON in the shape FreeShow exports and imports: a `[id, show]` pair. A bare show object also imports. This matches the format documented at <https://freeshow.app/docs/format-show> and the `Show` type in ChurchApps/FreeShow `src/types/Show.ts`.

- Each slide's words are text items. Lines are `items[].lines[].text[].value` with CSS `font-size` in pixels. The item's `style` is the box (`top`, `left`, `width`, `height`).
- Each layout cue points at that slide and at a `background` media id.
- `media` stores each background PNG. `path` is relative to the `.show` file (`media/slide-01.png`), `name` is the file name, `type` is `image`, `videoType` is `background`, and `base64` is a `data:image/png;base64,…` copy of the same PNG.
- `settings.resolution` is the canvas. `settings.customFonts` points at the bundled Source Sans 3 files on the machine that built the show.

Import: in FreeShow choose Import, then FreeShow Song/Presentation File, and pick the `.show`. Keep the `media/` folder next to the show so the relative path still resolves after you copy the folder to another computer. The PNG is also inside `base64`, so the image travels with the file even when the path does not. If FreeShow reports the background missing, add that `media/` folder in the Media drawer. FreeShow then finds `slide-01.png` by name. Slide text is in the text boxes either way.

This was checked against the published schema and the app's import code. It was not opened inside the FreeShow app itself.

## PowerPoint and Google Slides

The PPTX is a normal 16:9 deck (13.333 in × 7.5 in, or the same ratio when the canvas is not 16:9). Each slide is one picture and editable text boxes in Source Sans 3. Lines are wrapped a little short of the box so a substituted font still fits.

Google Slides: File, Import slides, Upload, and choose the PPTX. Or upload it to Drive and open it with Google Slides.

Optional Drive API conversion, when the user has OAuth set up and the Drive API enabled. Do not invent credentials.

```
POST https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart
metadata: {"name": "<title>", "mimeType": "application/vnd.google-apps.presentation"}
media: the .pptx as application/vnd.openxmlformats-officedocument.presentationml.presentation
```

Scope `drive.file` is enough for a file the user creates this way.

## ODP

The `.odp` is a normal OpenDocument zip (uncompressed `mimetype` first, then `content.xml`, styles, and the PNGs). Open it in LibreOffice Impress or OpenOffice. Text is real text, not a flattened picture.

## Font

Source Sans 3 (SIL Open Font License) is in `fonts/`, with `fonts/OFL.txt`. The tool uses it on macOS, Windows, and Linux. If those files are missing it falls back to Arial, Liberation Sans, or DejaVu Sans.

## Checklist

- The output folder contains each format the user asked for, and `layout.json`.
- `title_px` is the same on every slide, and `body_px` is the same on every slide.
- On the PNGs, no word is cut off, no word crosses the safe margin, and the words sit on the flat colour.
- `contrast` in `layout.json` is at least 4.5. `shadow` is `none` unless the ratio is under 7.
- The background image has no words. If the user supplied or described a picture, the PNGs use that picture rather than the seasonal fallback.
- The `.show` file's layout cues reference real slides and real media entries, and each slide's title and points appear in the text items.
- Tell the user the file paths, and how to import the FreeShow file and the PPTX.
