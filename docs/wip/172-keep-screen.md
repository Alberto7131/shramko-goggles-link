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
- [x] 1a retry_restore checks first (`AnalogApi.retry_restore`: no ok read -> `check(self._chosen)`; a Check that
      cannot read answers `not_read:<why>`, a refused Check its own code; a stock read that cleared the fact -> ok,
      nothing run; else the restore on that read)
- [x] 1b stock read clears not_restored (`_note_stock`: not_restored=False, restore_verb=None, same conditions)
- [x] 1c Check visible where a text asks for it. `choose_row` adds `check` to the actions of rows `CHECK_ROWS`
      (newly: not_restored, lock_held, removed, firmware_changed; adb_other, goggles3, dji_assistant, not_read had it)
      and of any row while the answer's code or the last code asks for Check (`asks_check`: every code except
      `NO_CHECK_CODES` and the row-says codes = shell.html ANA_ROW_SAYS; analog.code.other/usb ask too). Refusals go
      through `_fail(code)` so their snapshot knows the code (e.g. `not_checked` from Remove/Clean up/Boot now comes
      with Check). Both lists pinned against en.json by tests/test_analog_dead_end_172.py.
- [x] 2a-2d P1 question in the window, keep gate with consent. `Session.run_session`: kinds picture/web360/play360
      hitting 'keep' answer `analog_pause` with `ANALOG_PAUSE_TEXT` (= tg_coexist TEXTS['P1'], pinned); shell.html
      `analogPause` (next to the DJI Assistant question, in `ggl.act`, so every Start button) asks it with
      Continue/Cancel; Continue -> new contract method `home.pause_analog(consent)` -> `Session.allow_pause` (one start,
      within 120 s, used up by the next run_session whatever answers it) -> the same start again. The session thread runs
      under `analog.pause_consent`, so the launcher's own gate in main() lets the Keep fact through; `ask_pause` returns
      True only with `events.pause_ok` (logged), else no + no_dialog (P1_win) as before. keep_gate(pause_ok): unreadable
      facts, try_up, power-cycle facts still refuse. Console unchanged (no thread consent). i18n: py.stream.analog_pause,
      shell.pause_analog_{title,yes,no,left} in en + fr hu pl ru tr uk zh-Hans (my translations); community files
      (cs de id it nl pt-BR) fall back to English. Existing tests changed to the new behaviour: test_stream_gate_order
      (keep -> analog_pause), test_analog_wiring (no Remove text), test_gui_contract (pause_analog).
- [x] 3 tests + NEG + gates G1-G6. New: tests/test_analog_dead_end_172.py (55), tests/test_gui_keep_screen_172.py (11).
      NEG on ef25559: dead_end 20 failed / 35 passed (the passing ones are A2 rows that ask nothing), keep_screen 10
      failed / 1 passed: NEG OK both. Gates on 4b92bdb (log U:/Temp/goggles-video/main-pc/gates-172-keep-screen.log,
      with SHRAMKO_GOGGLES_BRIDGE of this worktree): 7 of 7 PASS, G4 7246 passed, 56 skipped (41 min).
      `skips_vs_base.sh` could not parse that log ("0 pytest summary lines"): skip reasons not compared.
- [x] Lead 38 item 5 (device safety): `restore_needed(verb, read)` (end: temporary_until_power_off or our leftovers;
      remove: INSTALLED, firmware_changed or our leftovers; boot-off: on_at_power_on); `retry_restore` runs the verb only
      then, else clears not_restored + restore_verb (other facts stay) and answers ok; Check first also when the read is
      older than the not_restored fact (`_read_seq <= _nr_seq`, `_mark_read()` in check and `_absorb`).
- [x] Lead 38 item 7: `stop()` with nothing in the runner -> `_stop_left_try()`: no ok read or older than
      READ_FRESH_S (60 s) -> Check first (`_check_first`); `try_left_up(read)` (ok, ours, temporary_until_power_off or
      leftovers) -> `_act('end')` (all write-verb gates); else nothing_runs (its row shows Check, 1c).
      Tests tests/test_analog_restore_needed_172.py (60): NEG on ef25559 59 failed / 1 passed (the passing one: a
      foreign Temporary is never ended, true on old code too) = NEG OK. All tests/test_analog_*.py + touched window
      tests: 586 passed. Gates NOT re-run after items 5 and 7.

Left for the next worker, in the lead's order (8, 1, 2, 6), then gates G1-G6 again (G4 takes ~41 min: commit first):
- [x] Item 8 as CHANGED by the lead (analog lead: in v0.5.4 only install/try/resume refuse not_ours; end, remove,
      boot-off never check ours; no owning-package field -> NO probe, NO owner search). gui/analog.py: `cli_ours(fin)`
      -> read fields `ours_pkg`, `ours_reason` (top level or result; None when left out); read['ours'] = gl- label OR
      'older_ours' (so item 7 Stop and item 5 restore still act on an earlier version's Try/leftovers/install);
      'other_tinkerglass' -> read['foreign'] (foreign row) and the write gate's status refuses every verb `foreign`;
      `older_version_on(read)` (ours_pkg False + older_ours): `_act` refuses try/install with `not_ours` before
      anything is sent, the write gate's fresh status does too; new row `older_ours` (primary Remove, no Start/Install;
      the Temporary keeps 'running'/Stop, Keep keeps the installed/update rows, Update = remove then install stays);
      `not_ours` in NO_CHECK_CODES; a CLI `not_ours` answer: try/install = refused (facts put back whatever the exit
      code), a restore verb = never the not_restored row (state error, a refused remove clears `unfinished`);
      `_absorb` takes ours words from a verb's read-back, a restored end/remove without them drops 'older_ours'.
      i18n `analog.row.older_ours`, `analog.code.not_ours` in en + fr hu pl ru tr uk zh-Hans (my drafts).
      The panel has no `resume` verb (VERBS): nothing to gate there. Test tests/test_analog_older_ours_172.py (27).
- [ ] Item 1 (P1_win in the window = main case: Keep put on by another laptop). Design worked out, not coded: in
      gui/stream.py `WindowHooks.ask_pause` without consent also sets `self.events.end_code = ANALOG_PAUSE_CODE`; in
      `Session._ended`, when `events.end_code == ANALOG_PAUSE_CODE`: end text = ANALOG_PAUSE_TEXT (never the P1_win
      --cli text; `end_extra` already turns end_code into the session_end/status `code`), consider clean=True (no red
      Problem pill, no lastError), and remember `self._pause_redo = (kind, list(self.last_options))` (cleared at the top
      of every run_session). `Session.allow_pause(True)` with a redo: arm the yes, release the lock, then
      `run_session(*redo)` and return `dict(result, armed=True, restarted=True)` (the second start's ask_pause answers
      True through events.pause_ok); without a redo: arm only (the run_session-refusal path, page calls again()). shell.html:
      a second `ggl.on('session_end', p => ...)` next to the one at ~line 838: `p.code === 'analog_pause'` -> askUser
      (same keys as analogPause) -> `api.home.pause_analog(yes === true)`; Cancel -> `barMsg(ggl.t('shell.pause_analog_left'))`;
      a failed restart -> barMsg(c.error.text). Also refuse `--pause-analog` inside window session options in
      run_session (the window asks itself). Test (lead): fake core with no Keep fact whose run() calls ask_pause and
      returns (1, tg_coexist.TEXTS['P1_win']) when it says no -> session_end code analog_pause, text without "--cli" ->
      HomeApi.pause_analog(True) restarts with the same kind/options -> second ask_pause True. Docs in jsapi
      HomeApi.pause_analog to mention the restart.
- [ ] Item 2 (console): allowed file shramko_goggles_link.py, gate check only. Plan: `analog_gate(bus=None,
      pause_ok=False)` -> `analog.pc_screen_gate(bus, pause_ok=True)` when pause_ok else the old call; a small
      `start_gate(argv)` (bus from --goggles, pause_ok = PAUSE_ANALOG_FLAG in argv) used at the call site ~line 2181
      ("review 7f: the PC screen never starts beside analog"). Test start_gate with a panel-state.json Keep fact
      (ACTIVE None, `ar.default_base` and `ar.journal_live` patched as in test_the_console_gate_never_sees_a_window_yes):
      with the flag None, without 'keep'; try_up/power-cycle still refuse. Never run the launcher.
- [ ] Item 6 (e3t Goggles 3 by charger boot shown as other_dji): lead's message: `usb_census` marks g3 only by bus
      name zv902 or the tinkerglass layout; the one DJI device on USB (or the chosen row) matching
      orchestrator/device_profiles.asks_model (e3t name, shared layout, no other DJI device) becomes a Goggles 3
      candidate; Check's `_reach_chosen` (pinned bus name) goes through the same identity request as the stream path
      (goggles_usb asks path), the e3t_zv902 model gate stays; zv900/zv901 -> refused with a clear text (analog is for
      Goggles 3 only), nothing else sent; before Check the row text says the model is read on Check (new i18n key, en
      + 7). Nothing sent before Check. Tests: e3t census -> candidate; identity zv902 -> read goes on; zv900 -> refused,
      no adb/DUML after the identity; two DJI devices with one e3t -> not a candidate. NEG on ef25559.

Requests to the lead (worker 2, items 8 and 6):
- After merging: run `python scripts/sync_shell_i18n.py` (en.json got new analog.* keys; shell.html carries an inline
  copy, not my file). Until then tests/test_gui_i18n.py::test_inline_english_table_equals_en_json fails in this
  worktree (the only failure of the analog + i18n run).

For the lead (decisions, not done here):
- Contract change: new JS method `home.pause_analog(consent)` (gui/jsapi.py HomeApi, tests/test_gui_contract.py).
- P1 in English says "Analog FPV (Permanent)"; the window calls that mode Keep. Kept the P1 words as the plan says.
- Goggles with Permanent this PC's panel never saw (no Keep fact): deploy still asks P1 through ask_pause, the window
  answers no, the person gets P1_win, whose text says "The window cannot pause it yet ... --cli --pause-analog"
  (orchestrator/tg_coexist.py, not my file). Needs either a P1_win text change or a session_end code the page turns
  into the P1 question + restart.
- 1b clears not_restored on a stock read of any goggles with a known key (the fact is PC-wide, not per goggles); the
  per-goggles Keep / power-cycle facts of the goggles that failed still hold the PC screen.
- Console: `--cli --pause-analog` still meets the panel's 'keep' gate before deploy (2d: unchanged).

## Cost notes
- 172 worker 1: most turns went to finding where the window's start, the launcher's own gate and the page's question
  live (stream.py, shramko_goggles_link.analog_gate, shell.html assistantOpen) and to four lead items arriving
  mid-stage; G4 alone is 41 min. Cheaper: a map row for "PC screen gate: window run_session -> launcher analog_gate ->
  gui/analog.pc_screen_gate" and lead items batched before the worker starts.
