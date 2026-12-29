"""MealKit module registry: checks entries/*.txt and builds index.json.

Entry files contain only name/repo/author (and "needs", below). Version/summary/tags/engine/dependencies are read from module.txt
at each v* tag of the module repo (so the information isn't in two places). There are no official modules or official badges.

  python tools/build_index.py                  check all entry files + write index.json
  python tools/build_index.py --check          check only (submission PRs)
  python tools/build_index.py --only cooldown  only that entry file (the one changed in a PR)
  python tools/build_index.py --allow-local    allow local folders as repo (for tests)
  python tools/build_index.py --check --repos-json repos.json   repos/latest tags of checked modules (submission PR builds)

Uses only the standard library. git must be on PATH.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")
# Names that collide with the engine/game (same list as the engine's cmake/MealKit.cmake)
RESERVED = {"mealkit", "sim", "view", "game", "assets", "modules", "std", "core", "net", "ui", "editor"}
REPO_RE = re.compile(r"^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(\.git)?$")
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
ENGINE_RE = re.compile(r"^\d+\.\d+(\.\d+)?$")  # 0.9: every 0.9 engine. 0.9.74: 0.9 engines from 0.9.74 on
# Limits that keep the site readable at a glance (tools/check_module.ps1 has the same ones)
CATEGORIES = ("combat", "characters", "world", "interface", "match")
SUMMARY_MAX, FEATURE_MAX, FEATURES_MIN, FEATURES_MAX = 80, 40, 3, 5


class Errors:
    def __init__(self):
        self.items = []

    def add(self, where, msg):
        self.items.append(f"{where}: {msg}")


def read_kv(text):
    """'@format' lines and 'key value' lines. Empty lines/# comments are skipped. The same key twice is an error."""
    fmt, kv, dup = None, {}, []
    for line in text.splitlines():
        line = line.strip().lstrip("﻿")
        if not line or line.startswith("#"):
            continue
        if line.startswith("@format"):
            fmt = line[len("@format"):].strip()
            continue
        key, _, value = line.partition(" ")
        if key in kv:
            dup.append(key)
        kv[key] = value.strip()
    return fmt, kv, dup


def git(*args, cwd=None):
    r = subprocess.run(["git", "-c", "advice.detachedHead=false", *args], cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout, r.stderr.strip()


def remote_tags(repo):
    """{tag: commit}. Annotated tags use the commit ^{} points to."""
    code, out, err = git("ls-remote", "--tags", repo)
    if code != 0:
        return None, err.splitlines()[-1] if err else "git ls-remote failed"
    tags = {}
    for line in out.splitlines():
        sha, ref = line.split("\t")
        name = ref[len("refs/tags/"):]
        if name.endswith("^{}"):
            tags[name[:-3]] = sha
        else:
            tags.setdefault(name, sha)
    return tags, None


def version_key(v):
    return tuple(int(x) for x in SEMVER_RE.match(v).groups())


def read_entry(path, errors, allow_local):
    where = "entries/" + os.path.basename(path)
    with open(path, encoding="utf-8") as f:
        fmt, kv, dup = read_kv(f.read())
    file_name = os.path.splitext(os.path.basename(path))[0]
    if fmt != "module-entry 1":
        errors.add(where, "first line must be '@format module-entry 1'")
    for key in dup:
        errors.add(where, f"'{key}' appears twice")
    for key in kv:
        if key not in ("name", "repo", "author", "needs"):
            errors.add(where, f"unknown key '{key}' (an entry holds only name, repo, author, needs; the rest comes from module.txt)")
    name, repo, author = kv.get("name", ""), kv.get("repo", ""), kv.get("author", "")
    if name != file_name:
        errors.add(where, f"name '{name}' must match the file name '{file_name}'")
    if not NAME_RE.match(name) or name in RESERVED:
        errors.add(where, f"name '{name}' must be 2-32 of a-z 0-9 _, start with a letter, and not be reserved")
    if not author:
        errors.add(where, "author is missing")
    owner = None
    m = REPO_RE.match(repo)
    if m:
        owner = m.group(1)
        repo = f"https://github.com/{m.group(1)}/{m.group(2)}"
    elif not (allow_local and os.path.isdir(repo)):
        errors.add(where, f"repo '{repo}' must be https://github.com/<owner>/<repo>")
    needs = []
    for item in filter(None, (p.strip() for p in kv.get("needs", "").split("|"))):
        words = item.split()
        if len(words) == 2 and SEMVER_RE.match(words[0]) and SEMVER_RE.match(words[1]):
            needs.append(tuple(words))
        else:
            errors.add(where, f"needs '{item}' must be '<module version> <engine version>', both MAJOR.MINOR.PATCH")
    return {"name": name, "repo": repo, "author": author, "owner": owner, "where": where, "needs": needs}


def engine_needed(entry, version, engine):
    """The engine a version is listed with. For tags that say only MAJOR.MINOR but don't build with every such engine, the entry's
    'needs 0.4.0 0.9.74' lists 0.4.0 and later with engine 0.9.74. Engines up to 0.9.74 offer only versions listed with exactly
    their MAJOR.MINOR, so they keep the newest version before it."""
    for since, needed in entry["needs"]:
        same_minor = needed.split(".")[:2] == engine.split(".")[:2]
        if same_minor and version_key(version) >= version_key(since) and [int(x) for x in needed.split(".")] > [int(x) for x in engine.split(".")]:
            engine = needed
    return engine


def parse_requires(words):
    """'camera 0.1 input' -> [{name: camera, version: 0.1}, {name: input}]: a number is the minimum version of the name before it."""
    requires = []
    for word in words:
        if word[0].isdigit() and requires:
            requires[-1]["version"] = word
        else:
            requires.append({"name": word})
    return requires


def parse_features(value):
    """'Damage and healing | Respawn' -> ["Damage and healing", "Respawn"]"""
    return [f.strip() for f in value.split("|") if f.strip()]


LANGUAGES = ("ko",)  # besides English: summary.ko and features.ko in module.txt


def translations(kv):
    """{"ko": {"summary": ..., "features": [...]}} of the languages that have a summary."""
    return {lang: {"summary": kv[f"summary.{lang}"], "features": parse_features(kv.get(f"features.{lang}", ""))[:FEATURES_MAX]}
            for lang in LANGUAGES if kv.get(f"summary.{lang}")}


def listing_problems(kv):
    """What makes a listing hard to read: a long summary, too few/many/long features, an unknown category."""
    problems, features = [], parse_features(kv.get("features", ""))
    if len(kv.get("summary", "")) > SUMMARY_MAX:
        problems.append(f"summary is {len(kv['summary'])} characters (at most {SUMMARY_MAX})")
    if not FEATURES_MIN <= len(features) <= FEATURES_MAX:
        problems.append(f"features has {len(features)} items ({FEATURES_MIN} to {FEATURES_MAX}, separated by ' | ')")
    problems += [f"feature '{f}' is {len(f)} characters (at most {FEATURE_MAX})" for f in features if len(f) > FEATURE_MAX]
    for lang, text in translations(kv).items():
        if len(text["summary"]) > SUMMARY_MAX:
            problems.append(f"summary.{lang} is {len(text['summary'])} characters (at most {SUMMARY_MAX})")
        if len(text["features"]) != len(features) or any(len(f) > FEATURE_MAX for f in text["features"]):
            problems.append(f"features.{lang} must have as many items as features, at most {FEATURE_MAX} characters each")
    if kv.get("category") not in CATEGORIES:
        problems.append(f"category '{kv.get('category', '')}' must be one of: {' '.join(CATEGORIES)}")
    return problems


def listing_checklist(folder):
    """What makes a module's page complete, as [(done, what to do)]. A reminder for its author, not a score: nothing here is required."""
    with open(os.path.join(folder, "module.txt"), encoding="utf-8") as f:
        kv = read_kv(f.read())[1]
    there = lambda *path: os.path.isfile(os.path.join(folder, *path))
    demo = "demo" in find_contents(folder)
    docs = ""
    if there("docs", "index.md"):
        with open(os.path.join(folder, "docs", "index.md"), encoding="utf-8") as f:
            docs = f.read()
    history = re.search(r"^## Version history$(.*)", docs, re.M | re.S)
    return [
        (not listing_problems(kv), "module.txt: a summary, 3 to 5 features and a category" + "".join("; " + p for p in listing_problems(kv))),
        (demo, "a demo window in editor/ (the registry records the clip and the cover from it)"),
        (demo or there("media", "cover.png"), "a cover: media/cover.png, or a demo to make it from"),
        (bool(history and re.search(rf"^- {re.escape(kv.get('version', ''))}\b", history.group(1), re.M)),
         f"docs/index.md: a line for {kv.get('version', 'this version')} under \"## Version history\""),
        ("One paragraph: what this module gives a game" not in docs and "First thing it does" not in kv.get("features", ""),
         "your own opening, summary and features in place of the template's"),
    ]


def find_contents(dst):
    """What the module comes with, seen from its files: ui (screens), demo (editor windows), system (usable in game.compose)."""
    def any_file(folder, ext, text=""):
        for dirpath, _, files in os.walk(os.path.join(dst, folder)):
            for name in files:
                if name.endswith(ext):
                    if not text:
                        return True
                    with open(os.path.join(dirpath, name), encoding="utf-8", errors="replace") as f:
                        if text in f.read():
                            return True
        return False
    found = (("ui", any_file("assets", ".ui")), ("demo", any_file("editor", ".cpp")), ("system", any_file("sim", ".cpp", "MEALKIT_SYSTEM")))
    return [name for name, there in found if there]


def check_version(entry, tag, commit, work, errors, strict=False):
    """Fetches one tag and looks at module.txt/LICENSE/docs/index.md. A version entry if valid, otherwise None."""
    where = f"{entry['where']} {tag}"
    dst = os.path.join(work, f"{entry['name']}-{tag}")
    code, _, err = git("clone", "--quiet", "--depth", "1", "--branch", tag, entry["repo"], dst)
    if code != 0:
        errors.add(where, f"cannot clone: {err.splitlines()[-1] if err else 'git clone failed'}")
        return None
    mt = os.path.join(dst, "module.txt")
    if not os.path.isfile(mt):
        errors.add(where, "module.txt is missing")
        return None
    with open(mt, encoding="utf-8") as f:
        fmt, kv, _ = read_kv(f.read())
    ok = True
    if fmt != "module 1":
        errors.add(where, "module.txt must start with '@format module 1'"); ok = False
    if kv.get("name") != entry["name"]:
        errors.add(where, f"module.txt name '{kv.get('name')}' differs from the entry '{entry['name']}'"); ok = False
    if kv.get("version") != tag[1:]:
        errors.add(where, f"module.txt version '{kv.get('version')}' differs from the tag '{tag}'"); ok = False
    if not ENGINE_RE.match(kv.get("engine", "")):
        errors.add(where, f"module.txt engine '{kv.get('engine')}' must be MAJOR.MINOR or MAJOR.MINOR.PATCH"); ok = False
    licenses = [n for n in os.listdir(dst) if n.upper().startswith("LICENSE")]
    if not licenses:
        errors.add(where, "LICENSE is missing"); ok = False
    if not os.path.isfile(os.path.join(dst, "docs", "index.md")):
        errors.add(where, "docs/index.md is missing"); ok = False
    if not ok:
        return None
    if not re.match(r"^[a-z][a-z0-9_-]*$", kv.get("icon", "x")):
        errors.add(where, "icon must be one lowercase keyword (docs/MODULES.md \"module.txt\")"); return None
    # Only a submission is refused for these: one long summary must not stop the daily rebuild of the whole list
    for problem in listing_problems(kv):
        if strict:
            errors.add(where, "module.txt " + problem); ok = False
        else:
            print(f"warn {where}: module.txt {problem}")
    if not ok:
        return None
    return describe(dst, kv) | {"tag": tag, "commit": commit}


def describe(dst, kv):
    """What the index says about the module in a folder (also used by tools/preview_module.py)."""
    licenses = [n for n in os.listdir(dst) if n.upper().startswith("LICENSE")]
    return {
        "category": kv.get("category", "") if kv.get("category") in CATEGORIES else "",
        "features": parse_features(kv.get("features", ""))[:FEATURES_MAX], "contents": find_contents(dst),
        "cover": next((p for p in ("media/cover.png", "docs/images/demo.png") if os.path.isfile(os.path.join(dst, p))), ""),
        "clip": "media/demo.webp" if os.path.isfile(os.path.join(dst, "media", "demo.webp")) else "",
        "with": [w for w in kv.get("with", "").split() if NAME_RE.match(w)], "text": translations(kv),
        "complete": all(done for done, _ in listing_checklist(dst)),
        "version": kv["version"], "engine": kv["engine"], "requires": parse_requires(kv.get("requires", "").split()),
        "title": kv.get("title", kv["name"]), "summary": kv.get("summary", ""),
        "tags": kv.get("tags", "").split(), "icon": kv.get("icon", ""), "license": guess_license(os.path.join(dst, licenses[0])) if licenses else "",
        "docs": {lang: f"docs/{f}" for lang, f in (("en", "index.md"), ("ko", "index.ko.md"))
                 if os.path.isfile(os.path.join(dst, "docs", f))},
    }


WORKFLOW = "MealKit-Engine/MealKit-Modules/.github/workflows/module.yml@"


def github(path):
    """A GitHub API answer, or None. GITHUB_TOKEN raises the limit of 60 requests an hour."""
    request = urllib.request.Request("https://api.github.com/" + path, headers={"Accept": "application/vnd.github+json", "User-Agent": "mealkit-registry"})
    if os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
    try:
        with urllib.request.urlopen(request, timeout=30) as r:
            return json.load(r)
    except (OSError, ValueError):
        return None


def find_tested(repo, commit):
    """The newest engine release this commit passed the shared workflow with: {engine, run, date}. {} when none, None when GitHub didn't answer.
    The workflow's job names end in "(engine v0.9.55)"."""
    repo = repo.removeprefix("https://github.com/")
    runs = github(f"repos/{repo}/actions/runs?head_sha={commit}&status=success&per_page=30")
    if runs is None:
        return None
    best = {}
    for run in runs.get("workflow_runs", []):
        if not any(w.get("path", "").startswith(WORKFLOW) for w in run.get("referenced_workflows") or []):
            continue
        jobs = github(f"repos/{repo}/actions/runs/{run['id']}/jobs?per_page=50")
        if jobs is None:
            return None
        for job in jobs.get("jobs", []):
            engine = re.search(r"\(engine v(\d+\.\d+\.\d+)\)$", job["name"])
            if engine and job["conclusion"] == "success" and (not best or version_key(engine.group(1)) > version_key(best["engine"])):
                best = {"engine": engine.group(1), "run": run["html_url"], "date": run["created_at"][:10]}
    return best


def guess_license(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.read(400)
    for spdx, marker in (("MIT", "MIT License"), ("Apache-2.0", "Apache License"), ("BSD-3-Clause", "BSD 3-Clause"),
                         ("Zlib", "zlib License"), ("MPL-2.0", "Mozilla Public License")):
        if marker.lower() in head.lower():
            return spdx
    return "other"


def build(entries, errors, previous, strict=False):
    work = tempfile.mkdtemp(prefix="mealkit-registry-")
    modules = []
    try:
        for entry in entries:
            tags, err = remote_tags(entry["repo"])
            if tags is None:
                errors.add(entry["where"], f"cannot read tags of {entry['repo']}: {err}")
                continue
            prev = previous.get(entry["name"], {})
            # index.json keeps title/summary/tags/license once per module. They're filled into the version being written.
            shared = {k: v for k, v in prev.items() if k not in ("name", "repo", "author", "latest", "versions", "tested")}
            old = {v["tag"]: shared | v for v in prev.get("versions", [])}
            for v in old.values(): # an index written before 2026-12-26 lists the minimum versions as names of their own
                v["requires"] = parse_requires([w for r in v["requires"] for w in (r["name"], r.get("version")) if w])
            newest = max((t for t in tags if t.startswith("v") and SEMVER_RE.match(t[1:])), key=lambda t: version_key(t[1:]), default="")
            versions = []
            for tag, commit in tags.items():
                if not (tag.startswith("v") and SEMVER_RE.match(tag[1:])):
                    continue
                if tag in old and old[tag]["commit"] != commit:
                    # Moving the tag of an already published version breaks the consumer's commit check. A new version must be released.
                    errors.add(f"{entry['where']} {tag}", f"tag moved from {old[tag]['commit'][:10]} to {commit[:10]}; publish a new version instead")
                    versions.append(old[tag])
                    continue
                v = old.get(tag)
                if v is None:
                    v = check_version(entry, tag, commit, work, errors, strict)
                elif tag == newest and "complete" not in v:  # listed before the index had these fields: read them once
                    v = (check_version(entry, tag, commit, work, errors) or v) | {"checks": v.get("checks", {})}
                if v:
                    versions.append(v | {"engine": engine_needed(entry, v["version"], v["engine"])})
            if not versions:
                errors.add(entry["where"], "no valid v<MAJOR.MINOR.PATCH> tag")
                continue
            versions.sort(key=lambda v: version_key(v["version"]), reverse=True)
            latest = versions[0]
            tested = prev.get("tested", {}) if prev.get("latest") == latest["version"] else {}
            if not strict and entry["owner"]:
                found = find_tested(entry["repo"], latest["commit"])
                tested = tested if found is None else found
            modules.append({
                "name": entry["name"], "repo": entry["repo"], "author": entry["author"],
                "title": latest["title"], "summary": latest["summary"],
                "category": latest.get("category", ""), "features": latest.get("features", []), "contents": latest.get("contents", []),
                "cover": latest.get("cover", ""), "clip": latest.get("clip", ""), "with": latest.get("with", []), "text": latest.get("text", {}), "tags": latest["tags"], "icon": latest.get("icon", ""),
                "license": latest["license"], "complete": latest.get("complete", False), "tested": tested, "latest": latest["version"],
                "versions": [{k: v[k] for k in ("version", "tag", "commit", "engine", "requires", "docs")} | {"checks": v.get("checks", {})}
                             for v in versions],
            })
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return modules


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entries", default=os.path.join(ROOT, "entries"))
    ap.add_argument("--out", default=os.path.join(ROOT, "index.json"))
    ap.add_argument("--check", action="store_true", help="do not write index.json")
    ap.add_argument("--only", nargs="*", default=[], help="entry names to check")
    ap.add_argument("--allow-local", action="store_true", help="accept local folders as repo (tests)")
    ap.add_argument("--repos-json", help="write {name: {repo, tag}} of the checked modules (registry.yml build matrix)")
    args = ap.parse_args()

    errors = Errors()
    paths = sorted(os.path.join(args.entries, n) for n in os.listdir(args.entries) if n.endswith(".txt"))
    for n in os.listdir(args.entries):
        if not n.endswith(".txt") and not n.startswith("."):
            errors.add(f"entries/{n}", "entries hold only <name>.txt files")
    entries = [read_entry(p, errors, args.allow_local) for p in paths]

    seen = {}
    for e in entries:
        key = e["repo"].lower()
        if key in seen:
            errors.add(e["where"], f"repo is already registered as '{seen[key]}'")
        seen[key] = e["name"]

    previous = {}
    if os.path.isfile(args.out):
        with open(args.out, encoding="utf-8") as f:
            previous = {m["name"]: m for m in json.load(f).get("modules", [])}

    targets = [e for e in entries if not args.only or e["name"] in args.only]
    for name in args.only:
        if name not in {e["name"] for e in entries}:
            errors.add(f"entries/{name}.txt", "not found")
    if not errors.items:
        modules = build(targets, errors, previous, strict=args.check)
        if args.repos_json:  # modules registry.yml builds with the shared workflow: {name: {repo: owner/repo, tag}}
            repos = {m["name"]: {"repo": m["repo"].removeprefix("https://github.com/"), "tag": m["versions"][0]["tag"]}
                     for m in modules}
            with open(args.repos_json, "w", encoding="utf-8") as f:
                json.dump(repos, f, separators=(",", ":"))
        if args.only:  # the rest keep the previous list as is
            done = {m["name"] for m in modules}
            modules += [m for n, m in previous.items() if n not in done and n in {e["name"] for e in entries}]
        modules.sort(key=lambda m: m["name"])
        for m in modules:
            print(f"ok  {m['name']} {m['latest']}  {m['repo']}")
        if not args.check and not errors.items:
            with open(args.out, "w", encoding="utf-8", newline="\n") as f:
                json.dump({"format": 1, "modules": modules}, f, ensure_ascii=False, indent=1)
                f.write("\n")
            print(f"wrote {args.out} ({len(modules)} modules)")

    for e in errors.items:
        print(f"error {e}", file=sys.stderr)
    return 1 if errors.items else 0


if __name__ == "__main__":
    sys.exit(main())
