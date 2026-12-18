# Lane 181-train: train-181 merges, gates G3/G4 on the lead's PC (lead 39, 18.12.2026)

Branch `train-181`, worktree `C:/dev/ggl-wt/train-181`, start head `aafb2bcb` (main 1.8.0 + models + mac-analog).
No goggles, read-only on GitHub. Logs: `U:/Temp/goggles-video/181/train/`.

## Checklist

- [x] merge `origin/wip/181-g2-bridge` (8601d660), `--no-ff`, clean: `8cc1af00`
- [x] G3 `start_notice` isolates APPDATA, LOCALAPPDATA, USERPROFILE, HOME and the update check's GitHub fetch:
      `aaed9728` (NEG OK); the one-copy guard of its own name (the owner's program window holds
      `Global\ShramkoGogglesLink-1`): `590ae943` (NEG OK, exit 3 before)
- [x] G4 limit 5400 s (measured 3352 s + 60 %), other gates 900 s, CI `--timeout 2700` unchanged: `5293a8c4` (NEG OK)
- [x] tests: the launcher's one-copy guard is the pytest process's own (`tests/conftest.py`): `23c8d709`; with the
      live window present test_deploy_guard + test_linux_adb_pin + test_instance_guard 99 passed, 1 skipped; NEG OK
      (12 failed before)
- [x] all gates on `23c8d709` (`gates4.log`): G1 G2 G5 G6 LINKS pass; G3 rc 3 (fixed in `590ae943`); G4 2 failed,
      8128 passed, 148 skipped, 3477 s: the known N3 page test (fixed by wip/181-n3-gate) and the boundary below
- [x] G3 on `590ae943` with the live window present: PASS rc 0, 236.3 s (`g3-590.log`); push `train-181`
- [x] pushed `train-181` e1df0fad; merged `origin/wip/181-n3-gate` (aa84d311) clean, shell.html in sync: `39c3a9f9`
- [x] all gates on `39c3a9f9` (`gates5.log`): G3 start_notice refused (DJI Assistant 2 open on this PC: the scene
      read the real process list; fixed in `1a2a6ecc`, NEG OK with a faked DJIBrowser.exe listing); G4 1 failed,
      8159 passed, 148 skipped, 3520 s: the web360 boundary again (14.156 s), set from measurement below
- [x] all gates `--base origin/main` on `3b2e8796` (`gates6.log`): 7 run, 0 failed; G4 8160 passed, 148 skipped,
      3439.5 s; G6 3 notices, all signed off above; push `train-181`

## Lead sign-off (G6 notices)

G6 (`scripts/scan_injection.py`) prints a notice for a changed gate file and reads no sign-off; the lead's sign-off
is recorded here, as in `docs/wip/180-train-tests.md`.

- `scripts/gates.py` (`5293a8c4`): accepted by the lead 18.12.2026 (lead 39): G4's own limit 5400 s is the measured
  3352 s full-suite run on the lead's PC plus 60 %; the other gates stay at 900 s and CI's `--timeout 2700` is unchanged.
- `goggles-mods/dist-n3-video0/n3_video0_rx` (SHA-256 `ae4ce595…49eb`, matches the file) and its line in
  `scripts/reviewed-binaries.txt` (from wip/181-n3-gate): accepted by the lead 18.12.2026: rebuilt byte for byte from
  its source in `src/` with NDK r26b (`build.sh`); the lead signed the entry on the n3-gate branch.
- `tests/test_web360_fix20a.py` limit 20 s (`3b2e8796`): accepted by the lead 18.12.2026: set from the measured
  14.16 s under the full suite plus 40 %, NEG OK (a start that ignores stop takes 26.5 s and fails).

## Known boundary

- `tests/test_web360_fix20a.py::test_m1_stop_during_launch_leaves_no_browser`: load-sensitive boundary. Under the
  full suite on `23c8d709` the launch-stop took exactly 14.0 s against `assert took < 14.0`; alone it passes (1 passed,
  34 s). If it fails again in the final run: measure its real launch-stop time under full-suite load and set the
  limit from that with a margin, with a negative control; never loosen it blindly.
  Done after it failed again (14.156 s): measured alone 13.30, 13.44, 13.44, 13.11 s (probe plugin: nearly all in
  Browser.close, 2 PowerShell process lists ~3.2 s, 2 taskkill ~2.8 s; not load-made, this PC's close path), under
  the full suite 14.00 and 14.16 s. Limit 20 s (14.16 + 40 %), stop(timeout=60) so the limit decides, not the 15 s
  join. NEG OK: with the browser start ignoring stop (mutation) the stop took 26.5 s and the test failed.

## Cost notes

- Most turns: three course changes during one ~60 min gate run (a new merge, the flaky tests, the G3 guard); each
  forced a new full run. Cheaper: check for a live program window (`Global\ShramkoGogglesLink-1`) before the first
  gate run, and give a train its lane notes file at the start.
