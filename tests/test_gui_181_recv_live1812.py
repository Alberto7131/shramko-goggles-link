"""Lane 181-recv: the Goggles -> PC tab after the first live run (DJI Goggles 3, firmware 01.00.16.00, 18.12.2026).

1. Every goggles power-on gives their USB network adapter a new MAC, Windows makes a new interface and the PC's
   192.168.60.1 is gone, so Start now does the network step itself (gui/recv/api.py, tests/test_recv_api.py). The texts
   say so: Windows may ask once after each goggles power-on, because the goggles get a new network address each time.
2. Two visual bugs in the window: the "On the goggles" disclosure showed two arrows (the browser's triangle marker plus
   the chevron icon), and the OSD row read "Telemetry (OSD) Telemetry (OSD) in the picture" (label repeated).
3. DJI's Live View over USB carries only the O4 aircraft stream (analog on screen, or no drone: 0 pictures), so the
   analog row says that analog and the goggles' menus do not come through it.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / 'gui' / 'ui' / 'i18n'
SHELL = ROOT / 'gui' / 'ui' / 'shell.html'
LANGS = sorted(p.stem for p in I18N.glob('*.json'))
EN = json.loads((I18N / 'en.json').read_text(encoding='utf-8'))
HTML = SHELL.read_text(encoding='utf-8')
INLINE = json.loads(re.search(r'<script type="application/json" id="i18n-en">(.*?)</script>', HTML, re.S).group(1))


def _table(lang):
    return json.loads((I18N / (lang + '.json')).read_text(encoding='utf-8'))


def _default(key):
    """The text shell.html shows before the language table is applied (the data-i18n element's own text)."""
    found = re.search(r'data-i18n="%s">([^<]*)<' % re.escape(key), HTML)
    assert found, key
    return found.group(1)


def _reason(text):
    """The part after the last colon: the shared 'the goggles get a new network address each time'."""
    return re.split(r'[:：]', text)[-1].strip()


# -- 1. Windows may ask once after each goggles power-on ------------------------------------------------------------
def test_english_says_start_does_the_network_step_after_each_power_on():
    for table in (EN, INLINE):
        note, msg = table['shell.rx_admin_note'], table['shell.rx_msg_needs_setup']
        last = table['shell.rx_help_steps'].split('\n')[4]
        assert note.startswith('Start does this step itself.') and 'after each goggles power-on' in note, note
        assert 'after each goggles power-on' in msg and 'Press Start' in msg, msg
        assert last.startswith('Close DJI Assistant, then press Start here.') and 'after each goggles power-on' in last
        for text in (note, last):
            assert text.endswith('the goggles get a new network address each time.'), text
    assert _default('shell.rx_admin_note') == EN['shell.rx_admin_note']


@pytest.mark.parametrize('lang', LANGS)
def test_every_language_names_start_and_the_new_address_after_each_power_on(lang):
    assert len(LANGS) == 14
    table = _table(lang)
    start = table['shell.rx_start']
    note, msg = table['shell.rx_admin_note'], table['shell.rx_msg_needs_setup']
    steps = table['shell.rx_help_steps'].split('\n')
    assert len(steps) == 5
    assert start in note and start in msg and start in steps[4], (lang, start)
    assert table['shell.rx_setup'] not in msg, (lang, msg)       # Start does it now; the button stays for the case
    reason = _reason(note)
    assert len(reason) >= 15 and _reason(steps[4]) == reason, (lang, note, steps[4])
    if lang != 'en':
        assert note != EN['shell.rx_admin_note'] and steps[4] != EN['shell.rx_help_steps'].split('\n')[4], lang


# -- 2. one arrow, and the OSD label once ---------------------------------------------------------------------------
def test_the_on_the_goggles_disclosure_shows_one_arrow():
    summary = re.search(r'id="rx-help"><summary>(.*?)</summary>', HTML, re.S).group(1)
    assert summary.count('icons.svg#chevron') == 1 and summary.count('<svg') == 1, summary
    css = re.sub(r'\s+', '', HTML)
    rule = re.search(r'\.rxhelp>summary\{([^}]*)\}', css)
    assert rule and 'list-style:none' in rule.group(1), rule
    assert '.rxhelp>summary::-webkit-details-marker{display:none}' in css


@pytest.mark.parametrize('lang', LANGS)
def test_the_osd_row_does_not_repeat_its_label(lang):
    table = _table(lang)
    label, value = table['shell.rx_osd_h'], table['shell.rx_osd']
    assert label.lower() not in value.lower() and 'OSD' not in value, (lang, value)
    if lang == 'en':
        assert _default('shell.rx_osd') == value and INLINE['shell.rx_osd'] == value
        assert 'OSD' not in _default('shell.rx_osd')


# -- 3. the analog row is honest -------------------------------------------------------------------------------------
@pytest.mark.parametrize('lang', LANGS)
def test_the_analog_row_says_live_view_carries_only_the_o4_picture(lang):
    text = _table(lang)['shell.rx_analog']
    assert 'DJI O4' in text or 'DJI-O4' in text, (lang, text)
    assert 'Live View' in text, (lang, text)
    if lang == 'en':
        assert text == ("Analog drones and the goggles' menus: not through this tab yet. The goggles' Live View sends "
                        "only the DJI O4 picture; a way through our own screen capture is being built.")
        assert _default('shell.rx_analog') == text and INLINE['shell.rx_analog'] == text
    else:
        assert text != EN['shell.rx_analog'], lang


def test_the_design_doc_has_the_measured_facts_of_18_12():
    doc = (ROOT / 'docs' / 'goggles-to-device' / 'RECEIVER-DESIGN.md').read_text(encoding='utf-8')
    part = doc.split('## Measured 18.12', 1)
    assert len(part) == 2, 'no "## Measured 18.12" section'
    section = part[1].split('\n## ', 1)[0]
    for fact in ('01.00.16.00', 'new MAC', 'needs_setup', '192.168.60.1', 'O4', '0 pictures', 'screen capture'):
        assert fact in section, fact
    readme = (ROOT / 'tools' / 'goggles-recv' / 'README.md').read_text(encoding='utf-8')
    assert 'power-on' in readme and 'Once, as Administrator' not in readme
