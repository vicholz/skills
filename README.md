# skills

Small, portable skills for coding agents. Each skill is a folder with a `SKILL.md` file and, when it needs one, a script. Cursor, Claude Code, Codex, Grok, and anything else that can read a markdown file and run a command can use them.

## Layout

```
skills/
  README.md
  AGENTS.md          conventions for adding a skill
  LICENSE            MIT
  <skill-name>/
    SKILL.md         YAML frontmatter (name, description) and the instructions
    scripts/         optional wrappers (.sh, .ps1, .cmd)
    ...              code, fonts, examples, tests
```

The folder name matches the `name` in `SKILL.md`. Instructions inside a skill stay tool-agnostic. Install notes for specific agents live here, not in the skill.

## Install a skill

Copy the skill folder into the agent's skills directory, or point the agent at the folder and tell it to follow `SKILL.md`.

| Agent | Project folder | Personal folder |
| --- | --- | --- |
| Cursor | `.cursor/skills/<name>/` or `.agents/skills/<name>/` | `~/.cursor/skills/<name>/` or `~/.agents/skills/<name>/` |
| Claude Code | `.claude/skills/<name>/` | `~/.claude/skills/<name>/` |
| Codex | `.agents/skills/<name>/` | `~/.agents/skills/<name>/` |
| Grok and others | No shared path. Point the agent at `<name>/SKILL.md`, or copy the folder into that tool's skills directory if it has one. | |

Restart the agent if it does not list the new skill. Claude Code can reload skills in the session. Invoke it by name, or ask for something the description matches.

## Skills

### presentation-slides

Builds a deck as a [FreeShow](https://freeshow.app) `.show` file, one PNG per slide, a PowerPoint `.pptx` (import that into Google Slides), and an ODP. Type is sized once for the whole deck and coloured from the default palette by contrast, with no text shadow or outline. Each text box spans the calm region up to the graphics, and the words are centred in it unless that region sits to one side. FreeShow, PowerPoint, and LibreOffice need Montserrat and Caveat Brush installed (`presentation-slides/scripts/install-fonts.sh`, or the `.ps1` / `.cmd` on Windows); then quit and reopen FreeShow before importing. With no image, it draws a word-free seasonal background in those same colours.

```bash
presentation-slides/scripts/render.sh presentation-slides/examples/deck.json -o dist
```

![Seasonal Notes, first slide](presentation-slides/examples/preview/01.png)
