#!/usr/bin/env python3
"""reFrozen's Linux first-run setup and launcher (scripts/linux_setup.py), on Linux:

  python3 -I tests/test_linux_setup.py

Runs a copy of the script in a scratch tree whose installer, tools, lift,
CMake, Ninja and dpkg-query are fakes that record what they were given, and
checks: the data folder (the XDG Base Directory specification: an unset, empty
or relative XDG_DATA_HOME means ~/.local/share); the package check (the list
in reference/LINUX.md; dpkg-query(1): a package counts only in status
"installed"); the inputs (the real installers accepted, a fake tome of the
real size, a swapped installer, a folder for the patch refused); the install
(the tools built first, the keys on the installer's standard input only, RoC
first, never in its arguments, environment, the output or the log; typed on a
terminal, not echoed; a failed
install leaves no game and no temporary folder); the build (the lift and the
build in the data folder) and the launch (the installed game, the player's
arguments).

Needs the player's installers (REFROZEN_DOTA, default ../DOTA: ICC Game client
install/), reference/LINUX.md from REFROZEN_ROOT (default this checkout) and
StormLib (libstorm-dev). The keys are made up. Prints a FAIL
line per failing check.
"""
import glob
import importlib.util
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the script under test
REAL = os.environ.get("REFROZEN_ROOT", ROOT)  # the checkout (tests/mutate.py runs a scratch copy)
DOTA = os.environ.get("REFROZEN_DOTA", os.path.join(os.path.dirname(REAL), "DOTA"))
SRC = os.path.join(DOTA, "ICC Game client install")
ROC = os.path.join(SRC, "Warcraft III 1.21b ROC Installer enGB")
TFT = os.path.join(SRC, "Warcraft III 1.21b TFT Installer enGB")
PATCH = os.path.join(SRC, "War3TFT_126a_English.exe")
# Made-up keys in the installer's format (26 characters of its alphabet).
KEY_ROC = "BCDEFGHJKMNPRTVWXYZ2467898"
KEY_TFT = "ZYXWVTRPNMKJHGFEDCB9876422"

failures = 0


def check(name, ok, detail=""):
    global failures
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + ("" if ok else f" ({detail})"))
    failures += not ok


def write(path, text, mode=0o755):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)
    os.chmod(path, mode)


def doc_packages():
    """The apt-get install line of reference/LINUX.md."""
    text = open(os.path.join(REAL, "reference", "LINUX.md")).read()
    m = re.search(r"sudo apt-get install -y ((?:.*\\\n)*.*)", text)  # with its continuation lines
    return m.group(1).replace("\\\n", " ").split()


def make_tree(tmp):
    """A scratch checkout: the real script, fake tools; returns (root, fake bin, record file)."""
    root, fake, rec = os.path.join(tmp, "root"), os.path.join(tmp, "bin"), os.path.join(tmp, "record")
    os.makedirs(os.path.join(root, "scripts"))
    shutil.copy(os.path.join(ROOT, "scripts", "linux_setup.py"), os.path.join(root, "scripts", "linux_setup.py"))
    record = f'printf "%s\\n" "$(basename "$0") $*" >> "{rec}"\n'
    write(os.path.join(root, "scripts", "setup_tools.sh"), "#!/bin/bash\n" + record +
          f'printf "%s\\n" "env LLVM_ROOT=$LLVM_ROOT STORMLIB=$STORMLIB" >> "{rec}"\n'
          'R=$(cd "$(dirname "$0")/.." && pwd)\n'
          'mkdir -p "$R/build" "$R/tools/x86recomp/out/build/debug/tools/lifter"\n'
          'touch "$R/build/bnupdate_patch" "$R/tools/x86recomp/out/build/debug/tools/lifter/recomp_lift"\n')
    write(os.path.join(root, "scripts", "lift.sh"), "#!/bin/bash\n" + record + 'mkdir -p "$2"\n')
    write(os.path.join(root, "scripts", "native_install.py"), f"""import json, os, sys
stdin = sys.stdin.read()
with open({rec!r}, "a") as f:
    f.write("native_install.py\\n")
with open({rec!r} + ".install.json", "w") as f:
    json.dump({{"argv": sys.argv, "env": dict(os.environ), "stdin": stdin}}, f)
out = sys.argv[sys.argv.index("--out") + 1]
os.makedirs(out)
open(os.path.join(out, "war3.exe"), "w").close()
print("installer saw: " + stdin.replace(chr(10), " "))
sys.exit(1 if os.environ.get("FAKE_FAIL") else 0)
""", 0o644)
    write(os.path.join(fake, "cmake"), "#!/bin/bash\n" + record)
    write(os.path.join(fake, "refrozen.fake"), '#!/bin/bash\nprintf "%s\\n" "$0" "$@"\n')
    write(os.path.join(fake, "ninja"), "#!/bin/bash\n" + record + f'mkdir -p "$2"; cp "{fake}/refrozen.fake" "$2/refrozen"\n')
    return root, fake, rec


def run(root, fake, data, args, stdin="", extra_env=None):
    env = dict(os.environ, PATH=fake + os.pathsep + os.environ["PATH"], XDG_DATA_HOME=data, **(extra_env or {}))
    return subprocess.run([sys.executable, "-I", os.path.join(root, "scripts", "linux_setup.py")] + args,
                          input=stdin, capture_output=True, text=True, env=env)


def test_xdg():
    spec = importlib.util.spec_from_file_location("linux_setup", os.path.join(ROOT, "scripts", "linux_setup.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    home = os.path.expanduser("~")
    saved = os.environ.get("XDG_DATA_HOME")
    try:
        cases = [("/srv/xdg", "/srv/xdg/reFrozen", "xdg: an absolute XDG_DATA_HOME is used"),
                 ("", f"{home}/.local/share/reFrozen", "xdg: an empty XDG_DATA_HOME means ~/.local/share"),
                 ("rel/dir", f"{home}/.local/share/reFrozen", "xdg: a relative XDG_DATA_HOME is ignored"),
                 (None, f"{home}/.local/share/reFrozen", "xdg: an unset XDG_DATA_HOME means ~/.local/share")]
        for value, want, name in cases:
            os.environ.pop("XDG_DATA_HOME", None)
            if value is not None:
                os.environ["XDG_DATA_HOME"] = value
            got = mod.data_dir()
            check(name, got == want, f"{got}, want {want}")
    finally:
        os.environ.pop("XDG_DATA_HOME", None)
        if saved is not None:
            os.environ["XDG_DATA_HOME"] = saved


def test_check(tmp):
    root, fake, _ = make_tree(os.path.join(tmp, "check"))
    pkgs = doc_packages()
    gone, half = pkgs[0], pkgs[5]  # not installed; removed with its configuration kept
    # dpkg-query(1): -W -f prints the format per package found; a package it
    # does not know is reported on stderr with exit status 1.
    write(os.path.join(fake, "dpkg-query"), f"""#!/bin/bash
p=${{@: -1}}
case "$p" in
  {gone}) echo "dpkg-query: no packages found matching $p" >&2; exit 1 ;;
  {half}) printf config-files ;;
  *) printf installed ;;
esac
""")
    r = run(root, fake, os.path.join(tmp, "check-data"), ["check"])
    check("check: exit 10 when packages are missing", r.returncode == 10, r.returncode)
    check("check: names exactly the missing packages", f"missing packages: {gone} {half}\n" in r.stdout, r.stdout)
    check("check: config-files counts as missing", half in r.stdout.split("missing packages:")[-1].split("\n")[0],
          r.stdout)
    # A fresh image has no package lists: apt-get install alone finds none (OBSERVED, exit 100).
    check("check: the install command updates the package lists first",
          f"\n  sudo apt-get update && sudo apt-get install -y {gone} {half}\n" in r.stdout, r.stdout)
    write(os.path.join(fake, "dpkg-query"), "#!/bin/bash\nprintf installed\n")
    r = run(root, fake, os.path.join(tmp, "check-data"), ["check"])
    check("check: all installed", r.returncode == 0 and f"all {len(pkgs)} installed" in r.stdout, r.stdout)


def test_inputs(tmp):
    spec = importlib.util.spec_from_file_location("linux_setup", os.path.join(ROOT, "scripts", "linux_setup.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for kind, path in (("roc", ROC), ("tft", TFT), ("patch", PATCH)):
        got = mod.verify_input(kind, path)
        check(f"input: the real {kind} input is accepted", got is None, got)
    got = mod.verify_input("roc", TFT) or ""
    check("input: a swapped installer is named", "--tft" in got, got)
    fake_dir = os.path.join(tmp, "fake-roc")
    os.makedirs(fake_dir)
    with open(os.path.join(fake_dir, "Installer Tome.mpq"), "wb") as f:
        f.truncate(os.path.getsize(os.path.join(ROC, "Installer Tome.mpq")))
    got = mod.verify_input("roc", fake_dir) or ""
    check("input: a fake tome of the real size is refused", "not Warcraft III" in got, got)
    got = mod.verify_input("roc", tmp) or ""
    check("input: a folder without a tome is refused", "no Installer Tome.mpq" in got, got)
    got = mod.verify_input("patch", SRC) or ""
    check("input: a folder for the patch is refused", "not a folder" in got, got)


def test_install_build_launch(tmp):
    root, fake, rec = make_tree(os.path.join(tmp, "install"))
    data = os.path.join(tmp, "data")
    args = ["install", "--roc", ROC, "--tft", TFT, "--patch", PATCH, "--owner", "Tester"]
    r = run(root, fake, data, args, stdin=f"{KEY_ROC}\n{KEY_TFT}\n")
    check("install: exit 0", r.returncode == 0, r.stderr[-500:])
    steps = [l.split()[0] for l in open(rec).read().splitlines() if not l.startswith("env ")]
    check("install: the tools are built before the installer runs",
          steps[:2] == ["setup_tools.sh", "native_install.py"], steps)
    check("install: the tools get the Linux LLVM and StormLib",
          "env LLVM_ROOT=/usr/lib/llvm-22 STORMLIB=/usr" in open(rec).read(), open(rec).read())
    seen = json.load(open(rec + ".install.json"))
    check("install: the keys reach the installer's stdin, RoC first", seen["stdin"] == f"{KEY_ROC}\n{KEY_TFT}\n",
          "order or content differs")
    check("install: no key in the installer's arguments", not any(k in a for a in seen["argv"] for k in (KEY_ROC, KEY_TFT)))
    check("install: no key in the installer's environment",
          not any(k in v for v in seen["env"].values() for k in (KEY_ROC, KEY_TFT)))
    check("install: StormLib named for the installer", "libstorm" in seen["env"].get("REFROZEN_STORMLIB", ""),
          seen["env"].get("REFROZEN_STORMLIB"))
    logs = "".join(open(p).read() for p in glob.glob(os.path.join(data, "reFrozen", "logs", "*")))
    check("install: no key in the output", KEY_ROC not in r.stdout + r.stderr and KEY_TFT not in r.stdout + r.stderr)
    check("install: no key in the log", logs and KEY_ROC not in logs and KEY_TFT not in logs)
    game = os.path.join(data, "reFrozen", "game")
    check("install: the game and its marker in the data folder",
          os.path.isfile(os.path.join(game, "war3.exe")) and os.path.isfile(os.path.join(game, "reFrozen-install.json")))

    failed = os.path.join(tmp, "data-failed")
    r = run(root, fake, failed, args, stdin=f"{KEY_ROC}\n{KEY_TFT}\n", extra_env={"FAKE_FAIL": "1"})
    check("install: a failed install exits 12", r.returncode == 12, r.returncode)
    check("install: a failed install leaves no game", not os.path.exists(os.path.join(failed, "reFrozen", "game")))
    check("install: a failed install leaves no temporary folder",
          not glob.glob(os.path.join(failed, "reFrozen", ".installing-*")))

    open(rec, "w").close()
    r = run(root, fake, data, ["build"])
    check("build: exit 0", r.returncode == 0, r.stderr[-500:])
    calls = open(rec).read().splitlines()
    generated, out = os.path.join(data, "reFrozen", "generated"), os.path.join(data, "reFrozen", "build")
    check("build: lifts the installed game into the data folder", f"lift.sh {game} {generated}" in calls, calls)
    cm = next((c for c in calls if c.startswith("cmake ")), "")
    check("build: cmake builds the lift in the data folder",
          f"-B {out} " in cm and f"-DREFROZEN_GENERATED={generated}" in cm.split(), cm)
    check("build: ninja builds refrozen there", f"ninja -C {out} refrozen" in calls, calls)

    r = run(root, fake, data, ["launch", "-window"])
    check("launch: the game folder and the arguments",
          r.stdout.splitlines() == [os.path.join(out, "refrozen"), "--game", game, "-window"], r.stdout)


def test_terminal(tmp):
    """The keys typed on a terminal: asked without echo (getpass), given to the installer."""
    root, fake, rec = make_tree(os.path.join(tmp, "tty"))
    env = dict(os.environ, PATH=fake + os.pathsep + os.environ["PATH"], XDG_DATA_HOME=os.path.join(tmp, "data-tty"))
    argv = [sys.executable, "-I", os.path.join(root, "scripts", "linux_setup.py"), "install",
            "--roc", ROC, "--tft", TFT, "--patch", PATCH, "--owner", "Tester"]
    pid, fd = pty.fork()
    if pid == 0:
        os.execve(argv[0], argv, env)
    seen = b""

    def until(text, secs):
        nonlocal seen
        end = time.time() + secs
        while text not in seen and time.time() < end:
            if select.select([fd], [], [], 1)[0]:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:  # the child closed the terminal
                    return False
                if not chunk:
                    return False
                seen += chunk
        return text in seen

    asked = until(b"Warcraft III CD key: ", 120)
    if asked:
        os.write(fd, KEY_ROC.encode() + b"\n")
        asked = until(b"The Frozen Throne CD key: ", 30)
    if asked:
        os.write(fd, KEY_TFT.encode() + b"\n")
    until(b"<the end>", 60)
    status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    os.close(fd)
    check("terminal: both keys are asked for", asked, seen[-300:])
    check("terminal: install exit 0", status == 0, status)
    check("terminal: no key echoed", KEY_ROC.encode() not in seen and KEY_TFT.encode() not in seen)
    got = json.load(open(rec + ".install.json"))["stdin"] if os.path.exists(rec + ".install.json") else ""
    check("terminal: the typed keys reach the installer's stdin", got == f"{KEY_ROC}\n{KEY_TFT}\n")


def main():
    if not sys.platform.startswith("linux"):
        print("FAIL Linux only (scripts/linux_setup.py refuses other hosts)")
        return 1
    for path in (ROC, TFT, PATCH):
        if not os.path.exists(path):
            print(f"FAIL prerequisite missing: {path}")
            return 1
    with tempfile.TemporaryDirectory() as tmp:
        test_xdg()
        test_check(tmp)
        test_inputs(tmp)
        test_install_build_launch(tmp)
        test_terminal(tmp)
    print("ALL PASS" if not failures else f"{failures} FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
