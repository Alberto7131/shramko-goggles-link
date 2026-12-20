# Lane 184-fixes (train 1.8.4, first lane)

Branch `lane/184-fixes` from origin/main 732d3c0f (release 1.8.3). Five user-reported bugs, one commit each with its
tests. Push of this branch only; no PR, nothing to main.

## Status

- [x] B-083 (high, privacy): report sanitizer masks `<model prefix>-<serial>` (`e3t-<14>`, `DJI Goggles 2-<serial>`,
  `Integra-...`) in `sanitise` and so in `sanitise_argv`; dict keys of `goggles`/`facts`/rows pass `sanitise` too.
  `orchestrator/feedback.py` `_MODEL_SERIAL`; test `tests/test_feedback_b083_serial.py` (5 passed); related report
  tests 317 passed, 1 skipped; negative control NEG OK (4 of 5 fail on 732d3c0f; the "not a serial stays" case passes
  on both by design).
  Server side (not changed): repo `AndriiShramko/shramko-drony-bydgoszcz`, `api/server.py`, `parse_app_report()` and
  `store_app_report()` (POST `/api/app-report`); it stores `diagnostics` as received (json.dumps of the parsed body
  into `reports/app/<id>.json`), no serial masking there. A server-side mask for old clients belongs there.
- [ ] B-075: no driver on the goggles (`parent driver=(none) problem=1`, no MI_xx): step 2 time limit, own text, live line
- [ ] B-081: foreign adb server killed by our client: remember it for the verdict (ADB_NOT_SEEN_TEXT)
- [ ] B-070: "ask for analog" report goes as a request, not as an error
- [ ] B-020: N3 refusal names the N3 beta and how to turn it on

## Cost notes
