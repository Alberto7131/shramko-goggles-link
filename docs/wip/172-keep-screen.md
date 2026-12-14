# 172-keep-screen: PC screen with Analog FPV Keep installed; no dead end after a failed restore (1.7.2)

Branch `fix/172-ram-json` (worktree `C:/dev/ggl-wt/172-ram`), on top of ef25559 (rule R reads `tgd status` JSON).
Base for RESUME-FIRST: `ef25559`. Lead: lead 38. No push, no tag, no goggles (the lead runs G8).

## Why (owner, 14.12.2026, after trying 1.7.1 on two laptops)
Owner's words (Russian, translated): "I do not like at all that analog must be removed from the goggles to play a
simulator with the screen streamed to them. It must be: I install analog on the goggles and at any time I can connect
them as a monitor and fly my simulator or watch VR videos." And: "it tells me to press Check my goggles first, but
there is no such button, and I cannot remove it from the goggles" / "can't uninstall analog and can't use goggle link".

Facts from his reports (A-20261214-0018..0022, 1.7.1, Goggles 3 fw 01.00.1600):
- Try ran (picture clear), End ended `not_restored`, later `error`; the panel then said "Press Check my goggles first."
  (`analog.code.not_checked`) with no Check button; the PC screen stayed blocked (`after_try` gate).
- Cause in code: `choose_row` (gui/analog.py ~491) gives the `not_restored` row only `retry_restore` + `report`;
  `retry_restore()` -> `_act()` refuses `not_checked` whenever `self._read` is not ok. The read is dropped by a new
  window (fresh panel), by `_choose()` (another row picked on the Goggles screen), by a `changed` refusal. The
  `not_restored` fact is saved in panel-state.json, so the dead end survives a restart and a power cycle.
- Keep + PC screen: `pc_screen_gate()` -> `keep_gate()` returns 'keep' -> ANALOG_KEEP_TEXT ("press Remove ..."), on
  purpose in 1.7.1 (comment at gui/analog.py ~1566: "until coexist rule B or C is built and tested"). The coexist path C
  exists in the launcher (orchestrator/tg_coexist.py `decide` -> 'C', `handover`: P1 question, then `tgd stop`, the
  analog paused until power-off), used by `--cli --pause-analog`; the window answers P1 with no
  (`WindowHooks.ask_pause`, gui/stream.py ~1020, `no_dialog` -> refusal P1_win). Rule R was broken (fixed in ef25559).

## Tasks
1. Dead end after a failed restore (gui/analog.py):
   a. `retry_restore()`: when there is no ok read, run the Check first on the chosen row (same as the page's
      `check(name)`), then, if the read is ok and the restore is still needed, act; if that Check's read cleared the
      fact (item b), return ok with the snapshot (nothing more to do).
   b. A stock read (the `_note_stock` conditions: known bus key, state not_installed, stock_now true, nothing in memory)
      also clears `not_restored` and `restore_verb`.
   c. The `not_restored` row offers `check` as a visible action too (primary stays `retry_restore`), so a person is
      never told to press a button the row does not show. Check every other row whose texts tell the person to press
      Check my goggles (grep `press Check` / `Check my goggles` in gui/ui/i18n/en.json `analog.row.*` and
      `analog.code.*`): each must show the Check button in that state, or its text must not ask for it. List what you
      changed in Status.
2. Keep + PC screen from the window (owner's requirement above). The design stays: the PC screen pauses Analog FPV
   until the next power-off, after the person's yes to P1 (tg_coexist TEXTS['P1']); radio-safety refusals B1, B1_on,
   B1_o4, B2, B2b, B4, B7, B7b stay as they are (no `tgd stop` while the analog picture runs: the O4 radio can stay in
   reset until power-off).
   a. The window gets the P1 question: when a Start of the PC screen (Home and the other Start buttons that run a
      Goggles 3 session) would hit the 'keep' gate, the page shows the P1 text with Continue / Cancel instead of the
      Remove text; Continue starts again with the person's consent; `WindowHooks.ask_pause` returns True only with that
      consent for this one start (logged), else stays as today (no dialog -> P1_win). Reuse the existing consent
      pattern of the window (the bridge risk box / `risk_ack`, the N3 report consent) instead of a new mechanism.
   b. `pc_screen_gate`: 'keep' no longer refuses a start that carries the consent; without consent it returns a code
      the page turns into the P1 question (not the Remove text). 'after_try', 'power_cycle', 'analog_busy' unchanged.
   c. The P1 question text and any new window text: English in the code, i18n keys for every language file in
      gui/ui/i18n (follow tests/test_i18n_all_keys.py; a translation you cannot write well: say so in Status, use the
      English text as the existing tests allow).
   d. The console path (`--cli --pause-analog`) unchanged.
3. Tests for 1 and 2 (fake panel/runner/adb, as the existing tests/test_analog_*.py and tests/test_gui_*.py do), each
   with a negative control on ef25559 (`neg_control.py`). Then `python scripts/gates.py` G1-G6 from this worktree's
   environment (`C:/dev/ggl-wt/ENV.md`).

Rules: device-safety rules of docs/wip/train-plan/00-common.md; never run the launcher or the window "to check
arguments"; no adb, no goggles. Files you may change: gui/analog.py, gui/stream.py, gui/jsapi.py, gui/home.py,
gui/ui/** (pages, i18n), tests/**, this file. Anything else: write a request in Status.

## Status
- [ ] 1a retry_restore checks first
- [ ] 1b stock read clears not_restored
- [ ] 1c Check visible where a text asks for it
- [ ] 2a-2d P1 question in the window, keep gate with consent
- [ ] 3 tests + NEG + gates G1-G6

## Cost notes
