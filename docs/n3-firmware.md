# DJI Goggles N3: which firmware, how to update or roll back

**The N3 is not officially supported in Shramko Goggles Link yet.** The N3 work is experimental: the
community is testing it, and there are no dates. On some firmware a tester has got the live PC picture into
the goggles (see the table below); on other firmware DJI has closed the way in and the picture cannot get
through. The program offers the experimental N3 picture only as an **experimental** step you turn on
yourself, after a consent screen that explains the risks. It can put your goggles back to the DJI screen
when you stop, but any experimental step can leave them needing a power-cycle.

This page is about the **DJI Goggles N3** (the model reports itself as `zv300`). It is not about the regular
DJI Goggles 3, which is a different model.

You do not need to change your firmware for this program. This page only tells you which firmware testers
have tried; it never asks you to change your firmware.

## Firmware numbers: N3 or Goggles 3?

DJI uses the same style of number (`01.00.xxxx`) for both models, and they are easy to mix up.

- The **regular DJI Goggles 3** have numbers like `01.00.1300`, `01.00.1400` and `01.00.1600`. The community
  runs this program on Goggles 3 with `01.00.1600`. That is about Goggles 3, not the N3: we have no N3 test
  report on a firmware with that number.
- The **DJI Goggles N3** have their own series, for example `01.00.0500`, `01.00.0600`, `01.00.0900`,
  `01.00.1100` and `01.00.1300`. The table below is only about these N3 numbers.

## What the community has tested on the N3

These are notes from community testers who ran experimental test builds on their own N3. They are notes, not
support, and any DJI update can change them. The program carries the **same table as data**
(`orchestrator/n3_firmware.py`), so what the window says and what this page says never drift apart.

- **picture** — a tester got the live PC picture into the goggles on this firmware with an N3 test build.
- **wall** — the goggles answer, but the step the picture needs is refused or does not start on this firmware:
  DJI closed the way in, and nothing the program sends gets through. Nothing is sent to goggles on these.
- **partial** — the goggles answered, but the test did not finish for a reason on the tester's side.
- **unknown** — no finished test report for this firmware yet.

| N3 firmware | Result | What testers saw | Source |
|---|---|---|---|
| `01.00.0400` | picture | One community report: ADB activation and the PC picture work with the N3 test build (around 47-49 fps on the 50 fps path). | [#293](https://github.com/AndriiShramko/shramko-goggles-link/issues/293) |
| `01.00.0900` | picture | The firmware the experimental N3 work is built and tested on; testers got furthest on it. | [#7](https://github.com/AndriiShramko/shramko-goggles-link/issues/7) |
| `01.00.0600` | partial | The goggles answered, but the test did not finish because a driver was missing on the tester's PC. | [#112](https://github.com/AndriiShramko/shramko-goggles-link/issues/112) |
| `01.00.1100` | wall | The goggles usually refuse the first step with a "busy" answer, so the test does not get further. | [#112](https://github.com/AndriiShramko/shramko-goggles-link/issues/112) |
| `01.00.1300` | wall | DUML works, but ADB activation is refused (`ack=c0 body=d6`): the picture path cannot get through. | [#309](https://github.com/AndriiShramko/shramko-goggles-link/issues/309) |
| `01.00.0500` and older | wall | The command channel the activation needs does not start on these early builds. | [#7](https://github.com/AndriiShramko/shramko-goggles-link/issues/7) |
| any other number, for example `01.00.1000` | unknown | Not tested yet. | — |

DJI writes the N3 build number both as `01.00.0400` and `01.00.04.00`; they are the same firmware.

## How to see your N3 firmware version

- In the **DJI Fly** app on your phone: open the goggles' settings and look for *About* or *Firmware version*.
- Or connect the goggles to **DJI Assistant 2** (Consumer Drones Series) on a PC. It shows the installed version.

## How to update the firmware

Only with DJI's own tools:

- **DJI Fly** on your phone: when a new version is offered, follow the update in the app.
- **DJI Assistant 2** on a PC: connect the goggles and update from there.

DJI's official N3 downloads and release notes: <https://www.dji.com/goggles-n3/downloads>

This program never changes your firmware.

## How to roll back to an older firmware

This program cannot roll back firmware and does not try.

- If DJI Assistant 2 offers an older version for your N3 in its firmware list, choosing it there is DJI's own way
  back. We have not checked which versions it offers for the N3.
- If DJI's tools offer no older version, there is no safe way back. Do not force an older version with unofficial
  tools: that can leave the goggles unusable.
- A new DJI update can change anything on this page.

## Want to help?

The N3 work happens in the open. If you own an N3 and want to help the community test it, or just want to follow
it, start at issue [#112](https://github.com/AndriiShramko/shramko-goggles-link/issues/112) (one place for
owners of Goggles 2, Integra and N3). Read what each step changes on the goggles before you start.
