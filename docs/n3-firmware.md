# DJI Goggles N3: which firmware, how to update or roll back

**The N3 is not supported in the released version of Shramko Goggles Link yet.** The N3 work is experimental:
the community is testing it. There are no dates. The window has an experimental N3 picture card on the Goggles
screen: it starts only after you accept its warning, community testers got a picture on some N3 firmware, and we
have not checked it on an N3 ourselves.

This page is about the **DJI Goggles N3** (the model reports itself as `zv300`). It is not about the regular
DJI Goggles 3, which is a different model.

You do not need to change your firmware for this program. Nothing on this page asks you to run anything.

## The firmware gate (why the experimental N3 path can refuse before it starts)

The experimental N3 picture runs **only** on N3 firmware `01.00.0900` or `01.00.0400` -- the two where a
community tester actually got the picture. On **every other** N3 firmware, including a number nobody has
reported yet, the program **refuses before it touches the USB at all**: it does not open the device, send any
network traffic to it, or change anything on it.

Why: on firmware `01.00.1100` the experimental connection **crashed Windows** for a user (a Device Manager
"Code 28" on the goggles' network adapter and two blue screens in the Windows Remote-NDIS drivers
`usb80236.sys` and `RNDISMP6.sys`). Nobody has shown the path is safe on any firmware other than the two
above, so the program will not try it there.

The goggles cannot tell the program their firmware until later in the connection, so the program **asks you
for the firmware number first** (the window has a list to pick it from; the console version needs the number
too). If the number is not one of the two allowed firmware, the program says so and stops, and points you back
to this page. If the program also sees that the goggles' network adapter is
missing, switched off or in "Code 28", it stops there too, so it cannot drive a device whose Windows driver
has already failed.

This program no longer changes the USB connection type on the goggles. An earlier experimental build rebuilt
that connection to add a debugging link; that rebuild is what crashed Windows, and it has been removed.

## What the experimental N3 picture does on the goggles

When the firmware gate allows it, the experimental N3 picture follows the open-source project that N3 owners
tested for this: [OpenN3Display](https://github.com/nitinbngowda/OpenN3Display) (fw `01.00.0900`). It sends
your PC screen to the goggles over their normal USB connection, the same way that project does:

- It copies a small receiver program into the goggles' **temporary storage** and starts it there. Nothing is
  written to the goggles' system area, and nothing is set to start when the goggles are switched on.
- While the picture is showing, the DJI screen is paused. When you stop, the DJI screen comes back and the
  receiver is removed; if the USB connection drops, the receiver brings the DJI screen back by itself.
- Switching the goggles off and on always returns them to stock. The picture goes over the goggles' existing
  USB network link; the USB connection type is never changed (that is the crash this build removed, above).

This is still experimental and has not been checked on an N3 on the maintainer's side.

## Firmware numbers: N3 or Goggles 3?

DJI uses the same style of number (`01.00.xxxx`) for both models, and they are easy to mix up.

- The **regular DJI Goggles 3** have numbers like `01.00.1300`, `01.00.1400` and `01.00.1600`. The community
  runs this program on Goggles 3 with `01.00.1600`. That is about Goggles 3, not the N3: we have no N3 test
  report on a firmware with that number.
- The **DJI Goggles N3** have their own series, for example `01.00.0500`, `01.00.0600`, `01.00.0900`,
  `01.00.1100` and `01.00.1300`. The table below is only about these N3 numbers.

## What the community has tested on the N3

These are notes from community testers who ran experimental test builds on their own N3. They are notes, not
support, and any DJI update can change them.

| N3 firmware | What testers saw |
|---|---|
| `01.00.0900` | Tested by the community. This is the firmware the experimental N3 work is built and tested on, and testers got furthest on it. |
| `01.00.0600` | Partly tested. The goggles answered, but the test did not finish because a driver was missing on the tester's PC. No confirmed picture, so the firmware gate refuses it: only `01.00.0900` and `01.00.0400` are allowed. |
| `01.00.1100`, `01.00.1300` | The goggles refuse the first step, so the test does not get further. On `01.00.1100` the experimental connection crashed Windows for a user (Code 28 on the network adapter, blue screens in `usb80236.sys` / `RNDISMP6.sys`). **Refused by the firmware gate above** -- the program will not touch the goggles on these. |
| `01.00.0400` | One community report (#293): activation and streaming worked with the test build v1.6.7-n3-test-9, on one device. |
| `01.00.0500` and older | Does not start. These early firmware builds do not answer the first step the test needs (`01.00.0400` above is the one exception). Refused by the firmware gate. |
| any other number, for example `01.00.1000` | Not tested yet. Refused by the firmware gate: the program will not touch the goggles on a firmware nobody has confirmed. |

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
