# 1.7.1: the PC screen on goggles with the analog Permanent mode (coexist design)

Status: design rev 2 (after the device-safety adversary, HOLD), 13.12.2026, read-only work (no adb, no goggles, nothing
built or run). English. Owner: lane `171-analog`.
Cites: `tg:` = `C:/dev/ggl-wt/_ref/tinkerglass-f5042f0/` (f5042f0; `session.c`, `tgd.c`, `tgd.h` under
`device/runtime/tgd/`), `pkg:` = the analog v0.5.1 package (`analog_cli.py`, `menu/orchestrator/analog_menu.py`), `dg3` =
`orchestrator/deploy_goggles3.py`, `wd` = `goggles-mods/dist/natartos_watchdog.sh`, `rig:` = `C:/dev/ggl-wt/lead-tools/rig/kit/`.
Measured 13.12 (fw 01.00.1600/38460, Permanent, usb-off, bus REV_0504): after power-on Permissive, /vendor ro, nothing of
ours, tgd boot session running, `run/analog/status` tone=grey value=Off with O4 chosen, no `analog_view`. No 1.7.0 run
was made on these goggles (the rig refused it, `rig:run_live.py:790-792`), so section 1 is by code only.

## 1. What 1.7.0 does on these goggles, and what tgd does at each step

| # | 1.7.0 | tgd / tinkerglass at that moment |
|---|---|---|
| 1 | Guard: REV_0504 is not `REV_0540` and no interface under tinkerglass' GUID (usb-off), so `present()` is False (`orchestrator/tinkerglass_guard.py:28-29,140-147`) and `reach_service_mode` sends DUML and raises adb (`shramko_goggles_link.py:1438-1470`). | Nothing: its USB mode is off; `tg-usbd` outlives sessions (`session.c:294`). |
| 2 | Read-only gates (`dg3:1187-1190`, `956-976`). | Nothing. |
| 3 | `take_guard`: ends an old watchdog, `tmp_probe` sees `Permissive` and calls the folder "refused" (`dg3:1828-1832`), so the closed order `selinux_first` (`dg3:1743-1746`). | Nothing. |
| 4 | `permissive_first` -> `selinux_permissive` finds permissive (`dg3:782-789`) -> `_adopt_permissive` (`dg3:700-717`): 1600 is not in `KNOWN_BUILDS` (`dg3:44`), so a structural search for one match (`dg3:684-695`). One match reading the permissive word: `selinux_wrote=True` and the false line "an earlier run did not finish ... set back to enforcing when this run ends" (`dg3:711-712`), `_owed()` gives the watchdog a restore file. Else `unrestorable` (`dg3:714`), and every exit prints RECOVERY claiming "permissive when this run began" (`dg3:1539-1541`, `751`). Which branch 1600 takes: not known. | tgd made it permissive at boot, after its gates (`session.c:663-672`, `tg:.../selinux.c:18-50`); tinkerglass never sets it back (`pkg:analog_menu.py:506-509`). |
| 5 | `ui_state` (`dg3:1207`): tgd's modded `dji_glasses` maps `/vendor/tinkerglass`, not `natartos`, so `UI_STATE` counts it as `stock` (`dg3:1379-1382`); no "earlier receiver" branch. | Its UI is a child of tgd, `init.svc.dji_glasses` is `stopped` (`session.c:388`, `tg:docs/architecture.md:92,98`). |
| 6 | `/vendor` rw, push `/vendor/natartos`, ro (`dg3:1215-1237`). | Holds its index open read-only (`session.c:492-494`); its admission flock was released (`session.c:657`). A ro remount beside its read-only mapped files: expected fine, not verified. |
| 7 | `inject.sh`: sleep 3, `stop dji_glasses` (no-op: already stopped), `kill $(pidof dji_glasses)` = SIGTERM to **tgd's UI**, sleep 1, own loop starts `/system/bin/dji_glasses -g -f` with our `LD_PRELOAD` (`goggles-mods/dist/inject.sh:27-34,48-56`). | `waitpid` sees its UI die (`session.c:826-827`), `stop_apps` (kills `analog_view` if any, `:830`), no restart request so `record_crash("killed by signal 15")` writes `state/last_crash` (`:836`, `:200-208`), crash count 1 (window reset, session older than 120 s, `:837-840`), sleeps 2 s (`:43,:848`) and **respawns its modded UI** (`:850-855`). |
| 8 | Loader poll finds our loader in an environ (`dg3:1262-1269`), bridge starts. | Two `dji_glasses` processes run: ours and tgd's. Each exec has one `LD_PRELOAD` (`session.c:409`, `inject.sh:54`). tgd never looks at other UIs while it supervises (`kill_leftover_ui` only in `stop_stock`, `session.c:328-344,395`). What two UIs do to planes, buttons, DUML: not known. |
| 9 | (during the run) | tgd's UI healthy at 35 s: session goes on beside ours. Not healthy, or 3 deaths in 120 s: `restore_stock` = init `start dji_glasses` (a third UI) and the session ends (`session.c:841-847,857-881,884-890`; limits `tg:device/sdk/tg_contract.h:134-140`). |
| 10 | Stop (`dg3:2105-2145`, closed branch `2119-2122` -> `_closed_stop` `1942-1966`): kill our loop and UI, then `start dji_glasses` because the service is not `running` (`dg3:1505-1506`, `wd:140`). `_stock_ok` then passes on tgd's modded UI counted as stock (`dg3:1405-1406`, `wd:106-110`): a false "own dji_glasses again". Adopted case: the watchdog writes **enforcing** (`wd:164-193`). Unrestorable case: `_closed_watchdog_stop` waits 30 s for an enforcing read that cannot come (`dg3:1918,1924-1939`), stop 'left', RECOVERY. | If its session still runs: its modded UI plus init's stock UI. Under enforcing the mods lose what needs permissive (`ptrace`, `EVIOCGRAB`, su to `dji_services`: `tg:docs/architecture.md:100-106,112-115`), until power-off. |

Boot counter: `attempts` is counted only by `tgd boot` and given back at the first healthy UI (`session.c:601-644,76-82,
857-868`). The attempt is open from `tgd boot`'s start (`session.c:706`) until the modded UI is healthy, 35 s after its
last spawn (`:857-868`), not "the first 35 s after power-on". A failure while it is open is a failed start (`:844,:878`,
`62-74`); two such boots pause boot start until `tg arm` (`TG_LIMIT_BOOT_ATTEMPTS_MAX 2`, `tg_contract.h:136`;
`session.c:629-635`). A host's stop while it is open gives it back (`:737`, also before the takeover `:687-692`), so the
counter is not at risk from option C. `started=` in the session file is wall clock, rewritten at every spawn and at
healthy (`session.c:709,804,821,854,865`): not an age. Age = `/proc/<ui>/stat` against `/proc/uptime` (`session.c:212-226`).
Does tgd fight our loader? Not while it supervises. A starting session SIGTERMs every UI whose cmdline is
`/system/bin/dji_glasses` or `dji_glasses` (`session.c:328-344,362,395`): our loop's UI matches (`inject.sh:56`).

State after our normal exit (by code): /vendor ro, `/vendor/natartos` left (`dg3:1314-1316`); SELinux enforcing
(adopted) or permissive plus a RECOVERY text (unrestorable); one to two UIs; menu ANALOG likely broken until power-off
(live only); `state/last_crash` holds our SIGTERM unless a later healthy UI cleared it (`session.c:863-864`). After the
next power-on tgd's gates (`session.c:535-672`) pass as before, if our run did not overlap an open attempt.

## 2. Read-only markers (adb after service mode, before any write)

| Marker | Read | Source |
|---|---|---|
| T1 installed | `[ -x /vendor/tinkerglass/current/bin/tgd ]`; also true for a Temporary (RAM) install | `pkg:analog_menu.py:53-54,423,690-706`; `tg_contract.h:13` |
| T2 Permanent | `ls state/armed state/disabled`; `grep ' /vendor/tinkerglass ' /proc/mounts` (tmpfs = RAM install) | `tgd.c:215-218`; `tg_contract.h:23,65-66`; `tg:.../install.c:30-32,153-161` |
| T3 session | `cat /data/tinkerglass/run/session` = `mode=boot|start tgd=P ui=Q started=W healthy=0|1 dir=v...`; `/proc/P/cmdline` = `.../tgd boot|start`; Q maps `/vendor/tinkerglass` | `session.c:415-421,592-593,887-888,409` |
| T4 counter, record | `cat state/attempts last_boot last_crash` | `tg_contract.h:67,70-71`; `session.c:52-58,200-208` |
| T5 analog live | `cat run/analog/status` (home text: `pid=`,`start=` then `tone=`,`value=`); `pidof analog_view` | `tg:mods/analog/entry.c:151-202,465-474,543`; `tg_status.h:9,196`; `tg:mods/analog/test/entry_test.c:283-303` |
| T6 SELinux | `getenforce; cat /sys/fs/selinux/enforce` (today's read) | `dg3:387-397` |
| T7 boot markers | `getprop init.svc.tinkerglass_boot init.svc.tinkerglass init.svc.dji_glasses`; `cat /proc/uptime /proc/sys/kernel/random/boot_id`; our marker `/data/local/tmp/natartos_tg_paused` | `tg:device/runtime/boot/boot.rc:22-32`; `session.c:388` |

T5 states (`entry.c:168-198`): grey/Off = not live; red/Failed ("Back to O4", `:171-172`) = not live; amber
(Starting, Searching, No video, Stopping), blue (Pick a channel, Paused), green (picture) = live. T5 counts only when T3
holds and its `pid=` equals the session's `ui=`: `run/` is on /data and survives power-off, and `clear_run` removes only
tgd's own files (`session.c:125-136`), so a status without a session is stale and ignored.
All are `cat`/`ls`/`getprop`/`pidof`//proc reads, the class of today's pre-write reads and the rig's `state_goggles`
(`rig:run_live.py:262-263`). Never `tgd status` from this path: its shared non-blocking flock on `run/session.lock`
(`tg:device/runtime/common/tgc.c:180-188`) can make a boot session that tries its lock in that instant give up for that
boot (`session.c:586-591`). `tgd stop` takes the same flock every 100 ms (`tgd.c:85-95`), so it is used only inside the
command that proved T3 (rule S). Enforcing does not mean "no session": the SELinux switch is gated by `boot &&` only
(`session.c:664`), a host session runs under whatever it finds, and a 1.7.0 run leaves a boot session under enforcing
(section 1 row 10). Under enforcing the root shell may not see `dji_services` processes (`dg3:1409-1412`).

## 3. Options, ranked by safety, then usefulness

1. **(B) Refuse** while anything reads as doubt. Zero writes. Alone, the PC screen is unusable on Permanent goggles.
2. **(C) Hand over through tinkerglass' own stop**: `tgd stop` (stop request; the session stops apps, cores, its UI after
   settle, starts init's UI, gives an open attempt back: `session.c:727-743`; `tgd.c:412-418`). The package's own stop on a
   Permanent install is `boot_never`: `tgd stop`, then `safe on`, under its lock (`pkg:analog_menu.py:836-841`); its
   `:686-688` is never reached on Permanent (`:677-678` refuses first). Then init's UI at least 20 s old
   (`tg:docs/safety.md:104-110`, `session.c:228-237`), today's PC screen with SELinux not ours. ANALOG returns at the next
   power-on by code (needs the /cache trigger, `safety.md:100-104`; G8 steps 8-9).
3. **(C+) C, plus give the session back at exit**, only through init: `setprop dji.tinkerglass.ping 1`, read
   `dji.tinkerglass.pong` (`boot.rc:19-20`), then `start tinkerglass` (`boot.rc:28-32`), or a menu-cli verb under the
   package's lock. Never `tgd start --detach` from the adb shell: `daemonize` only calls `setsid` (`session.c:456-478`),
   and stopping adbd kills its cgroup, children included (`boot.rc:34-35`); the session's UI would die with it after init's
   UI was stopped, and nothing restarts a UI for that boot (`safety.md:109-110`). Only after Q6.2.
4. **(A) Run beside the live session**: rejected (section 1).

**Chosen for 1.7.1: C for a healthy, not-live, Permanent boot session, inside one guarded goggles command under the
analog lock; B for every other state with tinkerglass present; C+ only after Q6.2.** If Q6.1 is no, 1.7.1 ships B.

### Exact rules (deploy and `--uninstall`)

- **Lock (L).** Before the first T read, take the package's folder lock non-blocking: `mkdir` of
  `%TMP%/shramko-analog-goggles.lock` with an `owner` line (`pkg:analog_cli.py:196-205,268-270`; the GUI uses the same
  name, `gui/analog_runner.py:82`); held until the run ends, freed in `finally`. Held by someone else: B6. Without T1 it
  is freed after the reads.
- **Reads.** `tg_state(adb)` (new, `dg3`): one shell command printing T1-T7 with an end marker (like `WD_PROC`,
  `dg3:1359-1361`); a missing or unreadable item is doubt.
- **No T1.** Enforcing: today's path. Permissive: today's adopt path, its line reworded "SELinux was already permissive
  (cause not known)" (`dg3:711-712`; the analog Temporary leaves it so, `pkg:analog_menu.py:495-509`).
- **T1 + Enforcing.** B3 if `init.svc.tinkerglass_boot` or `init.svc.tinkerglass` is `running`, or `run/session` exists
  or cannot be read, or `init.svc.dji_glasses`=stopped with no UI of ours. **B2b** if `armed` present, `disabled` absent,
  `tinkerglass_boot` empty and uptime < 180 s (`tgd boot` not run yet: trigger ~11 s after the stock UI,
  `safety.md:109`). Else (`tinkerglass_boot`=stopped, or uptime >= 180 s, or not armed, or disabled): today's path.
- **T1 + Permissive.** A running natartos watchdog (old run): B8 (its stop could write enforcing or start a UI,
  `wd:140,164-193`). T2 tmpfs, or T3 with `mode=start`: B7. T3 with `mode=boot`, `armed`, no `disabled`: owner
  `tinkerglass` (`SESSION['selinux_owner']`); then B1 if T5 live, B2 if `healthy=0`, else C. No T3: our marker with
  this `boot_id` = owner `tinkerglass`, no handover (paused by us earlier this power-on); else B3 (crash-loop wording
  when `last_crash` exists: `session.c:841-846` end the session, SELinux stays).
- **Owner tinkerglass** means: no `_adopt_permissive`, no address search, no devmem, no restore file, no `_owed()`;
  `tmp_probe` ignores `Permissive` for the order; `restore_enforcing`/`_closed_watchdog_stop` never wait for enforcing;
  start log from `mode=` (texts below).
- **C order.** (1) GUI P1, or `--pause-analog` on `--cli` (else B5); asked after the reads, lock held. (2) `_done(
  DONE_TG_PAUSED)`. (3) Rule S, one goggles shell command, adb timeout >= 35 s (`TGD_STOP_WAIT_MS` = 15+5+6 = 26 s,
  `tgd.h:44`): re-read `run/session`; same `tgd=`,`ui=`, `mode=boot`, `healthy=1`, empty `pidof analog_view`, T5 not
  live, else print `REFUSED_B1`/`REFUSED_B3` and stop nothing; then write the marker (`boot_id` + the session line) and
  run `tgd stop`. (4) After a timeout or non-zero exit: re-read T3 and `init.svc.dji_glasses`, then B4 or go on. (5) Wait
  for one UI, mapping neither tree, at least 20 s old (`/proc` age as `session.c:212-226`). `tgd stop` is never retried
  and never sent without rule S: with no session it starts init's UI itself (`tgd.c:412-418`).
- **Unwind.** `_STEP_DONE` reset (`dg3:1191`) moves before the handover; the handover has its own try/finally before
  `take_guard` (`dg3:1193`; deploy's try opens at `:1196`). With `DONE_TG_PAUSED` every exit, Ctrl+C included, ends with
  the ANALOG power-cycle line; `stopped_before_selinux_line` (`dg3:745-755`) and the H8 text never say "nothing was
  changed".
- **UI classes.** `UI_STATE` gets `foreign=` for a `dji_glasses` mapping `/vendor/tinkerglass`; `_stock_ok` needs no
  `foreign`; `restore_stock_ui` sends no `start dji_glasses` while a `foreign` UI runs (`dg3:1505-1506`). Same in the
  watchdog: `stock_glasses` (`wd:106-110`) excludes such a UI and `restore_stock_ui` skips its `start` (`wd:140`) with a
  log line; hash change accepted (tests pinning watchdog lines updated).
- **Uninstall with owner tinkerglass** (`dg3:2155-2185`): no `take_guard` watchdog, no SELinux step (none owed; else its
  `stop_by_watchdog` act starts init's UI beside tgd's, `dg3:2125`, `wd:140,210-228`). The PC alone: pkill bridge, kill
  our loop and UI, no `start` while `foreign` runs, rw, rm, ro, check. Other T1 states: deploy's B rules.

### Files and functions

- `orchestrator/deploy_goggles3.py`: new `tg_state`, `analog_lock`, `tinkerglass_handover(adb, log)` (B rules, rule S,
  marker, UI age); `deploy` calls them after `vendor_gate` (`dg3:1190`); `take_guard`/`tmp_probe` (`1729-1746`,
  `1828-1832`), `_adopt_permissive` line (`711-712`), `selinux_permissive` (`782-789`), `stopped_before_selinux_line`
  (`745-755`), `restore_enforcing` (`1537-1544`), `_closed_stop`/`_closed_watchdog_stop` (`1909-1966`), `UI_STATE`/
  `ui_state`/`_stock_ok`/`restore_stock_ui` (`1379-1406`, `1478-1521`), `uninstall` (`2155-2185`).
- `goggles-mods/dist/natartos_watchdog.sh`: the `foreign` rule (new hash, `verify_dist` sums).
- `shramko_goggles_link.py`: P1 after the reads; `--cli` needs `--pause-analog`, else B5; `stream_rounds` (`:2232-2261`)
  runs later rounds through the marker rule. `gui/stream.py`: refusal codes to texts. `gui/analog.py` unchanged
  (`pc_screen_gate`, `:997-1004`, covers only this window's Try; the lock covers the rest).

### User texts (English; P1 and the end text are "by code" until G8 steps 8-9 pass, results recorded)

- P1: "These goggles have Analog FPV (Permanent). The PC screen pauses it: ANALOG leaves the goggles' menu until you
  switch the goggles off and on. Continue?"
- B1: "Analog FPV is showing its picture now. Choose O4 in the goggles' menu, then start the PC screen again. Nothing
  was changed on the goggles." Log for red: "Analog FPV reports Failed (Back to O4): not running, not a refusal."
- B2: "The goggles are still starting Analog FPV. Wait one minute, then start again. Nothing was changed on the goggles."
- B2b: "The goggles are still starting. Wait one minute, then start again. Nothing was changed on the goggles."
- B3: "Analog FPV is installed, but this program cannot tell its state. Open the Analog FPV panel (Status, Boot off or
  Remove), then start again. Nothing was changed on the goggles." Crash loop: "Analog FPV stopped after repeated
  faults; ..." then the same panel line.
- B4: "Analog FPV did not pause when asked, so the PC screen did not start. Switch the goggles off and on. Nothing of
  this program was put on the goggles."
- B5 (CLI): "These goggles have Analog FPV (Permanent). Add --pause-analog to pause it until the next power-on."
- B6: "The Analog FPV panel or its command line is working on the goggles. Start again when it has finished. Nothing
  was changed on the goggles."
- B7: "Analog FPV was started from a computer (Temporary). End it in the Analog FPV panel first. Nothing was changed."
- B8: "An earlier run of this program is still ending on the goggles. Wait two minutes, then start again."
- Log, start: `mode=boot`: "SELinux was already permissive: tinkerglass' boot start switched it at power-on. This run
  writes nothing to it." Marker: "... permissive since this program paused Analog FPV earlier in this power-on."
- End: "SELinux left permissive as found. The PC screen has ended: switch the goggles off and on to get ANALOG back."

### Tests (new `tests/test_tinkerglass_coexist.py`, fake adb with scripted answers; NEG against `b5b3a90` with
`neg_control.py --files orchestrator/deploy_goggles3.py goggles-mods/dist/natartos_watchdog.sh`)

1. Permissive + T3 boot: no devmem or search call, `selinux_wrote` False, no "earlier run" (fails today).
2. `restore_enforcing` with owner tinkerglass: no RECOVERY, the end line. 3. `take_guard` with owner: `guarded`.
4. `deploy`: rule S command before any `remount`; `inject.sh` only after UI age >= 20 s (fake clock); adb timeout >= 35 s.
5. B1, B2, B2b, B3, B6, B7, B8: zero writes (no `remount`, `tgd stop`, devmem, push, `setsid`, mkdir on the goggles).
6. Enforcing + T1 + `tinkerglass_boot`=running + unreadable session file: B3, no devmem, remount or inject.
7. TOCTOU: the fake flips T5 to live between the reads and rule S: `REFUSED_B1`, no `tgd stop`.
8. RAM: tmpfs line, or `mode=start`: B7 (tests 1-5 also run with a RAM fixture).
9. Second round: marker with the current `boot_id`, no T3: owner tinkerglass, no handover, no B3; other `boot_id`: B3.
10. T5 stale (`pid=` not the session `ui=`, or no T3): ignored; red/Failed: not live.
11. Ctrl+C after `DONE_TG_PAUSED`: the ANALOG line, never "nothing was changed".
12. `ui_state` `foreign`; `_stock_ok` False; `restore_stock_ui` sends no `start` beside `foreign`.
13. `uninstall` with owner tinkerglass: no watchdog push or start, no `start dji_glasses`.
14. Watchdog (fake /proc, `WD_` env as the existing watchdog tests): a tinkerglass-mapped UI, service stopped: no `start`.
15. Controls (pass on both): no T1 keeps today's commands byte for byte (adopt line text aside).

## 4. Rig change (`rig:run_live.py`, `rig:live_lib.py`)

- New precondition `--goggles-state tinkerglass`: `rig:run_live.py:790-792` accepts `Permissive` only with T1, T2 armed
  and no tmpfs, T3 `mode=boot healthy=1` with a live `tgd boot`, T5 not live, /vendor ro, nothing of ours, no watchdog.
  `check_after`/`goggles_back` (`rig:live_lib.py:240-250,407-422`) in that mode expect Permissive after C.
- `state_goggles` (read-only) adds T1-T7 before and after: `getenforce`, enforce file, /vendor and /vendor/tinkerglass
  mount lines, `pidof tgd` + cmdline, `pidof analog_view`, per-pid maps of `dji_glasses`, the three `init.svc` props,
  uptime, `boot_id`, our marker, `run/session`, `run/analog/status`, `state/*`, `tail -n 40 log/tinkerglass.log`
  (`tg_contract.h:24,55`), our watchdog and inject log tails. Never `tgd status`.
- Verdict lines: attempts and last_boot before = after; no new "killed by signal" in last_crash; after C: no session,
  one `dji_glasses` mapping neither tree, service running.

## 5. G8 coexist checklist (fixed build, lead, goggles lock, evidence under `.../train-171/analog/coexist/`)

1. Power on, wait at least 180 s. R0: Permissive, ro, nothing of ours, `tgd boot` healthy, attempts 0, O4 chosen.
2. B1: ANALOG (bench drone picture), PC screen: B1, R1 = R0. Choose O4: O4 picture present.
3. B2b (only once rule B2b is built and tested): power cycle, PC screen within 30 s: B2b or B2, zero writes;
   `tinkerglass_boot` and uptime logged; attempts unchanged and last_boot "ok" after 180 s.
4. O4 -> PC screen -> P1 -> log: owner line, rule S ok, marker written, UI age wait, no SELinux search or write -> 60 s.
5. Exit -> R2: Permissive, ro, nothing of ours running, no session, one stock `dji_glasses`, attempts and last_boot as
   R0, no new last_crash, the end text.
6. Second PC-screen start in the same power-on: no B3, no handover, picture 60 s, exit as step 5.
7. Goggles' menu without a power cycle: ANALOG absent (C); O4 picture present.
8. Power cycle -> R3: `tgd boot` healthy, ANALOG in the menu, ANALOG picture, back to O4; attempts 0, last_boot "ok".
9. Record 7-8 against P1 and the end text; only then they lose "by code".
10. `--uninstall` with `/vendor/natartos` present and a live session: no watchdog started, exactly one `dji_glasses`
    (tgd's), no `start dji_glasses` in any log, session and its files untouched.
11. Temporary (goggles after Remove, Temporary started in the panel): PC screen gives B7, zero writes.
12. Not run: a 1.7.0 run on these goggles; two UIs at once; 01.00.1400 (not verified).

Only a live run can settle: whether the 1600 structural search finds one match (how bad the power-on race is today);
whether adb comes up before `tgd boot`'s gates; whether the root shell reads `/data/tinkerglass/run` and the props under
enforcing; whether `analog_view` hands the O4 radio back after SIGTERM/SIGKILL (`tg:mods/analog/view/load.c:21-30`);
whether the mod rewrites `run/analog/status` at session start; whether adbd's group is killed before power-off; the
goggles' wall clock; `boot_id` readable; what two UIs do to planes, buttons, DUML; behaviour on 01.00.1400.

## 6. Open questions for the analog lead

1. Is `tgd stop` without `safe on` (your `boot_never` does both, `pkg:analog_menu.py:836-841`), run by Goggles Link
   holding your folder lock (by `mkdir`, own `owner` line), acceptable on a Permanent install? Is the O4/ANALOG choice
   and the mod config kept across that stop and the next power-on?
2. Give the session back at exit: through init (`ping`/`pong`, `start tinkerglass`) or a menu-cli verb (e.g. `resume`)
   under your lock? A tgd started from the adb shell is in adbd's cgroup (`boot.rc:34-35`): does it survive an adbd
   restart on these goggles?
3. `run/analog/status`: is `pid=` always the UI's pid (`tg_status.h:196`), is the path stable in the contract, is it
   rewritten at session start, and is `analog_view` the only live-picture process?
4. Which mod features break if SELinux turns enforcing mid-session (a 1.7.0 run did this by code), and what do your
   status and menu show then?
5. Can tinkerglass leave "this boot was made permissive by tgd" with a `boot_id` (e.g. in `last_boot`), so ownership
   does not rest on a session that may have ended (crash loop)?
6. Is tinkerglass' PC Display (`pcdisplay_bridge`) in the pinned bundle? Is it a better path for the PC screen here
   (`orchestrator/tinkerglass_guard.py:34-38` names it)?
7. Does your panel show `last_crash` ("killed by signal 15") left by a 1.7.0 run as a fault, and should users be told?
8. After `analog_view` is stopped (SIGTERM, SIGKILL after 3 s, `session.c:274-319`), is the O4 radio
   (`dji.sdrs_agent_service`, reset and power GPIOs, console; `load.c:21-30`) handed back?
9. Is a tmpfs on `/vendor/tinkerglass` in `/proc/mounts` the stable sign of a RAM install (`install.c:153-161`)?

## Adversary round 1

All 15 findings were checked against the code and hold. None is refuted, all are applied: F1 T1+Enforcing rule; F2 B2b
and G8 step 3; F3 rule S; F4 uninstall without watchdog and the watchdog `foreign` rule; F5 B7; F6 marker and G8 step 6;
F7 T5 states; F8 C+ through init; F9 boot counter paragraph, B2; F10 rule S timeout; F11 `DONE_TG_PAUSED`; F12 `boot_never`
precedent; F13 texts; F14 lock L; F15 G8 steps. Found while checking: `tgd stop` with no session starts init's UI if the
service is not running (`tgd.c:412-418`); the Temporary makes SELinux permissive through our own `selinux_permissive`
(`pkg:analog_menu.py:495-503,675`); an old run's watchdog that still runs would do the 1.7.0 harm (B8).

Cost note: rev 1 spent most turns following one `dji_glasses` through four actors; rev 2 spent most turns verifying
cites across three trees. Line-numbered cites of tgd's stop and supervision (`session.c:686-891`, `tgd.c:85-95,412-418`)
and the analog status writer (`entry.c:151-202`) in the lane notes would have saved ~6 reads.
