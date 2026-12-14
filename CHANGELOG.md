# Changelog

All notable changes to reFrozen are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/). Each published release also has its notes on
[GitHub Releases](https://github.com/retronative/refrozen/releases).

## [Unreleased]

## [0.3.0-alpha.1]: 2026-12-14, Linux alpha (experimental, source only)

The first Linux build of reFrozen, for developers and testers. **Nothing changes for Mac users:
stay on 0.2.1** (no new Mac app; `VERSION` stays 0.2.1). There is no Linux package: you build
from a source checkout with your own game files. Details and the exact commands are in
[reference/LINUX.md](reference/LINUX.md).

### Added

- **Linux x86-64 support** (tested on one Ubuntu 26.04.1 machine without a GPU): sockets on Linux
  (epoll; runtime patch 0030), a lift byte-identical to the macOS one for the same game files, and
  a terminal first-run setup and launcher, `scripts/linux_setup.py`: dependency check, your
  installers and CD keys (typed without echo, passed only to the installer), install, recompile,
  launch. Data in `~/.local/share/reFrozen`.
- Mutants for code only one platform compiles run on that platform and are reported SKIPPED-HOST
  elsewhere.

### Verified (software rendering only)

- A full 65-minute DotA 6.83d AI match with nine computer players, to the score screen, without a
  crash, under Xvfb with software Vulkan (lavapipe): about 12–23 fps for the first 36 minutes,
  then about 10 fps. That match ran from an install made on a Mac; an install made on Linux by the
  setup was verified identical and reached the main menu.

### Known issues and limits

- **No real GPU has been tested.** Volunteers welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
- **Sound has not been heard:** audio ran on SDL's dummy driver.
- Developer setup only: a source checkout and the full toolchain (clang, SDL 3, FFmpeg, StormLib,
  ...). No graphical setup, desktop entry or package. arm64 Linux and LAN games with other
  machines are untested.

## [0.2.1]: 2026-10-30, maintenance

A maintenance release of 0.2.0 Beta. The full notes are on the
[release page](https://github.com/retronative/refrozen/releases/tag/v0.2.1). The SHA-256 of
`reFrozen-0.2.1.dmg` is `576a1e5836251c23b9751c7dded8922faf280c81de4f56b0fae820990a47a3cc`.

### Fixed

- **The intermittent crash in long AI matches** (a known issue of 0.1.0 and 0.2.0). A map's trigger
  that waited, then asked which unit attacked (`GetAttacker`, for attacks on any of a player's units
  or on one unit), could find that the game had discarded the event's information during the wait,
  and the game stopped. reFrozen now answers "no unit" in that case, as the game does for a unit that
  has left the game, and play continues. Verified with a regression test and mutation testing for
  both kinds of attack event, a test map that forces the condition, and a real DotA AI match in
  which the guard took effect and the game continued without a crash.

### Known issues

- **A related handle-reference issue is not fixed.** In the same situation, the game may have
  reused the reference the trigger still holds, so the answer can in rare cases be a different
  unit instead of none. It does not stop the game, but a map's script may then act on the wrong
  unit. It is unresolved and under investigation; this release does not fix every issue related
  to the crash.
- As in 0.2.0: Terror of the Tides stops the game when you start it; saved games of DotA v6.83d AI
  (PMV 1.42 EN) can't be loaded; the game opens on the Mac's main display; short pauses while the
  game loads, and an occasional freeze of about a second during a match.
- LAN games with the original Windows 1.26a client stay experimental; official testing is planned
  for 0.2.2.

## [0.2.0]: 2026-10-30, Beta (LAN multiplayer)

reFrozen 0.2.0 Beta adds LAN multiplayer between Macs to the offline game of 0.1.0. The full notes,
with the requirements, the known issues and the experimental status of games with the Windows
1.26a client, are on the [release page](https://github.com/retronative/refrozen/releases/tag/v0.2.0).

### Added

- Mac-to-Mac LAN games: hosting, finding games on the local network, joining, the lobby and chat.
- Custom map download when you join a game whose map you don't have.
- Hosting works with a VPN as the Mac's primary network connection: the game's LAN announcements go
  to each local network.
- The game's launcher carries reFrozen's name and a description of why it uses the local network,
  for macOS's local network permission.
- Installer: a refined progress bar (the light sweeps the whole track, a softer fill and a glowing
  progress edge; it stays still when Reduce Motion is on).

### Changed

- The game's clock follows Windows' standard 64 Hz system timer, as the original client does: the
  game draws up to 64 frames a second and runs its timers at the original cadence (0.1.0 drew
  about 170 frames a second, with its timers run one by one).

### Known issues

- **An intermittent crash in long AI matches** (as in 0.1.0). It happens occasionally in long
  matches with many computer players, and has also occurred on the dedicated test Mac. Its
  mechanism has been identified: a unit that a map's script still refers to across a wait can
  be removed during that wait, and the script's next lookup of it then fails. A fix is not
  verified yet; it is planned for 0.2.1. If it happens to you, please report it with the crash
  report from `~/Library/Application Support/reFrozen/crashes`.
- **Terror of the Tides (The Frozen Throne's Sentinel campaign) stops the game when you start it.**
  The game plays its opening cinematic through DirectShow, which reFrozen does not provide, and
  does not recover when that fails. The Founding of Durotar starts and its opening sequence plays (the rest of that campaign is
  not verified); the other campaigns are not verified yet.
- **Saved games of one map version, DotA v6.83d AI (PMV 1.42 EN), can't be loaded** (as in 0.1.0).
- **The game opens on the Mac's main display** and can't be moved to another display. To play
  on an external monitor, make it the main display in System Settings → Displays before you
  start the game.

## [0.1.0]: 2026-10-27, alpha (offline only)

reFrozen 0.1.0 (alpha, offline), the first public pre-release: Warcraft III: The Frozen Throne 1.26a
recompiled to run natively on Apple silicon Macs with macOS 14 or later, built on your Mac from your
own game files. The full notes, with the requirements and installation steps, are on the
[release page](https://github.com/retronative/refrozen/releases/tag/v0.1.0).

### What works

- Offline custom games: Single Player → Custom Game, including DotA maps you supply and DotA AI maps
  with computer players; choosing a hero by mouse.
- Sound, mouse and keyboard; fullscreen (Ctrl+Cmd+F switches to a window); Retina displays.
- Replays are written, and can be played back in the game.

Verified display configurations, from human playtests on an Apple M5 MacBook (the game's saved
settings): 1600 × 1200 and 2940 × 1912, both 32-bit colour, 60 Hz. No other resolution or display
mode is marked verified.

### Known limitations (alpha)

- **An intermittent crash in long AI matches.** It was seen 6 times in 12 runs on a development Mac
  running other heavy work at the same time. It was not seen in 3 clean 30-minute runs on a dedicated
  test Mac. Its cause is not known and it is not fixed. If it happens to you, please report it with
  the crash report from `~/Library/Application Support/reFrozen/crashes`.
- **A short pause before loading starts** (about half a second) when you select a map and when you
  press Start Game. The game fades its music out there and draws no frames meanwhile. This comes
  from the game itself.
- **The loading bar freezes for a few seconds** while a large map loads: one step of about 4.5 s on
  an M1 and less on newer Macs, plus shorter ones. Audio may stutter during match loading. Gameplay
  itself runs smoothly.
- The scoreboard may show expanded during a match.
- **Saved games of one map version, DotA v6.83d AI (PMV 1.42 EN), can't be loaded.** Saving works,
  but loading such a save shows "There was an error trying to load the save game. The save file is
  unavailable or corrupted.", and then the game crashes and closes. Your save files are not
  changed. This is specific to that map version, not to DotA AI maps in general: saving and loading
  work on a standard map (Booty Bay) and on DotA v6.78c AI 1.4e. How the original Warcraft III
  client behaves with this map version's saves has not been checked yet.

### Not in this release

LAN and private multiplayer, iCCup and Battle.net. Network menus are present but not supported.

### Checksum

`reFrozen-0.1.0.dmg` SHA-256: `0658af0ad31185e83b5b6af14e6eec7589a6c3a5739b394b759098eff4e46153`
(tag `v0.1.0`, commit `57a0db5`). The app is ad hoc signed and not notarized: see
[Getting started](docs/getting-started.md) for opening it.

[Unreleased]: https://github.com/retronative/refrozen/compare/v0.2.1...HEAD
[0.2.1]: https://github.com/retronative/refrozen/releases/tag/v0.2.1
[0.2.0]: https://github.com/retronative/refrozen/releases/tag/v0.2.0
[0.1.0]: https://github.com/retronative/refrozen/releases/tag/v0.1.0
