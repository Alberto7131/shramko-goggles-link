# Release 1.8.5 (train-185)

Worktree `C:/dev/ggl-wt/train-185`, branch `train-185` from origin/main 690f4a3f (the 1.8.4 release merge, PR #424).
Contents: `lane/185-safety` head 82189326 (F1: a session never streams once its watchdog is known gone; the PC
restores its own SELinux byte only when no watchdog of this session is confirmed running; honest stop endings; the
flaky harness test fixed; adversary SHIP; facts in `docs/wip/185-safety.md`) and `lane/185-fixes` head c7c8c3bd
(B-082 one capture restart and the encoder log tail in the report; F2 an adb freeze goes to the reconnect loop; B-070
note text; gates LINKS; adversary SHIP, L1-L6 fixed; facts in `docs/wip/185-fixes.md`).
Template: `docs/wip/184-release.md` on origin/main. No launcher run against goggles in this run.

## Status

- [x] 1. Worktree `train-185` from origin/main 690f4a3f7d181d7583da2a74bbb236ec0a3d0752.
- [x] 2. `git merge --no-ff 82189326` (merge d98eb73a) and `git merge --no-ff c7c8c3bd` (merge dcaa9099): both clean,
  no conflicts; the two lanes share no file.
- [x] 3. Version commit: `__version__ = '1.8.5'`; README.md (status line, `## What 1.8.5 changes`, the 1.8.4 known
  problem points to 1.8.5), docs/i18n/README.ko.md status line, AGENTS.md (current version), llms.txt (Version 1.8.5
  line; the 1.8.4 line says fixed in 1.8.5), docs/STATUS.md (line 3, `## What 1.8.5 changes`), SECURITY.md and
  docs/warnings.md ("after 1.8.4" -> "since 1.8.5" on the lane's watchdog paragraph), docs/releases/1.8.4.md (the three
  known problems fixed here point to 1.8.5), docs/releases/1.8.5.md (fixes in plain words, the relaxed-mode fix as the
  program does it now, Not verified, known problems: watchdog checked once per session, `--uninstall`, carried ones).
  No latency ms numbers added (0 added lines with "ms"). Checks: test_start_notice 12 passed; `-k "version or status
  or readme or llms or agents or release or docs or links"` 314 passed, 6 skipped, 9030 deselected; test_bridge_back,
  test_g8r4_review, test_185_safety (read SECURITY.md / warnings.md) 65 passed; `gates.py --only LINKS` PASS, 0
  missing.
- [x] 4. Push `train-185` (plain), draft PR #426 "Release 1.8.5" (body: base, the two lanes with heads, merges and
  verdicts, the release commit, attribution line; no comment). CI poll: `C:/dev/ggl-wt/logs-185/ci_poll.sh` (`gh -R`,
  every 5 min, log `ci.log`, result `ci-result.txt`). Local chain: `C:/dev/ggl-wt/logs-185/chain.sh` (waits for the
  lock, full gates, base gates, G7 after CI green, inventory diff against build-f8b4511, each G4 failure rerun alone,
  releases only its own lock; summary `summary-<head>.txt`). Both run on the head of this commit; no commit in this
  worktree while the chain runs, so gates and build see the same head.
- [ ] 5. CI on both gates jobs.
- [ ] 6. Full local gates under the lock, base gates, reruns of failures alone.
- [ ] 7. G7 check-only, build, selfcheck, inventory diff against build-f8b4511.
- [ ] 8. Lock released, status updated.

## Notes

## Cost notes
