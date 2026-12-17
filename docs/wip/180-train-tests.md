# Lane 180-train-tests: hermetic tests, DCO in CI, #389, analog plan note (train-180, lead 39, 17.12.2026)

Branch `train-180`, worktree `C:/dev/ggl-wt/train-180`, start head `76b8cf4`. Nothing pushed, nothing written on GitHub.

## Plan

1. Tests do not depend on this PC: the analog panel state (`%LOCALAPPDATA%\ShramkoGogglesLink\analog\panel-state.json`,
   read by `gui/analog_runner.default_base()` and `deploy_goggles3.analog_seen()`) and the registry stand-in of
   `tests/test_selfcheck_env_lines.py` (on main since #319; train-180 had no merge of main after it).
2. DCO job in `.github/workflows/ci.yml` (pull_request only, contents: read, checkout pinned by SHA), CONTRIBUTING line.
3. #389 (underspirit, Web360 mouse drag, flag off by default) merged as is.
4. `docs/wip/train-plan/171-analog-panel.md`: "Try first" superseded by T17-4 (Keep first).

## Status

- [x] full pytest before on 76b8cf4: 118 failed, 7360 passed, 130 skipped, 44 min
      (`U:/Temp/goggles-video/main-pc/pytest-train-180-76b8cf4.log`); all in launcher/window session tests
      (test_gui_clean_stop 21, exit_waits 11, launcher_passes_tuning 6, ...): the Keep gate from the owner's
      panel-state.json
- [x] 2 DCO job + `tests/test_ci_dco.py` (6 tests: job shape, run the step's script on a temp repo); NEG OK (6 failed
      on 76b8cf4 ci.yml + CONTRIBUTING); CONTRIBUTING sentence (DCO was already there under "License of contributions")
- [x] 2b lead's addition: `concurrency` (workflow + PR number or ref, cancel-in-progress) and `push` on main only in
      ci.yml (own commit c9a1541: 96f9c8e was committed before the request, no amend)
- [x] 4 plan note
- [x] merge origin/main a908d8a (616bed8; brings #319 and its `tests/test_selfcheck_env_lines.py`)
- [x] 1 conftest `_program_data_in_tmp` (per-test %LOCALAPPDATA%, %APPDATA% via tmp_path_factory.mktemp); NEG OK on
      the 7 window session files (55 failed with the old conftest, 80 passed with the new); selfcheck stand-in whole
      (OpenKeyEx, OSError for any other name, platform.platform pinned): 3 failed before, 10 passed after
- [x] 3 merge #389 (b4f4a1b, author underspirit kept; conflict only in shell.html inline i18n-en, re-synced from
      en.json); flag off by default (`--web360-drag` default None, window box unticked, Alt+M in the tab);
      web360 + spec + contract + i18n tests: 835 passed, 3 failed: 2 from the fixture's folders inside tmp_path
      (fixed in 204a6db), 1 only from the temp worktree's name containing "tests" (test_web360_lat walk filter)
- [x] gates `--only G1,G2,G5,G6,LINKS` on 204a6db: 5 run, 0 failed, exit 0; G6 notice: ci.yml is an
      agent-steering file, needs the lead's sign-off (`U:/Temp/goggles-video/main-pc/gates-train-180-204a6db.log`)
- [x] full pytest after on 204a6db: 1 failed, 7687 passed, 140 skipped, 48 min
      (`U:/Temp/goggles-video/main-pc/pytest-train-180-204a6db.log`). The one left:
      `test_web360_fixd9_player_error.py::test_page_that_stops_answering_said_once`, a 16 s wait on a headless
      browser page at the loaded end of the run; alone it passed 3 of 3 (33-35 s each): timing under load, not state
      of this PC. Not verified: Linux and macOS CI with the new fixture (LOCALAPPDATA/APPDATA set on every OS).

## Cost notes
- 17.12 lane 180-train-tests: most turns went to waiting on two 45-min full pytest runs in 3-min polls (the 92-100 % web360 browser tail takes ~20 min) and to a temp worktree whose name held "tests" (a walk filter in test_web360_lat); cheaper: one full run after all merges instead of before and after, the before count from the last nightly log, and a worktree name without "tests".
