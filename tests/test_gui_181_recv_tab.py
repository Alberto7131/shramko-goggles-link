"""181-recv (owner 18.12): the second Home tab is the working "Goggles -> PC" (beta): live picture, record, status, help.

Checked on the window's files (markup, the 14 language files) and on the real shell.html in headless Edge with a fake
`receive` API (tests/r181_recv_fake_api.js) that answers a scripted state and records every call. No goggles, no adb,
no USB, no network: the backend (gui/recv/*) is another worker's and is not imported here."""
import http.server
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from test_gui_ui_rules import SHELL, UI, has_icon, parse

I18N = UI / 'i18n'
EN = json.loads((I18N / 'en.json').read_text(encoding='utf-8'))
LANGS = sorted(p.stem for p in I18N.glob('*.json'))
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
FAKE = Path(__file__).resolve().parent / 'r181_recv_fake_api.js'
RX_KEYS = [k for k in EN if k.startswith('shell.rx_')]
# the message keys the backend sends (the contract of 18.12)
MSG_KEYS = ['shell.rx_msg_' + m for m in ('idle', 'busy_pc', 'no_adapter', 'several', 'needs_setup', 'setup_cancelled',
                                          'setup_failed', 'waiting_picture', 'live', 'picture_stopped', 'no_ffmpeg', 'saved',
                                          'record_failed', 'error')]
# wording that would say more than the tab can: works/supported, a time promise, a year
CLAIMS = re.compile(r'(?i)\b(?:works?|working|supports?|supported|guarantee[sd]?|always|soon|coming|shortly|upcoming|ready'
                    r'|released?|launch(?:es|ed)?|available|best|perfect)\b|\b(?:19|20)\d\d\b|\bnext (?:week|month|year|version)\b')
PLACEHOLDER = re.compile(r'\{\w+\}')


def _by_id(root, ident):
    return next(n for n in root.iter() if n.attrs.get('id') == ident)


# ---- the files -----------------------------------------------------------------------------------------------------

def test_every_backend_message_and_every_rx_key_is_in_all_14_languages_in_its_own_words():
    assert len(LANGS) == 14 and 'en' in LANGS, LANGS
    assert set(MSG_KEYS) <= set(RX_KEYS) and 'shell.rx_admin_note' in RX_KEYS and 'shell.rx_help_steps' in RX_KEYS
    for lang in LANGS:
        t = json.loads((I18N / (lang + '.json')).read_text(encoding='utf-8'))
        missing = [k for k in RX_KEYS if not (isinstance(t.get(k), str) and t[k].strip())]
        assert not missing, (lang, missing)
        holes = [k for k in RX_KEYS if sorted(PLACEHOLDER.findall(t[k])) != sorted(PLACEHOLDER.findall(EN[k]))]
        assert not holes, (lang, holes)
        steps = t['shell.rx_help_steps'].split('\n')
        assert len(steps) == 5 and all(s.strip() for s in steps), lang
        # DJI's English setting names stay in quotes, untranslated, in the right steps
        assert ('"OTG Wired Connection to Computer"' in steps[1]
                and '"Share Liveview to Mobile Device via Wi-Fi"' in steps[2]), (lang, steps)
        if lang != 'en':
            same = [k for k in RX_KEYS if t[k] == EN[k]]
            assert len(same) <= 7, (lang, same)          # REC, fps, Mbit/s, Start, Stop, Folder may match; text may not
            assert t['shell.rx_lead'] != EN['shell.rx_lead'] and t['shell.rx_help_steps'] != EN['shell.rx_help_steps'], lang
            assert all(t[k] != EN[k] for k in MSG_KEYS), (lang, [k for k in MSG_KEYS if t[k] == EN[k]])


def test_the_english_claims_nothing_beyond_the_brief():
    text = ' '.join(EN[k] for k in RX_KEYS + [k for k in EN if k.startswith('shell.recv_')])
    assert not CLAIMS.search(text), CLAIMS.search(text).group(0)
    assert EN['shell.recv_tab_recv'] == 'Goggles \u2192 PC' and EN['shell.recv_badge'] == 'beta'
    assert 'no re-encode' in EN['shell.rx_lead'] and 'Windows may ask for administrator permission once' in EN['shell.rx_admin_note']
    for gone in ('shell.recv_lead', 'shell.recv_status', 'shell.recv_k1', 'shell.recv_clean', 'shell.recv_plan'):
        assert gone not in EN, gone                       # the research lines that said nothing receives video


def test_the_panel_markup_has_the_picture_the_controls_and_icons_on_every_button():
    root = parse(SHELL)
    panel = _by_id(root, 'tp-recv')
    ids = {n.attrs.get('id') for n in panel.iter()}
    assert {'rx-view', 'rx-img', 'rx-ph', 'rx-full', 'rx-status', 'rx-stats', 'rx-from', 'rx-run', 'rx-record', 'rx-setup',
            'rx-setup-row', 'rx-folder', 'rx-folder-change', 'rx-folder-open', 'rx-help', 'rx-steps', 'rx-rec',
            'rx-quality-now'} <= ids
    view = _by_id(root, 'rx-view')
    assert _by_id(root, 'rx-img') in list(view.iter()) and _by_id(root, 'rx-full') in list(view.iter())
    assert 'hidden' in _by_id(root, 'rx-setup-row').attrs and 'hidden' in _by_id(root, 'rx-img').attrs
    assert _by_id(root, 'rx-status').attrs.get('role') == 'status'
    for b in (n for n in panel.iter() if n.tag in ('button', 'summary')):
        assert has_icon(b), b.attrs
        assert b.text().strip() or (b.attrs.get('aria-label') and b.attrs.get('data-i18n-aria-label')), b.attrs
    assert _by_id(root, 'rx-full').attrs['data-i18n-aria-label'] == 'shell.rx_fullscreen'
    assert _by_id(root, 'rx-steps').tag == 'ol'
    css = SHELL.read_text(encoding='utf-8')
    assert 'aspect-ratio:16/9' in css[css.index('/* 181-recv'):css.index('.missing{')]


# ---- in the real window: headless Edge, one run, many checks -------------------------------------------------------

@pytest.fixture(scope='module')
def out(tmp_path_factory):
    if not os.path.exists(EDGE):
        pytest.skip('Edge not on this PC')
    tmp = tmp_path_factory.mktemp('r181')
    ui = tmp / 'ui'
    shutil.copytree(UI, ui)
    shutil.copy(FAKE, ui / 'fake.js')
    shell = (ui / 'shell.html').read_text(encoding='utf-8')
    assert '<script>\n(function(){' in shell
    (ui / 'shell.html').write_text(shell.replace('<script>\n(function(){', '<script src="fake.js"></script>\n<script>\n(function(){', 1),
                                   encoding='utf-8')
    handler = type('Quiet', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None})
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), lambda *a, **k: handler(*a, directory=str(ui), **k))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = 'http://127.0.0.1:%d/shell.html' % srv.server_address[1]
    args = [EDGE, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--user-data-dir=' + str(tmp / 'edge'),
            '--window-size=1100,900', '--virtual-time-budget=60000', '--dump-dom', url]
    try:
        r = subprocess.run(args, capture_output=True, timeout=180, text=True, encoding='utf-8', errors='replace')
    finally:
        srv.shutdown()
    m = re.search(r'<pre id="rx-out">(.*?)</pre>', r.stdout, re.S)
    assert m, 'no harness output: ' + r.stdout[-400:] + r.stderr[-400:]
    data = json.loads(m.group(1).replace('&quot;', '"').replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&'))
    assert 'crash' not in data, data.get('crash')
    return data


def test_idle_shows_the_idle_message_start_and_the_help_steps_as_a_list(out):
    i = out['idle']
    assert out['beforeOpen'] == 0, out['beforeOpen']                     # no poll while the PC tab shows
    assert i['status'] == EN['shell.rx_msg_idle'] and i['ph'] == EN['shell.rx_msg_idle'] and i['phShown'], i
    assert i['run'] == 'Start' and not i['runDisabled'] and not i['runStop'] and i['runIcon'] == 'icons.svg#play', i
    assert i['recordDisabled'] and i['record'] == 'Record' and not i['setup'] and not i['imgShown'] and i['img'] is None, i
    assert i['folder'] == 'C:\\Users\\x\\Videos\\Goggles' and i['stats'] == '' and not i['rec'], i
    assert out['stepsTag'] == 'OL' and out['steps'] == EN['shell.rx_help_steps'].split('\n'), out['steps']
    assert out['cannot']['runDisabled'] is True, out['cannot']                     # !can_start and not running


def test_the_setup_button_shows_only_on_needs_setup_and_calls_setup_network(out):
    assert out['needsSetup']['setup'] is True and out['needsSetup']['status'] == EN['shell.rx_msg_needs_setup'], out['needsSetup']
    assert out['setupCalls'] == ['setup_network'], out['setupCalls']
    for step in ('idle', 'noAdapter', 'ready', 'live', 'error'):
        assert out[step]['setup'] is False, step
    # no adapter: the help opens once; closed by the user it stays closed
    assert out['idle']['help'] is False and out['noAdapter']['help'] is True and out['helpAfterClose'] is False, out


def test_start_sends_record_from_start_and_the_picture_is_set_once_per_url(out):
    assert out['startCalls'] == ['start:{"record":true}'], out['startCalls']
    w, lv = out['waiting'], out['live']
    assert w['img'] == '/recv/live.mjpg?k=abc' and w['phShown'] and w['ph'] == EN['shell.rx_msg_waiting_picture'], w
    assert w['run'] == 'Stop' and w['runStop'] and w['runIcon'] == 'icons.svg#stop' and w['fromDisabled'], w
    assert lv['img'] == '/recv/live.mjpg?k=abc' and lv['imgShown'] and not lv['phShown'], lv
    assert out['polls2s'] >= 3, out['polls2s']                             # it kept polling every 500 ms ...
    assert out['srcSets'] == ['/recv/live.mjpg?k=abc'], out['srcSets']    # ... and the picture was set only once
    assert out['error']['img'] is None and not out['error']['imgShown'], out['error']


def test_stats_line_and_quality_hide_unknown_parts(out):
    assert out['live']['stats'] == '1920\u00d71080 \u00b7 30 fps \u00b7 6.5 Mbit/s \u00b7 12 dropped \u00b7 00:42', out['live']
    assert out['live']['quality'] == 'Now: 1920\u00d71080 \u00b7 30 fps', out['live']
    assert out['partial']['stats'] == '30 fps \u00b7 1:02:05', out['partial']
    assert out['partial']['quality'] == 'Now: 30 fps', out['partial']
    assert out['idle']['quality'] == '', out['idle']


def test_record_toggles_and_shows_rec_with_the_file(out):
    assert out['live']['recordDisabled'] is False and out['live']['recordPressed'] == 'false'
    r = out['recording']
    assert r['rec'] and r['recFile'] == 'C:\\Users\\x\\Videos\\Goggles\\goggles-001.ts', r
    assert r['record'] == 'Stop recording' and r['recordPressed'] == 'true', r
    assert out['recordCalls'] == ['record:true', 'record:false'], out['recordCalls']


def test_stop_full_screen_folder_and_backend_messages(out):
    assert out['fs'] == ['rx-view'], out['fs']
    assert out['stopCalls'] == ['stop'], out['stopCalls']
    assert out['error']['status'] == EN['shell.rx_msg_no_ffmpeg'] + ' ffmpeg.exe', out['error']
    assert out['unknown']['status'] == EN['shell.rx_msg_error'] and 'shell.' not in out['unknown']['ph'], out['unknown']
    # a refused start (the PC -> goggles stream runs): the backend's words, not blocked by the window
    assert out['refusedCalls'] == ['start:{"record":true}'] and out['refused'] == EN['shell.rx_msg_busy_pc'], out
    assert out['saySaved'] == EN['shell.rx_msg_saved'] + ' C:\\v\\a.ts', out['saySaved']
    assert out['folderCalls'] == ['choose_folder', 'open_folder'], out['folderCalls']
    assert not CLAIMS.search(out['panelText']), CLAIMS.search(out['panelText']).group(0)


def test_polling_stops_when_the_tab_or_the_window_is_hidden(out):
    assert out['pollsHidden'] == 0 and out['imgAfterHide'] is None, out     # PC tab: no poll, the preview dropped
    assert out['pollsBack'] >= 2, out['pollsBack']                         # back on the tab: polling again
    assert out['pollsWinHidden'] == 0, out['pollsWinHidden']               # the window minimised / hidden
    assert out['pollsWinBack'] >= 1, out['pollsWinBack']
    assert out['pollsOffHome'] == 0, out['pollsOffHome']                   # another screen: the tab is closed
