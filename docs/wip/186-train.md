# Release 1.8.6 (train-186)

Worktree `C:/dev/ggl-wt/train-186`, branch `train-186` from origin/main e32c4fe1 (the 1.8.5 release merge, PR #426).
Contents: `lane/186-queue-freeze` head 6b649f23 (the picture freezes of Goggles 3; adversary SHIP; facts in
`docs/wip/186-queue-freeze.md`), and later `lane/186-bridge-x264` (the processor as the last encoder on Integra and
Goggles 2), which its author still finishes. Template: `docs/wip/185-release.md`. No goggles, USB, adb, launcher, build or
gates in this run.

## Status

- [x] 1. Worktree and branch; `git merge --no-ff 6b649f23` (merge f762109c), no conflicts. Tests of the files it touches:
  `test_186_queue_freeze` 115 passed, `test_b006_low_fps_182` + `test_launcher_passes_tuning` + `test_native_sender`
  51 passed (30 subtests). Before that 2 of the 115 failed on this PC's default Python 3.11, on the lane's own head too,
  and passed on 3.13: the test counted on a clock finer than 15.6 ms. The program is not touched, the test no longer
  depends on the clock's step or on how quick the simulated encoder starts (3.11 and 3.13 pass, NEG OK on c1ffce3d).
  Why it matters: the release chain runs the gates with the default `python`, which is 3.11.
- [x] 2. The old wording about the freezes ("a gap in the screen capture, cause unknown") now says what PR #426 says: the
  sending queue can drop pictures that arrive in a bunch, 1.8.4 has the same queue. Places: docs/releases/1.8.5.md,
  docs/STATUS.md, llms.txt, docs/wip/185-g8.md section 6. S2 to S4 ticked in docs/wip/185-release.md.
- [x] 3. CONTRIBUTORS.md: jonkers71 #412, #413, #414 as three lines of kind `help` under "Testing and reports" (documents,
  as #411 was entered), merge day 2026-12-21; `build_feed.py` wrote the snapshot (still 75 people, 65,818 bytes),
  `--check` up to date.
- [ ] 4. Leftovers of the 1.8.5 reviews.
- [ ] 5. Version 1.8.6 and the draft of the release notes.
- [ ] 6. Plan of the live check, `docs/wip/186-g8.md`.
- [ ] 7. Merge `lane/186-bridge-x264` when it is ready, fill the places marked `LANE 186-bridge-x264`.
- [ ] 8. Gates, CI, build, live check, release: the lead.

## Cost notes
