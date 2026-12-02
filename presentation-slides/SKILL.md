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

Run the tool in this folder. Do not draw slides by hand or pick font sizes. It fits the type, places it on the calm part of the background, and writes every format. Priority: FreeShow `.show` (with a background PNG beside it), then PNG, then PPTX (Google Slides import) and ODP.

## Collect

Ask only for what is missing: a title and points (or a short paragraph) per slide. Optional: one background image or a short description (deck or per slide), canvas size (default 1920×1080), formats (`png`, `freeshow`/`show`, `pptx`/`ppt`, `odp`; default all), and `date`, `hemisphere` (`north`/`south`), or `theme`. If they give neither an image nor a description, do not ask again.

## Rules the tool enforces

- Graphics stay on the edges. The centre is one flat colour. Generated art has no words, letters, numbers, or logos.
- Safe margin is 6% of the canvas (at least 64×48 px). The calm region is the flat field itself, grown out to the artwork and kept about 28 px clear of the graphics, inside that safe margin. The text box is that whole region. Never size a box from a character count. Title and body each get one box of that full width.
- Text is centred in the box. Left or right only when the calm region itself sits on that side. Vertical placement is top, middle, or bottom from where the region sits.
- One title size and one body size for the deck, each the largest that fits the tightest slide. The calm box is the only cap. A title stays at least 30% larger than the body. The fitter measures the bundled Montserrat and Caveat Brush files. Lines use 96% of the box (4% slack) so PowerPoint, Impress, and FreeShow do not add a wrap. Each planned line is its own paragraph. Words are never broken. A body line stays whole when a size down to about 85% of the largest that fits would hold the phrase. The bullet marker and the indent after it count. Wrap only on spaces. Line boxes are already twice the font size; the title/body gap is only enough for the rule.
- Body is Montserrat Light (`font-weight:300`). Titles are Montserrat Bold (`700`) unless `title_style` is `semibold`, `light`, `regular`, `thin`, `extrabold`, `black`, or `brush`. ExtraBold and Black are rare. Prefer SemiBold and Bold; use Thin, Light, and Regular for contrast.
- Proxima Nova is commercial and is not bundled. Montserrat (SIL OFL) is the stand-in. Opulent is not open. Caveat Brush (SIL OFL) is the brush accent, used only for `title_style: brush` or `*key words*`. Do not set a deck in the brush face.
- Every glyph, including the brush: tracking 25/1000 em (`letter-spacing: 0.025em`; PPTX `spc`; ODP `fo:letter-spacing`) and line spacing twice the font size (14 px font, 28 px line box; PPTX exact leading via the font em plus space-after, because a 2× exact line box sinks the glyphs; ODP `fo:line-height` plus bottom margin). Same sizes in px on the canvas; PPTX/ODP points are that size scaled to the page.
- No text shadow, outline, or glow in any format. Contrast is the flat field plus the palette colour with the best contrast (almost always white or dark grey).
- Bullets are red, the title rule is blue, `*emphasis*` is red in Caveat Brush. If that colour is already the text colour, the next palette colour is used. Seasonal art uses only the palette: dark-grey edge, one flat centre (white, or tan for autumn, Thanksgiving, Halloween), motifs in yellow, tan, red, blue, or white. Nothing is mixed into a seventh colour.

Palette (override with `"palette": {"yellow": "E6C200"}`; omitted names stay):

| Name | Hex |
| --- | --- |
| white | `FFFFFF` |
| yellow | `FDE430` |
| tan | `CEB893` |
| red | `F3483E` |
| blue | `42A0D9` |
| dark grey | `4F4E4E` |

## Backgrounds

1. A file in `background` (deck or slide), scaled to cover.
2. A description. Generate with the prompt below, save the PNG, set `background`, then run the tool.
3. Neither. The tool draws a word-free seasonal edge and a flat centre, and writes `PROMPTS.txt` if a description had no file.

```
Create a 1920x1080 pixel 16:9 presentation background. Subject: <what the user described, or "a <season> theme">. Paint one large perfectly flat single-colour field across the centre, about 70 percent of the width and height, with no texture, no gradient, no vignette, and no objects. Keep every illustration, pattern, and decoration in the outer edges and corners only. Do not include any words, letters, numbers, logos, or watermarks. The centre must stay empty so slide text can sit on one colour. Use only these colours: white #FFFFFF, yellow #FDE430, tan #CEB893, red #F3483E, blue #42A0D9, and dark grey #4F4E4E. The flat centre is one of those colours, with nothing else mixed into it.
```

Change `1920x1080` if the canvas differs. Themes: `winter`, `spring`, `summer`, `autumn`, `christmas`, `new_year`, `valentine`, `st_patrick`, `easter`, `halloween`, `thanksgiving`. Holidays beat the season near the date. `hemisphere: south` flips the seasons only.

## Run

macOS and Linux (Homebrew `/opt/homebrew/bin` and `/usr/local/bin` are added; `python3` is used):

```bash
./scripts/render.sh examples/deck.json -o dist
```

Windows: `scripts\render.cmd examples\deck.json -o dist` or `.\scripts\render.ps1 examples\deck.json -o dist`.

Flags: `--formats png,freeshow`, `--date 2026-11-29`, `--hemisphere south`, `--width`, `--height`, `--media-root`. `examples/christmas/deck.json` is Christmas (2026-12-25) with one brush title.

Deck JSON: `title`, `date`, `width`, `height`, `hemisphere`, `slides[]` with `title`, `points` (bullets), optional `paragraphs`/`body`, `notes`, `background`, `background_prompt`, `title_style`, `author`. Markdown: `#` per slide, `-` bullets, `notes:` / `background:` lines. YAML front matter holds deck fields. See `examples/deck.md` and `examples/deck.yaml`.

Output, next to each other in the output directory:

- `<deck>.show` and `slide-01.png`, `slide-02.png`, … (background only, no words) in that same folder. `media/slide-01.png` is the same file. `media.name` is that file name. `media.path` is a `data:image/png;base64,…` URL so FreeShow plays it (`activateActions` reads `path`, not `base64`; `isLocalFile` lets a `data:` URL through). A relative or foreign absolute path does not (`locateMediaFile`).
- `<deck>.project` zip (`data.json` plus those PNGs). Import rewrites missing paths in `files`.
- `slides/01.png` … full slides. `<deck>.pptx`, `<deck>.odp`, `layout.json`, `GOOGLE-SLIDES.txt`. `PROMPTS.txt` only when a description had no image.

FreeShow text is `items[].lines[].text[].style`: `font-family:Montserrat`, `font-weight` 300 or 700, `font-size` in canvas px, `line-height` twice that, `letter-spacing:0.025em`, no `text-shadow`. Item `style` is `top`/`left`/`width`/`height` of the full region; line align is `text-align:center` unless the region is on one side. `settings.customFonts` paths are absolute files copied to `fonts/` beside the show (`loadLocalFont` fetches `file:///`; a relative `fonts/…` path does not resolve). Install the faces, quit FreeShow, reopen, then import:

```bash
./scripts/install-fonts.sh
```

Windows: `scripts\install-fonts.cmd`. macOS copies to `~/Library/Fonts` (not `/Library/Fonts`). Linux copies to `~/.local/share/fonts`. Windows copies to `%LOCALAPPDATA%\Microsoft\Windows\Fonts` and registers them for the current user. The PNG renderer always uses the bundled files. If a build will not show a data URL, `./scripts/relink.sh dist/name.show --media-root DIR` (Windows: `relink.cmd` / `relink.ps1`) writes absolute image paths. This was checked against FreeShow's source, not by opening the app.

PPTX is 13.333 in × 7.5 in (or the same ratio). Boxes are the full region, autofit off, insets zero, wrap on. Bold is the family `Montserrat` with the bold bit (`Montserrat Bold` is only the full name). Body is `Montserrat Light`. Emphasis is `Caveat Brush`. Those faces must be installed or the lines move. Google Slides: File, Import slides, Upload, the PPTX. Optional Drive upload: `POST https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart` with metadata `mimeType` `application/vnd.google-apps.presentation` and the pptx as the media. Scope `drive.file`. Do not invent credentials.

ODP is a normal OpenDocument zip. Frames are the full region, one paragraph per planned line, no shadow. LibreOffice on macOS is `/Applications/LibreOffice.app/Contents/MacOS/soffice` (also `/opt/homebrew/bin` and `/usr/local/bin`). On Windows it is `LibreOffice\program\soffice.exe` under Program Files. On Linux it is `soffice` on `PATH`.

## Check

- Requested formats are in the output folder, plus `layout.json`. `slide-01.png` (and the rest) sit in that same folder as the `.show`, and `media.name` matches each file.
- `title_px` and `body_px` are each one value. `box` width equals `region` width. `align` is `center` unless the region is on the left or right. `shadow` is `none`. `contrast` is at least 4.5.
- On the PNGs, no word is cut off or past the safe margin, and the words sit on the flat colour. The background image has no words.
- Tell the user the paths, to install the fonts and reopen FreeShow before import, and how to import the `.show` and the PPTX.
