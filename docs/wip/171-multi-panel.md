# Lane 171-multi-panel (GAP 1: the Analog FPV panel acts on one chosen Goggles 3)

Base: train-171 b4197d3. Brief: U:/Temp/goggles-video/g8-171/multi/lane-171-multi-common.md.

## Status

- [~] Panel choice: `gui/analog.py` `usb_census` (`g3`, `adb` per device), `usb_facts(census, chosen)`, `pinned()`,
  `one_adb()`/`identity()` (exactly one adb device, pinned by `-t`), `AnalogApi._choose`, `_reach_chosen`,
  `_adb_devices` (the runner's gate before every CLI run), `_spawn_checked` (USB list first, then adb), A2 rows
  `chosen_not_g3`, `chosen_gone`, `adb_other`, `no_goggles3`; snapshot `goggles`; page passes
  `api.goggles.devices().selected` to `open`/`check`, shows `analog.target`; i18n (en, inline English, 13 languages);
  tests `tests/test_analog_multi_goggles.py` (18). Not yet committed: touched-suite run, NEG control, ruff.
- [ ] Report `U:/Temp/goggles-video/g8-171/multi/171-multi-panel-report.md`.

## How the panel's actions reach USB and adb (found 14.12)

- Open, Check: `open(goggles)` / `check(goggles)` -> `_look_usb` (PnP list only). Check -> `_read_goggles`:
  `_reach_chosen` (adb server list; then `shramko_goggles_link.reach_service_mode` with SHRAMKO_GOGGLES pinned to the
  chosen bus name) or the guard path (no reach) -> `identity` -> `runner.start('status')`.
- Try, Install (Keep), Remove, Update, boot, usb-off, clean up, retry restore: `_act` -> `_spawn_checked` (USB list,
  bus key, `identity`, `status`, verb) and `_follow` / `_await_power_cycle` (Install's usb-off, Update's step 2).
- Stop: `runner.request_stop()` -> the Try's `end` (and its status) through `Runner._execute`.
- Every CLI run (`Runner._execute`) asks `adb_devices` = `AnalogApi._adb_devices` first: all checks again, else
  refused `no_device`, nothing started. The CLI gets `--adb --expect-device <serial> --no-service-mode`; with exactly
  one adb device its `-s <serial>` reaches only that one.

## Requests (files this lane does not own)

1. `gui/jsapi.py` `AnalogApi.open`/`check` and `tests/test_gui_contract.py` PLANNED: the page methods now take
   `goggles=None` (`gui/analog.py AnalogPage`); the contract still reads `(self)` (calls without it still work).
2. `shramko_goggles_link.py` (lane 171-multi-bridge), CLI analog paths that still count or ask every device:
   - `reach_service_mode` -> `Adb.find_goggles` (`orchestrator/deploy_goggles3.py` 287-313) asks
     `getprop ro.product.device` of EVERY adb device in state `device`, also one that is not the chosen goggles; the
     panel now refuses before the reach when adb lists more than one device or one while the chosen goggles are in
     stock mode, but the console/PC screen path still asks them all.
   - Without `--goggles`, `reach_service_mode` -> `winpnp.list_goggles()` -> `pick_device()` takes the only zv902,
     else an unknown device (identity request 00/ff), else another model: while the Goggles 3 is off the bus during
     its mode switch it can pick the Integra. The panel pins the name; the console does not.
   - `analog_gate(bus)` (line ~2181) keys the PC screen gate by `--goggles` only; without it the key is unknown and
     every stored analog fact of every goggles blocks, also when exactly one Goggles 3 is on USB.
   - `_stop_bundled_adb` / `kill-server` restarts adb for every device (skipped while an analog run lives).

## Cost notes
