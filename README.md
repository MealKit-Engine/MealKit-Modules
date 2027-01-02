# MealKit-Modules

The list of source modules for [MealKit Engine](https://github.com/MealKit-Engine/MealKit) games. Every module is listed the same way; there are no official modules.

> **Beta (v0.x).** MealKit is under active development: APIs and file formats may change between versions, and projects are moved forward with the upgrade tool. Feedback and bug reports are welcome.

Each module lives in its own repository. This repository holds only:

| Path | What |
|---|---|
| `entries/<name>.txt` | One file per module: name, repository, author. Added by pull request |
| `index.json` | The full list, rebuilt by CI from each module's `v*` tags and `module.txt`. The engine tools, MkManager and the editor read it |
| `template/` | Starting files for a new module (`tools/new_module.py`) |
| `media/` | Clips and covers the registry made for modules without their own |
| `.github/workflows/module.yml` | The shared module CI: compiles a module's code against the engine, runs its tests and SimCheck |
| `web/` | The registry site (search, tag and engine filters, each module's `docs/index.md`). CI publishes it with `index.json` to GitHub Pages: [mealkit-engine.github.io/MealKit-Modules](https://mealkit-engine.github.io/MealKit-Modules/) |
| `tools/` | `build_index.py` (check entries, build `index.json`), `build_site.py` (the site with a page for each module), `make_clips.py` and `record_clip.py` (demos as clips), `check_module.ps1` and `check_code.py` (what the shared CI runs), `new_module.py`, `preview_module.py` |

## Make a module

```
python tools/new_module.py <name> <folder> --author "<you>" --owner <github owner> [--engine <version>]
```

`--engine` sets `engine` in `module.txt` and `docs/index.md` (the script's default is `0.5`, so pass `--engine 0.9` for the current engine). `engine 0.9` means the module builds with every 0.9 engine. When it uses something newer, name the first engine that has it, `engine 0.9.74`: engines before it then keep offering your last version that builds with them, and CI tests yours with that engine or a newer one (`main` until it is released). This needs `module.yml@v3` or newer in the module's `ci.yml`.

Write the code in `sim/` (deterministic, takes only the module's own state), `view/`, `app/` (screens and session code the game calls from its own `app/`, engine 0.9.8+), `editor/` (the module's own editor windows and its demo, engine 0.9.56+) and `assets/` (with `assets/strings/<lang>.txt` for the module's text), document it in `docs/index.md`, then push and tag `v0.1.0` (same as `version` in `module.txt`). The template's `.github/workflows/ci.yml` runs the shared CI on every push. Its `tag.yml` creates the tag for you on GitHub: Actions > Tag > Run workflow, with the tag and the full id of a commit on `main`.

The site shows these at a glance, so CI keeps them short:

| In the module | Limit |
|---|---|
| `summary` in `module.txt` | At most 80 characters |
| `features` in `module.txt` | 3 to 5, separated by ` \| `, at most 40 characters each |
| `category` in `module.txt` | `combat`, `characters`, `world`, `interface` or `match` |
| `summary.ko`, `features.ko` in `module.txt` | Optional Korean text with the same limits |
| `with` in `module.txt` | Optional: modules that go well with this one, shown as links |
| `media/demo.webp`, `media/cover.png` | Optional. The registry records a clip and a 16:9 cover from the module's demo when it has none |

Only the code, `LICENSE`, `docs/index.md` and the three texts are your work; add a demo in `editor/` and the pictures follow. To choose what the clip shows, write its mouse steps in `media/demo.clip` and run `tools/record_clip.py` (Linux). `media/` is only for the site: it isn't copied into games.

Say what a game gets, in the words someone would search for, not how it is made:

| | Good | Bad |
|---|---|---|
| `summary` | Hit points, damage, healing, death and respawn | A deterministic, allocation-free fixed-point health system |
| `features` | Protection after a hit or respawn | Easy to use and flexible |
| Opening of `docs/index.md` | Places trees, rocks or items on a map from one number, the seed. | Seed-based placement for lockstep games: peers exchange one seed. |

See the page before you publish it, with a list of what it still lacks:

```
python tools/preview_module.py <module folder>
```

A page that lacks nothing comes first in its category. Nothing on the list is required to publish.

The site sorts `docs/index.md` into tabs by its `##` headings: the opening text and "In the editor" go to Overview, "Designer surface" and "Reference" to Reference, "Version history" to Versions, and everything else to Guide.

Check locally the same way CI does (with a compiler environment, for example a Visual Studio x64 prompt):

```
powershell -File tools/check_module.ps1 -Module <module folder> -Engine <MealKit folder>
python tools/check_code.py --engine <MealKit folder> <module folder>
```

The first builds and runs `tests/`; the second compiles `view/`, `app/` and `editor/` too, which no headless build has (Linux with clang). CI runs both with the newest engine release of the module's `engine`, and the module's page then says "Tested with engine 0.9.55". After a new engine release, start the module's workflow by hand on its newest tag to test it again.

## Register a module

Add `entries/<name>.txt` in a pull request:

```
@format module-entry 1
name cooldown
repo https://github.com/MealKit-Engine/module-cooldown
author KingProtea99
```

The name is first come, first served. Version, summary, tags, engine version and requirements come from the module's tags and `module.txt`, never from the entry, with one exception: `needs 0.4.0 0.9.74` in the entry lists version 0.4.0 and later with engine 0.9.74, for tags that are already out and say only `engine 0.9`. Several are separated by ` | `. CI checks the entry and every `v*` tag (`module.txt` name and version match the tag, `LICENSE`, `docs/index.md`), then builds the newest tag with the shared workflow. A person reads the pull request and merges it after CI passes. CI does not review the code: a module runs inside the editor and the game, so read what you add.

The repository must be public. Once a version is listed, do not move its tag; publish a new version instead.

Preview the site locally: `python tools/build_site.py site`, then `python -m http.server -d site`.
