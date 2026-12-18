# lane/181-recv — backend worker (Goggles -> PC receiving half)

Worktree `C:/dev/ggl-wt/181-recv`, branch `lane/181-recv` from origin/main edf932e6. No push, no PR. No device touched.

## Status

- [x] 1. `gui/recv/` package; `live_protocol.py` moved there (MIT header kept, notice copied next to it); `tools/goggles-recv/recv.py` imports protocol, picture count and link helpers from `gui/recv/`; `tools/goggles-recv/live_protocol.py` is a re-export shim so `from live_protocol import ...` still works. `tests/test_goggles_recv*.py`: 35 passed.
- [x] 2. `gui/recv/session.py` ReceiveSession (phases, stats, re-request), `gui/recv/source.py` (Source + UdpLiveSource)
- [x] 3. preview (`gui/recv/preview.py`, route `/recv/live.mjpg?k=` in `gui/host.py` `_recv_preview`)
- [x] 4. recording by copy (`gui/recv/record.py`)
- [x] 5. `gui/recv/netsetup.py` (+ `orchestrator/winpnp.run_elevated_exe`, extracted from `run_elevated`)
- [x] 6. `ReceiveApi` (jsapi contract + `gui/recv/api.py`), host wiring, Session busy check (`gui/stream.py` `_receiving`)
- [x] 7. tests `tests/test_recv_session.py` (10), `test_recv_preview.py` (13), `test_recv_netsetup.py` (21),
      `test_recv_api.py` (10), `test_recv_mac_source.py` (4). Run (SHRAMKO_FFMPEG = Shutter Encoder ffmpeg):
      `pytest tests/test_recv_*.py tests/test_goggles_recv*.py tests/test_rndis*.py tests/test_gui_contract.py
      tests/test_gui_spec_lane_modules.py -q` -> 515 passed (twice). `ruff check` on every touched file: All checks passed.
- [x] 8. (coordinator addition) `rndis.py`, `rndis_framing.py`, `rndis_session.py` moved into `gui/recv/` (one copy);
      `tools/goggles-recv/<name>.py` are alias shims (`sys.modules[__name__] = gui.recv.<name>`); `usbnet.py` and
      `tests/test_rndis*.py`, `tests/test_recv_usbnet.py` import from `gui.recv`; spec hiddenimports extended.
- [x] 9. (coordinator addition) macOS wiring: `UdpLiveSource(platform, usb_opener)`: on darwin with no OS address on
      the goggles' /24, `open_usb_udp_socket(local_port)` -> `connect((host, port))` -> `settimeout(0.25)`; `source.net`
      'ready' after the RNDIS init, 'no_adapter' when it fails (retried every link poll); ReceiveApi on darwin takes
      `net` from the source (default 'no_adapter'), never calls netsetup.

Negative controls (`neg_control.py`):
- NEG OK tests/test_recv_session.py (ref edf932e6, all lane source files; collection error: gui/recv absent)
- NEG OK tests/test_recv_preview.py (same)
- NEG OK tests/test_recv_netsetup.py (same)
- NEG OK tests/test_recv_api.py (same)
- NEG OK tests/test_recv_mac_source.py (ref b81b37e3, gui/recv/source.py + api.py before the macOS wiring; exit 1)
- NEG OK per check, old version of ONE file only: gui/stream.py -> busy refusal test fails (exit 1); gui/host.py ->
  preview route tests fail (exit 1); orchestrator/winpnp.py -> elevation test fails (exit 1); gui/jsapi.py -> window
  close test (exit 2, collection: the old jsapi has no ReceiveApi)

Not verified: no real goggles, no Mac, no UAC prompt run (all faked by design); the preview's latency and CPU on a
real 1080p60 stream; `tests/test_recv_usbnet.py::test_recv_times_out_and_a_lost_device_ends_the_link` failed once in
one combined run (passed alone and in the two later combined runs): looks timing-sensitive, Mac worker's test.

## Decisions

- `stream_sink.py` stays in `tools/goggles-recv/` (only the script streams MPEG-TS; the window uses its own preview feeder).
- The LiveView link helpers (`link_address`, `open_socket`, constants) moved to `gui/recv/source.py`; recv.py imports them under its old private names, so its tests and monkeypatches keep working.

- Outside the owned list, minimal and needed: `orchestrator/winpnp.py` (run_elevated split into run_elevated +
  run_elevated_exe, no behaviour change: the helper only re-ran this program), `packaging/ShramkoGogglesLink-Setup.spec`
  (hiddenimports for gui.recv.*; tests/test_gui_spec_lane_modules.py requires every gui import listed),
  `tests/test_gui_contract.py` (PLANNED gains the `receive` namespace; the contract test pins NAMESPACES).
- The preview route is outside `/<token>/` (the page's `img src="/recv/live.mjpg?k=..."` is root-relative); it is
  guarded by the Host check plus the session's own random `k` (compare_digest); no `k` / wrong `k` / no session = 403.
  UiServer gets `receive=` so the route works in the pywebview window too (there `api=None`).
- `RECEIVING_TEXT` in gui/stream.py is English only (`shown()` passes it unchanged); the i18n key belongs to the UI
  worker if wanted. Every session kind is refused while receiving (restore_usb/uninstall also touch the goggles).
- The recordings folder is kept for the run only (no settings key added); default = Windows known folder Videos.
- Network setup script is generated from `netsetup.SETUP_SCRIPT` (setup-usb.ps1 logic without -Restore, result
  written to a file because an elevated process' output cannot be read); tools/goggles-recv/setup-usb.ps1 unchanged.

- rndis shims are module aliases, not `import *` re-exports, so private names and monkeypatches of the flat
  `rndis*` names reach the real module. `test_rndis_session.py`'s import-scope test now pins `gui.recv` (the codec only).
- macOS: `state.net` before any start is 'no_adapter' (the source has not tried the USB link; nothing is opened while
  idle). An OS adapter with a 192.168.60.x address (a third-party RNDIS driver) still wins over the USB link.

## Cost notes
- Most turns: reading the surrounding contracts (jsapi, host, stream, spec tests) before writing; the spec/contract
  tests that pin NAMESPACES and hiddenimports were found only by grepping. A line in docs/agent-map.md naming
  "adding a jsapi namespace = also tests/test_gui_contract.py PLANNED + spec hiddenimports" would have saved two turns.
