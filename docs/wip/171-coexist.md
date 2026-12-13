# Lane 171-coexist: the PC screen on goggles with the analog Permanent mode

Base: `b5b3a90` (NEG ref). Design: `docs/wip/train-plan/171-analog-coexist.md`. Read-only so far: no adb, no goggles,
nothing built or run.

## Status

- [x] Design rev 3: section 6 closed with the analog lead's answers A1-A9; rules L (lock owner line), T5 (picture
  live), R (`tgd status` only with a live session), E (never enforcing while tinkerglass is installed), P (O4 radio
  after `tgd stop`), Return policy (no C+ in 1.7.1); section 7 Code plan (stages C1, C2); "Rev 3" section. Commit `742674d`.
- [ ] Stage C1: detection, refusals with zero writes, SELinux ownership, watchdog rule, `--uninstall` (design section 7).
- [ ] Stage C2: handover, post-stop checks, return policy, user texts (design section 7).
- [ ] G8 coexist checklist (lead, goggles lock; design section 5).
- [x] Goggles-safety adversary round 2 on rev 3 (at `31362b9`, read-only): HOLD, 2 major (lock L scope and timing;
  later rounds: lock re-entry, B8 on our own watchdog, terminal refusals, no second `tgd stop`), 6 minor; rev 4 due.

## Cost notes

- Adversary round 2: most turns went to locating tinkerglass' stop, boot-trigger and /vendor-lock code and the
  package's lock code; a lane note with those cites (session.c stop path, boot.rc, install.c:126, analog_cli.py:216-260)
  would have saved ~4 reads.

- Rev 3 (design only): most turns went to checking the C+ question across our code (sgl, dg3, wd, 1.3.2 notes) and
  re-checking tinkerglass cites the answers named; a lane note listing where our code touches adbd, sys.usb.config and
  the DUML service-mode command would have saved ~3 reads.
