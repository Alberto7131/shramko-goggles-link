# Lane 180-fund: Support the project button in the window (T17-13, owner 17.12)

Owner's words (17.12): «opencollective.com тут у нас организован проект поэтому добавь кнопку донат в наших программах.
И информацию об этом для тех кто захочет помогать финансово».

## Plan

1. `gui/jsapi.py` contract: `CommunityApi.fund()`, `CommunityApi.support(where)`, `FUND_WHERE = ('header', 'community')`;
   `tests/test_gui_contract.py` PLANNED updated.
2. `gui/community.py`: `FUND_URL` (fixed, https://opencollective.com/shramko-goggles-link), `FUND_STATUS_URL`
   (https://drony-bydgoszcz.flyreelstudio.eu/api/fund/status, no query: the site answers its one collective),
   `validate_fund` / `parse_fund` (ok True, state live, balance int cents 0..1e9, currency `[A-Z]{3}`; all else dropped),
   `fund()` = one GET per run through the pilots getter (same host, UA `ShramkoGogglesLink`, no cookie, 3 s, 64 KB),
   capped wait `FUND_WAIT_S`, `pending` when still running; `support(where)` opens FUND_URL only.
3. `gui/ui/shell.html`: top bar `#bar-support` (plain `barbtn support`, heart icon) and `#bar-fund` line (hidden);
   script block "1.8.0 (T17-13" reads `community.fund()` once at the start, checks again, formats with Intl,
   textContent only; `[data-support]` click -> `community.support(where)`. `gui/ui/screens/community.html`: card
   `#c-support` (what the money goes to, how the fund is held, `#c-fund` line, `#c-support-btn`). `icons.svg#heart`.
4. Texts: 7 keys (`shell.support`, `shell.support_title`, `shell.fund_line`, `community.support_title`,
   `community.support_what`, `community.support_how`, `community.fund_balance`) in all 14 languages; inline English
   synced (`py -3.13 scripts/sync_shell_i18n.py`: Python 3.11 has no `read_text(newline=)`).
5. README `## Support financially` (the older "Support the project" paragraph kept). `.github/FUNDING.yml` already had
   `open_collective: shramko-goggles-link` (unchanged).
6. Tests `tests/test_gui_180_fund.py` (+ harness `tests/u180_fund_fake_api.js`, headless Edge); pinned heading order in
   `tests/test_gui_community.py` extended.

## Status

- [x] 1-6 code, texts, README, tests
- [x] affected tests: 345 passed, 0 skipped, rc 0 (`U:/Temp/goggles-video/180/fund/tests-1.log`)
- [ ] all `tests/test_gui*.py`
- [ ] negative control
- [ ] gates G1,G2,G5,G6,LINKS
- [ ] snapshot `U:/Temp/goggles-video/180/fund/`

## Cost notes
