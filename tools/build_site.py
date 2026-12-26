"""Builds the registry site: web/ and index.json, a page of its own for every module, and sitemap.xml.

  python tools/build_site.py <output folder> [--index index.json] [--url https://...]

app.js draws every page. A module's own page (<name>/index.html) is index.html with the module's title, description and picture in its
head, so a link to it shows them in chats and search results, and its short text for readers without JavaScript.
Uses only the standard library.
"""

import argparse
import html
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://mealkit-engine.github.io/MealKit-Modules/"


def own_pictures(m, media):
    """Pictures the registry made (tools/make_clips.py) for a module without its own, as site paths: {"clip": ..., "cover": ...}."""
    folder = f"{m['name']}/{m['latest']}"
    files = {"clip": "demo.webp", "cover": "cover.png"}
    made = {k: f"media/{folder}/{f}" for k, f in files.items() if os.path.isfile(os.path.join(media, folder, f))}
    if m.get("clip"):
        made.pop("clip", None)
    if m.get("cover", "").endswith("/cover.png"):  # its own. A plain demo.png is a whole window, too small on a card
        made.pop("cover", None)
    return made


def module_page(page, m, url):
    e = lambda s: html.escape(s, quote=True)
    title, address = f"{m['title']} · MealKit Modules", f"{url}{m['name']}/"
    head = ['<base href="../">', f'<link rel="canonical" href="{e(address)}">', '<meta property="og:type" content="website">',
            f'<meta property="og:title" content="{e(title)}">', f'<meta property="og:description" content="{e(m["summary"])}">',
            f'<meta property="og:url" content="{e(address)}">']
    raw = m["repo"].replace("https://github.com/", "https://raw.githubusercontent.com/")
    picture = url + m["made"]["cover"] if m["made"].get("cover") else f"{raw}/{m['versions'][0]['commit']}/{m['cover']}" if m.get("cover") else ""
    if picture:
        head += [f'<meta property="og:image" content="{e(picture)}">', '<meta name="twitter:card" content="summary_large_image">']
    features = "".join(f"<li>{e(f)}</li>" for f in m.get("features", []))
    body = f"<h1>{e(m['title'])}</h1><p>{e(m['summary'])}</p>" + (f"<ul>{features}</ul>" if features else "") + f'<p><a href="{e(m["repo"])}">{e(m["repo"])}</a></p>'
    for pattern, text in ((r"<title>.*?</title>", f"<title>{e(title)}</title>"),
                          (r'<meta name="description" content=".*?">', f'<meta name="description" content="{e(m["summary"])}">'),
                          (r'<meta charset="utf-8">', '<meta charset="utf-8">\n' + "\n".join(head)),
                          (r'<main id="app"></main>', f'<main id="app">{body}</main>')):
        page, n = re.subn(pattern, lambda _: text, page, count=1)
        if n != 1:
            raise SystemExit(f"web/index.html has no {pattern}")
    return page


def build_site(out, index, url=URL, media=os.path.join(ROOT, "media")):
    """index: what index.json holds. The site's copy also says which pictures the registry made."""
    shutil.copytree(os.path.join(ROOT, "web"), out, dirs_exist_ok=True)
    if os.path.isdir(media):
        shutil.copytree(media, os.path.join(out, "media"), dirs_exist_ok=True, ignore=shutil.ignore_patterns("failed.txt"))
    modules = [m | {"made": own_pictures(m, media)} for m in index["modules"]]
    with open(os.path.join(out, "index.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(index | {"modules": modules}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
        page = f.read()
    for m in modules:
        os.makedirs(os.path.join(out, m["name"]), exist_ok=True)
        with open(os.path.join(out, m["name"], "index.html"), "w", encoding="utf-8", newline="\n") as f:
            f.write(module_page(page, m, url))
    with open(os.path.join(out, "sitemap.xml"), "w", encoding="utf-8", newline="\n") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        f.writelines(f"<url><loc>{html.escape(url + p)}</loc></url>\n" for p in ["", *(m["name"] + "/" for m in modules)])
        f.write("</urlset>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--index", default=os.path.join(ROOT, "index.json"))
    ap.add_argument("--url", default=URL)
    a = ap.parse_args()
    with open(a.index, encoding="utf-8") as f:
        index = json.load(f)
    build_site(a.out, index, a.url)
    print(f"{a.out}: {len(index['modules'])} module pages")


if __name__ == "__main__":
    main()
