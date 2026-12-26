"""Shows a module's page as the registry site will draw it, before anything is published, and says what the page still lacks.

  python tools/preview_module.py <module folder> [--port 8123] [--no-serve]

Run it again after a change. Works on Windows, Linux and macOS with Python alone; nothing is uploaded.
"""

import argparse
import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from build_index import describe, listing_checklist, read_kv  # noqa: E402
from build_site import build_site  # noqa: E402


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module")
    ap.add_argument("--port", type=int, default=8123)
    ap.add_argument("--no-serve", action="store_true", help="only print the list")
    a = ap.parse_args()
    module = os.path.abspath(a.module)
    if not os.path.isfile(os.path.join(module, "module.txt")):
        sys.exit(f"{module} has no module.txt")
    with open(os.path.join(module, "module.txt"), encoding="utf-8") as f:
        kv = read_kv(f.read())[1]
    for key in ("name", "version", "engine"):
        if not kv.get(key):
            sys.exit(f"module.txt has no {key}")
    name, checklist = kv["name"], listing_checklist(module)
    print(f"{name} {kv['version']}")
    for done, text in checklist:
        print(f"  [{'x' if done else ' '}] {text}")
    if a.no_serve:
        return
    d = describe(module, kv)
    with open(os.path.join(ROOT, "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    old = next((m for m in index["modules"] if m["name"] == name), {})
    version = {k: d[k] for k in ("version", "engine", "requires", "docs")} | {"tag": "v" + d["version"], "commit": "0" * 40, "checks": {}}
    entry = {"name": name, "repo": old.get("repo", f"https://github.com/you/module-{name}"), "author": old.get("author", "you"), "latest": d["version"]}
    entry |= {k: v for k, v in d.items() if k not in version and k not in ("version", "docs")}
    entry |= {"versions": [version] + [v for v in old.get("versions", []) if v["version"] != d["version"]],
              "files": f"preview/{name}/", "checklist": [text for done, text in checklist if not done]}
    index["modules"] = sorted([m for m in index["modules"] if m["name"] != name] + [entry], key=lambda m: m["name"])
    with tempfile.TemporaryDirectory(prefix="mealkit-preview-") as site:
        address = f"http://127.0.0.1:{a.port}/"
        build_site(site, index, address)
        for folder in ("docs", "media"):
            if os.path.isdir(os.path.join(module, folder)):
                shutil.copytree(os.path.join(module, folder), os.path.join(site, "preview", name, folder))
        with http.server.ThreadingHTTPServer(("127.0.0.1", a.port), functools.partial(Quiet, directory=site)) as server:
            print(f"{address}{name}/   (Ctrl+C stops it)", flush=True)
            webbrowser.open(f"{address}{name}/")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
