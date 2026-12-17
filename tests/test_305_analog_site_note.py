"""Issue #305: the Analog receiver line and download link, prepared but not live.

PR #301 (an in-app Analog receiver button) was closed without merge, so no public
mention may promise that button. Every mention stays honestly flagged (alpha, bench
only, not for flying) and links the pinned analog release, never `releases/latest`.
The site itself lives outside this repo, so docs/wip/305-analog-receiver-site.md
holds the exact copy the owner publishes and must stay marked NOT LIVE.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANALOG_RELEASE = 'https://github.com/AndriiShramko/shramko-analog-fpv-link/releases/tag/v0.3.1-alpha-oneclick'
ANALOG_LATEST = 'https://github.com/AndriiShramko/shramko-analog-fpv-link/releases/latest'


def test_readme_points_at_the_pinned_analog_release_and_promises_no_button():
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert ANALOG_RELEASE in readme
    assert ANALOG_LATEST not in readme
    lines = [ln for ln in readme.splitlines() if ANALOG_RELEASE in ln]
    assert any('Analog receiver' in ln and 'alpha' in ln and 'bench only' in ln
               and 'not for flying' in ln and 'v0.3.1-alpha-oneclick' in ln for ln in lines), lines
    assert any('no button' in ln for ln in lines), lines
    assert 'press **Analog receiver**' not in readme
    assert 'pull/301' not in readme


def test_the_prepared_site_copy_is_marked_not_live_and_pinned():
    note = (ROOT / 'docs' / 'wip' / '305-analog-receiver-site.md').read_text(encoding='utf-8')
    assert 'NOT LIVE' in note and ANALOG_RELEASE in note
    assert ANALOG_LATEST not in note
    assert 'alpha' in note and 'bench only' in note and 'not for flying' in note
    assert 'closed' in note and 'without merge' in note
    # the ecosystem map records the site button as prepared, not live
    eco = (ROOT / 'docs' / 'ecosystem.md').read_text(encoding='utf-8')
    assert 'Analog receiver' in eco and '305-analog-receiver-site.md' in eco
    assert ANALOG_LATEST not in eco
