# Lane 172-n3: DJI Goggles N3 usable from the program WINDOW (release 1.7.2)

Worktree `C:/dev/ggl-wt/172-n3`, branch `wip/172-n3-window` from `origin/main`. Code + unit tests + docs
only. **No N3 on this PC** (Andrey 09.12 "N3 нет на руках"); every goggles-path change here is
**not live-verified (needs an N3 tester)**. Live confirmation = community (#112 / #293) and Andrey's N3 later.

Andrey 14.12: "В программе я вижу только Google 3 и Integra… Почему там нету никаких упоминаний, что N3 тоже
работает?" So the window must (a) mention the N3 truthfully, and (b) offer the working, community-tested
experimental picture path from the window itself, not only from a console flag.

## The problem in the released window (origin/main, before this lane)

- `gui/home.py goggles_on_usb()`: an N3 (`code=='zv300'`, `verdict=='not_zv902'`) falls through to the last
  `return 'ready', '<name> connected.', name` — the **Goggles-3 "ready + Start"** path. `listing_payload`
  then adds `before=BEFORE_START_G3`. So Home shows "DJI Goggles N3 connected." with a plain **Start** that
  looks like a Goggles 3 Start. (The launcher's `device_profiles.dispatch('zv300')=='refused'` stops any packet
  at run time, so nothing is sent — but the window is misleading, and it never says the N3 picture works.)
- The N3 picture path is real and merged (1.6.9): console flag `--experimental-n3-stream`
  (`shramko_goggles_link.n3_stream_mode` -> `n3_adb.run` activate -> `n3_video` bridge -> `n3_restore_stock`).
  It is reachable only from a console, never named in the window.

## Design (reuse only; no new device commands)

The picture path, activation, stop/restore and the refuse-before-any-packet guard all already exist and are
what 1.6.9 ships. This lane adds **no new device command, no new hack** — it surfaces the existing
`--experimental-n3-stream` session in the window, exactly as `--experimental-n3-report` is already surfaced
(same `Session.run_session` mechanism, same consent gate), and it makes Home tell the truth about the N3.

1. **Firmware map as data + doc.** New pure-data module `orchestrator/n3_firmware.py`: `{fw: (verdict, source)}`
   with `verdict in {'picture','wall','unknown'}` and `verdict(fw)` / `summary()` helpers. No USB, no I/O.
   `docs/n3-firmware.md` rewritten to the same map (picture / wall / unknown, each with its issue source).
   Sources (read-only `gh`): #293 fw `01.00.0400` picture (ADB+stream, ~47-49 fps, build v1.6.7-n3-test-9);
   fw `01.00.0900` picture (the fw the N3 work is built/tested on, #7); `01.00.0600` partial (answered, driver
   missing on tester PC); `01.00.1100`/`01.00.1300` wall (DUML ok, ADB refused `ack=c0 body=d6`, #309);
   `01.00.0500` and older wall (the command channel does not start); everything else unknown.

2. **Window — N3 shown truthfully, experimental Start from the Goggles screen.**
   - `gui/home.py goggles_on_usb()`: an N3 returns `('ready', <truthful N3 text>, 'DJI Goggles N3', 'n3', {...})`.
     `listing_payload` passes `path='n3'`. Home JS treats `path==='n3'` as "boxed" (like a Goggles 2): it
     **hides Home's own Start**, shows the N3 sentence and an **Open the Goggles screen** button. Home never
     auto-streams to an N3.
   - `gui/goggles.py`: new `GogglesApi.n3_stream(risk_ack)` -> consent gate ->
     `Session.run_session('n3_stream', [N3_STREAM_FLAG])`. The Goggles screen gets an EXPERIMENTAL N3 picture
     block (consent naming the risks honestly: experimental, community-tested on fw 0400/0900, root ADB stays
     on after Stop until `--stop`/power-cycle, DJI screen comes back on Stop) + a Start. The N3 readiness
     report block stays.
   - Stop: the normal session stop (`Session.clean_stop`) already raises `KeyboardInterrupt` into the launcher,
     whose `n3_video` `finally` runs `n3_restore_stock` (DJI screen back). No new stop code.
   - Honest text for non-picture firmware: the consent and the firmware page say plainly that DJI closed the
     way in on some firmware; the readiness report (already there) reports the actual firmware over adb; link
     to the firmware page and to #112 for how to help. Nothing is sent to the goggles on those firmware.
   - All strings via `i18n.tr(key, english)` + matching `en.json` key (other languages fall back to English
     until translated, per the i18n contract).

3. **Multi-device (rules of 171-multi-panel).** The N3 is chosen only by its bus name: `n3_adb.refuse_usb`
   already refuses unless the **one** DJI device on USB is an N3 by name; a Goggles 3 / Integra next to it is
   never touched. The receiver/bridge paths keep refusing zv300. No change needed beyond keeping these guards.

4. **Tests** (neg control = fail on origin/main): firmware map; Home shows the N3 as its own `path='n3'` and
   not a Goggles-3 Start; `GogglesApi.n3_stream` consent + the `n3_stream` kind/flag. ruff clean; targeted
   pytest only (lead runs full gates + the heavy Edge i18n test later).

5. **Tester text** `docs/wip/172-n3-tester.md` (what to install, what to press, what to report). No GitHub writes.

## Status

- [x] 0. Design (this file). Worktree + branch from origin/main.
- [ ] 1. Firmware map: `orchestrator/n3_firmware.py` + `docs/n3-firmware.md` + `tests/test_n3_firmware.py`.
- [ ] 2. Window: Home N3 state (`path='n3'`), Goggles `n3_stream` consent+Start, i18n, HTML.
- [ ] 3. Tests (neg control), ruff.
- [ ] 4. Tester text `docs/wip/172-n3-tester.md`.
- [ ] 5. Push `wip/172-n3-window`.

## Cost notes

- Read the brief's evidence summary instead of re-reading long issues; confirmed only fw numbers + fps in
  #293/#309 with `gh ... --json body -q .body | grep` (two short reads).
