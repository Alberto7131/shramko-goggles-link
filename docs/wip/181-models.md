# Lane 181-models: Analog FPV on DJI Goggles N3 and DJI Goggles 2 from the channel's `models` (1.8.1, 18.12)

Andrii 18.12: "N3 и Google 2 должны быть в нашей программе, в нашем аналоге тоже. И уже выпущены должны быть".
Branch `wip/181-models` from `origin/train-181` (95cbdc73). Builds on 1.8.0's `wip/180-models` (95e8ba2e). No goggles,
no adb run. NOT FINISHED: this commit is a clean stop, not pushed (tests below still fail).

## Course correction (analog lead 18.12 09:35, received mid-lane) - the target now
N3 and Goggles 2 get the SAME panel as Goggles 3: Keep (Install) first, Try second, Remove / On / Off when installed,
driven by the `models` entry's `modes` (`["permanent", "temporary"]`; Try may be missing: then only Keep). Verbs as on
G3 (`install`, `remove`, `boot-off`, `boot-on`, `status`, `try`, `end`); the v0.6.0 dispatcher (analog repo branch
`release/v0.6.0`, c69489b) routes every verb by `ro.build.product`. Rules 1, 2, 4 stay. `writes` per model come from the
signed record (serial 6, later): never hard-coded; G3 write safety (atomic write + SHA-256, backup, verified remove)
applies the same way. Goggles 3 unchanged. On 18.12 the analog repo had no `release/v0.6.0` on origin yet (fetched).

## Done in this commit (Try-only design of the first brief; the channel part stays valid)
- `gui/analog_channel.py`
  - `other_models(doc, signer)` reads top-level `models` into `channel['models']` {product: {name, needs, firmwares
    {incremental: {name, versions}}}}; an entry that fails, a product listed twice or `e3t_zv902` is set aside (never a
    ChannelError, so G3 keeps working). `_model_version`: G3 version rules + status `experimental` + `tested_live`.
  - `validate()`: signer rule and withdrawals also read the `models` versions (`_model_fws`, F2 rule); rule 2: a
    top-level firmware whose `device` is not e3t_zv902 is skipped.
  - `ChannelView.for_model(product, incremental)`: listed / known / fw_list / needs / one Try offer. TO CHANGE for the
    correction: it gives only `['temporary']` and refuses `modes` with permanent (`why_not` 'modes'); it must give the
    G3-like cards from `modes` (Keep needs `install_allowed` and the mainpc signer as on G3; PERMANENT_KEYS is G3-only
    today: add a per-model rule, e.g. the listed `product/incremental` keys of `models`).
  - `model_writes_ok`: denies `/system` and `/vendor` on N3 / G2 (first brief). OPEN QUESTION: the correction says
    writes come from the record with G3 safety; G3 itself writes `/vendor/tinkerglass`. Ask the lead whether N3/G2
    records may write under /vendor before lifting this deny.
- `gui/analog.py`
  - `read_other_model`: also `getprop ro.build.product` (must name the same model as ro.product.device) and
    `getprop ro.build.version.incremental` (rule 1; read-only).
  - `_read_model_only`: refreshes the channel and attaches `read['model']` (`_model_card`), serial, transport.
  - `_other_row`: rows `model_try` (primary `try_model`), `model_fw_other`, `model_not_startable`; not listed = 1.8.0
    row. `_choose_row` model_unread branch: `model_running` (Stop), `model_no_shell` (rule 4, no actions, nothing sent).
  - `facts()`: `model_run`, `model_needs`. `try_model()` / `_spawn_model_try()`: consent, gate, slot, same USB key in
    ADB mode, fresh getprop product/incremental/serial, channel again, package, `status` (not_installed) then `try`
    with --expect-device / --expect-incremental / --no-service-mode. `_finished`: a model run sets no G3 fact.
    `closing()`: ends a model Try with the window. `AnalogPage.try_model`; `gui/jsapi.py` AnalogApi.try_model.
  - TO CHANGE for the correction: drop the separate try_model path and route N3/G2 through the G3 path instead:
    `identity()` / `_spawn_checked()` accept a product listed in `models` (G3 gate unchanged for e3t_zv902), the
    `for_goggles`-equivalent for models feeds `_offer_for`, `_maintenance`, `_choose_row` (ready row Keep first),
    install + usb-off, remove, boot. Facts are keyed by `bus_key()`, which only knows `goggles3-`/`e3t-` bus names:
    N3/G2 bus names give None, and `_spawn_checked` refuses try/install with key None. A per-device key for N3/G2
    (USB key of `usb_census`) is needed before Keep can be offered.
- `tests/test_gui_181_models.py`: 23 tests (channel rules, rows, no shell, Try paths, texts).

## Test state at this stop (`U:/Temp/goggles-video/181/models/wip1.log`)
`pytest tests/test_gui_181_models.py tests/test_gui_180_models.py tests/test_analog_release.py`: 10 failed, 106 passed,
4 skipped. Failing:
- 5 in `test_gui_180_models.py`: they pin the shell calls `['getprop ro.product.device', 'getprop']`; rule 1 adds
  `getprop ro.build.product` and `getprop ro.build.version.incremental`. Update those 1.8.0 assertions (rule change).
- `test_gui_181_models.py`: signer/withdrawal test (laptop view), the `protocol` case (fixture kind/protocol pair), the
  two Try-path tests (fake runner flow), the texts test (keys not written yet). Most become obsolete with the
  correction: rewrite them for Keep first / Try second on N3 and G2.

## Left (in order)
1. Rework for the correction (above): models offers with Keep + Try from `modes`, the G3 machinery for N3/G2,
   per-device facts key, Remove / On / Off when installed; G3 code paths byte-identical in behaviour.
2. `gui/ui/shell.html` `anaRowText` + cards: model rows, the consent line "experimental, not checked live by us on this
   model, owners test it" and the `needs` line (keys `analog.needs.root_adb`, `analog.needs.root_adb_openg2`,
   `analog.row.model_no_shell`, ...) in all 14 `gui/ui/i18n/*.json`, then `py -3.13 scripts/sync_shell_i18n.py`.
3. NEG for each new test on `origin/train-181` (neg_control.py, files: gui/analog.py gui/analog_channel.py
   gui/jsapi.py gui/ui/shell.html + 14 i18n files).
4. Affected tests (`test_analog*.py`, `test_gui*analog*.py`, `test_gui_180_models.py`, `test_gui_181_models.py`,
   `test_gui_i18n.py`, `test_i18n_all_keys.py`, `test_gui_contract.py`), gates
   `--only G1,G2,G5,G6,LINKS --base origin/train-181`, then push `wip/181-models`.

## Not verified live
N3 (root ADB on 01.00.0900) and Goggles 2 (OpenG2 root ADB): no goggles here (in use by another job). Whether the
N3 in its adb composition gets a Windows bus name that `usb_facts` turns into `model_unread` is not verified live.

## Cost notes
- 18.12 lane 181-models: most turns went to reading the G3 machinery (`_spawn_checked`, `_finished`, facts keyed by
  `bus_key`) to build a parallel Try path, then the correction (Keep on N3/G2) made the parallel path the wrong shape.
  Cheaper: settle "Try-only or full G3 panel" with the analog lead before the lane starts; an agent-map line "analog
  verbs flow: gui/analog.py _act -> _spawn_checked -> runner; facts by bus_key; rows _choose_row" saves ~4 turns.
