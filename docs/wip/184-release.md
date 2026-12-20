# Release 1.8.4 (train-184)

Worktree `C:/dev/ggl-wt/train-184`, branch `train-184` from origin/main 732d3c0f (the 1.8.3 merge). Contents:
`lane/184-fixes` head 2f124166 (B-083 report serial mask, B-075 step 2 without a driver, B-081 foreign adb, B-070
analog request, B-020 N3 beta line; three adversary rounds, SHIP; facts in `docs/wip/184-fixes.md`) and
`lane/184-prs` head f019225c (12 PRs of 6 people with authorship kept, adversary CLEAN: #418 #419 #421 #422
Mative21, #403 #404 Canaill51, #409 suhanoves, #416 shahemtiaj, #411 ayoobekerja8-sys, #412 #413 #414 jonkers71).
Template: `docs/wip/183-release.md` on origin/train-183. No launcher run against goggles in this run.

## Status

- [x] 1. Worktree `train-184` from origin/main 732d3c0f.
- [x] 2. `git merge --no-ff 2f124166` (merge 9cd0b6ca) and `git merge --no-ff f019225c` (merge 76eb838b): both clean,
  no conflicts.
- [x] 3. Version commit: `__version__ = '1.8.4'`; docs/STATUS.md (line 3, `## What 1.8.4 changes`), README.md (status
  line, `## What 1.8.4 changes`), docs/i18n/README.ko.md status line, llms.txt (Version 1.8.4 line), AGENTS.md
  (current version), docs/releases/1.8.4.md (fixes, Thanks with the 12 PRs by login, Not verified, known problems
  carried from 1.8.3), this file. No latency ms numbers added. Checks: test_start_notice 12 passed; `-k "version or
  status or readme or llms or agents or release or docs or links"` 313 passed, 6 skipped, 8978 deselected;
  `gates.py --only LINKS` PASS, 0 missing relative links.
- [x] 4. Push `train-184` (plain), draft PR #424 "Release 1.8.4" (body: lanes, PRs, attribution line; no comment).
  CI poll: `C:/dev/ggl-wt/logs-184/ci_poll.sh` (every 5 min, log `ci.log`, result `ci-result.txt`). Local chain:
  `C:/dev/ggl-wt/logs-184/chain.sh` (waits for the lock, full gates, base gates, G7 after CI green, inventory diff,
  reruns of G4 failures alone, releases the lock; summary `summary-<head>.txt`). No commit in this worktree while
  the chain runs, so gates and build see the same head.
- [ ] 5. CI on the head: `gates (windows-2022)` and `gates (ubuntu-24.04)` completed success.
- [ ] 6. Full gates under `C:/dev/.goggles-lock`: `gates.py` (G1-G6, LINKS), then `--only G1,G5,G6,LINKS --base
  origin/main`. G4 against 1.8.3: 9068 passed, 114 skipped, 2 load-only failures.
- [ ] 7. G7: build_release.sh `--check-only`, real build, selfcheck, installer_inventory diff against
  `C:/dev/ggl-wt/builds/build-4684c0d/inventory.json`.
- [ ] 8. Lock released, Status updated, pushed.

## Notes

- `scripts/gates.py` line 202: when LINKS fails, `failure_report(..., limit)` raises UnboundLocalError (`limit` is
  set only for the other gates). Seen once here while this file did not exist yet; not fixed in this train.

## Cost notes
