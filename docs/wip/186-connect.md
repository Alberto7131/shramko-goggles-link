# Lane 186-connect (train 1.8.5)

Branch `lane/186-connect` from origin/train-185 2be0bddc. One fix (B-084), its test and a negative control
(neg_control.py). Plain push of this branch only; no PR, nothing to main. No goggles, no launcher runs, no goggles lock.

## Status

- [x] B-084 (connect): the goggles answer `detect()` but not `enable()`'s service-mode handshake.
  `orchestrator/goggles_usb.py`: new `NoHandshake(RuntimeError)`, raised by `Goggles.enable()` only when a Goggles 3
  link (zv902) got no answer to the handshake or went away during it, and no link answered as another model, named a
  refused model, or failed the hand-over identity rule (`ask_every_open` with no zv902 code); every other end keeps the
  plain `RuntimeError` with the same words. `shramko_goggles_link.py` `reach_service_mode()`: catches it (by
  `getattr`, so fakes without it are unchanged), logs `no answer to the service-mode handshake (try n of 5)`, says the
  existing "connected but not answering yet ... Waiting" line on the first try (the window's switch_on hint), sleeps 2 s
  and runs the round again (reach_clock, reach_total, Stop, tinkerglass guard apply as for every round); the 5th
  (`NO_ANSWER_TRIES`) ends with `Fatal(NO_ANSWER_TEXT)`: switch the goggles off and on, a USB port on the PC itself
  (not a hub or the front panel). A Fatal goes through `gui/stream.py`'s `sl.Fatal` branch: the window's end text and
  `_problem_line` (report `problem` and `events`); the console says `Problem: ...`. `UsbBusy` in `enable()` still
  `continue`s with no count.
  Window texts: `gui/texts.py` `NO_ANSWER_TEXT` in `FORMS` as `py.texts.no_answer`, the key in all 14
  `gui/ui/i18n/*.json` (after `py.texts.service_mode_stop`), `gui/ui/shell.html`'s inline English table by
  `scripts/sync_shell_i18n.py`; `tests/test_window_texts_170.py` `FORM_KEYS` got it.
  Test `tests/test_b084_no_handshake.py` 12 passed; NEG OK on origin/train-185 with goggles_usb.py,
  shramko_goggles_link.py, gui/texts.py and en.json old (11 of 12 fail; the UsbBusy case passes on both by design)
  and NEG OK with only the launcher old (the 4 launcher/window/report tests fail, the 8 goggles_usb ones pass).
  NEEDS NATIVE CHECK: `py.texts.no_answer` in cs, de, fr, hu, id, it, nl, pl, pt-BR, ru, tr, uk, zh-Hans is a machine
  translation (13 of 14 languages; for the 1.8.5 release notes' known limits).
- [x] Related tests: the 164 test files that name reach_service_mode, goggles_usb, i18n, texts' tables, enable( or
  Fatal: 3292 passed, 12 skipped, 2 failed (both: shell.html's inline English lacked the new key); after the sync
  the two files plus test_gui_contract and the new test: 118 passed. The first run also caught
  `test_goggles3_hand_over` (an unproven hand-over device must stay a plain RuntimeError): fixed in goggles_usb
  before the commit, 150 passed with test_libusb0_device and test_window_texts_170.

## Not done / not verified

- Not live-checked: no goggles in this lane; the real timing of a round with a silent handshake (HS_MS 300 ms, 20 reads
  per link) is not measured, so 5 tries is roughly 30-60 s, an estimate.
- The Mac (`orchestrator/service_mode.py`, `mac-app/backend/gl_session.py`) and Linux reach loops still treat the
  error as before (a RuntimeError); the report was Windows/libusb0.
- `gui/stream.py`'s generic "Unexpected problem" branch still writes no `Problem:` line for other unexpected errors
  (left as before: out of this bug's scope).

## Cost notes

- 186-connect: most turns went to finding how window texts are keyed (texts.FORMS, 14 locales, shell.html's inline
  English via scripts/sync_shell_i18n.py, FORM_KEYS in test_window_texts_170) and to the 6-min related run that found
  the shell.html sync; an agent-map row "new window text: texts.py FORMS + 14 json + sync_shell_i18n.py + FORM_KEYS"
  would have saved about 5 turns and one long run.
