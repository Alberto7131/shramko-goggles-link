# lane/181-recv — backend worker (Goggles -> PC receiving half)

Worktree `C:/dev/ggl-wt/181-recv`, branch `lane/181-recv` from origin/main edf932e6. No push, no PR. No device touched.

## Status

- [x] 1. `gui/recv/` package; `live_protocol.py` moved there (MIT header kept, notice copied next to it); `tools/goggles-recv/recv.py` imports protocol, picture count and link helpers from `gui/recv/`; `tools/goggles-recv/live_protocol.py` is a re-export shim so `from live_protocol import ...` still works. `tests/test_goggles_recv*.py`: 35 passed.
- [x] 2. `gui/recv/session.py` ReceiveSession (phases, stats, re-request), `gui/recv/source.py` (Source + UdpLiveSource)
- [x] 3. preview (`gui/recv/preview.py`, route `/recv/live.mjpg?k=` in `gui/host.py` `_recv_preview`)
- [x] 4. recording by copy (`gui/recv/record.py`)
- [x] 5. `gui/recv/netsetup.py` (+ `orchestrator/winpnp.run_elevated_exe`, extracted from `run_elevated`)
- [x] 6. `ReceiveApi` (jsapi contract + `gui/recv/api.py`), host wiring, Session busy check (`gui/stream.py` `_receiving`)
- [ ] 7. tests `tests/test_recv_*.py` + NEG per file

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

## Cost notes
