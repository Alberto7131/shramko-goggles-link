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
- [x] Negative control on c1ffce3d: NEG OK. 6 mutations of the rule and the cause word, each caught. 23 related test files:
  349 passed, 1 skipped; ruff clean. Not run: gates, whole suite, builds, any live run.
- [x] Experiment capgap.py, 22.12.2026 16:39-16:42, result below. Liftoff closed, monitor back at 3840x2160 at 30 Hz.
- [ ] Independent review; then the live check on Goggles 3 (below).

## Design

A picture is late by the time it really waited in the queue, not by how many stand behind it. Up to 2 periods: it goes
out. Longer: it still goes out while the queue drains (the send before took less than half a period), for 50 ms from the
first such picture (`CATCH_UP_S`) and never older than 100 ms (`CATCH_UP_AGE_S`); a queue still behind after that is a
standing one and is cut. More than 12 waiting
(`BURST_MAX`) are cut: the receiver holds 16 and throws all away at the 17th. The last picture waiting always goes.
Why: a send takes 0.4 ms (p50, 2 ms at most, 302,000 pictures), so a burst is gone in a few ms, while a drop on this path
costs the picture up to the next key (1 a second). Only the ffmpeg path with read times changed (default framing, also
macOS `sck`); `--framing flv` keeps its 2 periods of capture age, the native helper everything.

What a drop still costs: the wait for the next key by time, up to 1 s. ffmpeg cannot be asked for a key while it runs;
more keys cost bitrate. It is shorter now when a key picture is among the last 100 ms waiting (before: 33 ms at 60 fps).

Changed on purpose: the rule of d4c10e46 "at most 10 ms over 2 periods" was a bound on the guess. A picture may now
really wait up to 100 ms, but only in a queue that is empty again within 50 ms.

Log: `Low picture rate: picture frozen 907 ms at 6.8 s: the sender's queue dropped ...`, once per gap of 100 ms or more,
through `on_stats`. It starts with the low-rate prefix on purpose: the launcher always logs that, `deadman.FLOW_LINES`
never takes it for progress, `gui/stream.LOW_RATE_LINE` does not match it. The send line's new part stands in front of
`stats_tail`, because `timeline.STATS_TAIL` ends the line.

## Replay (old c1ffce3d against this branch, ms: freeze / oldest picture shown / normal after)

`python -X utf8 tests/u186_replay.py --old c1ffce3d`; made-up cases: the worst of 5 positions of the key picture.

| Case | old | new |
|---|---|---|
| 7 recorded gaps, dropped pictures put back, 4 together | 234-962 / 6-11 / 172-901 | 66-77 / 15 / 4-5 |
| 60 fps, holes 64 / 100 / 150 / 250 ms, 4 / 6 / 8 / 8 together | 951-1051 / 5-9 / 805-955 | the hole + 0-2 / 15-28 / 5-6 |
| 100 fps, the same | 951-1051 / 5-9 / 805-955 | the hole + 0-2 / 15-28 / 6-35 |
| link stands still 0.06 s (60 / 100 fps) | 891 / 64 / 895 | 78 and 73 / 64 / 14 and 28 |
| 0.3 s | 951 / 304 / 955 | 751 / 304 / 755 |
| 1 s | 1009-1016 / 1004 / 955 | the same / 1004 / 755 |
| 3 s | 3009-3016 / 3004 / 955 | the same / 3004 / 755 |

"Oldest" in a stall is the picture in the write that stood still, not one from the queue. A link that takes 0.9-1.1 of a
period per picture: one late picture, then the cut (p95 of the age: 19-21 ms at 60 fps up to 1.0, as before). The recorded
rows do not show how the dropped pictures came (they have no row): 4 at the end of a hole is made up, as is the model of
the link (a plain blocked write, no socket buffer).

## Bridge (Integra, Goggles 2)

goggles-bridge f1530642 `engine.py:347,383-393`: a queue of 1 picture, the reader waits (`put(timeout=.1)` in a loop) until
it is taken, nothing is dropped for age or number. The only drop is a picture over the size limit. No change; the
files are pinned by hash anyway.

## Experiment: why pictures come together

`capgap.py` from the analysis, unchanged but for the tree it imports (this one). Before it 90 s without another test run
or ffmpeg; 21 samples during it found none. Six parts of 20 s, 60 Hz:

| Part | fps | grab holes a minute (longest) | read holes a minute | without a grab hole | reads with 3 / 4+ |
|---|---|---|---|---|---|
| S strip, game minimised | 60.0 | 0 (17 ms) | 0 | 0 | 0 / 0 |
| G menu in front | 59.7 | 0 (34 ms) | 43 | 43 | 0 / 0 |
| GS both | 60.0 | 0 (34 ms) | 0 | 0 | 0 / 0 |
| GS both | 59.9 | 0 (33 ms) | 0 | 0 | 0 / 0 |
| G menu in front | 58.1 | 0 (34 ms) | 193 | 193 | 0 / 0 |
| S strip, game minimised | 60.0 | 0 (17 ms) | 0 | 0 | 0 / 0 |

- ddagrab did not stand still in any part: cause 2 of the analysis is not what happened here. The holes of 50 ms and more
  are behind the grab, between it and the read: the encoder step, or the reader.
- They come only with the menu in front and nothing else moving. The game's load alone is not it (GS has it too), and our
  reader hardly (the same reader is clean in S and GS). Left: the encoder step while the game has the screen to itself.
- Not told apart: the strip gives a new picture at every refresh AND keeps the game from drawing straight to the screen.
  Not known: which of the two matters.
- No read brought 3 or more pictures, so the moment that made the old queue drop did not come up in these 40 s of G. How
  close together the pictures came after a hole is not in the script's output.
- A longer G run with a row per picture (`caprows.py`, scratchpad) was started once and gave no data: the monitor did not take
  the 1080p mode, and at 4K the encoder refuses this command. Not repeated: someone had used the PC seconds before.

## What only real goggles can show

That the picture no longer freezes, and the latency around a burst. Live check: Goggles 3, Liftoff Micro Drones in its menu in
front, Auto, 60 Hz, 10 minutes, twice (1.8.5 and this branch). Read in the log:
- `picture frozen ... the sender's queue dropped`: none on this branch;
- the send line's `most at once` 4 or more and `late-dropped` unchanged at that moment: a burst came and went through;
- `lat p95` and `send->push p95`: not above 1.8.5's.
Then pull the USB cable's load up (a second adb push) or use a USB 2 port: `late-dropped` rises, `lat p95` is back within
a second.

## Not verified

- The real arrival times of dropped pictures (no row in any recording); r3 and a3 may have had another trigger.
- A process that stalls (cause 4) for over 100 ms still costs a drop, and `measured cause: link` can then be wrong: the queue
  sees how long the sender was away, not why.
- The tinkerglass receiver's own queue size (BURST_MAX is made for eyepiece_bridge's 16).

## Cost notes

- Most turns went into the tests of other lanes that pinned the count rule or used the ffmpeg queue for the native helper, and
  into the drain rule (a deadline alone let a slow link send late pictures for 50 ms). A list of tests that build a FreshQueue
  without `on_need_idr`, and the receiver's queue size in `docs/agent-map.md`, would have saved both.
