# Which ffmpeg options hold ~100 fps when the Intel GPU owns the desktop?

Research for [issue #29](https://github.com/AndriiShramko/shramko-goggles-link/issues/29)
(the laptop case of [#3](https://github.com/AndriiShramko/shramko-goggles-link/issues/3)), 2026-12-14.
Measured on one hybrid laptop, no goggles involved: every run ends in `-f null -`, as the issue asks.

This report is about the **hybrid case**: a laptop where the Intel GPU drives the screen and the NVIDIA
card has no output. A second cause produces the same "NVIDIA card not used" symptom and is *not* this
one — GTX 16xx cards refusing `-refs 1`, tracked in
[#300](https://github.com/AndriiShramko/shramko-goggles-link/issues/300). TN000's
[comment on #29](https://github.com/AndriiShramko/shramko-goggles-link/issues/29#issuecomment-7671882239)
tells the two apart by their log lines; nothing here applies to that one.

## The machine

| | |
|---|---|
| Laptop | Victus by HP 16-d0xxx, Intel Core i7-11800H |
| OS | Windows 11 Pro, build 26300 |
| Screen | internal panel 1920x1080 @ 144 Hz, 125 % scaling, single display |
| iGPU | Intel UHD Graphics, driver 32.0.101.7092 — **owns the screen** (`\\.\DISPLAY1`, primary) |
| dGPU | NVIDIA GeForce RTX 3050 Ti Laptop, driver 32.0.16.2147 — **no outputs at all** |
| ffmpeg | 9.1-full_build (gyan.dev), the build `find_ffmpeg()` picks up from PATH here |

**The issue's premise is confirmed on this machine before any capture runs.** `Win32_VideoController`
reports the current resolution (1920x1080) against the Intel UHD and *no* resolution against the RTX, and
the program's own `gpu_probe.analyze()` lists `\\.\DISPLAY1` under the Intel adapter and an empty output
list under the RTX. The frames `ddagrab` produces are therefore born on the Intel adapter.

## Why NVENC fails, with the exact error

Running the zero-copy NVENC path (`ddagrab` → `scale_d3d11` → `h264_nvenc`) gives a more precise failure
than the "Invalid argument" reported in #3:

```
[AVHWFramesContext] Could not create the texture (80070057)
[Parsed_scale_d3d11_1] Failed to configure output pad on Parsed_scale_d3d11_1
[fc#0] Error configuring filter graph
```

`0x80070057` is `E_INVALIDARG`. The filter that fails is `scale_d3d11`, on the D3D11 device of the monitor
— that is, the Intel one. `ddagrab` "exclusively returns D3D11 Hardware Frames"
([ffmpeg filters, 18.4](https://ffmpeg.org/ffmpeg-filters.html#ddagrab)), and those frames belong to the
adapter that owns the output; NVENC cannot adopt them. This is the root of the #3 symptom.

## How this was measured

Runner: `scripts/dualgpu_bench.py` (the R33 table), extended to seven variants. **Every ffmpeg command
comes from the sender's own `encoder_command()`** (`eyepiece-pc/eyepiece_pc.py:587`) — none was written by
hand — at 100 fps, 30 Mbit/s, IDR 1 s, 90 s per row, output `-f null -`. Per row: RTX temperature before
and during from `nvidia-smi`, CPU load of the whole PC, and a `foreign` mark when another job was running
(no row kept here is marked).

**The screen's content is a first-order variable, and it took three wrong turns to learn it.** Two regimes
are reported separately below, because they do not give the same ranking:

- **static desktop** — nothing moving. `ddagrab`'s `dup_frames` option is on by default and "will duplicate
  frames when the desktop has not been updated in order to maintain approximately constant target
  framerate" ([ffmpeg filters, 18.4](https://ffmpeg.org/ffmpeg-filters.html#ddagrab)), so the encoder sees
  nearly identical pictures. The project's own R33 table lists this as a weak point ("screen static, so the
  encoder sees easy content").
- **animated** — a full-screen animation running at the panel's 144 Hz. This is the regime that matters for
  a simulator.

Two practical notes for anyone repeating this. The capture must not be measured while a console scrolls
its own statistics on the same screen, and the display must be kept awake: once Windows switches the panel
off, `ddagrab` fails with `Desktop duplication access denied`. That cost us three rows outright here and
made a fourth unusable, so the measurements below hold the display awake for the whole series.

## Static desktop: all seven variants, default Windows graphics setting

| Variant | What it is | fps | CPU cores |
|---|---|---|---|
| `nvenc-zero-copy` | `ddagrab` + `scale_d3d11` + NVENC — the #3 case | **fails** (`E_INVALIDARG`, above) | — |
| `qsv-zero-copy` | everything stays on the Intel (`vpp_qsv`, GPU path) | 85.8 | 0.22 |
| `owner-scale-nvenc` | Intel scales to 1080p nv12, only that is downloaded, NVENC encodes | 88.0 | 0.96 |
| `nvenc-cpu-path` | whole screen downloaded as BGRA, CPU scales, NVENC encodes | 90.5 | 1.22 |
| `qsv-cpu-path` | same copy path, encoded by the Intel | 93.4 | 1.62 |
| `gdigrab-nvenc` | `gdigrab` instead of `ddagrab` (no D3D11 at all) | 44.9 | 1.09 |
| `x264-cpu` | software floor, one thread | 92.9 | 2.06 |

Two readings. **NVENC does work on a hybrid**, through `owner_scale` — 88.0 fps for about one core, with no
Windows setting touched. And **nothing reached 100 fps**: five very different `ddagrab` paths landed between
85.8 and 93.4, which is the rate `ddagrab` alone delivered the same day when asked for 100 (89.1). The
bottleneck was not the encoder.

## "High performance" in Windows graphics settings is a failure mode, not a fix

The issue lists this setting as a candidate. Forcing the program onto the RTX — the per-app
["Graphics preference", whose values include "High performance"][msgfx] — makes it *worse*: the process
then finds no output to duplicate, because the RTX has none, and `ddagrab` refuses to configure.

[msgfx]: https://support.microsoft.com/en-us/windows/hardware/display-graphics/optimizations-for-windowed-games-in-windows-11

| Variant | Default | "High performance" |
|---|---|---|
| every `ddagrab` variant (6 of 7) | see table above | **fails**: `ddagrab: Selected output not supported` |
| `gdigrab-nvenc` | 44.9 | 44.6 (now encoding on the RTX, encoder at 15 %) |

Only `gdigrab` survives, since it never touches D3D11 — it is a "Win32 GDI-based screen capture device"
([ffmpeg devices, 3.7](https://ffmpeg.org/ffmpeg-devices.html#gdigrab)) — but at half the fps of any
`ddagrab` path on the default setting. **Do not recommend this setting for hybrid laptops.**

## The ceiling was the request, not the encoder

`ddagrab`'s `framerate` is documented as a *maximum*, and the filter does not catch up when it falls
behind: "the interval between successive frames will not be smaller than the inverse of the framerate" and
"there is **no background buffering** going on, so when the filter is not polled often enough then the
actual inter-frame interval may be significantly larger"
([ffmpeg filters, 18.4](https://ffmpeg.org/ffmpeg-filters.html#ddagrab)). Any delay downstream is therefore
lost for good, so asking for exactly 100 can only ever deliver less than 100 on average.

`ddagrab` alone, 10 s per row, nothing but `hwdownload` behind it:

| `framerate=` | static desktop | animated (144 Hz) |
|---|---|---|
| 100 | 90 | 88 |
| 144 | 120 | 141 |
| 200 | 165 | 148 |

The static column was measured twice, eleven days apart on the same machine: 89.1 / 131.2 / 160.4 and
90 / 120 / 165. The two agree at a request of 100 and spread by about 9 % at 144 — worth knowing before
reading small differences elsewhere in this report as real.

Asking for more than the target does not force anything; it leaves slack. Note the animated column saturates
near 148 — the panel's own 144 Hz — while the static column reaches 165 by duplicating frames. Real content
cannot exceed the presentation rate; a still desktop can.

This also contradicts an assumption written into the sender: "The grabber already runs at the target rate,
so each captured picture is sent once" (`eyepiece-pc/eyepiece_pc.py`, above the `-fps_mode vfr` choice). On
this machine it does not, unless it is asked for more.

## Animated content: what actually holds 100 fps

Eight rows, 90 s each, same machine and build, with a full-screen animation running at the panel's 144 Hz
and nobody touching the machine. This is the table that answers the issue.

| Variant | `framerate=100` (what the sender asks today) | `framerate=144` | CPU cores at 144 | RTX encoder |
|---|---|---|---|---|
| `qsv-zero-copy` | 89.5 | **128.3** | **0.37** | 0 % |
| `owner-scale-nvenc` | 93.5 | **107.5** (needs `-level:v 5.2`) | 1.38 | 44 % |
| `nvenc-cpu-path` | 96.2 | **107.9** (needs `-level:v 5.2`) | 1.88 | 45 % |
| `qsv-cpu-path` | 91.8 | 89.3 | 1.72 | 0 % |

Three things fall out of it.

**At the rate the sender asks for today, nothing reaches 100 fps** on real content — 89.5 to 96.2. Asking
for 144 puts three paths of four above it.

**The best path is the one the project already ships.** `qsv-zero-copy` reaches 128.3 fps for 0.37 CPU
cores: a third of the CPU of any NVENC path, for 20 fps more. The Simulator-fps default for hybrids
(Intel QSV zero-copy) is the right encoder choice; it is simply being asked for too little.

**`qsv-cpu-path` gains nothing** (91.8 → 89.3): it is limited by the CPU copy, not by the capture. On a
static desktop that same path reached 141 fps, the highest of all — entirely on duplicated frames. It is the
clearest example of what the static regime makes you believe.

## The options, ranked, with the exact command

Ranked on animated content at 1080p, capture asked for 144. Each command is the sender's own
`encoder_command()` argv, `-t 90 -f null -` for measurement; `ffmpeg` stands for the full path to the
binary.

**1. QSV zero-copy — 128.3 fps, 0.37 cores. Recommended.** Everything stays on the adapter that owns the
screen, so the cross-adapter problem never arises.

```
ffmpeg -filter_complex ddagrab=output_idx=0:framerate=144:draw_mouse=1,hwmap=derive_device=qsv,format=qsv,vpp_qsv=w=1920:h=1080:format=nv12:async_depth=1[v] -map [v] -fps_mode vfr -an -c:v h264_qsv -preset veryfast -async_depth 1 -look_ahead 0 -low_delay_brc 1 -profile:v high -b:v 30000000 -maxrate 30000000 -bufsize 7500000 -bf 0 -refs 1 -forced_idr 1 -aud 1 -idr_interval 0 -g 100 -force_key_frames expr:not(mod(n,100)) -low_power 1 -flush_packets 1 -t 90 -f null -
```

**2. owner-scale + NVENC — 107.5 fps, 1.38 cores.** This is the option the issue itself proposed: the Intel
scales to 1080p nv12 *before* the download, so only that small frame crosses to system memory, and NVENC
encodes it. The way to use the NVIDIA card on a hybrid. Needs `-level:v 5.2` at 144.

```
ffmpeg -filter_complex ddagrab=output_idx=0:framerate=144:draw_mouse=1,hwmap=derive_device=qsv,format=qsv,vpp_qsv=w=1920:h=1080:format=nv12:async_depth=1,hwdownload,format=nv12[v] -map [v] -fps_mode vfr -an -c:v h264_nvenc -preset p1 -tune ull -rc cbr -zerolatency 1 -delay 0 -profile:v high -level:v 5.2 -b:v 30000000 -maxrate 30000000 -bufsize 7500000 -bf 0 -refs 1 -forced-idr 1 -aud 1 -g 100 -force_key_frames expr:not(mod(n,100)) -flush_packets 1 -t 90 -f null -
```

**3. NVENC on the full copy path — 107.9 fps, 1.88 cores.** Same fps as option 2 for half a core more: the
whole screen is downloaded as BGRA and scaled by the CPU. Prefer option 2.

```
ffmpeg -filter_complex ddagrab=output_idx=0:framerate=144:draw_mouse=1,hwdownload,format=bgra,scale=1920:1080:force_original_aspect_ratio=decrease:flags=bicubic:out_color_matrix=bt709:out_range=limited,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=nv12,setparams=color_primaries=bt709:color_trc=bt709[v] -map [v] -fps_mode vfr -an -c:v h264_nvenc -preset p1 -tune ull -rc cbr -zerolatency 1 -delay 0 -profile:v high -level:v 5.2 -b:v 30000000 -maxrate 30000000 -bufsize 7500000 -bf 0 -refs 1 -forced-idr 1 -aud 1 -g 100 -force_key_frames expr:not(mod(n,100)) -colorspace bt709 -color_primaries bt709 -color_trc bt709 -flush_packets 1 -t 90 -f null -
```

**4. QSV on the full copy path — 89.3 fps.** Does not reach the target on real content, and does not improve
when the capture is asked for more.

**5. `gdigrab` + NVENC — 44.9 fps** (static desktop; not re-measured animated). It is the one path that
survives the "High performance" setting, but at half the rate of any `ddagrab` path. Only a fallback.

**Does not work: `ddagrab` + `scale_d3d11` + NVENC** — `E_INVALIDARG`, for the reason given above. This is
the command to stop attempting on a hybrid.

### What this suggests for the automatic encoder choice

The fix is not a different encoder but a different request. In `encoder_command()`
(`eyepiece-pc/eyepiece_pc.py:587`) one `fps` argument feeds both `ddagrab=framerate=%d` and the encoder's
`-g` / `force_key_frames`, in all four graph branches. Separating the capture rate from the target rate —
asking the grabber for roughly 1.4x the target — is what turns 89.5 into 128.3 here, with no change to the
encoder, no Windows setting and no MUX switch. We have not measured what the right multiplier is, nor
whether it holds on other hybrids.

## The H.264 level blocks NVENC above ~120 fps

Raising the capture request hits a hard limit on the NVENC paths only. The sender fixes `-level:v 5.1`,
which allows 983,040 macroblocks/s
([H.264 levels, "Maximum decoding speed (macroblocks/s)"](https://en.wikipedia.org/wiki/Advanced_Video_Coding#Levels));
1920x1080 is 8,160 macroblocks, so 5.1 caps 1080p at **120.4 fps**. Checked by opening the encoder three
times, reading only whether it opens:

| command | result |
|---|---|
| `framerate=144` + `-level:v 5.1` (what the sender sets) | `InitializeEncoder failed: invalid param (8): Invalid Level` |
| `framerate=144` + `-level:v 5.2` | opens |
| `framerate=100` + `-level:v 5.1` | opens (control) |

Level 5.2 allows 2,073,600 macroblocks/s (254 fps at 1080p) and lifts the limit. **This is not a bench
detail:** the level is part of what is announced to the goggles, so changing it belongs to the
goggles-safety review, and what the Integra accepts is unknown to us. `h264_qsv` announces no level here and
is unaffected.

## What could not be confirmed

- **A real simulator.** The animated source is a full-screen browser animation at 144 Hz. It reproduces the
  presentation rate and gives the encoder changing content, but not a game's GPU load next to the capture.
  The R33 table's `gpuload` rows cover GPU load without presentation; neither covers both at once.
- **The ~60 fps anomaly.** Several runs typed into a console on 2026-12-14 returned 62-64 fps for every
  request (100, 144, 200). The second screen was ruled out (62-63 with it attached and after unplugging),
  background execution was ruled out (the same command run unattended returns 90/120/165), and so was the
  shell redirection. The animated regime does not explain it either: a 144 Hz animation gives 141, not 60.
  The remaining lead is the display power state: one row measured here while the panel was about to switch
  off returned 65.9 fps where the clean regime gives 89.5, and `ddagrab` fails outright once it is off.
  **Not established** — a dimmed or sleeping panel was never measured deliberately.
- **The cost of a second display.** An earlier −32 % figure was withdrawn: it compared measurements taken in
  two different regimes. Nothing is established.
- **MUX switch / Advanced Optimus**, the issue's remaining track. This laptop was not checked for one in its
  BIOS or vendor tool. NVIDIA describes it as "a hardware-based dynamic display switch that allows GeForce
  GPUs to directly control the display, rather than routing via the IGP"
  ([NVIDIA](https://www.nvidia.com/en-us/geforce/news/rtx-laptops-advanced-optimus/)), which would change the
  premise of this whole report; untested.
- **A single-GPU control.** The same bench has not yet run on a desktop with one NVIDIA card and no iGPU,
  which would prove the hybridisation is what breaks the zero-copy path rather than the command or driver.
- **ffmpeg build.** The R33 table used a bundled `ffmpeg-1.2.0`, this report 9.1. The two were not compared
  on the same variant.
- **`gfxcapture`**, a newer filter this project does not use, captures a *single window* through
  Windows.Graphics.Capture and states it "returns frames at whatever rate the compositor provides them"
  ([ffmpeg filters, 18.5](https://ffmpeg.org/ffmpeg-filters.html#gfxcapture)). For a simulator window it may behave
  differently from whole-desktop duplication. Not tested.
- **Cross-adapter d3d11 copies** beyond the three the code already implements.

## Compared with the project's own R33 table

[`docs/wip/train-plan/t2-b-autotune.md`](../wip/train-plan/t2-b-autotune.md) (stage 7) ran the same three
pipelines on 2026-12-03 on a test laptop with **the same CPU** (i7-11800H, Intel UHD owning the screen, an
RTX Laptop without outputs), static desktop, 90 s per row — a close match, which makes the differences
worth reporting.

| Pipeline | Test laptop (RTX 3070, 2560x1440 @ 165) | This laptop (RTX 3050 Ti, 1920x1080 @ 144) |
|---|---|---|
| Intel QSV zero-copy | **99.6** / 0.17 cores | 85.8 / 0.22 |
| NVENC, CPU copy path | 71.2 / 1.55 | **90.5** / 1.22 |
| owner-scale (Intel) + NVENC | 72.0 / 1.38 | **88.0** / 0.96 |

Both NVENC paths are clearly faster here than there, while QSV zero-copy is slower. That last one matters
beyond this report: the 99.6 fps row is what justifies the **Simulator fps default for hybrids** (Intel QSV
zero-copy).

The animated table settles how to read that. **The default's encoder choice is confirmed** — QSV zero-copy
is the best path here too, and by a wide margin once the capture is asked for more. But **the 99.6 fps
figure did not reproduce**: on this laptop the same pipeline gives 85.8 static and 89.5 animated at
`framerate=100`, and only passes 100 fps when the grabber is asked for 144. If the test laptop's 165 Hz
panel is what let it reach 99.6 at a request of 100, then the default is sized to one machine's refresh
rate. Worth one more measurement before relying on the number.

## Findings

| # | Finding | Evidence |
|---|---------|----------|
| 1 | On this laptop the Intel UHD owns the only output and the RTX has none — the issue's premise, confirmed before any capture | `Win32_VideoController`, `gpu_probe.analyze()` |
| 2 | `ddagrab` + `scale_d3d11` + NVENC fails with `Could not create the texture (80070057)` = `E_INVALIDARG` on `scale_d3d11`: the root of the "Invalid argument" in #3 | measured; `ddagrab` returns D3D11 frames owned by the screen's adapter (ffmpeg docs) |
| 3 | NVENC does work on a hybrid, through `owner_scale` (Intel scales before the download) — no Windows setting needed | 88.0 fps static, 107.5 fps animated |
| 4 | Windows "High performance" for the program is a failure mode, not a fix: 6 of 7 variants die with `ddagrab: Selected output not supported`, because the RTX has no output to duplicate | measured, both settings |
| 5 | `ddagrab`'s `framerate` is a documented *maximum* with no background buffering, so asking for the target rate can only undershoot it | [ffmpeg filters 18.4](https://ffmpeg.org/ffmpeg-filters.html#ddagrab) + measured 88/141/148 at 100/144/200 |
| 6 | On animated content no path reaches 100 fps at `framerate=100` (89.5-96.2); three of four pass it at `framerate=144` | 8 rows, 90 s each |
| 7 | The fastest and cheapest path is QSV zero-copy — 128.3 fps at 0.37 CPU cores — which is already the project's hybrid default; only the requested rate needs changing | animated table |
| 8 | `qsv-cpu-path` gains nothing from a higher request (91.8 → 89.3): it is copy-bound, and its 141 fps on a static desktop were duplicated frames | animated vs static |
| 9 | H.264 level 5.1, which the sender sets, caps 1080p at 120.4 fps and makes NVENC refuse to open at 144; 5.2 lifts it. Affects the NVENC paths only | `Invalid Level`, three open-only runs; [level table](https://en.wikipedia.org/wiki/Advanced_Video_Coding#Levels) |
| 10 | What the screen shows is a first-order variable: a static desktop lets `dup_frames` exceed the panel rate (165 at a request of 200), real content saturates at it (148) | both regimes |
| 11 | The R33 table's 99.6 fps for QSV zero-copy did not reproduce on a second laptop with the same CPU (85.8 static / 89.5 animated at the same request) | comparison above |
