# Lane 186-queue-freeze (after 1.8.5)

Branch `lane/186-queue-freeze` from c1ffce3d. One defect: the picture on Goggles 3 stands still for 0.2-0.9 s because the
sender's own queue drops a picture. Input: `C:/dev/ggl-wt/capture-gaps.md` (analysis of 22.12.2026, not in the repo).
No goggles, USB, adb, build or GitHub write besides pushing this branch.

## Status

- [x] Claim checked in the code: it holds. `FreshQueue.pick` counted `newer x period` as age on the ffmpeg path, limit 2
  periods + 3 ms, so 4 pictures waiting (3 newer = 3 periods) lost one whatever their real age; `need_idr` then drops
  up to the next key.
- [x] Fix in `eyepiece-pc/eyepiece_pc.py` (`FreshQueue._backlog`, constants at `CATCH_UP_S`).
- [x] Log lines (`freeze_line`, `wait_note`) and cause word `queue` (`flow_cause`).
- [x] Replay `tests/u186_replay.py`, tests `tests/test_186_queue_freeze.py`, data `tests/data/u186_gaps.csv`.
- [x] Bridge read: no such trap (below).
- [ ] Negative control, related test files, ruff.
- [ ] Experiment capgap.py, last, when nothing else runs.

## Design

A picture is late by the time it really waited in the queue, not by how many stand behind it. Up to 2 periods: it goes
out. Longer: it still goes out while the queue drains, for 50 ms from the first such picture (`CATCH_UP_S`) and never
older than 100 ms (`CATCH_UP_AGE_S`); a queue still behind after that is a standing one and is cut. More than 12 waiting
(`BURST_MAX`) are cut: the receiver holds 16 and throws all away at the 17th. The last picture waiting always goes.
Why: a send takes 0.4 ms (p50, 2 ms at most, 302,000 pictures), so a burst is gone in a few ms, while a drop on this path
costs the picture up to the next key (1 a second). Only the ffmpeg path with read times changed (default framing, also
macOS `sck`); `--framing flv` keeps its 2 periods of capture age, the native helper everything.

What a drop still costs: the wait for the next key by time, up to 1 s. ffmpeg cannot be asked for a key while it runs;
more keys cost bitrate. It is shorter now when a key picture is among the last 100 ms waiting (before: 33 ms at 60 fps).

Changed on purpose: the rule of d4c10e46 "at most 10 ms over 2 periods" was a bound on the guess. A picture may now
really wait up to 100 ms, but only in a queue that is empty again within 50 ms.

## Bridge (Integra, Goggles 2)

goggles-bridge f1530642 `engine.py:347,383-393`: a queue of 1 picture, the reader waits (`put(timeout=.1)` in a loop) until
it is taken, nothing is dropped for age or number. The only drop is a picture over the size limit. No change; the
files are pinned by hash anyway.

## Cost notes
