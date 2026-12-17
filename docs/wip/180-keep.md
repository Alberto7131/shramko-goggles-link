# Lane 180-keep: Keep (permanent install) is the default offer of the Analog FPV panel (T17-4, owner 17.12)

Owner's words (ТЗ 17.12, Т17-4): the analog panel offers the temporary version first; offer the permanent one right away,
in as few presses as possible, and keep the temporary one as a choice for people who are not sure yet.

## Plan

1. `gui/analog.py` `_choose_row`: row `ready` lists `install` first, and `install` is the primary whenever Keep is open
   (after the try_only filter); with Keep not allowed (offline, `install_allowed` false) Try stays the one offer.
2. `gui/ui/shell.html`: the Keep card first under "Your goggles" (consent, battery line, Install as `barbtn run`),
   the Try card second with class `anacard alt` (dashed border, muted title), its Start a plain button.
3. Texts: `analog.keep_t` "Keep it: install once, stays until you press Remove", `analog.try_t` "Not sure yet? Try it
   without installing: gone after power-off", in all 14 languages; inline English synced (`scripts/sync_shell_i18n.py`).
4. Tests: fixture `a2_rows.json` (ready: primary install), `test_analog_read.py` (keep_first), `test_analog_panel.py`
   (static order + gate test; headless Edge at 1100x680: Keep first, Install primary and whole in view unscrolled;
   the A2 run checks Keep first where both cards show). Harness `analog_panel_fake_api.js` records `order`, `inview`.
5. Unchanged on purpose: consent per card (Install sends `ana-keep-consent`), status checks, Remove, the PC-screen pause,
   the texts that Keep stays until Remove; nothing new goes to the goggles. No "bench only / never fly" text.

## Status

- [x] 1-4 code, texts, tests (commit 1)
- [ ] negative control, G1, G2, panel snapshot in `U:/Temp/goggles-video/180/keep/`
- [ ] vault: amendment 17.12 to the analog contract (13.12)

## Cost notes
