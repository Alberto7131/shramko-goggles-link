# Release 1.8.3 (train-183)

Worktree `C:/dev/ggl-wt/train-183`, branch `train-183` from origin/main 09f0629f (the 1.8.2 merge). Contents:
`lane/183-stopfix` head 3e00cc83 (adversary SHIP): 3b Stop after a reconnect, R1 honest stop result, 5c safe order
after Analog Try, small stop-path items, load-robust watchdog test. Facts from `docs/wip/183-stopfix.md`. No app,
launcher, goggles, adb or USB in this run.

## Status

- [x] 1. Worktree `train-183` from origin/main 09f0629f.
- [x] 2. `git merge --no-ff 3e00cc83` (merge 023387cf): clean, no conflicts.
- [x] 3. Version commit: `__version__ = '1.8.3'`; docs/STATUS.md (line 3, `## What 1.8.3 changes`, the three 1.8.2
  known problems moved to "Fixed in 1.8.3, pending live check"), README.md (status line, `## What 1.8.3 changes`),
  docs/i18n/README.ko.md status line, llms.txt (Version 1.8.3 line), AGENTS.md (current version + stop verdict rule),
  docs/releases/1.8.3.md, this file. Checks: test_start_notice 12 passed; `-k "version or status or readme or llms or agents or release or docs
  or links"` 290 passed, 5 skipped, 8893 deselected; `gates.py --only LINKS` PASS, 0 missing relative links.
- [x] 4. Push `train-183` (plain), draft PR #423.
- [ ] 5. CI on the head: `gates (windows-2022)` and `gates (ubuntu-24.04)` completed success.
- [ ] 6. Full gates under `C:/dev/.goggles-lock`: `gates.py` (G1-G6, LINKS), then `--only G1,G5,G6,LINKS --base
  origin/main`. G4 against 1.8.2: 9004 passed, 159 skipped.
- [ ] 7. G7: build_release.sh `--check-only`, real build, selfcheck, installer_inventory diff against build-7adef91.
- [ ] 8. Lock released, Status updated, pushed.

## Cost notes
