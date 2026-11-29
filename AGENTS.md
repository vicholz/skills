# Adding a skill

This repo is a catalog of agent skills. A skill is a folder any coding agent can follow: instructions in `SKILL.md`, plus scripts when the task needs them.

## Folder

- One skill per folder. The folder name is the skill name: lowercase, words separated by hyphens (`presentation-slides`).
- Put `SKILL.md` directly in that folder.
- Keep code, tests, examples, and fonts inside the skill folder. Do not add a top-level package that every skill shares unless two skills truly need it.
- Update the skill list in the root `README.md` in the same change.

## SKILL.md

Start with YAML frontmatter:

```yaml
---
name: skill-name
description: >
  What the skill produces and when to use it. Include the words a person
  would actually say, so an agent can tell this skill matches the request.
---
```

`name` matches the folder. `description` is the trigger: third person, specific, and long enough to mention the inputs and the outputs.

After the frontmatter, write instructions for the agent that will run the skill:

- When to use it, and when not to.
- What to collect from the user.
- The steps, in order, including the exact commands.
- A short checklist of what to verify before handing the result back.

Keep the instructions tool-agnostic. Do not mention Cursor, Claude Code, Codex, Grok, or any other product. Those install paths belong in the root `README.md`.

Prefer telling the agent to run a script over pasting a long procedure it might improvise. The script is the source of truth for anything that must be exact.

## Scripts

- Python 3 is the default language. Pin dependencies in `requirements.txt` inside the skill.
- The same command must run on macOS, Windows, and Linux. Use `pathlib`, UTF-8, and no shell-specific paths inside Python.
- Ship wrappers next to the tool: `scripts/<name>.sh` for macOS and Linux, and `scripts/<name>.ps1` plus `scripts/<name>.cmd` for Windows. The wrappers create a virtualenv in the skill folder and install `requirements.txt` when it is missing.
- If the script needs a font, bundle an open-license font and its license file. Montserrat and Caveat Brush (both OFL) are in `presentation-slides/fonts/` if a grotesque or a brush script is enough.
- Do not commit `.venv/`, `__pycache__/`, or build output. The root `.gitignore` covers those. Do commit a small example and, when the skill renders something visual, a preview a person can open on GitHub.

## Tests

- Use pytest, run from the skill folder.
- Cover the behaviour the skill promises, not the internals of a helper. For a renderer that means the output files open and the visible rules hold.
- A change that alters a committed preview must regenerate that preview and keep the test that compares them.

## License

The repo is MIT (`LICENSE`). Leave it that way. Third-party files keep their own license beside them, the way `presentation-slides/fonts/OFL-Montserrat.txt` sits next to Montserrat. Do not relicense those files.

## Do not

- Do not put secrets, API keys, or user data in a skill.
- Do not add a skill that only wraps one vendor's chat product.
- Do not create git tags or GitHub releases as part of adding a skill.
