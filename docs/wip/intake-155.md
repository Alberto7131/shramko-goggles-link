# Intake of #155 (mulasnet): tinkerglass mode behind `--tinkerglass`

Decision of the lead: PART. Branch `intake/pr-155` from `origin/main` 1140ca99; the PR (base 2032103, ~935 commits behind) was carried over by meaning, not merged.

## The branch and the PR

- `origin/intake/pr-155` already held an earlier intake from 2026-12-07: 9 commits, 954 behind main, with a merge of #155's head ba4a7f9 and adversary fixes. My first push to that name was rejected (no force). My `gh pr create` still ran, because a `| tail` hid the failed push, and it opened **#397** on the old head d4e28545.
- The lead's decision: keep #397 and move it onto this work without force. The old branch was merged into this work with a normal merge (it is now in this branch's history), and the result was pushed to `intake/pr-155` as a fast-forward.
- Taken from the old branch:
  - A1: `--tinkerglass` next to `--scan-report` or `--uninstall` is refused. Before, `wanted()` dropped the flag and the run went on into the service-mode path. This is the safe variant, so it replaces that behaviour.
  - A3: the video interface is opened before `Launch`, so a busy interface launches nothing.
  - A4: a control client ended by `close_control()` never opens control 1 again.
  - The window text for the refusal (`gui/texts.py`).
  - The tests `test_tg_adversary_intake.py` (fixture adapted to main: `window_start`, `cli_console`, analog lock, Assistant gate, tuning are stubbed), `test_tg_rule3_intake.py`, `test_tg_window_text_intake.py`, and the A3 fake in `test_tg_device_choice.py`.
- Dropped from the old branch, because v2 already covers it: its merge of the PR's files (v2 has the same files, ported onto current main), the PR's README section, its NOTICE, THIRD_PARTY, spec and conftest lines (v2 has its own), and its A2 (v2 already refused `--experimental-bridge`; the check now sits in one list with A1).
- `intake/pr-155-v2` had been pushed to origin before the lead said not to push it. It is still there: deleting it would be another write on GitHub.

## Commits

1. `267cc9df` his code, ported (trailer `Co-authored-by: mulasnet`): `eyepiece-pc/tg_wire.py`, `tg_usb.py`, `goggles_link.py`, `orchestrator/tinkerglass_mode.py`, `contract/tinkerglass/*`, `docs/TINKERGLASS.md`, tests (`test_tg_wire`, `test_tg_pipe_tcp`, `test_tg_link`, `test_tg_device_choice`, `test_tinkerglass_mode`, `fake_tg_bridge`), his edits to `eyepiece_pc.py` (`connect_goggles`, `proto` in `send_video` and `session`, `--transport`) and to the launcher (`--tinkerglass`, `tinkerglass_rounds`). Main's newer `send_video(before=)`, native helper, latch, pacing and window steering were kept; those opt-ins go to the bridge only when its EP_INFO `features` has them, and a tinkerglass Info has no `features`, so none go to PC Display.
2. `eeac0290` ours: nothing of tinkerglass loads without the flag. `eyepiece_pc` imports `goggles_link` only in the tinkerglass branch of `connect_goggles` (it keeps its own `TRANSPORTS`); the launcher calls `tinkerglass_wanted()`, which imports `tinkerglass_mode` only when `--tinkerglass` is given; `--tinkerglass` together with `--experimental-bridge` stops before anything starts. Test: `tests/test_tinkerglass_flag_off.py`.
3. `3120ba28` ours, the files a contributor PR does not change, written by the meaning of his lines: NOTICE and THIRD_PARTY.md (tinkerglass, Zuim, AGPL-3.0-or-later, used as a protocol source only, nothing bundled, pin `2b09651`), the spec's hidden imports for the four modules, a conftest fixture that keeps TG_PIPE_TCP from the developer's shell out of tests, his CONTRIBUTORS line under "Code on main" (moved from "On the way"), `gui/ui/community/snapshot.json` rebuilt by `tools/community/build_feed.py`.

Not taken: the PR's README section (`docs/TINKERGLASS.md` has the same text).

## Checks by hand (code read, nothing of the PR run)

- Flag: without `--tinkerglass`, `goggles_link`, `tg_usb`, `tg_wire` and `tinkerglass_mode` are not imported (checked in a fresh interpreter: sender import, default `--transport`, an Eyepiece connection); `main()` imports `tinkerglass_mode` only under `if tg_mode`. Negative control against `267cc9df`: NEG OK (all 6 tests fail on the port as the PR had it).
- What goes to the goggles in this mode:
  - control 1 sends Hello, `Launch pcdisplay -1` (replace=True), Status, and ReadFile of `/sys/class/thermal/...` and `/blackbox/system/system.log(.1)` (reads only). `tg_wire` has no WriteFile, Config or Reload builder.
  - the video interface carries only PC Display protocol v4: Ping, Configure, Video, Control (Quit, Headtrack).
  - There is no `set_configuration`. On Linux it detaches the kernel driver of the tinkerglass interface only and claims it; Windows uses host-side WinUSB pipe policies only.
  - No adb: `adb = None`, deadman is not installed, and `deploy` is used only for `parse_health` and the battery limits. No `/system`, no shell.
- Network: the product code listens on no port. `TcpPipe` connects only to `127.0.0.1:<port>` from TG_PIPE_TCP (a test hook), and any other host is refused before anything is sent. The fake bridge in the tests binds to 127.0.0.1.
- Nothing that comes in is executed: the records are parsed with `struct` and a hand-written protobuf reader. The record limit is 4 MiB and the control frame limit is 16 KiB. Goggles log lines only go to the log. No eval, exec, pickle or subprocess.
- The schemas in `contract/tinkerglass/` match the SHA-256 in its README (both checked with sha256sum).
- Dependencies: on Windows, WinUSB through ctypes and system DLLs (setupapi, winusb, kernel32), with no libusb. On Linux and macOS, pyusb with libusb-1.0 through the existing `goggles_usb.libusb1_backend()`. pyusb is already in the build (spec `collect_submodules('usb')`, `scripts/build_onefile.ps1`). grpcio-tools is only for optional cross-check tests (skipped here). No new build dependency.

## Runs

After the merge of the 07.12 branch:

- The tinkerglass tests plus the old branch's three test files (`test_tg_adversary_intake`, `test_tg_rule3_intake`, `test_tg_window_text_intake`): 71 passed, 6 skipped.
- Negative control of `test_tg_adversary_intake.py` and `test_tg_window_text_intake.py` against e27cee1a (`goggles_link.py`, `shramko_goggles_link.py`, `gui/texts.py`): NEG OK. A1 x2, A3, A4 and the window text fail there. A2 passes there, because v2 already had it.
- Gates G1, G2, G5, G6, LINKS: 5 run, 0 failed.

Before the merge:

- tinkerglass tests (`test_tinkerglass_flag_off`, `test_tg_wire`, `test_tg_pipe_tcp`, `test_tg_link`, `test_tg_device_choice`, `test_tinkerglass_mode`): 61 passed, 6 skipped (grpc_tools is not installed, so the protoc cross-check is skipped).
- Negative control of `test_tinkerglass_flag_off` against `267cc9df` (`eyepiece_pc.py`, `shramko_goggles_link.py`): NEG OK, 6 of 6 failed.
- The larger set: 107 files of tinkerglass, window (`test_gui_*`, `test_e3t_window`, `test_window_texts_170`), launcher (`test_launcher_*`, bridge, linux, mac and web360 launcher tests), spec and notices. Result: 1374 passed, 92 failed, 10 skipped.
  - 91 of the 92 also fail on `origin/main` 1140ca99 (checked in a separate worktree). The cause is the environment: the analog gate reads a stored "Keep" fact on this PC (`analog_pause`, "Analog FPV stays installed on these goggles").
  - The other one, `test_gui_stage3.py::test_s12_5_one_log_per_session`, failed once in the long run. It then passed 3 of 3 times alone on both trees, and also in a run of its whole file. It is order-dependent and has nothing to do with this change.
- `python -X utf8 scripts/gates.py --only G1,G2,G5,G6,LINKS`: 5 run, 0 failed.

## Not verified

- Never run on tinkerglass hardware: we have none. The author tests the candidate.
- `--capture native` together with `--tinkerglass` (the PR predates the native sender) has no test.
- macOS and Linux paths: no run here (Windows host only).

## Risks for the adversary

- `Launch ... replace=True` may end a PC Display bridge that the tinkerglass web app's panel started.
- No heat pause in this mode (the Goggles 3 has no `/sys/class/thermal`), only the battery pause; the probe reads up to 24 x 12 KiB of the blackbox log over control 1 each time.
- No deadman in this mode: when the window is killed, the goggles end the `-1` bridge after about 5 s of silence (the author's claim, not checked).
- `tg_wire.ProtoError` from a bad record is not caught in `reader_loop` (that ends its thread). The session then sees no more frames.
- The window refuses the mode late: `Fatal(WINDOW_TEXT)` comes after the instance guard, the DJI Assistant gate, the analog lock and the tuning.

## Cost notes

- Most turns: reading the PR files for the safety check and fitting the eyepiece_pc and launcher edits to main. The worst loss was a PR opened on the wrong branch: `git ls-remote origin intake/pr-155` before the push, and a push that is not piped into `tail`, would have stopped it.
