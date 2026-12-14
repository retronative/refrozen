# reFrozen on Linux (experimental, developers only)

Status: milestones L1 and L2, released as the source-only Linux alpha 0.3.0-alpha.1 (experimental;
no Linux package). Everything below was OBSERVED on one machine: a GCP e2-standard-8 VM (8 vCPU, no GPU),
Ubuntu 26.04.1 LTS x86-64, 2026-12-11. arm64 Linux is untested.

## What works (OBSERVED on that VM)

- `scripts/setup_tools.sh` from a clean checkout: x86recomp with patches 0001–0028 and 0030,
  `build/mpq_extract`, `build/bnupdate_patch`.
- x86recomp's CTest (22/22) and these tests: `test_lifter_patches`, `test_loader`,
  `test_run_on_stack`, `test_lan_broadcast`, `test_jumptable_corrections`, `test_event_data`,
  `test_win32` (582 checks; the stall sampler exists only on macOS arm64), and the Linux-only
  mutants L1-S1–L1-S5 (`tests/mutate.py`, see `reference/TEST_COVERAGE.md`).
- `scripts/native_install.py` from the player's installers (RoC and TFT 1.21b, the 1.26a patch;
  keys on stdin, `REFROZEN_STORMLIB=libstorm.so.9`): 49 s, `--verify` against the macOS-made
  install PASS (all files identical; only the owner-name key file font.clh differs: another `--owner`).
- `scripts/lift.sh`: byte-identical output to macOS for the same tools, config and game binaries.
- `build/main/refrozen`, run under Xvfb with software Vulkan (lavapipe): the menus, a DotA
  6.83d AI lobby and a full 65-minute match with nine computer players, to the score screen.

## Not yet working or not tested

- **GPU gameplay: not tested.** The VM has no GPU; rendering was software (lavapipe), about
  10–23 fps.
- **Sound: not heard.** Audio went to SDL's dummy driver (`SDL_AUDIO_DRIVER=dummy`).
- `test_mutate.py`: the first-run builder's checks need Xcode (`xcrun`) and fail on Linux (the
  builder is macOS-only).
- LAN between Linux and other machines, packaging, a graphical setup, a desktop entry: not started.
- The setup below needs a source checkout and the whole build toolchain; `setup_tools.sh` and
  `lift.sh` still write `tools/`, `build/` and `game/symbols-lift/` inside the checkout. No stamp
  says when a built game is stale: run `build` again after updating the checkout.

## First-run setup and launcher (`scripts/linux_setup.py`)

The player's path on Linux, a terminal script (no GUI toolkit): from a checkout,

```sh
python3 -I scripts/linux_setup.py check     # missing packages and the apt command to install them
python3 -I scripts/linux_setup.py [all] --roc "<RoC installer dir>" --tft "<TFT installer dir>" \
  --patch "<War3TFT_126a_English.exe>" --owner "<name>"   # options not given are asked for
python3 -I scripts/linux_setup.py launch [game arguments]
```

`all` checks the packages, checks the three inputs by size and SHA-256 (the versions the macOS
setup accepts), builds the tools (`setup_tools.sh`), asks for the two CD keys without echo
(standard input when it is not a terminal) and installs with `native_install.py` (the keys on its
standard input only), lifts (`lift.sh`) and compiles (CMake, Ninja, the commands below). Data:
`$XDG_DATA_HOME/reFrozen` (default `~/.local/share/reFrozen`): `game/`, `generated/`, `build/`,
`logs/`. OBSERVED on a fresh VM of the same kind (Ubuntu 26.04.1, e2-standard-8, 2026-12-11):
`check` listed the 18 missing packages (git, rsync and python3 come with the image); `apt-get
install` alone failed there (no package lists yet), so the printed command runs `apt-get update`
first; then `all` ran in 1029 s (tools, install, lift, compile); the install's 196 loose files are
byte-identical to the macOS-made install's and 12 of its 13 MPQs too (war3.mpq, which holds the
owner name in font.clh, differs and is 1 byte larger: HYPOTHESIS, the different owner name); `all`
again skipped install and build; `launch` under Xvfb (SDL_GPU on Vulkan; the VM has no GPU
device, so software Vulkan, presumably lavapipe; `SDL_AUDIO_DRIVER=dummy`) reached the main
menu. Tested by `tests/test_linux_setup.py` (Linux only) and mutants L2-U1–L2-U12.

## Build (the commands that ran)

```sh
sudo apt-get install -y clang-22 llvm-22-dev lld-22 cmake ninja-build pkg-config git rsync \
  libsdl3-dev libavcodec-dev libavformat-dev libavutil-dev libswresample-dev libswscale-dev \
  glslang-tools glslang-dev spirv-tools libstorm-dev mesa-vulkan-drivers xvfb python3
export PATH=/usr/lib/llvm-22/bin:$PATH LLVM_ROOT=/usr/lib/llvm-22 STORMLIB=/usr
scripts/setup_tools.sh
export REFROZEN_LLVM_BIN=/usr/lib/llvm-22/bin PYTHON=python3
scripts/lift.sh                 # needs game/native-install (your own files)
cmake -S . -B build/main -G Ninja -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_C_COMPILER=clang-22 -DCMAKE_CXX_COMPILER=clang++-22 -DRECOMP_LLVM_ROOT=/usr/lib/llvm-22
ninja -C build/main refrozen    # about 11 minutes on 8 vCPU
```

Tests: `xvfb-run -a python3 -I tests/test_win32.py` (and the others) with `REFROZEN_LLVM_BIN` set;
the Linux-only mutants: `PYTHON=python3 REFROZEN_LLVM_ROOT=/usr/lib/llvm-22 xvfb-run -a python3 -I
tests/mutate.py --only L1-S1,L1-S2,L1-S3,L1-S4,L1-S5 --focused`.

## Rules that still apply

Your own game files only; game files, maps and CD keys never go into Git, logs or reports.
Run on a private machine; stop cloud VMs when done.
