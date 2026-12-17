# Lane 180-report-email: the e-mail of Report a problem is required and kept (owner 17.12)

Owner's words (17.12): «В самой программе нужно сделать обязательным заполнением имейла. И если человек один раз
заполнил, то чтобы оно там все время было заполнено, а не каждый раз он свой имейл вводил. Это важно нам сделать,
чтобы … писал этим пользователям, что на такую-то ошибку, которую они тогда обнаружили, было выпущено такие-то там
правки».

Branch `wip/180-report-email` from `76b8cf4` (train-180). Window only (`gui/`); automatic reports, the console's
R/S keys and the self-check are untouched.

## Plan and what was done

1. Required field: `gui/report.py` `CONTACT_RE` / `contact_ok()` (form only: name@domain.tld, no spaces, no `..`,
   <= 200 = `feedback.CONTACT_MAX`); `screens/report.html` the same pattern (`const EMAIL`), Send off until it holds,
   `#rp-need` beside Send says why (`report.email_needed` / `report.email_bad`). `ReportApi.send()` refuses with
   `fail('no_contact')` too (a page call cannot get round it).
2. Texts at the field in 14 languages: `report.email_label`, `report.email_placeholder`, `report.email_why`,
   `report.email_needed`, `report.email_bad`, `py.report.no_contact`; put where `report.contact_optional` and
   `report.email_so_we_can_reply` were (both removed, unused now); inline English synced (`py -3.13 scripts/sync_shell_i18n.py`).
3. Kept: `report-contact.json` beside `settings.json` (`i18n.settings_path().with_name(...)`, %APPDATA%\ShramkoGogglesLink
   on Windows), a file of its own so stats/autotune that read settings.json never see it (legal note sect. 7: state
   apart from the program's settings). Written at Send (sent, queued or refused); `build()` answers `contact`; the page
   fills an empty field with it; `set_note(.., '')` (emptied field) deletes it at once.
4. G5: the field ticks group 5 (`feedback.Report.set_note`), `send()` requires a valid contact AND group 5, so the
   address always reaches the site's `parse_app_report` (keeps `contact` only with 5). The Copy fallback (a public
   GitHub issue) carries `"contact": "<email>"` (`masked()` in report.html).
5. Logs: no log line carries the address (only `report: built at`, `report: sending N bytes`); the note keeps its
   `<email>` mask; nothing but `gui/report.py` reads the kept file.

## Status

- [x] 1-5 code, texts, `gui/jsapi.py` docstrings (no new page method; contract unchanged)
- [x] new `tests/test_gui_180_report_email.py` (+ harness `tests/u180_report_email_fake_api.js`, headless Edge): 67 passed
- [x] affected window tests updated: `tests/test_gui_report.py` (3 sends now give an e-mail), `tests/u161_d1_fake_api.js`
      (build answers a kept e-mail); run with ui_rules(_c), u161_s2, u161_d1, i18n, contract, feedback_bundle,
      180_fund: 266 passed, rc 0 (`U:/Temp/goggles-video/180/report-email/tests-1.log`)
- [x] NEG on 76b8cf4: NEG OK, 63 failed / 4 passed on the old files (`neg.log`)
- [x] snapshots `U:/Temp/goggles-video/180/report-email/report-email-empty-1100x900.png`, `report-email-filled-1100x900.png`
      (script `shots_180_email.py` in the lane's scratchpad, through `edge()` of the test)
- [x] gates `--only G1,G2,G5,G6,LINKS`: 5 run, 0 failed, exit 0 (`gates.log`)
- Not run: the whole suite and other `tests/test_gui*.py` (lead's milestone run)

## For the lead (not done here)

- Legal basis: a required address cannot rest on consent (RODO art. 7(4): the report is conditional on it). The
  field names the purpose; the privacy text/FAQ should name the basis as handling the person's own report
  (art. 6(1)(b)/(f)) and the retention of app reports on the site (not named anywhere the window links to).
- A refused send's text (feedback.SendResult, shared with the console) says "attach the saved file to an issue": that
  file holds the address. Not changed (console text, all languages of the console).
- Native Mac app (`mac-app/`) and the console R/S flow: the e-mail stays optional there.

## Cost notes

- 180-report-email: most turns went to finding where contact/G5 travel (report.py -> feedback.Report -> site
  parse_app_report) and to the 14-language texts; a map line "report e-mail: gui/report.py -> feedback.Report.set_note
  -> site api/server.py parse_app_report g5" in docs/agent-map.md would have saved 4 greps.
