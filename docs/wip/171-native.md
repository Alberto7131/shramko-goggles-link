# Lane 171-native: TN000's native helper and sender series

Branch `lane/171-native` from `origin/train-171` (fb36995). Rules: `docs/wip/train-plan/00-common.md`. Register rows:
`docs/wip/train-plan/171-tasks.md` (native + encoder). Intake rules: vault skill `pr-intake` (merge commit of the PR
head unchanged, no rebase, no squash; our fixes as separate commits after).

Owner's words (register, 13.12): "#343, #310, #311, #312, #313, #314, then #320 (review owed first), #315 (rebased on
#314), ... Rig A/B for the stream-changing ones." How this lane meets it: each PR head merged `--no-ff` in that order
after its diff was read line by line; the tests the change touches run on the merge; the A/B the lead runs on goggles
is listed below. Reply drafts for the lead: `U:/Temp/goggles-video/intake/1313/r-native-<N>.md`.

## Files this lane owns

- `eyepiece-pc/eyepiece_pc.py`, `eyepiece-pc/native_sender.py`
- `windows-native/sgl-capture-win.cpp`, `windows-native/README.md`
- `tests/test_native_sender_win.py`, `tests/test_native_screen_rhythm.py`, `tests/test_native_key_pictures.py`,
  `tests/test_native_colour.py`, `tests/test_native_late_alone.py`, `tests/test_native_no_screen_note.py`,
  `tests/fake_native_helper.py`, `tests/test_native_synthetic.py`, `tests/test_native_red_knee.py`,
  `tests/test_native_blue_knee.py`, `tests/test_native_key_asked_again.py`, `tests/test_nvenc_refs0.py`
- `docs/ARCHITECTURE.md` (one sentence of #320 only)
- `tools/colour-tests/README.md`, `tools/colour-tests/check_scale.py`, `tools/colour-tests/make_film.py`,
  `tools/colour-tests/make_pictures.py`, `tests/test_colour_tests_strong.py`
- `docs/wip/171-native.md`

## Credit

All nine PRs: TN000 (commits authored as `TNO <95405751+TN000@users.noreply.github.com>`, the noreply address, so
GitHub links them). #343 cites jonkers71's report in #322 (credit as tester).

## Status

- [x] 0. Threads and diffs read (all nine), security scan: regex over every added line (exec, network, obfuscation, hidden Unicode 0, skips, agent text), no forbidden file touched (`.github`, `.claude`, conftest, pins, packaging, scripts: 0); every code and test hunk read; README prose of #314, #315 read by the regex and skimmed
- [x] 1. #343 merged (fa897c8): `tests/test_native_sender_win.py` 25 passed. Test-only; `late-dropped 0` kept, its clock made lenient (`FRESH_PERIODS` 1000) and a count assertion added (helper wrote <= received + 3). jonkers71 found the assertion in #322 (recovered traceback, 13.12)
- [x] 2. #310 merged (b03a3ab, clean): `tests/test_native*.py` (8 files), `test_step_policy.py`, `test_nvenc_refs0.py`, `test_stream_guard.py`: 227 passed, 16 skipped (built helper or ffmpeg with libx264; see the run with SHRAMKO_FFMPEG below)
- [x] 3. #311 merged (55f0d33 on b03a3ab, clean): native + sender tests (8 native files, step_policy, nvenc_refs0, stream_guard, sender_options, au_framing, latency_stats) 276 passed, 10 skipped (all: built helper). From here PATH carries the Shutter Encoder ffmpeg, so the libx264 tests run
- [x] 4. #312 merged (700403a, 58942b7, clean): native + sender tests 248 passed, 10 skipped (built helper)
- [x] 5. #313 merged (5505e04, clean): `test_native_synthetic.py` + `test_native_helper_lines.py` 86 passed, 17 skipped (built helper: its 7 new option cases run only against a build, the lead's G7 or CI)
- [x] 6. #314 merged (dfa732a): conflicts with #311 resolved in the merge commit by keeping both sides (`native_sender.py`: `key_picture_bytes`/`KeyRequests` and `red_knee`/`blue_knee`; `native_command(..., key_bytes=0, key_ms=0, red_knee='', blue_knee='')`, key options then knees; `sgl-capture-win.cpp` start line: the knee text in `shift`, the key text in `keys`). Native tests + `test_colour_test_pictures.py` 247 passed, 17 skipped (built helper); ruff clean. Default output: the PR's tests pin it at command level (no `--red-knee`/`--blue-knee` unless the switch is set) and at shader level (off = K = C = 0.5, the knee lines do not run); pixel level needs a build (lead, list below)
- [x] 7. #320 merged (ac46a87, clean): `test_nvenc_refs0.py` + `test_native_sender_win.py` 47 passed. Compared with the 1.7.0 path: the check `one_reference_frame` (max_num_ref_frames <= 2, 1 active reference) is unchanged and still reads every retry stream; #320 only adds `-dpb_size 1` next to `-refs 0` in the retry and in the sessions it allows (`nvenc_refs0()`). The ffmpeg we ship (gyan 9.1 essentials, `packaging/licenses/ffmpeg-SOURCE.txt`) lists `-dpb_size` for h264_nvenc (checked with `-h encoder=h264_nvenc` on the Shutter Encoder ffmpeg of the same line); an ffmpeg without it fails the retry and falls back as before
- [x] 8. #315 merged (782af1c on dfa732a, clean; only its own commit comes in, #314 is already merged): `test_colour_tests_strong.py`, `test_colour_test_pictures.py`, both knee tests and every test naming `colour-tests`: 49 passed. Its red windows check is not a test failure: the CI log (run 49012299346) ends `G4 FAIL rc=124 1800.1s tests/test_web360_sites.py::test_deovr_gyro_fallback_on_local_page`, the 1800 s limit of G4 on the windows runner (same as the #290 merge on 11.12, which TN000 named); #314 on the same image took 33 min and passed. Fix is ours, not the PR's: R5 of the register (G4 timeout 3600 s), request to the lead
- [x] 9. #346 merged (6d02717, clean): native + sender + refs0 tests 297 passed, 17 skipped (built helper). Checked with #311: the queue's `on_need_idr` is `control.idr` directly (`eyepiece_pc.py` session, native branch), not `KeyRequests`, so the 1 s gap of #311 does not swallow the second request; pause end also calls `control.idr()` directly
- [ ] 10. Reply drafts written, rig A/B list final

## Cost notes
