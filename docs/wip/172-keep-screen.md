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
- [ ] Item 8 (analog v0.5.4, `older_ours`): the lead's message, verbatim points (a)-(e): keep the CLI's `ours` and
      `ours_reason` from the status result (fin or fin['result']) in the read (today `_read_goggles` computes `ours`
      from the label prefix, gui/analog.py ~line 1063 `r['ours'] = ...LABEL_PREFIX`); `older_ours` -> the way-out verbs
      (end, remove, boot-off, and `_stop_left_try`) use the package that owns the install: `_packages.installed()`
      records of this device first (same key first, newest first, like the fallback in `_installed_writes`/`_maintenance`),
      then a read-only `status` with each other channel version for this firmware (newest first, each downloaded once,
      stop at the first ours=true); one swappable probe function; remember the owning offer for the session; the row
      names the version on the goggles (new i18n key, en + fr hu pl ru tr uk zh-Hans as draft); none owns it:
      Temporary -> text "switching the goggles off and on ends it", Permanent -> "Remove needs the version that installed
      it" + Report, no verb sent; `other_tinkerglass` -> the existing 'foreign' row; a `not_ours` code never asks for
      Check in a loop (add to NO_CHECK_CODES with its own text, row from the cases above); install/try keep the chosen
      offer, their not_ours text says to remove the older version first. Note: `try_left_up` and `restore_needed` use
      `ours`, so (a) changes what they see. Tests with fake status results per case + NEG on ef25559.
- [x] Item 1 (P1_win in the window = main case: Keep put on by another laptop), worker 172-b, branch fix/172-b.
      gui/stream.py: `WindowHooks.ask_pause` without the yes marks `events.end_code = ANALOG_PAUSE_CODE` (only kinds
      PAUSE_KINDS); `Session._ended` turns that end into clean=True, text ANALOG_PAUSE_TEXT (never P1_win/--cli), no
      'error' status, session_end/status `code` 'analog_pause', and keeps `_pause_redo = (kind, last_options)` when the
      start answered ok (checks passed or the page has its answer); an end before that answer is answered by
      run_session itself as fail('analog_pause') (one question, no code on session_end, page analogPause + again()).
      `allow_pause(True)` with a redo arms the yes and runs `run_session(*redo)` -> its result + armed, restarted;
      Cancel, any new run_session and a Stop (`_stop` drops the code) forget it. run_session refuses `--pause-analog`
      (and `--pause-analog=`) in window options and drops an armed yes. shell.html: second `ggl.on('session_end')`
      next to the lastError one: code 'analog_pause' -> askUser (analogPause's keys) -> `api.home.pause_analog(yes ===
      true)`; Cancel -> barMsg(shell.pause_analog_left); failed restart -> barMsg(c.error.text). No new i18n key.
      jsapi: EVENTS session_end documents `code`; HomeApi.pause_analog documents the restart.
      Test tests/test_gui_p1_restart_172b.py (13, fake core: P1 no -> (1, TEXTS['P1_win'])): NEG on ef25559 13 failed
      = NEG OK (on d38bfaf 12 failed / 1 passed: the uninstall kind keeps today's end, true before too).
- [x] Item 2 (console), worker 172-b: shramko_goggles_link.py `analog_gate(bus=None, pause_ok=False)` (only a True
      yes -> `pc_screen_gate(bus, pause_ok=True)`) and `start_gate(argv)` (bus from --goggles, yes = PAUSE_ANALOG_FLAG
      in argv), used at the review 7f call site in main(). Console 'keep' text without the flag unchanged.
      Test tests/test_console_pause_gate_172b.py (4, panel-state.json Keep fact, ACTIVE None): flag -> None, no flag ->
      'keep', try_up -> after_try, power-cycle -> power_cycle, unreadable -> analog_busy. NEG on ef25559 4 failed = OK.
      Run (one command): tests/test_stream*, test_gui_* (incl. contract, keep_screen_172, p1_restart_172b),
      test_analog_wiring*, the new console test, test_analog_keep_per_goggles, test_goggles3_hand_over,
      test_bridge_goggles2: 1116 passed, 6 skipped. Gates not run (lead).
      Follow-up (lead 38): console ANALOG_GATE_TEXTS['keep'] (no flag) now names the way forward ("run the same
      command again with --pause-analog: Analog FPV pauses until you switch the goggles off, then comes back by
      itself"), no Remove; after_try/power_cycle texts unchanged. Test test_the_keep_refusal_names_the_way_forward_not_
      remove (5 in the file pass); NEG on ef25559 1 failed = OK. tests/test_analog_texts_1412b.py pinned the old console
      words: its keep line now checks the flag and no Remove (10 passed with the new file). Still saying "PC screen does not work / press Remove"
      (not changed): gui/stream.py ANALOG_KEEP_TEXT = py.stream.analog_keep (en + 14 language files, pinned by
      tests/test_analog_texts_1412b.py), now reached only by non-PC-screen kinds (bridge, uninstall, restore_usb,
      n3_report) because PAUSE_KINDS answer analog_pause; gui/analog.py: none found (grep "press Remove", "does not
      work with it yet", analog_keep); shell.html analog.keep_fw "press Remove here first" is the firmware-update
      advice, correct as is; docs/releases/1.7.1.md lines 45, 49 describe 1.7.1 (history).
- [ ] Item 6 (e3t Goggles 3 by charger boot shown as other_dji): lead's message: `usb_census` marks g3 only by bus
      name zv902 or the tinkerglass layout; the one DJI device on USB (or the chosen row) matching
      orchestrator/device_profiles.asks_model (e3t name, shared layout, no other DJI device) becomes a Goggles 3
      candidate; Check's `_reach_chosen` (pinned bus name) goes through the same identity request as the stream path
      (goggles_usb asks path), the e3t_zv902 model gate stays; zv900/zv901 -> refused with a clear text (analog is for
      Goggles 3 only), nothing else sent; before Check the row text says the model is read on Check (new i18n key, en
      + 7). Nothing sent before Check. Tests: e3t census -> candidate; identity zv902 -> read goes on; zv900 -> refused,
      no adb/DUML after the identity; two DJI devices with one e3t -> not a candidate. NEG on ef25559.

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
- 172 worker b (items 1, 2): most turns went to reading the session start/end paths in stream.py and one timing
  fix (a fake core ends before run_session answers: decide by checks-passed, not by who takes the lock first).
  Cheaper: the Status design already named every function; a map row for the session end path would save two reads.
- 172 worker b follow-up: one extra turn because test_analog_texts_1412b pinned the old console words; grep tests for
  the exact old sentence before changing a user text.
