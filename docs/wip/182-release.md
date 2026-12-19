# Release 1.8.2 (train-182)

Worktree `C:/dev/ggl-wt/train-182`, branch `train-182`, start head 79687830. Facts only from `docs/wip/182-b006.md`,
`docs/wip/182-b006-laptop-l39-1.md`, `docs/wip/182-startstall.md`, `docs/wip/182-360stop.md` and
`git log 9cbd3ddc..HEAD`. No ffmpeg, ffprobe, Edge, app, launcher, adb or goggles (a live series runs on this PC).

## Steps

- [x] 1. `git fetch origin`: origin/main 9cbd3ddc is an ancestor of HEAD 79687830; nothing to merge.
- [x] 2. `__version__ = '1.8.2'`. Followed: README status line, Korean README status line (`docs/i18n/README.ko.md`,
  the 1.8.1 commit e0ebb376 changed it too). Left on purpose (history notes or fixtures, not the current version):
  `# 1.8.1 ...` comments in gui/analog.py, gui/analog_channel.py, gui/analog_runner.py, gui/stream.py,
  gui/ui/shell.html, orchestrator/deploy_goggles3.py, scripts/gates.py, shramko_goggles_link.py (lines 1698, 3176,
  3752, 3790), tests (docstrings, `tests/r181_recv_fake_api.js` fake `about` answer); README "in progress for 1.8.1"
  (Goggles → PC, Mac Analog panel: 1.8.2 does not change them); `## What 1.8.1 changes` sections; ICU/MPL numbers in
  packaging/licenses/PLATFORM-TOOLS-NOTICE.txt; other i18n READMEs name older versions (v1.3.2-v1.7.1), untouched.
- [x] 3. docs/STATUS.md (line 3 + `## What 1.8.2 changes` with Known open problems), README.md (status line +
  `## What 1.8.2 changes`), llms.txt (Version 1.8.2 line), AGENTS.md (current version + keyframe/NVENC/heat rule),
  new `docs/releases/1.8.2.md` (README and llms.txt link the notes of each version).
- [x] 4. `pytest -q tests -k "version or status or readme or llms or agents or release or docs or links or discord"`:
  310 passed, 5 skipped, 8800 deselected. The files that read `__version__` (test_launcher_131, test_start_notice,
  test_gui_update, test_gui_brand_links, test_selfcheck_env_lines, test_mac_package::test_core_version_is_the_launchers):
  107 passed. `scripts/gates.py --only LINKS`: PASS, 0 missing relative links. Not run: G2-G4, the full suite, ruff
  (no Python logic changed), anything with ffmpeg, Edge, the app or goggles.
- [x] 5. Commit `1.8.2: version and docs`, push to `train-182` (fast-forward only).

## Cost notes

- Most turns went to collecting the facts from four lane files (65 KB) and checking which `1.8.1` hits name the
  current release; a ready "release facts" block at the top of each lane file would have cut that to one read.
