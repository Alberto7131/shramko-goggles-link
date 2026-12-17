# Analog module in Goggles Link - design (#298)

**Status: design only, docs-only - no code in this PR.** Refs #298.

## Read this first: the module already exists (1.7.1 spec A0, lane `171-analog`)

#298 asks for the analog function to live in Goggles Link as one separate module with
its own boundary, tests, and a pinned Analog FPV Link release, designed before any code.

That module now exists. It was built and merged under a later, related effort: **lane
`171-analog`, the "1.7.1 spec A0"**. Its design of record is
`docs/wip/train-plan/171-analog-panel.md` (the channel, the package, the runner) and
`docs/wip/train-plan/171-analog-coexist.md` (PC screen and analog on one pair of
goggles); its code is `gui/analog_channel.py`, `gui/analog_runner.py`, `gui/analog.py`;
its tests are the 28 `tests/test_analog_*.py` files, all runnable without goggles.

That work answers every point #298 step 2 asks for, and in one place it goes further than
#298 did:

- #298 pins the analog release in **one small file in this repo** (version + zip name +
  SHA-256), bumped by one PR per analog release. The 1.7.1 design replaces that with a
  **signed channel**: `analog-channel.json` + `.sig` on the analog repo's `channel`
  branch, Ed25519-signed, serial-checked. A new analog version arrives **without a new
  Goggles Link release**. The 1.7.1 spec states the reason outright - a pin kept here "is
  the opposite of the goal" (`171-analog-panel.md`, "Against 171-tasks.md": the signed
  channel replaces #301, #344 and #299).

So this document does not propose a second module. It (1) records how the realized module
answers each of #298's step-2 points, so #298 has a reviewed design of record, and (2)
names the one thing #298 still asks that 1.7.1 did not do - folding the three
`gui/analog_*.py` files into a single module folder with a documented call-site list - and
leaves it to the owner whether that refactor is worth a PR or #298 is closed as fulfilled.

## The module, point by point (#298 "How we work" step 2)

### 1. The boundary

The analog function is three files in `gui/`:

- `gui/analog_channel.py` - fetches and verifies the signed channel, downloads and checks
  the version zip (size + sha256 before unpack, re-checked before every run).
- `gui/analog_runner.py` - runs one verb of a checked package at a time, in the program's
  own hidden `--analog-run` mode.
- `gui/analog.py` - `AnalogApi`, the panel's Python side: the read path, the state machine
  under one lock, the consent, and the PC-screen gate.

The program-facing boundary is `AnalogApi` (the jsapi namespace `analog`) plus
`pc_screen_gate()`; the rest of the program reaches analog only through those. The package
(`analog_cli.py`, protocol `menu-cli/1`) is never imported - it runs as a child process.
The boundary is small and versioned, as #298 asked.

### 2. The interface

A small versioned interface: `CONTRACT = 1`, `PROTOCOL = 'menu-cli/1'`. The runner starts
the program's own executable as `--analog-run <package dir> <verb> <CLI options>`; the
verbs are `status, try, end, install, remove, boot-on, boot-off, usb-off, usb-on`. Every
verb is given `--json`, `--adb <copy of the bundled adb>`, `--out <run folder>`,
`--expect-device <serial>`, `--expect-incremental <build>`, `--label <run id>`,
`--no-service-mode`; `--accept-risk` is passed only when the consent box was ticked, and
never for `status`. This is #298's "start / stop / status / logs" in the package's own
vocabulary: `try` / `install` start, `end` / `remove` / `boot-off` stop and restore,
`status` reads, and the run folder's `run.log` + `summary.txt` are the logs.

### 3. Where the pin lives

Not a file in this repo. The pin is the signed channel: `analog-channel.json` + `.sig` on
the `channel` branch of `AndriiShramko/shramko-analog-fpv-link`, fetched from
raw.githubusercontent.com (else jsDelivr), checked Ed25519 over
`shramko-analog-channel/1\n` + the bytes (trusted keys `mainpc-2026-12`,
`laptop-2026-12`), then JSON-typed, serial-ordered, and the zip's size + sha256 checked
before unpack and re-checked before every run. A version is *startable* only when its
`entry.kind` / `protocol` is python / `menu-cli/1`, its `adb_version` matches the bundled
adb, and its `writes` stay inside the built-in allowlist. The copy built into a release
shows texts only - it never authorises a download or a run. This is #298's pin, superseded:
the channel delivers a new analog version with no Goggles Link release, which is exactly
the goal #298 set and a static pin could not meet.

### 4. How the app starts and stops the module

Start - the panel's `try` / `install` verb spawns the runner above. Stop - never a kill:
the panel writes `stop.request` into the run folder, the running package polls it and exits
by itself, and `end` starts only after `try` exited. No signal, no timeout that ends a run,
no second process. The write verbs hold `SetThreadExecutionState(ES_CONTINUOUS |
ES_SYSTEM_REQUIRED)` and the window's shutdown block until they end; closing the window
during a `try` sends one Stop and waits.

### 5. How errors and the restore result are shown

A run is *restored* only when exit is 0, the last stdout line is JSON with this
contract/protocol/verb and `ok` true, `state` is in the verb's expected set, "NOT FULLY
RESTORED" appears nowhere, and an immediate `status --json` agrees. Anything else is shown
as "not restored", and a `result.wrote` path outside the entry's `writes` as "not as
declared". The panel shows the run's own code, the CLI's sentence (passed through as text),
and where the goggles are now as the CLI read them back (`state`, `stock_now`,
`needs_power_cycle`, `left`). #298's "if the restore is not confirmed, the app says so and
asks the user to switch the goggles off and on" is the `needs_power_cycle` / power-cycle
fact path.

### 6. What is off by default

Off by default, as #298 requires. Nothing is fetched, checked, started or restored at
program start or in the background. The user sees the risk text and ticks the consent box
before every live start; `--accept-risk` reaches the package only then, and never for
`status`. The panel's `CONSENT_VERBS` are `try`, `install`, `boot-on`, `usb-on`.

### 7. The hard rules (analog SAFETY.md / DISCLAIMER.md)

Enforced by the channel's "Startable" gate and the runner's contract:

- volatile changes only - a power cycle returns the goggles to stock;
- never write `/system`, `/dev/block`, the bootloader, the radio, reboot, the radio's
  calibration, firmware files or one-time memory (the channel's deny list), and a version's
  `writes` must stay inside the built-in allowlist (`/vendor/tinkerglass`,
  `/data/tinkerglass`, `/data/local/tmp`, the two named `/cache/upgrade_test` files);
- always restore, and say so when it is not confirmed;
- the firmware gate - #298 fixed it at 01.00.1400; the 1.7.1 channel keys versions per
  firmware incremental and 01.00.1600 is the main path with 01.00.1400 below it;
- bench only - the app never suggests flying; no power cycle inside a script.

Widening the allowlist is a Goggles Link release + review.

### 8. What happens when the normal screen stream is running

The goggles have one USB user, shared by the PC screen and the analog panel through one
`UsbSlot`. The PC screen's Start asks `pc_screen_gate()` first and is refused while the
panel holds the goggles (`analog_busy`), after a Try until a package `status` showed nothing
running (`after_try`), and on goggles carrying a Keep fact (`keep` / `power_cycle`, keyed
per goggles by the sha256 of their USB bus serial, never the serial). A Keep fact lets a
window start through only when it carries the person's yes to the P1 question
(`pause_consent`, one start); the launcher's coexist path then pauses Analog FPV until the
next power-off, and a console start never does. The full coexistence design - what the
analog Permanent mode does to the DJI UI, the read-only markers, the watchdog, the failure
cases - is `docs/wip/train-plan/171-analog-coexist.md`.

## What #298 still adds, if the owner wants it

The one point 1.7.1 did not take is #298's structure: the analog code sits as three files
in `gui/` (`analog_channel.py`, `analog_runner.py`, `analog.py`), not in one module folder,
and there is no single documented list of the places the app calls it. If the owner wants
#298's "one separate module folder" literally, the remaining work is a refactor - move the
three files into an `analog/` package, keep the `AnalogApi` + `pc_screen_gate` boundary,
and add the call-site list - with the 28 tests following the move. The pin, the interface,
the boundary, the restore reporting, the consent and the coexistence are already done by
1.7.1 and would not change.

## Recommendation

#298's goal - analog as one clean module with a pinned release, designed before code - is
met by the 1.7.1 Analog FPV panel; its signed channel is a strict improvement on #298's pin
(a new analog version needs no Goggles Link release). The owner can either close #298 as
fulfilled by 1.7.1, or keep it open for the single remaining piece (the module-folder
refactor + call-site list), in which case this design is its reviewed design of record.