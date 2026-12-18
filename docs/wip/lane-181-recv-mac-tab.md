# lane/181-recv-mac — the Mac app's "Goggles -> Mac" tab

Worktree `C:/dev/ggl-wt/181-recv-mac`, branch `lane/181-recv-mac` from `lane/181-recv` 0337adda. Files owned:
`mac-app/**`, this file. No push, no goggles, no USB, no network.

## Status

- [x] 1. Python helper `mac-app/backend/gl_receive.py` + `mac-app/backend/tests/test_gl_receive.py` (8 tests, fake USB
      link with pretend goggles). Bundle: `scripts/build_app.sh` copies `gui/__init__.py` + `gui/recv/` into
      `Resources/upstream/gui/`; `scripts/check_core.py` asserts `gui.recv.usbnet` / `session` load from the app.
- [x] 2. Swift core (not compiled here: no Swift toolchain on Windows): `GogglesLinkCore/ReceiveStream.swift` (unit framing, status line parse, Annex-B -> NAL units),
      `Toolchain.receiveCommand`, tests `Tests/GogglesLinkCoreTests/ReceiveStreamTests.swift`.
- [x] 3. Swift app (not compiled here): `ReceiveProcess` (in `BackendProcess.swift`, see below), `LiveVideoView.swift`
      (AVSampleBufferDisplayLayer feeder), `ReceiveModel.swift`, `ReceiveTab.swift` rewritten (beta mark, picture,
      Start/Stop, Record/Stop recording, Show in Finder, measured size/fps/Mbit/s, steps, exclusion text),
      `AppModel` (`receiver`, `canStartReceiving`, `startReceiving`, `isSending`; send `canStart` and uninstall off
      while receiving), `MainView` (`ReceiveTab(model:)`), `DirectionTabs` badge "research" -> "beta",
      `de.lproj`: 7 obsolete keys out, 30 new keys in (checked by a script against the literals; the real check is
      `scripts/check_localization.sh` on a Mac).
- [ ] 4. Lead: macOS CI compile (`swift build` / `swift test` of mac-app/app, `check_localization.sh`, the app job
      with `check_core.py`); send compile errors back. Then a Mac with real goggles.

## Design (and why it differs from the brief)

- Helper = the core's `ReceiveSession` (phases, stall re-request, stats, recording by copy) over the core's
  `UdpLiveSource` (darwin: RNDIS over libusb). It is wrapped, not re-implemented: a tee source hands each unit to
  stdout, the session's preview slot gets a no-op (the app decodes itself), ffmpeg is only the remux by copy.
- stdout carries each goggles unit as 4-byte big-endian length + Annex-B bytes, not one raw Annex-B stream: the app
  then hands a unit to the decoder the moment it is whole (a raw stream needs the next start code first = one unit
  more delay) and needs no Annex-B access-unit detection. Bytes are unchanged.
- The pipe queue is 8 units and never blocks the receiving thread (acks must keep flowing); after a drop it waits
  for a unit with an SPS.
- Recording stays in Python (`gui/recv/record.py`: raw .h264 while it arrives, `ffmpeg -c copy` to .mp4 on stop;
  without ffmpeg the .h264 stays). Started/ended by SIGUSR1/SIGUSR2. Not GogglesLinkRecorder: see step 3 notes.
- Picture: the app's own `LiveVideoFeeder` (AVSampleBufferDisplayLayer, VideoToolbox decodes; each unit's NAL
  units re-wrapped start code -> length into one sample with DisplayImmediately; SPS/PPS -> format description),
  not `player-recorder`'s StreamPlayer: (1) it is a separate SwiftPM package (tools 5.10) whose every target uses
  `unsafeFlags`, which SwiftPM refuses in dependencies at least for remote packages (for a local path dependency
  not verified here), so linking it into the app is a build risk this lane cannot check; (2) its ReceiveSession is
  a strict gate (refuses B-frames, field pictures, parameter set changes, "uncertain" pictures, needs an explicit
  rational rate, fails a run when the sync window ends without a validated IDR). What DJI's live view carries is
  unknown until a Mac sees it; a live view should show whatever VideoToolbox decodes. Swapping in StreamPlayer
  later only touches `LiveVideoFeeder`.
- Recording not by GogglesLinkRecorder for the same package reason, and because the core's tested
  `record.py` already does copy-only recording with the measured rate.
- `ReceiveProcess` lives in `BackendProcess.swift`: `tests/test_mac_app_contract.py` pins the Swift files that
  start a program to `['BackendProcess.swift', 'SystemProbes.swift']` (a separate file failed that test).
- Record buttons are enabled only after the first status line: before that Python has not installed its
  SIGUSR1/SIGUSR2 handlers and the default action would end the helper.
- The helper takes the same one-copy guard (`orchestrator/instance_guard`) as the sending helper: sending and
  receiving can never run together, also from the command line (exit 3, message 'busy').

## Tests and negative controls

- `pytest -q mac-app/backend/tests/test_gl_receive.py` -> 8 passed; `python -m unittest -q` in
  `mac-app/backend/tests` -> 141 tests OK (6 skipped). `ruff check` on both files: All checks passed.
- NEG OK for each of the 8 tests (neg_control.py, ref lane/181-recv, gl_receive.py absent -> exit 2).

- Also run: `pytest -q tests/test_mac_app_contract.py tests/test_gui_181_recv_tab.py tests/test_gui_u167_recv_tab.py`
  -> 48 passed (after moving ReceiveProcess into BackendProcess.swift).
- Swift tests `Tests/GogglesLinkCoreTests/ReceiveStreamTests.swift` (framing at every cut, broken length, NAL split,
  length prefix, status parse, every phase, other lines, receive command): not run, no Swift here; no NEG for them.

## Texts fix 18.12

- [x] ReceiveTab steps follow the goggles' real names ("OTG Wired Connection to Computer", "Share Liveview to Mobile
      Device via Wi-Fi"), a no-picture line under the steps, two status lines; de.lproj in step (guard:
      tests/test_gui_181_recv_steps.py checks every English line is a de.lproj key). Not compiled (no Swift here).

## Not verified

- Nothing Swift is compiled (no toolchain on Windows): first macOS CI run will tell.
- No Mac, no goggles: the USB link on real hardware, what a goggles unit holds (one picture? SPS with every IDR?),
  whether AVSampleBufferDisplayLayer shows it without timing, latency, CPU, the remux on a real recording.
- The send tab shows no reason when its Start is off because this tab receives (the receive tab says it).

## Cost notes

- 2026-12-18 Mac tab worker: most turns went to reading the Mac app and player-recorder APIs before choosing the
  design (player-recorder alone is ~4000 lines); one turn to a contract test that pins which Swift files may start
  a process (found only by running it). A line in docs/agent-map.md "new Swift file that runs Process() = update
  tests/test_mac_app_contract.py" and a one-paragraph player-recorder API summary would have saved 3-4 turns.
