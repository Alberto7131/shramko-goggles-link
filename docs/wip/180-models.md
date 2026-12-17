# Lane 180-models: model and firmware only from the goggles, honest analog status per model (T17-7, 17.12)

Analog lead's verdict (17.12, report n3-g2): analog on the N3 exists only on firmware 01.00.0900; Goggles 2 has another
radio, research only; Integra nothing. Branch `wip/180-models` from `76b8cf4` (train-180). Nothing pushed, no goggles.

## How the model is read now (before and after)

- Before: `orchestrator/device_profiles.py` `_name_code()` took a model code from the USB name ("integra", "n3",
  "goggles3", "goggles2"); the analog panel's `gui/analog.py` `usb_facts()` showed the row `other_goggles` with that
  model for a single device named so (model by USB name). The Goggles 3 gate itself was already a read:
  `identity()` getprop `ro.product.device` == `e3t_zv902` before the firmware read, and item 6's identity answer
  (`_default_ask_model`, DUML 00/ff) for an `e3t-<serial>` device.
- After: `gui/analog.py` `model_of(device, code)` maps only what the goggles answered (getprop `ro.product.device`, or
  the identity answer's code) to g3 / n3 / g2 / integra / unknown; `firmware_in()` takes the DJI firmware number from
  the getprop list (the rule of `deploy_goggles3.firmware_of` and `n3_report.j_firmware`); `model_status()` gives
  n3_fw / n3 / g2 / integra / None. A USB name never gives a model: `usb_facts()` returns `model_unread`.
  Unknown or empty answer = not a Goggles 3 (rows `adb_other` / `not_read`, nothing offered).

## Plan and status

- [x] 1. `gui/analog.py`: `model_of`, `firmware_in`, `model_status`, `read_other_model` (one more read-only `getprop`
      list after the G3 gate refused a known other model), `_other_row`; `usb_facts` -> `model_unread`;
      `check()` on `model_unread` in ADB mode = `_read_model_only()` (getprop only: no reach, no USB packet, no CLI);
      the read is tied to the USB device key (`usb_key`).
- [x] 2. Panel (`gui/ui/shell.html` `anaRowText`): `other_goggles` with `status` -> `analog.row.model_<status>`
      ({fw}, {need}); row `model_unread`; only Ask for analog on N3 / Goggles 2 / Integra, never Keep, Try, Update,
      Remove. Goggles 3 rows unchanged (Keep first).
- [x] 3. Channel (`gui/analog_channel.py`): `model_is_goggles3()` skips a firmware or version entry whose `model` is
      not Goggles 3 before any other check (never offered, never an error); unknown sections and fields ignored;
      `other_models(doc)` = the one place where the non-G3 section will be read (format from the analog lead by
      19.12), returns {} now.
- [x] 4. Texts: 6 keys `analog.row.model_*` in all 14 languages, right after `analog.row.other_dji`; inline English
      synced (`py -3.13 scripts/sync_shell_i18n.py`: needs Python 3.13, 3.11 fails on `read_text(newline=)`).
- [x] Tests: `tests/test_gui_180_models.py`; three old tests updated to the new rule (`test_analog_read.py`
      USB-name rows and the unknown device of `test_wrong_model_no_package_calls`, `test_analog_e3t_172.py` getprop
      e3t_zv901 -> Integra status).
- [ ] NEG on 76b8cf4, snapshots, gates G1,G2,G5,G6,LINKS.

## Live check (no N3 / Goggles 2 here)

An N3 on 01.00.0900 in ADB mode and one on another firmware, a Goggles 2 (stock and rooted with adb): open the
analog panel, press Check, the row says the model and the read firmware, no Keep/Try, and `adb` saw only `getprop`.

## Cost notes
