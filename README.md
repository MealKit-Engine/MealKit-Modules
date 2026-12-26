# MealKit-Modules

The list of source modules for [MealKit](https://github.com/MealKit-Engine/MealKit) games. Every module is listed the same way; there are no official modules.

> **Beta (v0.x).** MealKit is under active development: APIs and file formats may change between versions, and projects are moved forward with the upgrade tool. Feedback and bug reports are welcome.

Each module lives in its own repository. This repository holds only:

| Path | What |
|---|---|
| `entries/<name>.txt` | One file per module: name, repository, author. Added by pull request |
| `index.json` | The full list, rebuilt by CI from each module's `v*` tags and `module.txt`. The engine tools, MealKit Manager and the editor read it |
| `template/` | Starting files for a new module (`tools/new_module.py`) |
| `.github/workflows/module.yml` | The shared module CI: builds a module's tests against the engine and runs SimCheck |
| `web/` | The registry site (search, tag and engine filters, each module's `docs/index.md`). CI publishes it with `index.json` to GitHub Pages: [mealkit-engine.github.io/MealKit-Modules](https://mealkit-engine.github.io/MealKit-Modules/) |
| `tools/` | `build_index.py` (check entries, build `index.json`), `build_site.py` (the site with a page for each module), `record_clip.py` (a module's demo as a clip), `check_module.ps1` (what the shared CI runs), `new_module.py` |

## Make a module

```
python tools/new_module.py <name> <folder> --author "<you>" --owner <github owner> [--engine <MAJOR.MINOR>]
```

`--engine` sets `engine` in `module.txt` and `docs/index.md` (the script's default is `0.5`, so pass `--engine 0.9` for the current engine).

Write the code in `sim/` (deterministic, takes only the module's own state), `view/`, `app/` (screens and session code the game calls from its own `app/`, engine 0.9.8+), `editor/` (the module's own editor windows and its demo, engine 0.9.56+) and `assets/` (with `assets/strings/<lang>.txt` for the module's text), document it in `docs/index.md`, then push and tag `v0.1.0` (same as `version` in `module.txt`). The template's `.github/workflows/ci.yml` runs the shared CI on every push.

The site shows these at a glance, so CI keeps them short:

| In the module | Limit |
|---|---|
| `summary` in `module.txt` | At most 80 characters |
| `features` in `module.txt` | 3 to 5, separated by ` \| `, at most 40 characters each |
| `category` in `module.txt` | `combat`, `characters`, `world`, `interface` or `match` |
| `summary.ko`, `features.ko` in `module.txt` | Optional Korean text with the same limits |
| `with` in `module.txt` | Optional: modules that go well with this one, shown as links |
| `media/cover.png` | Optional 16:9 picture for the list. Without it the site uses `docs/images/demo.png` |
| `media/demo.webp` | Optional clip of the demo for the module's page, recorded with `tools/record_clip.py` from the mouse steps in `media/demo.clip` |

`media/` is only for the site: it isn't copied into games.

The site sorts `docs/index.md` into tabs by its `##` headings: the opening text and "In the editor" go to Overview, "Designer surface" and "Reference" to Reference, "Version history" to Versions, and everything else to Guide.

Check locally the same way CI does (with a compiler environment, for example a Visual Studio x64 prompt):

```
powershell -File tools/check_module.ps1 -Module <module folder> -Engine <MealKit folder>
```

## Register a module

Add `entries/<name>.txt` in a pull request:

```
@format module-entry 1
name cooldown
repo https://github.com/KingProtea99/module-cooldown
author KingProtea99
```

The name is first come, first served. Version, summary, tags, engine version and requirements come from the module's tags and `module.txt`, never from the entry. CI checks the entry and every `v*` tag (`module.txt` name and version match the tag, `LICENSE`, `docs/index.md`), then builds the newest tag with the shared workflow. A person reads the pull request and merges it after CI passes. CI does not review the code: a module runs inside the editor and the game, so read what you add.

The repository must be public. Once a version is listed, do not move its tag; publish a new version instead.

Preview the site locally: `python tools/build_site.py site`, then `python -m http.server -d site`.
