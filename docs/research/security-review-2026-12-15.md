# Security review — what Shramko Goggles Link does to DJI Goggles 3

Issue #59. Date: 2026-12-15. Reviewer: Qwen 4 (local, uncensored), running in Herdr on the maintainer's
PC. **Read-only review: the code was read, no command was run on any device** — no goggles, no drone, no
PC driver change. Every claim below cites the file and line it comes from on `main` (56f03da5).

The question SECURITY.md asks: does the code match the documented behaviour? Short answer: **yes, with two
documented residual risks (F1, F3) and no finding that can brick the goggles.** The design is unusually
careful: every write to the goggles is volatile, single-byte where it matters, hash-verified, read back,
and never retried after a mismatch; `/system` is never written; the model and firmware gates run before
anything else.

## 1. What runs as root on the goggles, and why

- **Root ADB / service mode** (in memory, until power-off). The first device command of deploy, uninstall
  and the stop hook is a read-only `getprop ro.product.device`; anything but `e3t_zv902` (Goggles 3) is
  refused before any write (`orchestrator/deploy_goggles3.py:1009-1013`, `model_gate`). This matches
  SECURITY.md "other models are refused".
- **The watchdog script** `goggles-mods/dist/natartos_watchdog.sh`, pushed to
  `/data/local/tmp/natartos_watchdog.sh` (`deploy_goggles3.py:1075`, `REMOTE`), started detached by
  deploy (`take_guard`, `deploy_goggles3.py:1998`). It runs as root (adb shell) and is the only thing
  that writes SELinux back to enforcing (rule A, one restorer — `restore_enforcing`,
  `deploy_goggles3.py:1800-1808`). It has no boot hook and does not survive a reboot (script header,
  lines 2-5). Its timing constants match SECURITY.md exactly: keep-alive lost 45 s, grace 90 s before the
  first keep-alive, no client 20 s, stall 60 s (`natartos_watchdog.sh:44-49`: `NOCLIENT=20`, `GRACE=90`,
  `STALL=60`, `ALIVE_LOST=45`).
- **The watchdog's one kernel write**: its own pid (`$$`, no other) into `/acct/cgroup.procs`, at most
  121 times (one at start, `CG_TICKS=120` more on its 1 s ticks — `natartos_watchdog.sh:299-301`), and
  only when all preconditions hold: `/acct` is a `cgroup` mount with the whole option `cpuacct`
  (`cg_mount_ok`, `natartos_watchdog.sh:307-315`), its own cpuacct line starts with `/uid_`
  (`cg_try`, `natartos_watchdog.sh:318-322`), and the file exists as a regular file — never created
  (`natartos_watchdog.sh:330-332`). The proof is a read-back of its own cgroup line, never the exit
  status of the write (`natartos_watchdog.sh:333-341`). This matches the SECURITY.md table row exactly.
- **The receiver**: `inject.sh` stops init's `dji_glasses`, then runs `/system/bin/dji_glasses -g -f`
  with `LD_PRELOAD` of the hash-verified loader and enabled mods (`goggles-mods/dist/inject.sh:36-56`).
  It respawns at most `MAX_CRASHES=5` times per `WINDOW_SEC=120` and then gives up (`inject.sh:5-6`,
  `inject.sh:73-80`); when it gives up or the session ends, the watchdog's `restore_stock_ui` starts the
  goggles' own `dji_glasses` again (`natartos_watchdog.sh:135-172`).
- **What is pushed as root** is hash-verified twice: locally against `goggles-mods/dist/SHA256SUMS.txt`
  before anything is pushed (`verify_dist`, `deploy_goggles3.py:1090-1110`), and on the goggles after the
  push — `push_verified` pushes to `<remote>.tmp`, runs `sha256sum` on the goggles, and only `mv`s into
  place when the hash matches; a mismatch removes the `.tmp` and leaves the old file
  (`deploy_goggles3.py:1119-1136`). SECURITY.md "We do not run third parties' prebuilt binaries as root"
  holds: the binaries are cross-compiled from upstream sources with the NDK (`goggles-mods/build.sh`,
  hashes in `dist/SHA256SUMS.txt`).

**Finding F1 (residual, documented).** On firmware that is not in `KNOWN_BUILDS` (only `01.00.1400` is
listed — `deploy_goggles3.py:46`), the SELinux address comes from the structural search, which can find
`0x17e6888` — the second address of the toolya table whose build attribution is unknown
(`UNVERIFIED_ADDRS`, `deploy_goggles3.py:47-51`; the search result is written when it is the only match,
`_selinux_address`, `deploy_goggles3.py:695-716`). *What can go wrong:* the one write lands at an address
whose build is not verified. *Likelihood:* low — the search requires the exact kernel shape
(`disabled=0, enforcing, checkreqprot∈{0,1}, initialized=1` plus two distinct kernel pointers,
`deploy_goggles3.py:452-471`), the 4 bytes read right before the write must be exactly
`SELINUX_ENFORCING` (`deploy_goggles3.py:861-876`), and the write is a single byte with a read-back.
*Fix:* none needed — the design already bounds the damage to one volatile byte (a wrong byte can panic
the kernel, which reboots the goggles and resets everything; nothing persistent is written). Suggested
follow-up, as the code comments already say: verify a new firmware live and add it to `KNOWN_BUILDS`.

## 2. The SELinux step

The address is found and checked before the single write, and set back afterwards:

1. **Finding the address** (rule 4, `_selinux_address`, `deploy_goggles3.py:695-716`): `KNOWN_BUILDS`
   for this firmware, else the structural search `selinux_candidates` (`deploy_goggles3.py:422-471`) —
   read-only: the kernel data area from `/proc/iomem` (or the low memory `0x80000-0x2000000` while
   enforcing, when `/proc/iomem` is unreadable — `deploy_goggles3.py:435-443`) is copied out with
   `busybox dd` and searched; the copy must be at least `MEM_COPY_MIN = 4 MB` (`deploy_goggles3.py:374`).
   **If the search finds more than one place, it refuses with zero writes** (`deploy_goggles3.py:708-712`).
2. **Checking before the write** (`selinux_permissive`, `deploy_goggles3.py:804-928`): the 4 bytes at the
   address are read right before the write (`_devmem_read`, `deploy_goggles3.py:497-504`) and must be
   exactly `SELINUX_ENFORCING = 0x01000100`; `SELINUX_PERMISSIVE = 0x01000000` with the kernel saying
   Enforcing is refused (the bytes are not the live state, `deploy_goggles3.py:869-872`); anything else is
   refused with zero writes (`deploy_goggles3.py:874-876`). No answer at all is refused
   (`deploy_goggles3.py:862-868`).
3. **The write**: exactly one single-byte write of `0x00` to the enforcing byte at `addr+1`
   (`deploy_goggles3.py:885`), then a read-back (`deploy_goggles3.py:886`). A mismatch sets
   `SESSION['blocked']` — from then on this process never writes `/dev/mem` again — and raises
   `SelinuxWriteMismatch`; no second write is ever made (`deploy_goggles3.py:887-907`). The same rule the
   watchdog follows (`restore_selinux`, `natartos_watchdog.sh:180-215`: the restore file is validated —
   hex format, `byte == addr+1`, `expect == 0x01000000` — the 32-bit word must read exactly permissive
   before the write, one single-byte write of `0x01`, read-back, and the restore file is removed before
   the write so a second write can never come from it, `natartos_watchdog.sh:185-186`).
4. **Setting it back**: only the watchdog writes enforcing (rule A — `restore_enforcing` is read-only,
   `deploy_goggles3.py:1800-1862`). The one exception is `_pc_restore` (`deploy_goggles3.py:1864-1890`):
   when no watchdog of this session ever watched (`wd_pending`), the PC makes the same single-byte write
   by the same rule (read the 4 bytes, they must read permissive, one write, read-back, a mismatch blocks
   and never retries — `deploy_goggles3.py:1874-1890`). If the restore is not confirmed, the session says
   so and asks for a power cycle (`_recovery` calls in `restore_enforcing`); this matches SECURITY.md
   "if that can't be done safely nothing is written, the program prints the recovery steps".

**This part looks fine.** The one residual risk is F1 above (unknown firmware + search finds exactly one
place). The write is volatile: a power cycle returns SELinux to stock (SECURITY.md table, row 2).

## 3. What stays on the goggles, and whether `--uninstall` removes exactly that

Literal paths the program leaves behind:

- `/vendor/natartos/` and its subdirectories `mods`, `enabled`, `apps`, `apps/eyepiece`
  (`OUR_DIRS`, `deploy_goggles3.py:1063-1064`), containing `natartos_loader.so`, the three mods
  (`hook_overlay.so`, `hook_menu.so`, `mod_zuim_eyepiece.so` — `MODS`, `deploy_goggles3.py:110`),
  `apps/eyepiece/eyepiece_bridge`, `inject.sh` (`REMOTE`, `deploy_goggles3.py:1069-1076`).
- `/data/local/tmp/`: the 20 literal names in `OUR_TMP_FILES` (`deploy_goggles3.py:1548-1554`) —
  `eyepiece.lock`, `eyepiece.log`, `eyepiece_fb.log`, `fb_shared`, `fb_stop`, `fb_override`,
  `fb_write.bin`, `natartos.log`, `natartos_inject.log`, `natartos_restart`, `screencap.bin`,
  `screencap.log`, and the watchdog's seven files (`natartos_watchdog.pid/.log/.state/.restore/.stop/
  .alive/.sh`). `natartos_inject.pid` is removed by `restore_stock_ui` when the inject loop ends
  (comment, `deploy_goggles3.py:1545-1546`).

`uninstall()` (`deploy_goggles3.py:2461-2537`) removes exactly that and nothing else:

- The `rm -rf /vendor/natartos` is **literal** and guarded: if the `OUR_DIRS[0]` constant ever drifted
  from `/vendor/natartos`, uninstall refuses before removing anything (`deploy_goggles3.py:2472-2474`,
  the `rm` itself at `deploy_goggles3.py:2494`).
- The `/data/local/tmp` removal is `cd /data/local/tmp && rm -f <the literal OUR_TMP_FILES list>`
  (`deploy_goggles3.py:2495`); the watchdog's own files are removed either by the watchdog itself
  (`CLOSED=uninstall` mode, `natartos_watchdog.sh:255-266`) or by the PC after its stop
  (`deploy_goggles3.py:2530`).
- `/vendor` is remounted read-only in a `finally` after the removal (`deploy_goggles3.py:2496-2499`), and
  a read-back check (`_ours_left`, `deploy_goggles3.py:2454-2459`) raises `UninstallFailed` naming every
  file still there (`deploy_goggles3.py:2521-2522`, `2533-2536`).
- The order is deliberate: the watchdog acts only on a stop request or its own timers, and the removal
  leaves its pid file in place so it never exits because of the `rm` (docstring, `deploy_goggles3.py:2461-2470`).

**This part looks fine.** `/system` is never written: the only `/system` references in the deploy path
are read-only (`cat` of the SELinux file contexts, `deploy_goggles3.py:546`; `ls /system/bin/dji_glasses`,
`deploy_goggles3.py:1172`, `1221`) and a comment about the init rc (`deploy_goggles3.py:1532`). The
SECURITY.md table row "`/system` — never touched" holds.

**Finding F2 (minor, honest gap).** On closed-folder goggles (`first` order), after the removal the PC
cannot list `/data/local/tmp` any more (SELinux is back to enforcing), so uninstall reports what it
checked and what it could not: "Not checked: the watchdog's own files there … it removes them itself"
(`deploy_goggles3.py:2517-2527`). *What can go wrong:* if the watchdog's self-removal fails, its files
stay until a power cycle (they are in `/data/local/tmp`, which a power cycle does not clear — but they
are inert: the watchdog is gone). *Likelihood:* low. *Fix:* none needed — the report is already honest
about the gap; a power cycle is the documented recovery.

## 4. The PC side

- **The WinUSB driver change** binds Microsoft's own in-box driver only: the only driver ever installed
  is `winusb.sys` from `%SystemRoot%\INF\winusb.inf`, part of Windows — nothing third-party is shipped
  (`orchestrator/winpnp.py:9-10`, the INF path at `winpnp.py:539`). It runs elevated through one Windows
  prompt (`run_elevated`, `winpnp.py:640-680`; `setup_winusb`, `shramko_goggles_link.py:899-935`), and
  only when no usable driver is present: the stock-mode control interface when `goggles_usb.NoDriver`
  (`shramko_goggles_link.py:1765`), and the service-mode ADB interface only when it has no driver
  (`shramko_goggles_link.py:1710-1715`). It registers the program's own interface GUID
  (`SHRAMKO_GUID`, `winpnp.py:26`) and restarts the node (`winpnp.py:600-610`). This matches SECURITY.md
  "WinUSB driver on one USB interface (only if no DJI driver is present) … `--restore-usb`".
- **`--restore-usb`** (`restore_usb`, `shramko_goggles_link.py:952-1000`): finds the goggles' interfaces
  MI_03..MI_07 that are on WinUSB, removes those device nodes with `pnputil /remove-device`, rescans, and
  reads back what driver each instance has now (`restore_after_lines`, `shramko_goggles_link.py:1019-1032`).
  It removes the device node only — it does not delete driver packages and does not touch other devices.
  *Note:* the `DeviceInterfaceGUIDs` registry value written by `bind_winusb` stays under the device's
  `Device Parameters` key (it is per device instance, `winpnp.py:594-600`); after a rescan Windows picks
  the driver again, and the stale GUID registration is inert. *Likelihood of a problem:* none known.
- **Downloads at install time:** the Windows installer bundles `adb.exe` next to the program
  (`deploy_goggles3.py:138-141`, `BUNDLES_ADB`; the spec is `packaging/ShramkoGogglesLink-Setup.spec`);
  the installer itself is downloaded from the project's own site (SECURITY.md "What leaves your computer").
  The program's only automatic network traffic is the update feed — a static JSON on GitHub, advisory
  only, it never installs anything (`update_notice.py:7-8` "downloads nothing besides the feed (client
  rule 11)", `FEED_URLS` at `update_notice.py:23-24`, both https; the feed is capped at
  `MAX_FEED_BYTES = 4096`, `update_notice.py:29`; help URLs are restricted to two prefixes,
  `update_notice.py:27`, and feed text may not contain `://`, `www.`, `@` — `BANNED_IN_TEXT`,
  `update_notice.py:39`). The streaming part sends nothing anywhere (SECURITY.md; the head-tracking pose
  goes only to opentrack on `127.0.0.1`).
- **Rights:** the elevated copy runs only `--bind-winusb <instance id> <model> <result file>`
  (`shramko_goggles_link.py:879-897`); the instance id comes from the program's own PnP enumeration, the
  result file is in `%TEMP%` and is removed after reading (`shramko_goggles_link.py:921-925`). Nothing
  runs with more rights than the one driver bind needs.
- **Fail-closed on an unreadable process list:** when the PC's process list could not be read (twice),
  whether DJI Assistant 2 runs is unknown and every path that reaches the goggles handles it like "it
  runs": nothing is sent, nothing is ended (`AssistantUnknown`, `winpnp.py:683-687`). Good.

**Finding F3 (residual, small race).** Deploy chmods `/data/local/tmp` to `777`
(`deploy_goggles3.py:1455`) and the watchdog script lives in that folder. Between the hash-verified push
and its start, another root process on the goggles could replace the script. *What can go wrong:* a
modified watchdog runs as root for the session. *Likelihood:* very low — the push is hash-verified on the
goggles before the `mv` (`push_verified`, `deploy_goggles3.py:1119-1136`), the watchdog is started at once
in the same `take_guard` call (`deploy_goggles3.py:2024-2031`), and the folder mode is set back at the
stop (`tmp_mode_back`, `deploy_goggles3.py:2170`, `2435`). The closed-folder order (`selinux_first`)
starts the watchdog while the folder is still closed. *Fix:* none needed for the bench; if it ever matters,
the watchdog could be started from a `chmod 700` subfolder or verified by hash again at start.

## 5. SECURITY.md cross-check

Every row of the SECURITY.md table was checked against the code:

| SECURITY.md claim | Code | Verdict |
|---|---|---|
| Service mode / ADB root: in memory, until power-off | `model_gate` first command is read-only (`deploy_goggles3.py:1009-1013`); no persistent service install | matches |
| SELinux permissive: in memory; set back on stop, `--uninstall`, and by the watchdog; "if that can't be done safely nothing is written" | rule A one restorer (`deploy_goggles3.py:1800-1808`); watchdog restore validates + single byte + read-back (`natartos_watchdog.sh:180-215`); `_recovery` texts | matches |
| Watchdog: one per session, no boot hook, gone after power-off | script header (`natartos_watchdog.sh:2-5`); one-instance guard (`natartos_watchdog.sh:222-229`) | matches |
| Watchdog cgroup write: own pid only, ≤121 attempts, preconditions, file never created | `natartos_watchdog.sh:299-341` | matches |
| Receiver files in `/vendor/natartos/` and `/data/local/tmp/`; removed by `--uninstall` | `OUR_DIRS`/`OUR_TMP_FILES` (`deploy_goggles3.py:1063`, `1548`); literal guarded `rm` (`deploy_goggles3.py:2472-2495`) | matches |
| `/system` never touched | only read-only references (`deploy_goggles3.py:546`, `1172`) | matches |
| `/vendor` remounted read-only after each write | `vendor_readonly` in `finally` (`deploy_goggles3.py:1466-1467`, `2496-2499`); watchdog also (`natartos_watchdog.sh:174-180`) | matches |
| WinUSB on one interface, only if no DJI driver; `--restore-usb` undoes it | `winpnp.py:9-10`, `528-620`; `shramko_goggles_link.py:1710-1715`, `1765`, `952-1000` | matches |
| Watchdog timings (45 s / 90 s / 20 s / 60 s, "about a quarter of a minute" measured) | `natartos_watchdog.sh:44-49` | matches |
| "We do not run third parties' prebuilt binaries as root" | `verify_dist` + `push_verified` hashes (`deploy_goggles3.py:1090`, `1119`); `goggles-mods/build.sh` | matches |

## 6. Findings summary

| # | Severity | File:line | What can go wrong | Likelihood | Suggested fix |
|---|---|---|---|---|---|
| F1 | low (documented) | `deploy_goggles3.py:47-51`, `695-716` | On unknown firmware the one SELinux write can land at `0x17e6888`, whose build is unverified | low (shape check + exact 4-byte pre-read + single volatile byte) | verify new firmware live, add to `KNOWN_BUILDS`; no code change needed |
| F2 | info | `deploy_goggles3.py:2517-2527` | On closed-folder goggles uninstall does not read back the watchdog's own files | low (they are inert; power cycle clears nothing but they cause no harm) | none; the report is already honest about the gap |
| F3 | low | `deploy_goggles3.py:1455`, `2024-2031` | `/data/local/tmp` is `777` while the watchdog script lives there; a race could swap the script before its start | very low (hash-verified push, started at once, mode set back at stop) | none for the bench; if it ever matters, start the watchdog from a `700` subfolder |

No finding can brick the goggles: every write is volatile (a power cycle returns them to stock), the
single SELinux byte is the only kernel write, and `/system`, the bootloader, the radio calibration and
the firmware files are never touched (the deploy path writes only `/vendor/natartos/` and
`/data/local/tmp/`, `deploy_goggles3.py:1063-1076`, `1544-1554`).

## Method

Read-only review of `main` at 56f03da5 on 2026-12-15: `SECURITY.md`, `orchestrator/deploy_goggles3.py`,
`orchestrator/winpnp.py`, `orchestrator/update_notice.py`, `orchestrator/feedback.py`,
`shramko_goggles_link.py`, `goggles-mods/dist/natartos_watchdog.sh`, `goggles-mods/dist/inject.sh`.
No command was run on any device. Agent: Qwen 4 (Qwen4-35B-A3B, local, uncensored), Herdr PC.