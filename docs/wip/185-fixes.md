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
- [ ] F2 (eyepiece): a picture-stall retry during an adb freeze goes to the reconnect loop.
- [ ] B-070 note: report.html compares the note with the trimmed last automatic text.
- [ ] gates.py: `--only LINKS` with a missing link is a failed check, not a crash.

## Cost notes
