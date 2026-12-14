# G8 live check of 1.7.1 (2026-12-14)

- Installer: `ShramkoGogglesLink-Setup-1.7.1.exe`, built from `d6a33f1` by `build_release.sh`,
  SHA-256 `4b97d5a62d4d6fc610ae1741ad2b3849ce0c08ec908d384742166e91e1e875df` (from its `manifest.json`).
  Release head `d3160ea` differs from `d6a33f1` in tests only ("code = candidate" check).
- Goggles: our DJI Goggles 3 (firmware 01.00.1600) by bus name `Goggles3-75..PF`, with our DJI Goggles Integra
  (`e3t-5V..NQ`) on USB beside it. Every program call named its goggles with `--goggles`; the driver compared the
  other goggles before and after each step. Every program launch used a scratch app-data folder.
- Gates G1-G6 PASS on `d6a33f1` (G4: 7125 passed); CI windows-2022 and ubuntu-24.04 green on `d3160ea`.
- Evidence (logs, reads of the goggles, window screenshots) is kept privately; serial numbers are masked here.

## Steps that ran

| Step | What | Result |
|---|---|---|
| A1, A3 | DJI Assistant 2 open, PC screen Start in the window | question shown, default "Do not close it"; after No nothing started; when Assistant did not close, refusal text, nothing sent |
| A2, A2c | `--selfcheck` and the console with Assistant open | no service mode, goggles stay stock, Integra untouched |
| A3 (again) | Start with a Permanent analog session running | refused with B2b "The goggles are still starting" at uptime ~8600 s: defect, see below |
| A12 | Analog FPV panel, Check on a Keep install made by other tools | "These goggles: Goggles3-75..PF"; Installed line (names 0.3.0-dev instead of v0.5.2-alpha); PC screen refused with the Keep text |
| A14, A15 | Remove from the panel | removed, start-up back, analog stopped in memory |
| A16 | PC screen Start after Remove, before the power cycle | started (no analog in memory): 56 fps, p95 5 ms; ended with the program's Stop |
| O1 | owner power cycle | goggles back as stock DJI |
| B2 | read after Remove + power cycle | no tinkerglass folders, nothing of ours |
| B3, B4, B5 | console PC screen, 60 s each | READY, 59.3 and 58.3 fps on the video plane; Integra untouched in B3 and B4 (it ran out of battery during B5) |
| B9 | window: Check, Try, PC screen Start | "Analog is not on these goggles now"; Try runs until power-off; PC screen refused with the power-cycle text |
| B10 | read during Try | Permissive, analog running, as designed |
| B13 | window: Stop analog | "Done: analog is off ..." with the SELinux note; nothing of ours left in memory |
| B15 | window closed while Try runs | the program exits; Try keeps running until power-off (1.7.1 design: Stop on close only while Try is still starting) |

## Not run

- `N1`-`N4`, `B6`-`B8`: the plan ran `--capture native` on the installer, which has no `--capture` option (native
  sender is from source only). Nothing reached the goggles; plan error, not a program defect.
- `O2` and later (`C1z`-`C6`, `O3`, `D1`-`D4`): Keep install from the panel and its survival after power-off. The
  owner was away; these need two power cycles. Listed under Not verified in the release notes.
- `A6`-`A8` (`--pause-analog`) and `I1`-`I3` (Integra start beside the Goggles 3): blocked by the B2b defect and by
  the Integra's battery.

## Defect found

B2b: `orchestrator/tg_coexist.py` `decide()` treats `init.svc.tinkerglass_boot = running` as "still starting", but the
boot session keeps that service running for its whole life. Goggles with a Permanent analog session are therefore
refused with "The goggles are still starting" at any uptime, and `--pause-analog` never runs. Safe (nothing is sent to
the goggles), but the text is wrong and the pause is unreachable. Fix on `train-171` (`33f7de2`), reviewed SHIP, goes
into 1.7.2 with a live check of A3w and A6-A8.

## Plan expectations corrected for 1.7.2

B14 (Permissive stays after Stop until power-off), B15 (no Stop on close after Try finished starting), A16 (Start is
allowed after Remove when no analog is in memory), reads without root after a power cycle, `-refs 1` checked from the
"Streaming with" line, and "others untouched" when the other goggles leave the bus by themselves.
