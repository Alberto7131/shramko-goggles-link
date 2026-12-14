# Recorded native macOS captures

Fixtures of `tests/test_validate_stream.py` (`NativeCaptureFixtures`). Text only, as in
`tests/fixtures/vr360`: no video files in git.

Each `.sglf.hex` file is one SGLF record stream, lowercase hex, 32 bytes per line.
`bytes.fromhex` ignores the line breaks, so the decoded bytes are exactly the recorded
capture. `#193` covers the same identity check with pictures encoded at test time; these
files add what only a real capture can: H.264 from VideoToolbox, decoded by FFmpeg.

## Provenance

Both streams were recorded on an M1 MacBook Pro (macOS 27.0.1) with ScreenCaptureKit
through `macos-native/sgl-capture`: a 1920×1080 capture at a configured 60 fps of a
deterministic fixture window that presented three pictures carrying the 32-bit luma
identities of `#119`/`#193`, in the order `0, 2147483649, 4294967295`. No goggles and no
USB connection were involved. The results were published in
[Discussion #179](https://github.com/AndriiShramko/shramko-goggles-link/discussions/179#discussioncomment-20339285).
The bytes here are unchanged; hex encoding is the only transformation.

| file | SHA-256 of the decoded bytes | SGLF records | access-unit bytes | decoded identities |
|---|---|---|---|---|
| `native-capture-success.sglf.hex` | `faf89e72a7c653001e50808832fa0ecf0b89a1bf1d5517587b03d812a2c4f4d3` | 3 (1 keyframe) | 828 | `0, 2147483649, 4294967295` |
| `native-capture-failed.sglf.hex` | `84e7d9666737aec55c6f61a6b2c4450ad8bf338421f5f3d6072dd4d75afa95db` | 3 (1 keyframe) | 777 | `0, 0, 2147483649` |

The first file is the successful capture. The second is from an attempt the fixture
interrupted: the first picture appears twice and the last picture (`4294967295`) is absent,
so the sequence decoded to `0, 0, 2147483649`. That attempt also saw a presentation
callback timeout; the cause of the repeated picture is not established. The stream itself is
valid (three records, three distinct decoded pictures, no decoder error), so only the
identity check rejects it.
