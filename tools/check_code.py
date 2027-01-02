"""Compiles a module's sim/, view/, app/ and editor/ code against an engine, the way a game's editor build would, without building the engine.

  python tools/check_code.py --engine <MealKit folder> <module folder> [--build <folder>]

check_module.ps1 builds only what runs without a window (sim/ and tests/). This finds the rest: a function, a type or a module version
the engine doesn't have. Every .cpp and every header is compiled on its own (syntax and types only, nothing is linked).
Source modules in "requires" are looked for beside the module, as module-<name>. editor/ needs an engine with module windows
(mealkit/editor/ModuleDemo.h, 0.9.56); with an older one it is skipped, as that engine skips it too.
Linux with clang, cmake, ninja and the X11 headers (libx11-dev libxext-dev libxi-dev libxrandr-dev). Standard library only.
"""

import argparse
import concurrent.futures
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_index import parse_requires, read_kv  # noqa: E402

FOLDERS = ("sim", "view", "app", "editor")
EDITOR_HEADER = "editor/include/mealkit/editor/ModuleDemo.h"


def read_module(folder):
    with open(os.path.join(folder, "module.txt"), encoding="utf-8") as f:
        return read_kv(f.read())[1]


def configure(engine, build):
    """The engine's Editor configuration, for its compile flags and generated headers."""
    commands = os.path.join(build, "compile_commands.json")
    if not os.path.isfile(commands):
        r = subprocess.run(["cmake", "-S", engine, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=RelWithDebInfo", "-DMEALKIT_BUILD_KIND=Editor",
                            "-DMEALKIT_LINUX_FRONTEND=ON", "-DCMAKE_DISABLE_PRECOMPILE_HEADERS=ON",  # the flags would name a file nobody built
                            "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON", "-DCMAKE_C_COMPILER=clang", "-DCMAKE_CXX_COMPILER=clang++"],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"the engine's Editor configuration failed:\n{(r.stdout + r.stderr)[-4000:]}")
    return commands


def compile_flags(commands):
    """The flags of an editor source: the same include folders and defines a module's code gets."""
    with open(commands, encoding="utf-8") as f:
        command = next(c["command"] for c in json.load(f) if c["file"].endswith("ModulesPanel.cpp"))
    flags, words = [], iter(shlex.split(command)[1:])
    for w in words:
        if w in ("-o", "-c", "-MF", "-MT", "-MQ"):
            next(words)
        elif w not in ("-MD", "-MMD", "-g"):
            flags.append(w)
    return flags + ["-w"]


def link_modules(module, include):
    """include/<name> for the module and the source modules it requires, as in a project's modules/ folder."""
    os.makedirs(include, exist_ok=True)
    missing, waiting, beside = [], [(None, os.path.abspath(module))], os.path.dirname(os.path.abspath(module))
    while waiting:
        wanted, folder = waiting.pop()
        kv = read_module(folder)
        link = os.path.join(include, kv["name"])
        if os.path.lexists(link):
            continue
        os.symlink(folder, link)
        for r in parse_requires(kv.get("requires", "").split()):
            path = os.path.join(beside, "module-" + r["name"])
            if os.path.isfile(os.path.join(path, "module.txt")):
                waiting.append((r, path))
            else:
                missing.append(r)
    return missing


def version(text):
    return tuple(int(x) for x in re.findall(r"\d+", text))


def missing_engine_modules(engine, wanted):
    problems = []
    for r in wanted:
        manifest = os.path.join(engine, "modules", r["name"])
        if r["name"] in ("core", "platform", "jobs"):
            continue
        if not os.path.isfile(os.path.join(manifest, "module.txt")):
            problems.append(f"requires {r['name']}: not a source module beside this one and not an engine module")
            continue
        has = read_module(manifest).get("version", "0")
        if version(has) < version(r.get("version", "0")):
            problems.append(f"requires {r['name']} {r['version']}: this engine has {has}")
    return problems


def sources(folder, folders):
    for sub in folders:
        for path, _, files in os.walk(os.path.join(folder, sub)):
            for f in sorted(files):
                if f.endswith((".cpp", ".h", ".hpp")):
                    yield os.path.relpath(os.path.join(path, f), folder)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--build", help="where the engine is configured (default: a temporary folder)")
    ap.add_argument("module")
    a = ap.parse_args()
    engine, module = os.path.abspath(a.engine), os.path.abspath(a.module)
    name = read_module(module)["name"]
    with open(os.path.join(engine, "VERSION"), encoding="utf-8") as f:
        engine_version = f.read().strip()
    failed = 0
    with tempfile.TemporaryDirectory(prefix="mealkit-code-") as work:
        include = os.path.join(work, "modules")
        for problem in missing_engine_modules(engine, link_modules(module, include)):
            print(f"FAIL {problem}")
            failed += 1
        folders = FOLDERS
        if not os.path.isfile(os.path.join(engine, EDITOR_HEADER)):
            folders = FOLDERS[:-1]
            if os.path.isdir(os.path.join(module, "editor")):
                print(f"skip editor/ (engine {engine_version} has no module windows)")
        flags = compile_flags(configure(engine, os.path.abspath(a.build) if a.build else os.path.join(work, "build")))
        pch = os.path.join(engine, "cmake", "MealKitGamePch.h")  # a game's code gets it in front of every file
        flags += ["-include", pch] if os.path.isfile(pch) else []

        def compile_one(file):
            source = os.path.join(include, name, file)
            if not file.endswith(".cpp"):
                source = os.path.join(work, re.sub(r"\W", "_", file) + ".cpp")
                with open(source, "w", encoding="utf-8") as f:
                    f.write(f'#include "{name}/{file.replace(os.sep, "/")}"\n')
            return file, subprocess.run(["clang++", *flags, "-I", include, "-fsyntax-only", "-ferror-limit=5", source], capture_output=True, text=True)

        with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
            for file, r in pool.map(compile_one, sources(module, folders)):
                if r.returncode:
                    print(f"FAIL {file}\n{r.stderr.replace(include + '/' + name + '/', '')}")
                    failed += 1
                else:
                    print(f"ok   {file}")
    print(f"{name}: {failed} problem(s) with engine {engine_version}" if failed else f"{name} compiles with engine {engine_version}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
