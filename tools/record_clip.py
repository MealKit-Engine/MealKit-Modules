"""Records a module's editor demo as media/demo.webp, the moving picture on its page of the registry site, and a cover.

  python tools/record_clip.py --engine <MealKit folder> [--build-engine] [--out <folder>] <module folder> [<module folder> ...]

You don't have to run this: the registry records a listed module that has a demo and no clip (tools/make_clips.py). Run it to see
that clip first, or to make a better one.

The demo runs off-screen (tools/clip/recorder.cpp draws ImGui without a window). Without a script it crosses the demo and uses some of
its controls. The module's media/demo.clip says it better:

  crop 60 384        rows of the 918 x 648 window to keep
  lossy 85           optional: only for a picture that changes everywhere at once (lossless is sharper and usually small)
  move 440 260 0     then the recorder's steps: wait s, move x y s, down, up, click, rclick, wheel n, record

media/cover.png (640 x 360) is written only when the module has none. --out writes both there instead.
Needs the engine's Editor build (build/linux/Editor; --build-engine makes it), clang++, lld and ffmpeg. Linux only. Modules a demo
includes are found beside it (module-<name>).
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from check_code import EDITOR_HEADER, compile_flags, configure, link_modules, read_module  # noqa: E402

WIDTH, HEIGHT, FPS = 918, 648, 20
COVER = (640, 360)
SECONDS_MAX = 20
LOSSLESS_MAX = 1000 * 1024


def ffmpeg(frames, filters, out, *options):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
                    "-vf", filters, *options, out], check=True, input=frames)


def write_clip(frames, crop, out, lossy):
    encode = lambda *quality: ffmpeg(frames, crop, out, "-c:v", "libwebp_anim", *quality, "-compression_level", "6", "-loop", "0")
    if not lossy:
        encode("-lossless", "1")
        if os.path.getsize(out) <= LOSSLESS_MAX:
            return
    encode("-lossless", "0", "-q:v", lossy or "85")


def record(module, engine, build, flags, work, out=None):
    """Writes demo.webp, and cover.png when the module has none. Raises subprocess errors and ValueError."""
    kv = read_module(module)
    name = kv["name"]
    include = os.path.join(work, name + "-modules")
    out = out or os.path.join(module, "media")
    script = os.path.join(module, "media", "demo.clip")
    if not os.path.isfile(script):
        script = os.path.join(work, "auto.clip")
        with open(script, "w", encoding="utf-8") as f:
            f.write("auto\n")
    with open(script, encoding="utf-8") as f:
        lines = [line.split() for line in f if line.strip()]
    lossy = next((w[1] for w in lines if w[0] == "lossy"), None)

    link_modules(module, include)
    sources = [os.path.join(HERE, "clip", "recorder.cpp")]
    for folder in ("editor", "sim", "view", "app"):
        for path, _, files in os.walk(os.path.join(include, name, folder)):
            sources += sorted(os.path.join(path, f) for f in files if f.endswith(".cpp"))
    for required in os.listdir(include):  # their code too: a demo may run it
        if required != name:
            for folder in ("sim", "view"):
                for path, _, files in os.walk(os.path.join(include, required, folder)):
                    sources += sorted(os.path.join(path, f) for f in files if f.endswith(".cpp"))
    exe = os.path.join(work, name)
    editor = next((f for f in (f"{build}/editor/libmealkit_editor.a", f"{build}/engine/libmealkit_editor.a") if os.path.isfile(f)), None)  # engine/ before 0.9.73
    if not editor:
        raise ValueError(f"{build} has no libmealkit_editor.a: build the target mealkit_editor")
    subprocess.run(["clang++", *flags, "-I", include, "-include", os.path.join(HERE, "clip", "marks.h"), *sources, "-fuse-ld=lld", f"-Wl,-rpath,{build}/engine",
                    editor, f"{build}/engine/libmealkit.so", "-o", exe], check=True)
    run = subprocess.run([exe, name, str(WIDTH), str(HEIGHT), str(FPS), os.path.join(engine, "third_party/fluent-icons/FluentSystemIcons-Regular.ttf"), script],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    said = run.stderr.decode("utf-8", "replace")
    if run.returncode:
        raise ValueError(f"the demo ended with {run.returncode}: {said.strip()[-500:]}")
    size, frames = WIDTH * HEIGHT * 3, run.stdout[:SECONDS_MAX * FPS * WIDTH * HEIGHT * 3]
    crop = re.search(r"^crop (\d+) (\d+)", said, re.M)
    top, bottom = (int(crop.group(1)), int(crop.group(2))) if crop else next((int(w[1]), int(w[2])) for w in lines if w[0] == "crop")
    if len(frames) < size or bottom - top < 2:
        raise ValueError("the demo drew nothing")

    os.makedirs(out, exist_ok=True)
    rows = (bottom - top) // 2 * 2
    clip = os.path.join(out, "demo.webp")
    write_clip(frames, f"crop={WIDTH}:{rows}:0:{top}", clip, lossy)
    print(f"{clip}  {len(frames) // size / FPS:.1f} s, {os.path.getsize(clip) // 1024} KB")
    if not os.path.isfile(os.path.join(module, "media", "cover.png")):
        at = len(frames) // size * 6 // 10 * size
        background = "0x" + frames[at + (rows // 2 + top) * WIDTH * 3:][:3].hex()  # the window's left edge
        # The left part, where demos draw, and all of a flat one
        wide = min(WIDTH, max(rows * 16 // 9, WIDTH * 2 // 3)) // 2 * 2
        ffmpeg(frames[at:at + size], f"crop={wide}:{min(rows, wide * 9 // 16)}:0:{top},scale={COVER[0]}:-2:flags=lanczos,"
               f"pad={COVER[0]}:{COVER[1] + 2}:0:(oh-ih)/2:{background},crop={COVER[0]}:{COVER[1]}", os.path.join(out, "cover.png"), "-frames:v", "1")
        print(os.path.join(out, "cover.png"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--build-engine", action="store_true", help="configure and build the engine's Editor libraries first")
    ap.add_argument("--out", help="write here instead of the module's media/ (one module)")
    ap.add_argument("modules", nargs="*", help="none: only --build-engine")
    a = ap.parse_args()
    engine = os.path.abspath(a.engine)
    build = os.path.join(engine, "build", "linux", "Editor")
    if not os.path.isfile(os.path.join(engine, EDITOR_HEADER)):
        sys.exit(f"{engine} has no module demos (engine 0.9.56 or newer)")
    if a.build_engine:
        configure(engine, build)
        subprocess.run(["cmake", "--build", build, "--target", "mealkit", "mealkit_editor"], check=True)
    if not os.path.isfile(os.path.join(build, "compile_commands.json")):
        sys.exit(f"{build} is missing: build the engine's Editor configuration first, or add --build-engine")
    flags = compile_flags(os.path.join(build, "compile_commands.json"))
    with tempfile.TemporaryDirectory(prefix="mealkit-clip-") as work:
        for module in a.modules:
            record(os.path.abspath(module), engine, build, flags, work, a.out and os.path.abspath(a.out))


if __name__ == "__main__":
    main()
