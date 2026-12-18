# Lane 181-recv, UI worker: the Home tab "Goggles → PC" (beta)

Backend contract (other worker, gui/recv/*, jsapi.py): `receive.state()` -> {phase, message, detail, preview_url, recording,
record_file, folder, stats{width,height,fps,mbps,pictures,dropped,seconds}, can_start, net}; calls start({record}), stop(),
record(on), setup_network(), choose_folder(), open_folder() -> {ok, message, detail}. This worker does not touch gui/recv/*,
gui/jsapi.py, gui/host.py, tools/, tests/test_recv_*.py.

## Status
- [x] i18n: 39 new `shell.rx_*` keys + 4 changed `shell.recv_*` values (tab_recv, badge, title, help_h) in all 14 files;
      11 stale keys removed (recv_status, recv_lead, recv_known, recv_k1-4, recv_clean_h, recv_clean, recv_plan_h,
      recv_plan); en.json synced into shell.html (`scripts/sync_shell_i18n.py`)
- [x] shell.html: CSS (inside the u167 block, no hex colours, no motion), panel markup, JS (poll, render, calls, fullscreen)
- [x] tests/test_gui_u167_recv_tab.py + tests/u167_recv_fake_api.js adapted to the new truth (38 passed with u161_s2)
- [ ] tests/test_gui_181_recv_tab.py + tests/r181_recv_fake_api.js (headless Edge)
- [ ] negative control per new test (NEG OK lines below)
- [ ] run: new test, u167, ui rules, i18n

## Decisions
- `rx_setup_note` dropped: the coordinator's `shell.rx_admin_note` (18.12) sits next to the setup button instead.
- `shell.rx_help_steps`: the coordinator's exact 5 steps (18.12); DJI's English setting names stay in quotes untranslated
  in every language ("Settings" → "About" → "OTG Wired Connection", "LiveView sharing").
- Polling: setTimeout chain, one call in flight; runs only while `#tp-recv` is not hidden and `document.hidden` is false.
  Hiding the panel also drops the img src (the MJPEG stream stops loading) and leaves full screen.
- preview_url is used only if it is a path of the local server (starts with one `/`); set once per URL.
- Call replies: shown under the buttons when `ok === false` or a `detail` came (e.g. saved file path); the status line is
  always the last state() message + detail. An unknown message key shows `shell.rx_msg_error`, never the raw key.
- Record is enabled only while running (preparing … live); "Record from start" checkbox is disabled while running.
- Full screen button: icon `monitor` (no fullscreen symbol in icons.svg; not adding one keeps the sprite test unchanged).
- The Build-it-with-us item `shell.building_recv*` ("Nothing in this program receives video…") is NOT changed here: it is
  guarded by tests/test_gui_168_building.py and outside this tab; the lead decides (open item).

## Cost notes
