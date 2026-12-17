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

- [ ] full pytest before on 76b8cf4 (`U:/Temp/goggles-video/main-pc/pytest-train-180-76b8cf4.log`)
- [x] 2 DCO job + `tests/test_ci_dco.py` (5 tests, run the step's script on a temp repo); CONTRIBUTING sentence
- [x] 4 plan note
- [ ] merge origin/main (brings the selfcheck tests)
- [ ] 1 conftest fixture, selfcheck stand-in
- [ ] 3 merge #389
- [ ] full pytest after, gates

## Cost notes
