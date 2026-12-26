"""Clones the source modules a module requires beside it, as module-<name>, where the checks look for them.

  python tools/fetch_requires.py <module folder>

Their repositories come from the registry's index.json as it is now (this folder may be an older tag of it). Engine modules (camera, input...) come with the engine and are skipped.
"""

import json
import os
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from build_index import parse_requires, read_kv  # noqa: E402


INDEX = "https://raw.githubusercontent.com/MealKit-Engine/MealKit-Modules/main/index.json"


def read_index():
    try:
        with urllib.request.urlopen(INDEX, timeout=30) as r:
            return json.load(r)
    except OSError:
        with open(os.path.join(ROOT, "index.json"), encoding="utf-8") as f:
            return json.load(f)


def fetch_requires(module):
    repos = {m["name"]: m["repo"] for m in read_index()["modules"]}
    beside = os.path.dirname(os.path.abspath(module))
    waiting = [os.path.abspath(module)]
    while waiting:
        with open(os.path.join(waiting.pop(), "module.txt"), encoding="utf-8") as f:
            requires = parse_requires(read_kv(f.read())[1].get("requires", "").split())
        for name in (r["name"] for r in requires):
            path = os.path.join(beside, "module-" + name)
            if name not in repos:
                print(f"required {name}: not in the registry, taken as an engine module")
            elif not os.path.isdir(path):
                subprocess.run(["git", "clone", "--quiet", "--depth", "1", repos[name], path], check=True)
                print(f"required {name}: {repos[name]}")
                waiting.append(path)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    fetch_requires(sys.argv[1])
