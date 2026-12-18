# lane/181-recv-mac — the Mac app's "Goggles -> Mac" tab

Worktree `C:/dev/ggl-wt/181-recv-mac`, branch `lane/181-recv-mac` from `lane/181-recv` 0337adda. Files owned:
`mac-app/**`, this file. No push, no goggles, no USB, no network.

## Status

- [x] 1. Python helper `mac-app/backend/gl_receive.py` + `mac-app/backend/tests/test_gl_receive.py` (8 tests, fake USB
      link with pretend goggles). Bundle: `scripts/build_app.sh` copies `gui/__init__.py` + `gui/recv/` into
      `Resources/upstream/gui/`; `scripts/check_core.py` asserts `gui.recv.usbnet` / `session` load from the app.
- [x] 2. Swift core (not compiled here: no Swift toolchain on Windows): `GogglesLinkCore/ReceiveStream.swift` (unit framing, status line parse, Annex-B -> NAL units),
      `Toolchain.receiveCommand`, tests `Tests/GogglesLinkCoreTests/ReceiveStreamTests.swift`.
- [ ] 3. Swift app: `ReceiveProcess.swift`, `LiveVideoView.swift`, `ReceiveModel.swift`, `ReceiveTab.swift` rewritten,
      AppModel (send Start off while receiving), MainView; German strings in `de.lproj`.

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
- The helper takes the same one-copy guard (`orchestrator/instance_guard`) as the sending helper: sending and
  receiving can never run together, also from the command line (exit 3, message 'busy').

## Tests and negative controls

- `pytest -q mac-app/backend/tests/test_gl_receive.py` -> 8 passed; `python -m unittest -q` in
  `mac-app/backend/tests` -> 141 tests OK (6 skipped). `ruff check` on both files: All checks passed.
- NEG OK for each of the 8 tests (neg_control.py, ref lane/181-recv, gl_receive.py absent -> exit 2).

## Not verified

- No Mac, no goggles: the whole path on real hardware (USB link, the goggles' units, VideoToolbox) is unproven.

## Cost notes
