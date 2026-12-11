# reFrozen on Linux (experimental, developers only)

Status: milestone L1, branch `feat/linux-sockets`. Linux is not a supported platform and has no
release. Everything below was OBSERVED on one machine: a GCP e2-standard-8 VM (8 vCPU, no GPU),
Ubuntu 26.04.1 LTS x86-64, 2026-12-11. arm64 Linux is untested.

## What works (OBSERVED on that VM)

- `scripts/setup_tools.sh` from a clean checkout: x86recomp with patches 0001–0028 and 0030,
  `build/mpq_extract`, `build/bnupdate_patch`.
- x86recomp's CTest (22/22) and these tests: `test_lifter_patches`, `test_loader`,
  `test_run_on_stack`, `test_lan_broadcast`, `test_jumptable_corrections`, `test_event_data`,
  `test_win32` (582 checks; the stall sampler exists only on macOS arm64), and the Linux-only
  mutants L1-S1–L1-S5 (`tests/mutate.py`, see `reference/TEST_COVERAGE.md`).
- `scripts/lift.sh`: byte-identical output to macOS for the same tools, config and game binaries.
- `build/main/refrozen`, run under Xvfb with software Vulkan (lavapipe): the menus, a DotA
  6.83d AI lobby and a full 65-minute match with nine computer players, to the score screen.

## Not yet working or not tested

- **GPU gameplay: not tested.** The VM has no GPU; rendering was software (lavapipe), about
  10–23 fps.
- **Sound: not heard.** Audio went to SDL's dummy driver (`SDL_AUDIO_DRIVER=dummy`).
- The player's install path (`scripts/native_install.py` from the installers) has not been run on
  Linux: the install used was made by it on a Mac and copied.
- `test_mutate.py`: the first-run builder's checks need Xcode (`xcrun`) and fail on Linux (the
  builder is macOS-only).
- LAN between Linux and other machines, packaging, and the setup app: not started.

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
