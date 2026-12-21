# Lane 185-fixes (train 1.8.5)

Branch `lane/185-fixes` from origin/main 690f4a3f (merge of PR #424, release 1.8.4; it holds train-184 62a941c5).
Four fixes, one commit each with its test and a negative control (neg_control.py). Plain push of this branch only;
no PR, nothing to main. No goggles, no launcher runs, no goggles lock.

## Status

- [x] B-082 (bridge): capture ended mid-stream. `orchestrator/bridge_goggles2.py` `run_bridge()`: a
  `Capture ended` RuntimeError after the engine's `streaming` event (picture on), with no Stop, no window close and
  no refusal, builds one new `BridgeEngine` on a fresh jsonl (`capture_restart_log_path`: goggles-bridge's EventLog
  opens with 'x') and runs it; logged (`CAPTURE_RESTART_LOG`, the window line `CAPTURE_RESTART_TEXT`); once per run.
  A second end or a restart without picture: `capture_ended_hint(..., mid_stream=, restarted=)` gives
  `MID_STREAM_END_TEXT` (ddagrab too; without mid_stream the old '' stays, as tests r22 and capture_hint pin).
  `log_encoder_tail()` writes the last 25 lines of the encoder log (progress runs collapsed) into the run log at the
  restart and at the final error, so the report's `runLog` carries it through `feedback.sanitise` (no new
  diagnostics key: the site allowlists keys). Normal path: no added work. Test
  `tests/test_bridge_b082_capture_restart.py` 7 passed; NEG OK on 690f4a3f (5 of 7 fail; the "before any picture"
  and "normal run" cases pass on both by design). Related (bridge_*, r22, gui_bridge_honest, feedback*, u161)
  577 passed, 27 skipped. Not live-checked (no goggles in this lane).
- [x] F2 (eyepiece): a picture-stall retry during an adb freeze goes to the reconnect loop.
  `eyepiece-pc/eyepiece_pc.py` `_stream_one()`: in RETRY, a retry that ends 'lost' by a link timeout (`session`
  now sets `result['lost_timeout']` from the OSError type; text 'timed out' also counts) or raises a timeout
  (GogglesLost of a timed-out connect, a raw socket.timeout) ends the run with GogglesLost after one line
  `LINK_FROZEN_LINE` (`link_timed_out()`, `_link_frozen_in_retry()`), so the launcher's reconnect loop takes it, as
  when the send times out first (Q1-Q4). A receiver that closes the connection (t3-b r1 F1, 'closed'), a refused
  connect and every other end of the retry still end with PictureStopped; NORMAL state unchanged. Test
  `tests/test_f2_retry_link_frozen.py` 6 passed; NEG OK on 690f4a3f (4 of 6 fail; the two "as before" cases pass on
  both by design). Related (45 files that use _stream_one / PictureStopped / GogglesLost / picture_state /
  lost_cause) 698 passed, 30 subtests passed. Not verified: a real send timeout setting `lost_timeout` (no test
  drives a full send buffer; P1's text 'timed out' is covered by the text rule) and the launcher side live.
- [x] B-070 note (G8 1.8.4 N1): `gui/ui/screens/report.html` `report_open` compares the trimmed note with
  `lastAuto.trim()` and cuts by that length, so a request ending in "run_log: " is replaced by the error sentence and
  the person's own words after it stay. Node harness `tests/b070_report_kind.js` got an `append` step; two cases in
  `tests/test_b070_report_kind.py` (6 passed); NEG OK on 690f4a3f (the 2 new fail, the 4 old pass). Related
  (b070_ask_analog_request, gui_180_report_email, gui_u161_s2, gui_ui_rules_c, gui_contract) 126 passed.
- [ ] gates.py: `--only LINKS` with a missing link is a failed check, not a crash.

## Cost notes
