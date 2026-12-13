```
RESUME-FIRST: before anything run `git log b5b3a90..HEAD --oneline`, `git status --short` and read
"## Status" in docs/wip/171-first-screen.md. If work exists, you are continuing it: never redo committed steps or
re-run checks that passed for unchanged inputs; uncommitted files are your predecessor's work in progress —
inspect the diff, finish or revert it, commit first. CHECKPOINTS: commit after every finished step and
update the Status checklist in the same commit; commit before any run longer than 2 minutes.
```

```
COST: every reply re-reads your whole context. Start from the lane status file and docs/agent-map.md.
Read a file by the needed slice, once; keep
command output under 3k tokens (tail, counts, logs to a file). Write files with the Write tool, never a
heredoc. Negative control in one command: neg_control.py --repo R --ref OLD --files F -- <test>.
Before returning add one line to "## Cost notes": what took the most turns, what would make it cheaper.
```

# Train 1.7.1, lane `first-screen`: the first screen names every supported model

Goal, the owner's words (13.12.2026, translated): "Why, when I open the program, does it tell me to connect the
Goggles 3, if it already works with many other goggles?"

Spec: `docs/wip/train-plan/171-analog-panel.md`, part B (what is wrong, where, the table of lines per USB state).
Base: `b5b3a90` (written by the lead in Status 0). Branch `lane/171-first-screen`. This lane merges before the analog
lane: both edit `gui/ui/i18n/en.json`.

## Files this lane owns

- `orchestrator/device_profiles.py`: a new `support` field per Profile (`'supported'` | `'experimental'` | `'no'`) and
  `supported_sentence(lang_template)` built from PROFILES. Integra `support='supported'`, Goggles 2 `'experimental'`,
  N3 `'no'`, Goggles 3 `'supported'`. The existing `supported` flag and `dispatch` keep their behaviour: before
  touching `supported=False` of zv901, find every reader of it (`grep -rn "\.supported\b"`) and write in Status what it
  gates. If it gates a code path, leave it and add `support` beside it; no behaviour change in this lane.
- `gui/home.py` (`NOGOGGLES_TEXT`, the N3 line), `gui/ui/screens/home.html` (the plug line), the console
  `SUPPORTED_TEXT` use in `shramko_goggles_link.py` (2 lines only).
- Keys `py.home.nogoggles`, `home.plug_the_dji_goggles_3_into`, `faq.dji_goggles_3_goggles_2_and` and the N3 key in all 8
  files `gui/ui/i18n/*.json`: a template with `{supported}` and `{experimental}`; model names are not translated. The
  other 7 languages: translate the new template by the meaning of the English line; keep each file's style.
- Tests: new `tests/test_first_screen_models.py`.

Not this lane: head-tracking, `video360.*`, `picture.*_g3` and analog texts (they are right: those features are
Goggles 3 only); the analog panel.

## Stages

1. **Code and English** (by spec). `support`, `supported_sentence()`, home texts, console text. Done: the tests below pass.
2. **Locales** (by spec). The 3 keys plus the N3 key in 8 files. Done: the i18n guard tests pass; no file has a
   first-screen key with "Goggles 3" alone.
3. **Review** (one independent agent, `code-review` on the lane diff). `SHIP`/`HOLD` first line. No goggles-safety
   adversary needed unless the diff touches `dispatch`, USB, adb or service mode (then it does).

## Tests without goggles

- The sentence is built from PROFILES: add a fake profile in the test, the sentence names it; remove Integra's
  `support`, the test fails.
- A first-screen key in any of the 8 files that names only "Goggles 3" fails the test (NEG: the 1.7.0 files fail it).
- Home with nothing on USB shows the new line; with a fake N3 on USB shows "found, not supported yet, nothing was sent"
  and no Start; with a fake Integra shows "DJI Goggles Integra connected." as today.
- `dispatch` results for zv902, zv901, zv900, zv300 are unchanged (table test against the base).
- NEG control of the new test file against `b5b3a90`: `neg_control.py` prints `NEG OK`.

## Live check

None needed on goggles (texts only). The lead looks at the first screen of the built exe with nothing on USB and with
the Integra on USB, screenshot each, in the G8 report of the train.

## Status

- [x] 0. Lead: base `b5b3a90` (main, 1.7.0) on branch train-171
- [x] 1. Code and English, tests (tests/test_first_screen_models.py; NEG OK against b5b3a90 on the 3 source files)
  - `.supported` has one reader: gui/goggles.py:262 (the Goggles screen row flag). Left as is; `support` sits beside it.
  - Stage 2 must: translate keys `py.home.nogoggles`, `home.plug_the_dji_goggles_3_into` (templates with
    `{supported}` and `{experimental}`; the joiner is " and " in English, `supported_sentence(t, joiner)` takes the
    language's "and"; home.nogoggles_text() passes the default for now), new key `py.home.n3` ("{name} found. ..."),
    and `faq.dji_goggles_3_goggles_2_and` (a literal sentence with model names, no placeholders; the test checks the
    English one equals the PROFILES sentence). Until then 7 locale tests (test_first_screen_models locale guard,
    test_gui_i18n valid-file) fail: expected, they are the stage 2 guard.
  - Not done: the "unknown DJI device" line from the spec (verdict unknown still shows 'ready' with the bus name).
  - Edited outside lane: tests/test_gui_bridge_gate.py:46 only to add the 'Virtual Flight' check (line 46 keeps 'Integra' not in text, as in b5b3a90).
- [x] 2. Eight locales, i18n guard tests (7 files translated; new keys py.home.joiner (the language's "and", used by home.nogoggles_text) and py.home.n3 in all; shell.html inline table synced)
- [x] 2b. Review fixes (1 blocker, 1 major, 4 minor)
  - blocker: SUPPORTED_TEXT is again the 1.4.0 console text (test_n3_report passes); the window uses supported_sentence().
  - major: refuse_service_mode for zv900/zv901 now names the way in (Goggles screen button / BRIDGE_FLAG), no "works with"; stale `why` of zv901 and zv900 replaced; tests added.
  - minor: N3 payload carries 'found' (4th tuple item): Home hides "Looking for them...", DeviceWatch clears Goggles 2 marks only when not found (test_gui_integra_home len check edited). Static key home.plug_the_dji_goggles_3_into has no placeholders now (8 files + shell.html). No-op replace removed.
  - Deferred: the Goggles 2 line "DJI Goggles 2 connected (experimental)." and the unknown-DJI line: Goggles 2 shows BRIDGE_HINT, the text of the consent box (safety text, pinned by tests); not changed in this lane.
- [x] 2c. Review-2 minors: `why` of zv901/zv900 true on every platform (+Mac reader test); refuse_service_mode bridge branch shares bridge_way_lines() with not_goggles3_text (risk clause + Virtual Flight); with BRIDGE_FLAG it says unplug/replug; gui_bridge_gate:46 restored
- [x] 2d. Review-3 (HOLD, 2 major, 2 minor) fixed:
  - M1: refuse_service_mode / not_goggles3_text take `bridge_run` (default False), never read sys.argv. New
    `bridge_run_of(argv)` = main()'s old expression; main, bridge_path (not_goggles3_text) and stream_rounds use it on
    the argv main() received (window: its options). reach_service_mode(adb, first, bridge_run=False) passes it on;
    stream_rounds adds the kwarg only on a bridge run (`bridge_kw`), so the 15 test files that fake
    reach_service_mode(adb, first=...) stay as they are.
  - M2: hand-over ZV902 -> ZV901/ZV900 gets the bridge refusal (flagged, as main passes bridge_run True); test updated.
  - m1: bridge_way_lines(True) "The goggles did not show up as Goggles 2 / Integra on USB this time: unplug them, plug
    them in again and start again." m2: Windows bridge refusal ends with "Progress: <ROADMAP>"; `why` of zv900/zv901
    has no model name (Mac prints it after the name; Mac test checks the name once).
  - Red test of this lane fixed: test_web360_fixd6c_launcher_gates fake device_profiles had no `code`/`bridge_codes`
    (red since a49e809, green on b5b3a90).
- [ ] 3. Review `SHIP`

## Cost notes
- Stage 1: most turns went to finding how html/JS fill a template (no helper for placeholders in static screens); an agent-map note on that would save ~4 turns.
- Stage 2: one failed i18n test needed scripts/sync_shell_i18n.py (inline table); say so in the stage plan to save a turn.
- Review fixes: the neg_control against an old ref is trivial for a new test file; use --ref HEAD with the changed source files.
- Review-2 fixes: one wrong slice (my script cut past not_goggles3_text); anchor on the next def, not a later one.
- Review-3 fixes: most turns went to the reach_service_mode signature: an always-passed kwarg broke 53 tests in 15 files with old fakes; grep 'reach_service_mode.*lambda' in tests before threading a new argument saves a full run.
