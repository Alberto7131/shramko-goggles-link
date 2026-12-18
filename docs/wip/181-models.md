# Lane 181-models: Analog FPV on DJI Goggles N3 and DJI Goggles 2 from the channel's `models` (1.8.1, 18.12)

Andrii 18.12: "N3 и Google 2 должны быть в нашей программе, в нашем аналоге тоже. И уже выпущены должны быть".
Branch `wip/181-models` from `origin/train-181` (95cbdc73), on top of 1.8.0's `wip/180-models` (95e8ba2e). No goggles,
no adb was run. The analog repo had no `release/v0.6.0` and no c69489b (`git branch -a`, `git log --all` on 18.12):
the fixtures follow the analog lead's description (top-level `models`, `product`, `needs`, `firmwares[].versions[]`
with the Goggles 3 fields, `modes`, `status: experimental`, `tested_live`, `writes`).

## Decisions this lane follows
- Brief 18.12 rules: (1) model only by `getprop ro.build.product` in a shell; (2) top-level `firmwares` = Goggles 3
  only; (3) `models[product]` present: offer, absent: the 1.8.0 row; (4) no shell: say what is needed, send nothing.
- Analog lead 18.12 09:35 (Andrii: "Сначала надо делать с записью на очки"): N3 / Goggles 2 get the SAME panel as
  Goggles 3, Keep first, Try second, Remove / On / Off when installed, driven by the entry's `modes`.
- Lead decision 18.12: Keep writes ONLY the paths of that product's `writes` in the signed record, through the Goggles
  3 machinery; `/vendor/...` allowed when listed; `/system`, `/dev/block`, bootloader, radio never (the record is set
  aside for that model, Goggles 3 untouched); no `writes` = no Keep (Try only if `modes` has temporary). Facts of
  N3 / Goggles 2 keyed by product + bus name.

## What changed (file:line on head)
- `gui/analog_channel.py`
  - :325 `MODEL_STATUSES`, `MODEL_NEEDS`, `MODEL_MAIN_STATUSES`, `MODEL_WRITES_ROOTS` (/vendor, /data).
  - :342 `_never_written`; :348 `_model_version` (G3 version rules + `experimental`, `tested_live`, writes from the
    version else the model, a never-written path refuses the record); :365 `_model_entry`; :389 `other_models`
    (an entry that fails, a product twice or e3t_zv902 is set aside, never a ChannelError).
  - :406 `model_write_allowed` / `model_writes_ok` (G3 allowlist, or inside /vendor/... or /data/..., never a
    never-written path, never Goggles Link's own /data/local/tmp files).
  - :444 `validate`: the signer rule and withdrawals also read the `models` versions (F2); :462 rule 2, a top-level
    firmware whose `device` is not e3t_zv902 is skipped; result has `models`.
  - :624 `ChannelView.model_listed` / `model_info`; :633 `_fw` (top level for G3, `models` for other products);
    :654 `_offer` for model versions (writes by the model rule, Try without writes allowed), :670 Keep key = G3's
    PERMANENT_KEYS or a model version with listed writes; :686 `for_goggles` main = recommended or experimental for
    models, `g['model']` = name and needs. `known_firmware_names` and `installed_withdrawn` go through the same split.
- `gui/analog.py`
  - :110 `model_key(product, bus_name)` (sha256, never a G3 key); :127 `keep_gate(..., key=None)`.
  - :435 `usb_facts` model_unread carries the bus name; :525 `identity_model` (getprop ro.build.product,
    the model of ro.product.device, incremental); :584 `read_other_model` reads ro.build.product and the incremental.
  - :747 `_choose_row`: a read of a listed model goes on through the Goggles 3 rows; :755 row `model_no_shell` (no
    actions); :818 no Update on N3 / Goggles 2 (its power-cycle wait is Goggles 3's).
  - :1313 `_read_model_only`: listed product = `_read_tail` (:1376, the G3 read after identity: channel card, the
    package's read-only `status`) under `model_key`; :1338 `_key()`, :1348 `_on_usb()` replace `bus_key(self._bus)`
    where facts are keyed (check D15, `_look_usb`, `retry_restore`, `_spawn_checked`, `held`); for a Goggles 3 they
    return exactly `bus_key(self._bus)` / the old condition.
  - :1202 `_adb_devices` (the runner's device check) also accepts the pinned listed model, re-read by getprop.
  - :1698 `_spawn_checked` re-reads by `identity_model` for a model read; :1750 / :2076 an install on N3 / Goggles 2
    ends without `usb-off` (v0.6.0 verbs have none); `_act` shows install as 1 step there.
- `gui/ui/shell.html`: :440 `ana-model-note`, :955 `anaNeed`, :987 `model_no_shell` text, :1049 the note line
  ("Experimental on {model}: not checked live by us on this model. Owners of these goggles test it." + needs line)
  above the Goggles 3 cards of a listed model. Inline English synced (`py -3.13 scripts/sync_shell_i18n.py`).
- `gui/ui/i18n/*.json` (14): `analog.row.model_no_shell`, `analog.model_note`, `analog.needs.root_adb`,
  `analog.needs.root_adb_openg2`, after `analog.row.model_unread`.
- `tests/test_gui_181_models.py` (35 tests); `tests/test_gui_180_models.py`: the two getprop-list assertions now
  include the added `getprop ro.build.product` and `getprop ro.build.version.incremental` reads (rule 1).

## Goggles 3 unchanged (diff review)
Every G3 branch takes the old value: `_key()` = `bus_key(self._bus)` when the USB is not model_unread; `_on_usb(r)` =
`usb == 'goggles3' and bus_key == r.bus_key` for G3; `for_goggles('e3t_zv902', ...)` reads the same top-level entry
with main = recommended; `keep_key` = `key in PERMANENT_KEYS` (no `for_model`); `_run_model` False; `_pin_model` None.
Only G3-visible difference: a channel whose `models` holds a non-withdrawn `permanent` version is accepted only under
the main PC key (the F2 signer rule, now covering `models`). Test proof below (G3 tests green, outputs unchanged).

## Proof (logs in `U:/Temp/goggles-video/181/models/`)
- NEG vs origin/train-181 (gui/analog.py, analog_channel.py, shell.html, 14 i18n): `neg.log` NEG OK, 36 failed /
  54 passed (181 + 180 files); `neg2.log` the 31 new-behaviour tests: NEG OK, 31 failed. The 4 tests
  `*keeps_the_180_row` pin unchanged 1.8.0 behaviour and pass on both (4 passed on head).
- Affected tests (`test_analog*.py`, `test_gui*analog*.py`, `test_gui_180_models.py`, `test_gui_181_models.py`,
  `test_gui_i18n.py`, `test_i18n_all_keys.py`, `test_gui_contract.py`, `test_gui_ui_rules.py`, `-x`): 801 passed,
  4 skipped, exit 0 (`tests.log`). The N3 needs text carries the firmware as `{need}` (the panel's banned-words test
  forbids firmware numbers in analog texts).
- Gates `--only G1,G2,G5,G6,LINKS --base origin/train-181`: 5 run, 0 failed, exit 0 (`gates.log`).

## Not verified live
- N3 (root ADB on 01.00.0900) and Goggles 2 (OpenG2 root ADB): no goggles here (in use by another job), no adb run.
- The v0.6.0 package itself (dispatcher by ro.build.product, its `status` fields on N3 / Goggles 2): not on the analog
  origin on 18.12; tests use the fake CLI. The real signed serial 6 record (its `writes`) comes later.
- Whether an N3 in its adb composition and a rooted Goggles 2 get a Windows bus name that `usb_facts` turns into
  `model_unread` (the 1.8.0 classification) is not verified live.
- Not done here: Update on N3 / Goggles 2 (hidden; Remove then Keep again), the Mac app (`mac-app/`, Swift), the PC
  screen gate (`pc_screen_gate`) for N3 / Goggles 2 Keep facts (it still reads the Goggles 3 bus key).

## Cost notes
- 18.12 lane 181-models: most turns went to reading the G3 machinery (`_spawn_checked`, `_finished`, facts keyed by
  `bus_key`) to build a parallel Try path, then the correction (Keep on N3/G2) made the parallel path the wrong shape.
  Cheaper: settle "Try-only or full G3 panel" with the analog lead before the lane starts; an agent-map line "analog
  verbs flow: gui/analog.py _act -> _spawn_checked -> runner; facts by bus_key; rows _choose_row" saves ~4 turns.
- Second part: the runner's own device check (`_adb_devices`, set as `runner.adb_devices`) refused the model's status
  with `no_device` and cost two debug turns; a docstring pointer from `_read_tail` to `_adb_devices` would have shown
  it. neg_control prints only the tail of the run: use `-k` to split new-behaviour and kept-behaviour tests.
