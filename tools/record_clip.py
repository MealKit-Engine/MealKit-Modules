"""Records a module's editor demo as media/demo.webp, the moving picture on its page of the registry site.

  python tools/record_clip.py --engine <MealKit folder> <module folder> [<module folder> ...]

The demo runs off-screen (tools/clip/recorder.cpp draws ImGui without a window) with the mouse steps of the module's media/demo.clip:

  crop 60 384        rows of the 918 x 648 window to keep
  lossy 85           optional: only for a picture that changes everywhere at once (lossless is sharper and usually small)
  move 440 260 0     then the recorder's steps: wait s, move x y s, down, up, click, rclick, wheel n, record

Needs the engine's Editor build (build/linux/Editor), clang++ and ffmpeg. Linux only. Modules a demo includes are found beside it (module-<name>).
"""

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WIDTH, HEIGHT, FPS = 918, 648, 20


def compile_flags(build):
    """The flags of an editor source: the same include folders and defines a module's editor/ code gets."""
    with open(os.path.join(build, "compile_commands.json"), encoding="utf-8") as f:
        command = next(c["command"] for c in json.load(f) if c["file"].endswith("ModulesPanel.cpp"))
    flags, words = [], iter(shlex.split(command)[1:])
    for w in words:
        if w in ("-o", "-c", "-MF", "-MT", "-MQ"):
            next(words)
        elif w not in ("-MD", "-MMD", "-g"):
            flags.append(w)
    return flags + ["-w"]


def record(module, engine, build, flags, work):
    name = re.search(r"^name (\S+)", open(os.path.join(module, "module.txt"), encoding="utf-8").read(), re.M).group(1)
    script = os.path.join(module, "media", "demo.clip")
    with open(script, encoding="utf-8") as f:
        lines = [line.split() for line in f if line.strip()]
    top, bottom = next((int(w[1]), int(w[2])) for w in lines if w[0] == "crop")
    lossy = next((w[1] for w in lines if w[0] == "lossy"), None)

    include = os.path.join(work, "modules")
    os.makedirs(include, exist_ok=True)
    beside = os.path.dirname(os.path.abspath(module))
    for d in os.listdir(beside):
        link = os.path.join(include, d.removeprefix("module-"))
        if d.startswith("module-") and not os.path.exists(link):
            os.symlink(os.path.join(beside, d), link)
    sources = [os.path.join(HERE, "clip", "recorder.cpp")]
    for folder in ("editor", "sim", "view", "app"):
        path = os.path.join(include, name, folder)
        sources += sorted(os.path.join(path, f) for f in os.listdir(path) if f.endswith(".cpp")) if os.path.isdir(path) else []
    exe = os.path.join(work, name)
    subprocess.run(["clang++", *flags, "-I", include, *sources, "-fuse-ld=lld", f"-Wl,-rpath,{build}/engine",
                    f"{build}/engine/libmealkit_editor.a", f"{build}/engine/libmealkit.so", "-o", exe], check=True)
    frames = subprocess.run([exe, name, str(WIDTH), str(HEIGHT), str(FPS), os.path.join(engine, "third_party/fluent-icons/FluentSystemIcons-Regular.ttf"), script],
                            check=True, stdout=subprocess.PIPE).stdout
    out = os.path.join(module, "media", "demo.webp")
    quality = ["-lossless", "0", "-q:v", lossy] if lossy else ["-lossless", "1"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
                    "-vf", f"crop={WIDTH}:{(bottom - top) // 2 * 2}:0:{top}", "-c:v", "libwebp_anim", *quality, "-compression_level", "6", "-loop", "0", out],
                   check=True, input=frames)
    print(f"{out}  {len(frames) // (WIDTH * HEIGHT * 3) / FPS:.1f} s, {os.path.getsize(out) // 1024} KB")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True)
    ap.add_argument("modules", nargs="+")
    a = ap.parse_args()
    engine = os.path.abspath(a.engine)
    build = os.path.join(engine, "build", "linux", "Editor")
    if not os.path.isfile(os.path.join(build, "compile_commands.json")):
        sys.exit(f"{build} is missing: build the engine's Editor configuration first")
    flags = compile_flags(build)
    with tempfile.TemporaryDirectory(prefix="mealkit-clip-") as work:
        for module in a.modules:
            record(module, engine, build, flags, work)


if __name__ == "__main__":
    main()
