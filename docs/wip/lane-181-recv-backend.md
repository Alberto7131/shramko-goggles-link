# lane/181-recv — backend worker (Goggles -> PC receiving half)

Worktree `C:/dev/ggl-wt/181-recv`, branch `lane/181-recv` from origin/main edf932e6. No push, no PR. No device touched.

## Status

- [x] 1. `gui/recv/` package; `live_protocol.py` moved there (MIT header kept, notice copied next to it); `tools/goggles-recv/recv.py` imports protocol, picture count and link helpers from `gui/recv/`; `tools/goggles-recv/live_protocol.py` is a re-export shim so `from live_protocol import ...` still works. `tests/test_goggles_recv*.py`: 35 passed.
- [ ] 2. `gui/recv/session.py` ReceiveSession (phases, stats, re-request)
- [ ] 3. preview (`gui/recv/preview.py`, route `/recv/live.mjpg?k=`)
- [ ] 4. recording by copy (`gui/recv/record.py`)
- [ ] 5. `gui/recv/netsetup.py`
- [ ] 6. `ReceiveApi` (jsapi contract + `gui/recv/api.py`), host wiring, Session busy check
- [ ] 7. tests `tests/test_recv_*.py` + NEG per file

## Decisions

- `stream_sink.py` stays in `tools/goggles-recv/` (only the script streams MPEG-TS; the window uses its own preview feeder).
- The LiveView link helpers (`link_address`, `open_socket`, constants) moved to `gui/recv/source.py`; recv.py imports them under its old private names, so its tests and monkeypatches keep working.

## Cost notes
