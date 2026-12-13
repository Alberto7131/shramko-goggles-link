# 1.7.1: the PC screen on goggles with the analog Permanent mode (coexist design)

Status: design, 13.12.2026, read-only work (no adb, no goggles, nothing built or run). English. Owner: lane `171-analog`.
Cites: `tg:` = `C:/dev/ggl-wt/_ref/tinkerglass-f5042f0/` (f5042f0), `pkg:` = the analog v0.5.1 package
(`analog_cli.py`, `menu/orchestrator/analog_menu.py`), `dg3` = `orchestrator/deploy_goggles3.py`, `wd` =
`goggles-mods/dist/natartos_watchdog.sh`, `rig:` = `C:/dev/ggl-wt/lead-tools/rig/kit/`. Line numbers at the cited commits.
Measured 13.12 (fw 01.00.1600/38460, Permanent, usb-off, bus REV_0504): after power-on Permissive, /vendor ro, nothing of
ours, tgd boot session running, `run/analog/status` tone=grey value=Off with O4 chosen, no `analog_view`. No 1.7.0 run
was made on these goggles (the rig refused it, `rig:run_live.py:790-792`), so section 1 is by code only.

## 1. What 1.7.0 does on these goggles, and what tgd does at each step

| # | 1.7.0 | tgd / tinkerglass at that moment |
|---|---|---|
| 1 | Guard: REV_0504 is not `REV_0540` and no interface under tinkerglass' GUID (usb-off), so `present()` is False (`orchestrator/tinkerglass_guard.py:28-29,140-147`) and `reach_service_mode` sends DUML and raises adb (`shramko_goggles_link.py:1438-1470`). | Nothing: its USB mode is off; `tg-usbd` outlives sessions (`tg:device/runtime/tgd/session.c:294`). |
| 2 | Read-only gates (`dg3:1187-1190`, `956-976`). | Nothing. |
| 3 | `take_guard`: ends an old watchdog, `tmp_probe` sees `Permissive` and calls the folder "refused" (`dg3:1828-1832`), so the closed order `selinux_first` (`dg3:1743-1746`). | Nothing. |
| 4 | `permissive_first` -> `selinux_permissive` finds permissive (`dg3:782-789`) -> `_adopt_permissive` (`dg3:700-717`): 1600 is not in `KNOWN_BUILDS` (`dg3:44`), so a structural search for one match (`dg3:684-695`). One match reading the permissive word: `selinux_wrote=True` and the false line "an earlier run did not finish ... set back to enforcing when this run ends" (`dg3:711-712`), `_owed()` gives the watchdog a restore file. Else `unrestorable` (`dg3:714`), and every exit prints RECOVERY claiming "permissive when this run began" (`dg3:1539-1541`, `751`). Which branch 1600 takes: not known. | tgd made it permissive at boot, after its gates (`session.c:663-672`, `tg:.../selinux.c:18-50`); tinkerglass never sets it back (`pkg:analog_menu.py:506-509`). |
| 5 | `ui_state` (`dg3:1207`): tgd's modded `dji_glasses` maps `/vendor/tinkerglass`, not `natartos`, so `UI_STATE` counts it as `stock` (`dg3:1379-1382`); no "earlier receiver" branch. | Its UI is a child of tgd, `init.svc.dji_glasses` is `stopped` (`session.c:388`, `tg:docs/architecture.md:92,98`). |
| 6 | `/vendor` rw, push `/vendor/natartos`, ro (`dg3:1215-1237`). | Holds its index open read-only (`session.c:492-494`); its admission flock was released (`session.c:657`). A ro remount beside its read-only mapped files: expected fine, not verified. |
| 7 | `inject.sh`: sleep 3, `stop dji_glasses` (no-op: already stopped), `kill $(pidof dji_glasses)` = SIGTERM to **tgd's UI**, sleep 1, own loop starts `dji_glasses` with our `LD_PRELOAD` (`goggles-mods/dist/inject.sh:27-34,48-56`). | `waitpid` sees its UI die (`session.c:826-827`), `stop_apps` (kills `analog_view` if any, `:830`), no restart request so `record_crash("killed by signal 15")` writes `state/last_crash` (`:836`, `:200-208`), crash count 1 (window reset, session older than 120 s, `:837-840`), sleeps 2 s (`:43,:848`) and **respawns its modded UI** (`:850-855`). |
| 8 | Loader poll finds our loader in an environ (`dg3:1262-1269`), bridge starts. | Two `dji_glasses` processes run: ours and tgd's. Not two hook sets in one process: each exec has one `LD_PRELOAD` (`session.c:409`, `inject.sh:54`). tgd never looks at other UIs while it supervises (`kill_leftover_ui` only in `stop_stock`, `session.c:328-344,395`). What two UIs do to planes, buttons, DUML: not known. |
| 9 | (during the run) | tgd's UI healthy at 35 s: session goes on beside ours. Not healthy, or 3 deaths in 120 s: `restore_stock` = init `start dji_glasses` (a third UI) and the session ends (`session.c:841-847,857-881,884-890`; limits `tg:device/sdk/tg_contract.h:134-140`). |
| 10 | Stop (`dg3:2105-2145`, closed branch `2119-2122` -> `_closed_stop` `1942-1966`): kill our loop and UI, then `start dji_glasses` because the service is not `running` (`dg3:1505-1506`, `wd:140`). `_stock_ok` then passes on tgd's modded UI counted as stock (`dg3:1405-1406`, `wd:106-110`): a false "own dji_glasses again". Adopted case: the watchdog writes **enforcing** (`wd:164-193`). Unrestorable case: `_closed_watchdog_stop` waits 30 s for an enforcing read that cannot come (`dg3:1918,1924-1939`), stop 'left', RECOVERY. | If its session still runs: its modded UI plus init's stock UI. Under enforcing the mods lose what needs permissive (`ptrace`, `EVIOCGRAB`, su to `dji_services`: `tg:docs/architecture.md:100-106,112-115`), until power-off. |

Boot counter: `attempts` is counted only at boot and given back at the first healthy UI (`session.c:601-644,76-82,
857-868`); later failures do not count (`session.c:703-706`; `boot_failed` only `if (attempt)`, `:844,:878`). So a run
started after the boot session became healthy changes neither `attempts` nor `last_boot`. A run started in the first
~35 s after power-on (attempt still open) makes a crash loop or "not healthy" a failed start (`session.c:62-74`); two such
boots pause boot start until `tg arm` (`TG_LIMIT_BOOT_ATTEMPTS_MAX 2`, `tg_contract.h:136`; `session.c:629-635`).
Does tgd fight our loader? No, not during supervision; it only respawns its own UI. It SIGTERMs every `dji_glasses`
only when a new session starts (`session.c:395`).

State after our normal exit (by code): /vendor ro, `/vendor/natartos` left (`dg3:1314-1316`); SELinux enforcing
(adopted) or permissive plus a RECOVERY text (unrestorable); one to two UIs (init's stock, plus tgd's if its session
survived), menu ANALOG likely broken until power-off (live only); `state/last_crash` holds our SIGTERM unless a later
healthy UI cleared it (`session.c:863-864`). After the next power-on: our run touched none of `armed`, `disabled`,
`build`, the trigger files or `attempts` (outside the 35 s window), so tgd's boot gates pass as before
(`session.c:535-672`): permissive, session, ANALOG in the menu. Live check needed (section 5).

## 2. Read-only markers (adb after service mode, before any write)

| Marker | Read | Source |
|---|---|---|
| T1 tinkerglass installed | `[ -x /vendor/tinkerglass/current/bin/tgd ]` | `pkg:analog_menu.py:53-54,423`; `tg_contract.h:13` |
| T2 Permanent armed / off | `ls /data/tinkerglass/state/armed /data/tinkerglass/state/disabled` | `tgd.c:215-218`; `tg_contract.h:23,65-66` |
| T3 session running | `cat /data/tinkerglass/run/session` = `mode=boot tgd=P ui=Q started=T healthy=1 dir=v...`; `/proc/P/cmdline` = `tgd boot`, `/proc/Q/environ` has `LD_PRELOAD=/vendor/tinkerglass`; `getprop init.svc.tinkerglass_boot` = running; `getprop init.svc.dji_glasses` = stopped | `session.c:415-421,592-593,887-888`; `tg:device/runtime/boot/boot.rc:22`; `session.c:388,409` |
| T4 counter and record | `cat /data/tinkerglass/state/attempts last_boot last_crash` | `tg_contract.h:67,70-71`; `session.c:52-58,200-208` |
| T5 analog selected / live | `cat /data/tinkerglass/run/analog/status` (tone, value: writer not in our source, format not known beyond the 13.12 read); `pidof analog_view` | measured 13.12; Q6.3 |
| T6 SELinux | `getenforce; cat /sys/fs/selinux/enforce` (today's read) | `dg3:387-397` |

All are `cat`/`ls`/`getprop`/`pidof`//proc reads, the same class as today's pre-write reads (`ui_state`, `selinux_read`,
`tmp_probe`) and the rig's `state_goggles` (`rig:run_live.py:262-263`): no lock rule changes (the goggles lock for the rig,
`ANALOG_LOCK` and the panel slot for the program). Not allowed from the PC-screen path: `tgd status`. It takes a shared
non-blocking flock on `run/session.lock` (`tg:device/runtime/common/tgc.c:180-188`), and a boot session that tries its
exclusive lock in that instant gives up with the stock UI for that boot (`session.c:586-591`). `tgd status` stays with
the analog CLI under `ANALOG_LOCK`. Under enforcing the root shell may not see `dji_services` processes
(`dg3:1409-1412`); a session cannot run enforcing at boot (`session.c:663-672`), so T1 with Enforcing means "no session".

## 3. Options, ranked by safety, then usefulness

1. **(B) Refuse** while T3 holds or anything reads as doubt. Zero writes. The PC screen is unusable on Permanent goggles
   until Remove or boot-off plus a power cycle; the G8 Permanent line "the PC screen starts" (`docs/wip/171-analog.md:179-181`)
   then fails.
2. **(C) Hand over through tinkerglass' own stop.** After the reads: `tgd stop` (stop request, then the stock UI ensured:
   `tg:device/runtime/tgd/tgd.c:85-95,412-421`; the session stops apps, cores, its UI after settle, starts init's UI, and
   gives the attempt back if open: `session.c:727-743`). The analog package does the same before install
   (`pkg:analog_menu.py:686-688`). Then wait until init's `dji_glasses` is at least 20 s old (tinkerglass' 15 s rule and the
   panic it records: `tg:docs/safety.md:104-110`, `session.c:228-237`), then today's PC screen on a stock UI with SELinux
   **not ours**. Exit as today. ANALOG returns at the next power-on; the texts say so.
3. **(C+) C, plus give the session back at exit**: `runcon u:r:dji_services:s0 tgd start --detach`, as the package does
   (`pkg:analog_menu.py:58,706`). A host start counts no boot attempt (`session.c:706`), waits for our fresh stock UI to
   settle (`session.c:376-386`), falls back to stock if not healthy (`:877`). Only with the analog lead's yes (Q6.2),
   better as their CLI verb than our raw command.
4. **(A) Run beside the live session** (1.7.0 with a quiet SELinux line): rejected. It kills tgd's UI, gets it respawned
   next to ours, writes `last_crash`, may start a third UI (section 1).

**Chosen for 1.7.1: C, with B for every doubt; C+ only after Q6.2.** If the analog lead says no to Q6.1, 1.7.1 ships B.

### Exact rules (deploy and `--uninstall`, evaluated once, before the first write)

- `tg_state(adb)` (new, `dg3`): one shell command that prints T1-T6 with an end marker (like `WD_PROC`, `dg3:1359-1361`);
  a missing marker counts as doubt.
- **SELinux owner.** Permissive + T1 + T3 (session file present, its tgd pid alive with cmdline `tgd boot` or `tgd start`)
  gives `SESSION['selinux_owner']='tinkerglass'`, remembered before `tgd stop` (which unlinks the session file). Then:
  no `_adopt_permissive`, no address search, no devmem read or write, no restore file, no `_owed()`. `tmp_probe` ignores
  `Permissive` as a reason for the closed order (open order; the stop does not end enforcing here). `restore_enforcing`
  and `_closed_watchdog_stop` never wait for or report enforcing. No text says "an earlier run".
  Permissive + T1 without T3 means doubt: refuse (B3). Permissive without T1: today's adopt path, unchanged.
  Enforcing: today's path, unchanged (T1 may be present with boot start off: no session runs).
- **Refuse (B), zero writes**, when any of these holds: B1 T5 live (`analog_view` runs or the status is not grey/Off);
  B2 `healthy=0` or session younger than 60 s (attempt may be open); B3 doubt (above, or any T read incomplete);
  B4 `tgd stop` not ok, or within `TGD_STOP_WAIT_MS` (`tg:.../tgd.h:44`) T3 still holds or a UI still maps `/vendor/tinkerglass`.
- **UI classes**: `UI_STATE` gets `foreign=` for a `dji_glasses` mapping `/vendor/tinkerglass`; `_stock_ok` needs no
  `foreign`; `restore_stock_ui` never runs `start dji_glasses` while a `foreign` UI runs (`dg3:1505-1506`). Same rule in
  `uninstall` (`dg3:2155-2183`): with a live session and nothing of ours, no UI step at all.

### Files and functions

- `orchestrator/deploy_goggles3.py`: new `tg_state`, `tinkerglass_handover(adb, log)` (B rules, `tgd stop`, UI age read
  as tgd does it, `session.c:212-226`); `deploy` calls both between the gates and `take_guard` (`dg3:1190-1193`);
  `take_guard`/`tmp_probe` (`1729-1746`, `1828-1832`), `selinux_permissive` (`782-789`), `stopped_before_selinux_line`
  (`745-755`), `restore_enforcing` (`1537-1544`), `_closed_stop`/`_closed_watchdog_stop` (`1909-1966`), `UI_STATE`/`ui_state`/
  `_stock_ok`/`restore_stock_ui` (`1379-1406`, `1478-1521`), `uninstall` (`2155-2183`). The watchdog stays as is (no restore
  file means it writes nothing, `wd:165-167`), so `natartos_watchdog.sh` and its hash do not change.
- `shramko_goggles_link.py`: the GUI asks once before the handover (text P1); `--cli` needs `--pause-analog`, else B5.
- `gui/stream.py`: maps the new refusal codes to texts; `gui/analog.py` unchanged (`pc_screen_gate` `:118-124,997-1005`
  already keeps the PC screen off during panel runs).

### User texts (English)

- P1 (confirm): "These goggles have Analog FPV (Permanent). The PC screen pauses it: ANALOG leaves the goggles' menu until
  you switch the goggles off and on. Continue?"
- B1: "Analog FPV is showing its picture now. Choose O4 in the goggles' menu, then start the PC screen again. Nothing
  was changed on the goggles."
- B2: "The goggles are still starting Analog FPV. Wait one minute, then start again. Nothing was changed on the goggles."
- B3: "Analog FPV is installed, but this program cannot tell its state. Switch the goggles off and on, wait one minute,
  then start again. Nothing was changed on the goggles."
- B4: "Analog FPV did not pause when asked, so the PC screen did not start. Switch the goggles off and on. Nothing of
  this program was put on the goggles."
- B5 (CLI): "These goggles have Analog FPV (Permanent). Add --pause-analog to pause it until the next power-on."
- Log, start: "SELinux was already permissive: Analog FPV (tinkerglass) switched it at power-on. This run writes nothing
  to it and leaves it as found."
- Log and console, end: "SELinux left permissive as found (Analog FPV switched it at power-on). The PC screen has ended:
  switch the goggles off and on to get ANALOG back in their menu."

### Tests (new `tests/test_tinkerglass_coexist.py`, fake adb with scripted answers; NEG against `b5b3a90` with
`neg_control.py --files orchestrator/deploy_goggles3.py`)

1. Permissive + T3: `selinux_permissive` makes no devmem or search call, `selinux_wrote` False, no "earlier run" (fails today).
2. `restore_enforcing` with owner tinkerglass: no RECOVERY, the end line (fails today: unrestorable RECOVERY).
3. `take_guard` with owner tinkerglass returns `guarded` (fails today: `selinux_first`).
4. `deploy`: `tgd stop` comes before any `remount`, and `inject.sh` starts only once the UI age is at least 20 s (fake clock) (fails today).
5. B1-B4 each: zero writes (no `remount`, `tgd stop`, devmem, push, `setsid`) and the code (fails today: deploy proceeds).
6. `ui_state` gives `foreign` for a tinkerglass-mapped UI and `_stock_ok` is False (fails today).
7. `restore_stock_ui` with a `foreign` UI and the service stopped sends no `start dji_glasses` (fails today).
8. `uninstall` with a live session and nothing of ours: no UI step (fails today).
9. Controls (pass on both): permissive without T1 keeps the adopt path; enforcing keeps today's commands byte for byte.

## 4. Rig change (`rig:run_live.py`, `rig:live_lib.py`)

- New precondition mode `--goggles-state tinkerglass`: the `rig:run_live.py:790-792` refusal accepts `Permissive` only when
  the snapshot shows T1, T2 armed, T3 with `healthy=1` and a live `tgd boot`, T5 grey/Off without `analog_view`, /vendor ro
  and nothing of ours. Otherwise the same STOP. `check_after`/`goggles_back` (`rig:live_lib.py:240-250,407-422`) in that
  mode expect Permissive after (C) and judge the tinkerglass lines below; the default mode does not change.
- `state_goggles` (read-only, `rig:run_live.py:262-263`) adds, before and after: `getenforce`, `/sys/fs/selinux/enforce`;
  the `/vendor` mount line; our processes (today); `pidof tgd` and `/proc/<pid>/cmdline`; `pidof analog_view`;
  `pidof dji_glasses` with per-pid `tinkerglass`/`natartos` in maps; `getprop init.svc.dji_glasses init.svc.tinkerglass_boot`;
  `cat /data/tinkerglass/run/session`, `/data/tinkerglass/run/analog/status`;
  `cat /data/tinkerglass/state/attempts last_boot last_crash`, `ls .../state/armed .../state/disabled`;
  `tail -n 40 /data/tinkerglass/log/tinkerglass.log` (`tg_contract.h:24,55`; a `service.log` is not named in the f5042f0
  source: not known if one exists); our `natartos_watchdog.log` and `natartos_inject.log` tails (today). Never `tgd status`.
- Verdict lines: attempts and last_boot before = after; last_crash gets no new "killed by signal" line; after (C): no
  session, one `dji_glasses` mapping neither tree, service running.

## 5. G8 coexist checklist (fixed build, lead, goggles lock, evidence under `.../train-171/analog/coexist/`)

1. Power on, wait at least 60 s. R0 (section 4 reads): Permissive, ro, nothing of ours, `tgd boot` healthy, attempts 0, O4 chosen.
2. B1: choose ANALOG (picture from the bench drone), start the PC screen: B1 text, R1 = R0 (no write). Choose O4.
3. B2: power cycle, start the PC screen within 30 s of power-on: B2 text, zero writes; attempts unchanged after 60 s.
4. O4 -> start the PC screen -> P1 -> log: owner line, `tgd stop` ok, UI age wait, no "earlier run", no SELinux search
   or write lines -> PC picture 60 s.
5. Exit -> R2: Permissive (as found), ro, nothing of ours, no tgd session, one stock `dji_glasses`, attempts and
   last_boot as R0, no new last_crash; the end text names the power cycle.
6. Goggles' menu without a power cycle: ANALOG absent (C), or working (C+ after Q6.2). Record which; the text matched it.
7. Power cycle -> R3: `tgd boot` healthy, ANALOG in the menu, ANALOG picture, back to O4; attempts 0, last_boot "ok"
   with a new time.
8. `--uninstall` on these goggles: no second UI, tgd session untouched, its files untouched.
9. Not checkable here: a 1.7.0 run on these goggles (refused by design); two UIs at once (never provoked); 01.00.1400.

## 6. Questions only the analog project can settle

1. Is `tgd stop` from Goggles Link (root adb shell, the session healthy) acceptable on a Permanent install? Is the
   O4/ANALOG choice and the mod config kept across that stop and the next power-on?
2. May we give the session back at exit (`runcon ... tgd start --detach`), or will `menu-cli/1` get a verb for it
   (e.g. `resume`) that the panel runs under `ANALOG_LOCK`?
3. The `run/analog/status` format: which tone/value pairs mean "analog picture live", and is `analog_view` the only
   live-picture process? Is that path stable in the contract, or should we read it through `status`?
4. Which mod features break if SELinux turns enforcing mid-session (a 1.7.0 run did this by code), and what do your
   status and menu show then?
5. Can tinkerglass leave a marker for "this boot was made permissive by tgd" (e.g. a boot id in `last_boot`), so
   ownership does not rest on a session that may have ended (crash loop)?
6. Is tinkerglass' own PC Display (`pcdisplay_bridge`) part of the pinned bundle the analog mode installs? If so, is it
   a better path for the PC screen on these goggles (`orchestrator/tinkerglass_guard.py:34-38` already names it)?
7. Does your panel show `last_crash` ("killed by signal 15") left by a 1.7.0 run as a fault, and should users be told?

Cost note: most turns went into following one `dji_glasses` through four actors (tgd, inject.sh, the watchdog, the PC
stop); a lane note naming tgd's UI-supervision lines (`session.c:825-881`) and the analog status format would save ~5 reads.
