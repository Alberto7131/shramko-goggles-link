# Lane 186-bridge-x264 (version 1.8.6)

Branch `lane/186-bridge-x264` from 5e1678ad (head of `lane/185-b082-d6`). Goggles 2 / Integra route: a PC whose graphics
card cannot encode with our FFmpeg 9.1 (GTX 900/10: no NVIDIA driver 610; Intel only) got no picture (B-003, B-008).
First step of the analysis `b003-analysis.md`: libx264 as the last step of the encoder test ladder. Unit tests and
offline encodes only: no goggles, no launcher, no USB.

## Status

- [ ] Measurement: slices of NVENC against libx264, largest frame on hard content, time per picture and CPU on 4 cores
      (waits for `C:/dev/.goggles-lock`)
- [ ] Final thread count: see "Open: slices"
- [x] Ladder: libx264 last; Intel-only and other cards without an encoder go there; gfxcapture -> ddagrab retry
- [x] Run log keeps the first and the last lines of FFmpeg's output, masked
- [x] Window: one plain line, 14 languages
- [x] Tests with negative controls
- [ ] Live run on Integra (the lead)

## What was built

- `choose_settings()`: the tests on the graphics card keep their order and settings. A card that encodes gets one test and
  the same command as before. When none passes, `x264_candidates()` follows: ddagrab, then gfxcapture (a capture whose last
  test gave no picture goes second; `--capture` of the person is kept; none with `--encoder`, which is not replaced).
- No NVENC and no AMF on the PC: libx264 at once, no test of a card first.
- NVENC that refuses the frames of gfxcapture: the same card with ddagrab, then the rest.
- goggles-bridge accepts only `nvenc` and `amf`, so the libx264 settings are built as `amf` (that command copies the
  picture off the card) and `bridge_command()` replaces the encoder part. `check_settings()` checks the result.
- Window: "The graphics card could not encode the picture, so the processor does it now (...). The picture may be slower
  and the game may lose frames." A driver is named only for a card that can get it, never for GTX 900/10.
- Run log: first 12 and last lines of each failed encoder test, first 25 and last lines for the session, whole lines. The
  report masks them before it cuts.

## Open: slices

`-tune zerolatency` gives one slice per thread. The Goggles 3 route uses `threads=1` because "the goggles' decoder wants one
slice per frame" (`eyepiece_pc._encoder_args`). Whether Integra and Goggles 2 take several is not proven. To decide:
the slices per frame of the NVENC command that Integra already plays, and the time per picture with one thread.

NEEDS NATIVE CHECK: `home.bridge_processor`, `home.bridge_processor_driver`, `home.bridge_processor_amd` in cs, de, fr, hu,
id, it, nl, pl, pt-BR, ru, tr, uk, zh-Hans are machine translations; `py.texts.no_nvidia_amd_model` was only shortened.

## Next (not in this lane)

- gdigrab for a PC where neither ddagrab nor gfxcapture gives a picture: its own capture graph (no hwdownload), a contract
  entry, and a latency run; about one screen refresh more is expected (estimate).
- A second FFmpeg with NVENC headers 11.1 for GTX 900/10: a pinned build, its licence files, a choice by driver, a tester
  with such a card.
- QSV for Intel: the largest frame on hard content under 56,000 bytes must be shown first, on a PC with Intel graphics.
- README.md lines 55 and 395 say "NVIDIA or AMD graphics" for this route: change after the live run.
