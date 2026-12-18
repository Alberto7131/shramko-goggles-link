# Lane 181-n3-onebutton: N3 analog Try behind one start, as on a Goggles 3

Worktree `C:/dev/ggl-wt/181-n3-onebutton`, branch `wip/181-n3-onebutton`, base `origin/wip/181-n3-gate` (`aa84d311`).
Source: the analog lead's checklist in the GL dev-lead inbox (18.12, analog PR #219,
`docs/research/n3/N3-one-button-evidence-2026-12-18.md`). No goggles and no N3 on this PC: every goggles-side
step below is **not live-verified (needs an N3 owner on 01.00.0900, analog issue #73)**.

Safety order kept: firmware gate before any USB activity (B-063); no USB composition change; stop on INACTIVE /
Code 28 (unchanged `n3_adb.activate`); the old values kept on the PC + rollback + power-cycle recovery; never
firmware, bootloader, `/system`, `/vendor`.

## Status

- [x] **Item 1 - DJI Assistant 2 before the N3 activation: already done on 14.12 (2d7f0895)**, `main()` runs
      `assistant_gate` before every N3 mode. Coordinator round 2: not duplicated (a first-round re-check inside
      `n3_adb.run` was reverted to train-181's file). The one-button flag `--experimental-n3-analog` is in main()'s
      `goggles_modes_first`, and the window's `run_session` checks Assistant before any session kind. Test
      `tests/test_n3_onebutton.py::test_the_one_button_runs_behind_the_same_assistant_gate_as_every_n3_mode`
      (NEG OK on origin/train-181: 3 failed with the launcher swapped).
- [x] **Merged `origin/train-181` (6335de35, contains 7b68aef8)** into this branch, no conflicts.
- [x] **The window's one button (backend).** `gui/goggles.py` `GogglesApi.n3_analog(risk_ack, firmware)`: risk ack ->
      `onebutton_refusal` (1000+: `downgrade: true`, `help: true`, the downgrade text; nothing starts) -> the analog
      panel's checked package `gui/analog.py` `AnalogApi.n3_package()` (its own channel copy, `for_goggles('e3t_zv300',
      '29024')`, the temporary card, `PackageStore.prepare`) -> ONE `run_session('n3_analog', [--experimental-n3-analog,
      --n3-firmware=01.00.0900, --analog-package=FOLDER])`. Contract `gui/jsapi.py` + `SESSION_KINDS`, pinned in
      `tests/test_gui_contract.py`. `check_argv` now accepts `--analog-package=FOLDER` (the window test caught it).
      Tests `test_n3_onebutton.py::test_the_window_button_*`, `::test_the_panels_n3_package_*` (NEG OK: 6 + 1 failed).
- [x] **The Goggles 3 panel is unchanged.** `git diff origin/train-181 -- gui/analog.py gui/analog_runner.py`: 0 removed
      lines (only `n3_package` and two constants added). Pinned by `::test_the_goggles3_analog_panel_code_is_unchanged`
      (sha256 of the source of 12 G3 panel / runner steps, taken on train-181) and
      `::test_a_goggles3_try_still_gets_exactly_its_old_arguments`. These two pass on the old code by design (they
      pin, they do not add behaviour), so no negative control applies.
- [x] **Item 2 - one start: temp-root -> the analog package's Try.** `orchestrator/n3_onebutton.py` `run()`:
      preflight -> `n3_adb.run` (root channel, stock RNDIS) -> identity over the channel (`ro.build.product`
      e3t_zv300, incremental 29024) -> Keep check (`n3_analog_kept`) -> old adb values read and logged ->
      `setprop service.adb.root 1; setprop service.adb.tcp.port 5555; stop/start adbd` (no `sys.usb.config`, no
      `persist.*`) -> `adb connect 192.168.60.2:5555` -> the analog package's `try` -> on every end (also error,
      Ctrl+C) `end`, `adb disconnect`, old values back (adbd started again only if it ran), channel closed
      (`n3_adb.stop_and_revert`). Launcher flag `--experimental-n3-analog --n3-firmware=01.00.0900
      --analog-package=FOLDER` (`n3_analog_mode`); the analog verbs go through the analog panel runner's own
      `Runner.params` / `cli_args` (`--no-service-mode --accept-risk`, model e3t_zv300) in the hidden mode, as on
      a Goggles 3. Windows spec hiddenimports gains `n3_onebutton`; `docs/warnings.md` says what it changes.
      Tests `test_n3_onebutton.py::test_one_start_*`, `::test_the_rollback_*`, `::test_a_stop_during_the_try_*`,
      `::test_a_refusal_after_the_preflight_*`, `::test_no_adb_answer_*`, `::test_the_console_one_button_wires_*`.
      NEG OK on aa84d311 (collection error: the module does not exist there).
- [x] **Item 3 - firmware preflight.** `n3_firmware.onebutton_refusal`: 01.00.0900 only; 01.00.1000+ get
      `DOWNGRADE_TEXT` (a one-time downgrade to 0900 in DJI Assistant 2 is the user's own step; this program never
      changes the firmware; nothing changed). `gate_refusal` appends the same sentence for 1000+. The preflight
      runs before adb lookup and USB in `n3_analog_mode`. Tests `::test_the_one_button_preflight_allows_0900_only`,
      `::test_1000_and_newer_are_told_*`, `::test_a_1300_one_button_start_touches_nothing`. NEG OK on aa84d311
      (collection error: `onebutton_refusal` does not exist there).
- [x] **Item 4 - `zv300` stays `refused`** in `device_profiles` until an owner on 0900 confirms the picture
      (analog #73). Pinned by `::test_the_n3_profile_stays_refused_until_hardware_confirms`.

## What is left

1. **The visible button in `gui/ui/screens/goggles.html`.** The backend `api.goggles.n3_analog(ack, fw)` is done
   and contract-pinned; the N3 card needs a button next to `gg-n3stream` (same firmware picker `gg-n3fw`, its own
   risk box, `MINE` gains `n3_analog`) and its label + the refusal texts as i18n keys in all 14 languages, synced
   by `scripts/sync_shell_i18n.py`. Not done in this round (budget); the refusal texts are English for now.
   Also: the launcher runs the analog verbs with the runner's `params` / `cli_args` but not through
   `Runner.start` / `judge`, so the `models` entry's `writes` are not judged after the N3 Try yet.
2. **Live check on an N3 on 01.00.0900** (owner, #73): that adbd listens on 192.168.60.2:5555 after the setprops
   without any USB composition change, that Windows keeps the RNDIS adapter up through the adbd restart (B-063
   class), and that the rollback leaves `service.adb.tcp.port` / adbd as before.
3. The fw 11/13 d6 sweeps (`--experimental-n3-sweep`) stay behind the firmware gate (lane 181-n3 decision 1).

## Checks (round 2, on c81dc598)

- `tests/test_n3*.py tests/test_analog*.py tests/test_gui*.py tests/test_assistant*.py` (the N3 probe / sweep tests
  in `test_n3_adb.py` included): 2137 passed, 7 skipped.
- `scripts/gates.py --only G1,G2,G5,G6,LINKS --base origin/train-181`: 5 run, 0 failed.
- Negative controls vs origin/train-181 (`neg_control.py`): window button 6 failed, panel package 1 failed, launcher
  flag / preflight / wiring 3 failed: all NEG OK. Round 1 vs aa84d311: preflight and chain NEG OK by collection error
  (the new symbols did not exist there).

## Cost notes

- Round 1 + 2: the most turns went to reading the G3 analog panel (`gui/analog.py` `_spawn_checked`, `_adb_devices`,
  runner `params`/`cli_args`) to see that it only knows USB adb, and to the re-scope after the coordinator's message
  (item 1 already done in 2d7f0895). A line in `docs/agent-map.md` saying "assistant_gate covers every N3 mode in
  main()" and the analog panel's adb assumptions would have saved about eight turns.
