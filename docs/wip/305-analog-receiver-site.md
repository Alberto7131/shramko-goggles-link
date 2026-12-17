# Issue #305: Analog receiver download button for the download page (prepared, NOT LIVE)

> **History only: this note is about the OLD version v0.3.1.** The program's built-in channel
> (`gui/analog_channel_builtin.json`) marks `v0.3.1-alpha-oneclick` as "old". Do not send people to it:
> README.md now leads through the Analog FPV panel, which installs the recommended version, and to the
> list of releases of the analog project. The copy below is kept as it was written.

Status: **NOT LIVE. Do not publish this on the site yet.** The copy below is for the
download page, which lives outside this repo
(<https://drony-bydgoszcz.flyreelstudio.eu/en/dji-goggles/>; this repo holds no site
sources, only this prepared copy and the matching lines in README.md and
docs/ecosystem.md).

The in-app "Analog receiver" button proposed in
[#301](https://github.com/AndriiShramko/shramko-goggles-link/pull/301) was **closed
without merge**: no release of Shramko Goggles Link has that button, so the copy
below does not mention one. It sends people to the sister project's release page.

## Which release

The pinned release is `v0.3.1-alpha-oneclick` of the analog project (the one this
note was prepared against; SHA-256 of its zip
`9198c795008b288470b5d296d4908bb473a560d2c83a6346d66b5bd1bd1200d9`). The link below
uses the tag URL, not `releases/latest`, so a newer analog release does not change
what the site and the README promise. When the owner moves to a newer analog
release, change the link, the version named here and the README together after
reading that release's notes and limits.

## Exact copy for the download page (English; translate for pl/uk/ru by the site lane)

Line:

> **Analog receiver (alpha, bench only, not for flying).** A separate sister
> project shows analog 5.8 GHz FPV on DJI Goggles 3. Its one-click package is
> downloaded from its own release page (release `v0.3.1-alpha-oneclick`); Shramko
> Goggles Link has no button for it. Read the SAFETY.md and DISCLAIMER.md in the
> package before you use it.

Button:

> [Download the Analog receiver one-click package (alpha) →](https://github.com/AndriiShramko/shramko-analog-fpv-link/releases/tag/v0.3.1-alpha-oneclick)

Notes for whoever turns this on:

- Keep the honest limits next to the button: alpha, bench only, not for flying,
  DJI Goggles 3 on firmware 01.00.1400, NTSC analog camera. The release page
  itself carries the full list (cable, power, SAFETY.md / DISCLAIMER.md in the zip).

## Already done in this repo

- README.md, under the download line: the same line and the pinned release link, no
  promise of an in-app button. Same link again on the Shramko Analog FPV Link bullet
  in "Related open projects".
- docs/ecosystem.md, Site row: the button recorded as prepared, not live, pointing
  here.
- tests/test_305_analog_site_note.py pins the link, the alpha/bench labels and this
  NOT LIVE marker.

## Not verified

- The live site page (it is in the site repository, not this one): no site file was
  changed here, and the button above is prepared copy, not a deployed button.
- pl/uk/ru translations of the copy (site lane, as with the phone page).
