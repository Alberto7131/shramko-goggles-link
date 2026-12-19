# Lane 182-stopreconnect: Stop during a reconnect must always finish

Worktree `C:/dev/ggl-wt/182-stopreconnect`, branch `lane/182-stopreconnect`, base `origin/train-182` 3e176f01.
Code and unit tests only; no goggles, adb, USB, app start or gates: **not live-verified**.

## Steps

- [x] 1. Data read: rig note (b006-ab.md, "Finding 2") and `train/g8-7968783/T1.out`. The full run log
  `run-20261219-223735.log` is no longer in `%LOCALAPPDATA%/ShramkoGogglesLink/logs` (rotated), so only the rig's
  excerpt is known: one `window stop: dead-man stop request sent`, at the window close.
- [x] 2. Reproduce with the real launcher (`stream_rounds`) + real `LauncherCore`/`Session`, fake goggles: a plain
  Stop in the pause, in the re-install and in the second stream already ends clean on 3e176f01 (the one Ctrl+C
  lands). T1 is reproduced only when that one Ctrl+C is lost during the re-install or the stream.
- [x] 3. Fix + test, NEG OK (see below).
- [x] 4. `_watchdog_survives`: reads every 0.5 s, the first read without a watchdog decides at once.
- [ ] 5. Nearby tests (57 files that drive stream_rounds / LauncherCore / take_guard), commit, push.

## Cause (code reading; the device log line for line is not available)

The window's Stop (`gui/stream.py` `Session._stop`) ends a session with exactly one asynchronous Ctrl+C
(`LauncherCore.interrupt` -> `PyThreadState_SetAsyncExc`). After it, `core.stopping` is read only at the park
points of `stream_rounds` (`shramko_goggles_link.py`): the top of each round and the exception handlers. The
reconnect round of 3e176f01 has none after `deploy.deploy` returns and none in the stream, and its pauses are one
`time.sleep`. In T1 the Stop came at 22:38:16 during the re-install; `_request_stop` sent nothing because the
goggles' watchdog had already ended the receiver (`SESSION` inactive, `gui/stream.py:1370`), the Ctrl+C did not end
the round, and nothing else looked at `stopping` again: the receiver started (22:38:33) and the stream ran until the
window closed. Where exactly the one Ctrl+C was lost is not proven (log rotated); CPython drops an asynchronous
exception raised inside a finalizer or callback ("Exception ignored in").

## Fix

- `shramko_goggles_link.py` `stream_rounds`: park points after `reach_within` and after `deploy.deploy` returns
  (no stream after a Stop during the install; main()'s finally `stop_once` stops the new receiver); every pause of
  the loop is `parked_sleep(park, s)` (park point every `PARK_STEP_S` 0.2 s).
- `gui/stream.py`: the stream's park point `LauncherCore._park_in_stream` in the chained `on_stats` (only the
  thread that runs main(); after the dead-man request, as `WindowHooks.park`); `interrupt` takes `_plock` with a
  bound (`REQUEST_BUDGET_S`), so no stop step waits without end.
- `orchestrator/deploy_goggles3.py` `_watchdog_survives`: up to 5 `WD_PROC` reads, `WD_SURVIVE_STEP_S` 0.5 s apart;
  False at the first full answer without a watchdog; True only from the last read (reads span `WD_SURVIVE_S`).
  Only the existing read-only `WD_PROC`; no new goggles command.

## Tests

`tests/test_stop_reconnect_182.py`: 11 tests. On 3e176f01 (neg_control): 8 failed, 3 passed (the 3 plain-stop
controls). With the fix: 11 passed.

## Cost notes
