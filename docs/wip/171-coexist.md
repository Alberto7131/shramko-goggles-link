# Lane 171-coexist: the PC screen on goggles with the analog Permanent mode

Base: `b5b3a90` (NEG ref). Design: `docs/wip/train-plan/171-analog-coexist.md`. Read-only so far: no adb, no goggles,
nothing built or run.

## Status

- [x] Design rev 3: section 6 closed with the analog lead's answers A1-A9; rules L (lock owner line), T5 (picture
  live), R (`tgd status` only with a live session), E (never enforcing while tinkerglass is installed), P (O4 radio
  after `tgd stop`), Return policy (no C+ in 1.7.1); section 7 Code plan (stages C1, C2); "Rev 3" section. Commit `742674d`.
- [ ] Stage C1: detection, refusals with zero writes, SELinux ownership, watchdog rule, `--uninstall` (design section 7).
  NEG ref for C1: `f87cb7b`.
  - [x] C1a: `orchestrator/tg_coexist.py` (TG_STATE, parse_tg_state, analog_state, tg_status_ram rule R, decide,
    TgRefused, VENDOR_RW rule V, AnalogLock lock L with lock_path/pid_alive/other_live, TEXTS) and
    `tests/test_tg_coexist_detect.py` (C1 tests 1-5 module part, 13 shell part; 52 passed, NEG OK). Commit: see git log
    (`tg_coexist: detection module`).
    Choices (safer, plan left open): T1 unread, or a `/vendor/tinkerglass` folder without an executable tgd = B3;
    `tgd status` without a parseable `ram` = B3; a live T3 whose session fields cannot be confirmed (tgd=P not a live
    tgd, Q not a UI mapping /vendor/tinkerglass, or live only by the lock) = B3; mandatory reads (end marker, uptime,
    boot_id, SELinux with both readings agreeing, /proc/locks, `state/`, WD_PROC end) missing = B3 after B8/B2b;
    /proc/locks matched by inode only (no device), so a collision gives more refusals, never fewer; UI age assumes
    CLK_TCK 100 (not read live); lock: an owner line that cannot be read or matched, or a dead owner whose takeover
    loses a race = B6; `other_live()` is True for an unreadable or unmatched owner (no `kill_server` then);
    VENDOR_RW refuses when /vendor's inode or /proc/locks cannot be read.
  - [ ] C1b: dg3 `coexist_gate(adb, log)` in `deploy` after `vendor_gate` (C -> B0; B6 if T1 and lock not held;
    `SESSION['tg_installed']`, `SESSION['selinux_owner']`); `sgl.stream_rounds` catches `deploy.TgRefused` before
    `(RuntimeError, SystemExit)` -> Fatal (C1 test 14). Interim rule until C1c lands: `today_e` also refused (B3),
    so no T1 state writes anything before rule E exists in dg3 and wd.
  - [ ] C1c: rule E in dg3 (`_owed`, `restore_enforcing`, `_closed_watchdog_stop`, no restore file) and owner
    tinkerglass (`_adopt_permissive`/`selinux_permissive`/`take_guard`/`tmp_probe`); adopt line reworded for no T1;
    then open `today_e` (E2). C1 tests 6, 7, 12.
  - [ ] C1d: `foreign` UI class (`UI_STATE`, `ui_state`, `_stock_ok`, `restore_stock_ui`) and wd (`stock_glasses`,
    `restore_stock_ui` skip, rule E check `[ -e /vendor/tinkerglass ]` before the enforcing write), new wd hash in
    `SHA256SUMS.txt`. C1 tests 8, 10.
  - [ ] C1e: `uninstall` with owner tinkerglass (no watchdog, no SELinux step) and rule V in deploy's and uninstall's
    remount when T1. C1 tests 9, 13 (deploy/uninstall part).
  - [ ] C1f: sgl `main()` lock L (picture run and `--uninstall`, never `--scan-report`/`--selfcheck`/`--restore-usb`,
    freed after `stop_once`), `_analog_run_live()` on `LOCK.other_live()`, `gui/analog_runner.default_lock_path()` ->
    `tg_coexist.lock_path()`, refusal codes to texts in sgl and `gui/stream.py`. C1 tests 5 (sgl part), 11.
- [ ] Stage C2: handover, post-stop checks, return policy, user texts (design section 7).
- [ ] G8 coexist checklist (lead, goggles lock; design section 5).
- [x] Goggles-safety adversary round 2 on rev 3 (at `31362b9`, read-only): HOLD, 2 major (lock L scope and timing;
  later rounds: lock re-entry, B8 on our own watchdog, terminal refusals, no second `tgd stop`), 6 minor; rev 4 due.
- [x] Design rev 4: all 8 round-2 findings applied, none refuted (section "Adversary round 2"): lock L in `main()`
  before any adb/DUML, held to `stop_once`, never on `--scan-report`, CLI path order, re-entrant; kill-server rule;
  T1 decision order (B8 by watchdog hash, B2b by uptime, marker rule -> B4, liveness not file); T9, T10, rule V (B10);
  `TgRefused` never retried; due = `was_analog`; B6a/B6g, B7b, B9; rule S marks and 60 s bound; Code plan C1/C2 and
  tests updated. Commit `7c3ff4b`.

## Cost notes

- Rev 4 (design only): most turns went to re-checking the adversary's cites (sgl rounds and kill-server, the package's
  lock path in `_wt/analog-channel/release/v0.5.1`, tg install.c/session.c/entry.c); a lane note giving the real
  package path (not only the zip hash) would have saved ~2 reads.

- Adversary round 2: most turns went to locating tinkerglass' stop, boot-trigger and /vendor-lock code and the
  package's lock code; a lane note with those cites (session.c stop path, boot.rc, install.c:126, analog_cli.py:216-260)
  would have saved ~4 reads.

- Rev 3 (design only): most turns went to checking the C+ question across our code (sgl, dg3, wd, 1.3.2 notes) and
  re-checking tinkerglass cites the answers named; a lane note listing where our code touches adbd, sys.usb.config and
  the DUML service-mode command would have saved ~3 reads.
