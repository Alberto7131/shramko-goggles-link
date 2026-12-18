# Lane 181-n3 / bug B-063: the N3 firmware gate and the end of the USB-composition switch

Worktree: `C:/dev/ggl-wt/181-n3`, branch `wip/181-n3-gate`, based on `origin/train-181`.
Code + unit tests + docs. No goggles on this PC: every goggles-path change is **not live-verified
(needs an N3 tester)**. All N3 behaviour stays behind `--experimental-n3-*`.

Bug: N3 firmware `01.00.1100`, Windows 10, Goggles Link 1.8.0, experimental N3 connection ->
Device Manager Code 28 on the RNDIS adapter and two blue screens in `usb80236.sys` / `RNDISMP6.sys`.
Research read first: `lead-reports/review-39/n3-g2-working-code.md` (in the Obsidian vault).

## Status

- [x] **Decision 1 - firmware gate before ANY USB activity.** `orchestrator/n3_firmware.py`:
      `allowed_firmwares()` / `is_allowed()` / `gate_refusal(fw)` allow only `01.00.0900` and
      `01.00.0400` (the two `picture` verdicts, so gate and evidence table never drift). Every other
      firmware, unknown and empty included, is refused with a plain ASCII text that says it crashed
      Windows on 1100 (B-063) and links `docs/n3-firmware.md`. Wired into `n3_adb.run` / `run_sweep`
      before `refuse_usb` / `open_link`, into `n3_stream_mode` before `in_adb_composition`'s libusb
      open. The number comes from the user: console `--n3-firmware=NUMBER` (launcher
      `n3_firmware_arg`, `check_argv` accepts it), window firmware pick (see "what is left").
      Passive read from USB descriptors is not reliable for the N3 firmware, so the user tells us.
      Tests: `tests/test_n3_firmware.py::test_gate_*`, `tests/test_n3_adb.py::test_blocked_firmware_refused_before_any_usb`,
      `::test_no_firmware_number_is_refused_before_any_usb`, `::test_allowed_firmware_reaches_the_port`,
      `::test_sweep_is_gated_too`.
- [x] **Decision 2 - stop on an absent / disabled / Code-28 (INACTIVE) RNDIS adapter.**
      `n3_adb.activate` now stops on `INACTIVE` as well as `NOTFOUND` / `ERROR` (was NOTFOUND/ERROR
      only); `ensure_host_ip` logs a Code-28-specific hint. One libusb open per attempt (unchanged:
      `open_link` opens once, `spawn_shell` reuses that link); no repeated probing (the adb-poll
      loop went away with the composition switch). Test:
      `tests/test_n3_adb.py::test_activate_stops_on_an_inactive_code28_adapter`.
- [x] **Decision 3 (scoped per the fallback clause) - the USB-composition teardown/rebuild is gone.**
      Removed `USB_ADB_SH`, `STOCK_USB_SH`, `USB_ADB`, `verify_adb`, `revert`, the `SCRIPTS` loop and
      the `setprop sys.usb.config none` -> rebuild from `STOP_REVERT_SH`. `activate` now opens a root
      command channel on `192.168.60.2:4444` over the **stock RNDIS** composition and changes nothing
      about the USB composition (the E420Z-main / plisek98 "never touch `sys.usb.config`" model). No
      new third-party code was copied in (the fix is removal + gate), so no `CREDITS.md` / header /
      `Co-authored-by` is owed; E420Z stays credited where it already is (the sweep probe, NOTICE,
      THIRD_PARTY). Tests: `tests/test_n3_adb.py::test_the_module_never_changes_the_usb_composition`,
      `::test_scripts_are_plain_readable_shell`.
- [x] **Decision 4 - texts + firmware page.** `py.goggles.n3_firmware_ask` and
      `py.goggles.n3_firmware_blocked` added to `en/ru/uk/pl` (the complete-language files) and synced
      into `shell.html` by `scripts/sync_shell_i18n.py`; the other 10 languages fall back to English,
      the repo's existing convention. `docs/n3-firmware.md`: new "The firmware gate" section + the
      B-063 evidence in the `01.00.1100` / `01.00.1300` and `0600` / catch-all rows.

## Negative controls

Each new behaviour was proven to fail on `origin/train-181` with
`.claude/skills/limit-safe-work/scripts/neg_control.py` (results in the lane commit message / the
worker reply). The firmware-gate tests import `n3_firmware.gate_refusal`, which does not exist on
train-181; the INACTIVE and no-composition tests fail on train-181's `activate` / module source.

## What is left (not done in this branch)

1. **Sending the PC picture over the stock RNDIS link.** Following E420Z/plisek98 fully (push the
   receiver over the `nc` command channel and have it stream to the PC over `192.168.60.1` TCP,
   replacing the `adb reverse` path) is a rewrite of `n3_video` that cannot be verified without an
   N3. For now `--experimental-n3-stream` opens the root channel and, unless the user already had
   ADB on their N3 (`in_adb_composition` true), says plainly that the picture over RNDIS is not
   built yet and stops. This is the main remaining engineering piece.
2. **The window's firmware picker (HTML).** The GUI backend is done: `GogglesApi.n3_stream(risk_ack,
   firmware)` gates with `is_allowed` and localized text and passes `--n3-firmware=`. `shell.html`
   still needs a small firmware input/select on the N3 picture card so the user can supply the
   number; until then the window shows the localized "tell me your firmware" refusal. Kept out of
   this commit to avoid touching the headless-Edge i18n test under budget.
3. **The `--experimental-n3-sweep` d6-wall probe** is now behind the firmware gate too (it opens
   libusb on the N3), so the 11/13 wall can no longer be probed on hardware from this tool. That is
   the correct trade per decision 1 (no USB activity on an unconfirmed firmware).

## Cost notes

Most turns went to tracing every test that referenced the removed symbols (`USB_ADB`, `SCRIPTS`,
`verify_adb`) across `test_n3_adb.py` and `test_analog_package.py`'s source-sweep lists. A single
grep for the symbols across `tests/` up front (done late) would have saved two edit-run cycles.
