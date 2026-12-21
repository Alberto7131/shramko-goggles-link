# Lane 186-bridge-x264 (version 1.8.6)

Branch `lane/186-bridge-x264` from 5e1678ad (head of `lane/185-b082-d6`). Goggles 2 / Integra route: a PC whose graphics
card cannot encode with our FFmpeg 9.1 (GTX 900/10: no NVIDIA driver 610; Intel only) got no picture (B-003, B-008).
First step of the analysis `b003-analysis.md`: libx264 as the last step of the encoder test ladder. Unit tests and
offline encodes only: no goggles, no launcher, no USB.

## Status

- [ ] Measurement: libx264 settings, largest frame on hard content, time per picture and CPU on 4 cores
- [ ] Ladder: libx264 last; Intel-only and other cards without an encoder go there; gfxcapture -> ddagrab retry
- [ ] Run log keeps the first and the last lines of FFmpeg's output, masked
- [ ] Window: one plain line, 14 languages
- [ ] Tests with negative controls
- [ ] Live run on Integra (the lead)
