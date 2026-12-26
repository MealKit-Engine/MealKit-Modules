"""Clips and covers for listed modules that have a demo and none of their own (registry.yml "clips").

  python tools/make_clips.py list                              names that need one, as JSON
  python tools/make_clips.py engine                            the engine ref to record with
  python tools/make_clips.py make --engine <folder> --out <folder> <name> ...
  python tools/make_clips.py accept <folder>                   what "make" wrote -> media/<name>/<version>/

"make" runs the modules' code, so in CI it runs in a job that can't write to the repository; "accept" runs in another one and takes
only pictures of the expected names and sizes. A demo that can't be recorded leaves failed.txt, so it isn't tried again every day:
delete that file to retry. tools/build_site.py puts media/ on the site.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEDIA = os.path.join(ROOT, "media")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from build_index import SEMVER_RE, remote_tags, version_key  # noqa: E402

ENGINE = "MealKit-Engine/MealKit"
KINDS = {"demo.webp": (b"RIFF", 4 << 20), "cover.png": (b"\x89PNG", 1 << 20), "failed.txt": (b"", 4096)}


def modules():
    with open(os.path.join(ROOT, "index.json"), encoding="utf-8") as f:
        return {m["name"]: m for m in json.load(f)["modules"]}


def needing():
    return [n for n, m in modules().items()
            if "demo" in m.get("contents", []) and not m.get("clip") and not os.path.isdir(os.path.join(MEDIA, n, m["latest"]))]


def engine_ref():
    """The newest engine release when it has module demos, else main."""
    tags, error = remote_tags(f"https://github.com/{ENGINE}")
    if tags is None:
        sys.exit(error)
    newest = max((t for t in tags if t.startswith("v") and SEMVER_RE.match(t[1:])), key=lambda t: version_key(t[1:]))
    try:
        from check_code import EDITOR_HEADER
        urllib.request.urlopen(f"https://raw.githubusercontent.com/{ENGINE}/{newest}/{EDITOR_HEADER}", timeout=30).close()
        return newest
    except urllib.error.HTTPError:
        return "main"


def make(names, engine, out):
    from check_code import compile_flags
    from fetch_requires import fetch_requires
    from record_clip import record
    engine, listed = os.path.abspath(engine), modules()
    build = os.path.join(engine, "build", "linux", "Editor")
    flags = compile_flags(os.path.join(build, "compile_commands.json"))
    for name in names:
        m = listed[name]
        to = os.path.join(os.path.abspath(out), name, m["latest"])
        os.makedirs(to, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="mealkit-clip-") as work:
            folder = os.path.join(work, "module-" + name)
            try:
                subprocess.run(["git", "clone", "--quiet", m["repo"], folder], check=True)
                subprocess.run(["git", "-C", folder, "checkout", "--quiet", m["versions"][0]["commit"]], check=True)
                fetch_requires(folder)
                record(folder, engine, build, flags, work, to)
            except (subprocess.SubprocessError, OSError, ValueError) as e:
                if isinstance(e, subprocess.CalledProcessError):
                    e = f"{e.cmd[0]} ended with {e.returncode} (the log above says why)"
                print(f"::warning::no clip of {name} {m['latest']}: {str(e)[:300]}")
                for f in os.listdir(to):
                    os.remove(os.path.join(to, f))
                with open(os.path.join(to, "failed.txt"), "w", encoding="utf-8") as f:
                    f.write(re.sub(r"[^\x20-\x7e]", " ", str(e))[:1000] + "\n")


def accept(folder):
    listed = modules()
    for name in sorted(os.listdir(folder)):
        for version in sorted(os.listdir(os.path.join(folder, name))):
            if name not in listed or version != listed[name]["latest"]:
                print(f"skipped {name} {version}: not the listed version")
                continue
            files = {}
            for kind, (magic, most) in KINDS.items():
                path = os.path.join(folder, name, version, kind)
                if os.path.isfile(path) and not os.path.islink(path) and os.path.getsize(path) <= most:
                    with open(path, "rb") as f:
                        files[kind] = f.read()
                    if not files[kind].startswith(magic):
                        sys.exit(f"{path} is not what its name says")
            if not files:
                continue
            shutil.rmtree(os.path.join(MEDIA, name), ignore_errors=True)  # only the listed version's are kept
            os.makedirs(os.path.join(MEDIA, name, version))
            for kind, data in files.items():
                with open(os.path.join(MEDIA, name, version, kind), "wb") as f:
                    f.write(data)
            print(f"{name} {version}: {', '.join(files)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("engine")
    p = sub.add_parser("make")
    p.add_argument("--engine", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("names", nargs="+")
    sub.add_parser("accept").add_argument("folder")
    a = ap.parse_args()
    if a.command == "list":
        print(json.dumps(needing()))
    elif a.command == "engine":
        print(engine_ref())
    elif a.command == "make":
        make(a.names, a.engine, a.out)
    else:
        accept(a.folder)


if __name__ == "__main__":
    main()
