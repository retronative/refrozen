#!/usr/bin/env python3
"""reFrozen on Linux (experimental, reference/LINUX.md): first-run setup and launcher.

  python3 -I scripts/linux_setup.py [check | install | build | launch [game args] | all]
      [--roc <RoC installer dir>] [--tft <TFT installer dir>]
      [--patch <War3TFT_126a_English.exe>] [--owner <name>]

  check    the apt packages reference/LINUX.md builds with: what is missing and
           the command that installs it
  install  checks the three inputs (the versions reFrozen is verified with),
           builds the tools (scripts/setup_tools.sh) and installs and patches
           the game (scripts/native_install.py)
  build    lifts the installed game (scripts/lift.sh) and compiles it (CMake,
           Ninja) into the launcher
  launch   starts the built game on the installed one
  all      (the default) each step still to do, then asks whether to launch

Run from a source checkout. Everything the player's files make goes to the data
folder, $XDG_DATA_HOME/reFrozen (default ~/.local/share/reFrozen): game/, the
lifted code (generated/), the build (build/) and logs/. The CD keys are asked
without echo (read from standard input when it is not a terminal) and given to
the installer on its standard input only: never in arguments, the environment,
files or logs. Inputs not given as options are asked for on a terminal.
Exit: 0 done, 2 usage, 10 packages missing, 11 a wrong input, 12 install
failed, 13 tools or build failed.
"""
import ctypes.util
import datetime
import getpass
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LLVM = "/usr/lib/llvm-22"
# reference/LINUX.md's build packages.
PACKAGES = ("clang-22 llvm-22-dev lld-22 cmake ninja-build pkg-config git rsync libsdl3-dev "
            "libavcodec-dev libavformat-dev libavutil-dev libswresample-dev libswscale-dev "
            "glslang-tools glslang-dev spirv-tools libstorm-dev mesa-vulkan-drivers xvfb python3").split()
# The inputs reFrozen is verified with (app/setup/Core.swift): only the installers'
# "Installer Tome.mpq" is read, so it identifies an installer folder.
INPUTS = {
    "roc": ("Warcraft III: Reign of Chaos 1.21b (English)", "Installer Tome.mpq", 645_534_718,
            "a88d5388f9c48f4538046ead9ae0f28a0874e1948cce0a1dfb2b8d906372a6c5"),
    "tft": ("Warcraft III: The Frozen Throne 1.21b (English)", "Installer Tome.mpq", 603_465_958,
            "43e33ad4b779f35419e4188759dbefba0b06e6ebf9ee2ad6a6181b60c37f480e"),
    "patch": ("Patch 1.26a (English)", None, 58_718_061,
              "24d004397ab7f7c204b7e6312542f2269e212c43813e88f67b552ddd8a830ab2"),
}
ASK = {"roc": "the Reign of Chaos installer folder", "tft": "the Frozen Throne installer folder",
       "patch": "the 1.26a patch (War3TFT_126a_English.exe)"}
LIFTER = os.path.join(ROOT, "tools", "x86recomp", "out", "build", "debug", "tools", "lifter", "recomp_lift")
PATCHER = os.path.join(ROOT, "build", "bnupdate_patch")


class Failed(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def data_dir():
    # XDG Base Directory: an unset, empty or relative XDG_DATA_HOME means ~/.local/share.
    xdg = os.environ.get("XDG_DATA_HOME", "")
    base = xdg if os.path.isabs(xdg) else os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "reFrozen")


def missing_packages():
    missing = []
    for p in PACKAGES:
        r = subprocess.run(["dpkg-query", "-W", "-f=${db:Status-Status}", p], capture_output=True, text=True)
        if r.stdout.strip() != "installed":
            missing.append(p)
    return missing


def check():
    missing = missing_packages()
    if missing:
        print("missing packages: " + " ".join(missing))
        # A fresh image has no package lists yet: without the update, apt finds none of these.
        print("install them with:\n  sudo apt-get update && sudo apt-get install -y " + " ".join(missing))
        raise Failed(10, "packages missing")
    print(f"packages: all {len(PACKAGES)} installed")


def verify_input(kind, path):
    """None if `path` is the expected input, else why not."""
    label, inner, size, sha = INPUTS[kind]
    if not os.path.exists(path):
        return f"{path} does not exist"
    if inner:
        f = os.path.join(path, inner)
        if not os.path.isfile(f):
            return f"{path} has no {inner}: choose {ASK[kind]}"
    elif os.path.isdir(path):
        return "choose the patch file itself, not a folder"
    else:
        f = path
    h = hashlib.sha256()
    with open(f, "rb") as fh:
        while chunk := fh.read(8 << 20):
            h.update(chunk)
    digest = h.hexdigest()
    if os.path.getsize(f) == size and digest == sha:
        return None
    for other, (olabel, _, _, osha) in INPUTS.items():
        if other != kind and osha == digest:
            return f"{path} is {olabel}: give it as --{other}"
    return f"{path} is not {label}: reFrozen is verified with that version only"


def ask(prompt):
    if not sys.stdin.isatty():
        raise Failed(2, f"{prompt} is needed: give it as an option")
    return input(f"{prompt}: ").strip()


def read_key(product):
    # As scripts/native_install.py reads it: no echo on a terminal, else one line of stdin.
    text = getpass.getpass(f"{product} CD key: ") if sys.stdin.isatty() else sys.stdin.readline()
    return text.strip()


class Log:
    def __init__(self, data):
        os.makedirs(os.path.join(data, "logs"), exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        self.path = os.path.join(data, "logs", f"setup-{stamp}.log")
        self.file = open(self.path, "a", encoding="utf-8")
        self.secrets = []

    def line(self, text):
        for s in self.secrets:
            text = text.replace(s, "•••")
        print(text, flush=True)
        self.file.write(text + "\n")
        self.file.flush()

    def run(self, cmd, env=None, stdin_text=None, cwd=None):
        """Runs `cmd`, its output line by line (secrets removed) to the terminal and the log."""
        self.line("$ " + " ".join(cmd))
        p = subprocess.Popen(cmd, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
                             text=True, errors="replace")
        if stdin_text is not None:
            p.stdin.write(stdin_text)
            p.stdin.close()
        for text in p.stdout:
            self.line(text.rstrip("\n"))
        return p.wait()


def build_env():
    env = dict(os.environ)
    env["PATH"] = os.path.join(LLVM, "bin") + os.pathsep + env.get("PATH", "")
    env.update(LLVM_ROOT=LLVM, STORMLIB="/usr", REFROZEN_LLVM_BIN=os.path.join(LLVM, "bin"), PYTHON=sys.executable)
    return env


def tools(log):
    if os.path.isfile(LIFTER) and os.path.isfile(PATCHER):
        return
    log.line("== building the tools (x86recomp, bnupdate_patch, mpq_extract): about 5 minutes")
    if log.run([os.path.join(ROOT, "scripts", "setup_tools.sh")], env=build_env()) != 0:
        raise Failed(13, "the tools did not build")


def install(args, data, log):
    game = os.path.join(data, "game")
    if os.path.exists(game):
        raise Failed(12, f"a game is already installed in {game}")
    paths = {}
    for kind in INPUTS:
        paths[kind] = os.path.abspath(getattr(args, kind) or ask(ASK[kind]))
        log.line(f"checking {ASK[kind]}")
        problem = verify_input(kind, paths[kind])
        if problem:
            raise Failed(11, problem)
    owner = args.owner or ask("your name (the installer's owner name)")
    tools(log)
    storm = ctypes.util.find_library("storm")
    if not storm:
        raise Failed(10, "StormLib not found: sudo apt-get install -y libstorm-dev")
    keys = [read_key("Warcraft III"), read_key("The Frozen Throne")]
    log.secrets = [k for k in keys if k] + ["".join(k.split()).replace("-", "").upper() for k in keys if k]
    tmp = os.path.join(data, f".installing-{os.getpid()}")
    shutil.rmtree(tmp, ignore_errors=True)
    env = dict(os.environ, REFROZEN_STORMLIB=storm)
    log.line("== installing Reign of Chaos and The Frozen Throne, then patch 1.26a: a few minutes")
    try:
        status = log.run([sys.executable, "-I", os.path.join(ROOT, "scripts", "native_install.py"),
                          "--roc", paths["roc"], "--tft", paths["tft"], "--patch", paths["patch"],
                          "--out", tmp, "--owner", owner], env=env, stdin_text=f"{keys[0]}\n{keys[1]}\n")
        if status != 0:
            raise Failed(12, f"the installation stopped (exit {status}): nothing was installed")
        with open(os.path.join(tmp, "reFrozen-install.json"), "w") as f:
            json.dump({"installed": datetime.datetime.now().isoformat(timespec="seconds"),
                       "inputs": [INPUTS[k][0] for k in INPUTS]}, f, indent=2, sort_keys=True)
        os.rename(tmp, game)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    log.line(f"installed: {game}")


def build(data, log):
    game = os.path.join(data, "game")
    if not os.path.isfile(os.path.join(game, "reFrozen-install.json")):
        raise Failed(13, "no installed game: run install first")
    tools(log)
    env = build_env()
    generated, out = os.path.join(data, "generated"), os.path.join(data, "build")
    log.line("== lifting the game code: about a minute")
    if log.run([os.path.join(ROOT, "scripts", "lift.sh"), game, generated], env=env) != 0:
        raise Failed(13, "the lift failed")
    log.line("== compiling: about 10 minutes on 8 cores")
    if log.run(["cmake", "-S", ROOT, "-B", out, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Debug",
                "-DCMAKE_C_COMPILER=clang-22", "-DCMAKE_CXX_COMPILER=clang++-22",
                f"-DRECOMP_LLVM_ROOT={LLVM}", f"-DREFROZEN_GENERATED={generated}"], env=env) != 0:
        raise Failed(13, "CMake could not configure the build")
    if log.run(["ninja", "-C", out, "refrozen"], env=env) != 0:
        raise Failed(13, "the game did not compile")
    log.line(f"built: {os.path.join(out, 'refrozen')}")


def launch(data, extra):
    exe, game = os.path.join(data, "build", "refrozen"), os.path.join(data, "game")
    if not os.path.isfile(exe):
        raise Failed(13, "no built game: run build first")
    os.execv(exe, [exe, "--game", game] + extra)


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("step", nargs="?", default="all", choices=["check", "install", "build", "launch", "all"])
    for kind in INPUTS:
        ap.add_argument(f"--{kind}")
    ap.add_argument("--owner")
    args, extra = ap.parse_known_args()
    if extra and args.step != "launch":
        ap.error("unrecognized arguments: " + " ".join(extra))
    if not sys.platform.startswith("linux"):
        sys.exit("linux_setup.py is for Linux; on macOS use the reFrozen app")
    data = data_dir()
    try:
        if args.step == "launch":
            launch(data, extra)
        if args.step == "check":
            check()
            return 0
        log = Log(data)
        log.line(f"reFrozen setup: data folder {data}, log {log.path}")
        if args.step == "all":
            check()
            if not os.path.isdir(os.path.join(data, "game")):
                install(args, data, log)
            if not os.path.isfile(os.path.join(data, "build", "refrozen")):
                build(data, log)
            if sys.stdin.isatty() and input("launch reFrozen now? [y/N] ").strip().lower() == "y":
                launch(data, [])
        elif args.step == "install":
            install(args, data, log)
        else:
            build(data, log)
        return 0
    except Failed as e:
        print(f"setup stopped: {e}", file=sys.stderr)
        return e.code
    except KeyboardInterrupt:
        print("cancelled", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
