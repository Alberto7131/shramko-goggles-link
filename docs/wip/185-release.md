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
- [ ] 3. Version 1.8.5, docs/releases/1.8.5.md, version and docs tests, test_start_notice.
- [ ] 4. Plain push, draft PR "Release 1.8.5".
- [ ] 5. CI on both gates jobs.
- [ ] 6. Full local gates under the lock, base gates, reruns of failures alone.
- [ ] 7. G7 check-only, build, selfcheck, inventory diff against build-f8b4511.
- [ ] 8. Lock released, status updated.

## Notes

## Cost notes
