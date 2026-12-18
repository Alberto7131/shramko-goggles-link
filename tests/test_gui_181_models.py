"""1.8.1 (Andrii 18.12, analog v0.6.0; lead decisions 18.12 09:35 and later): Analog FPV on DJI Goggles N3 and DJI Goggles 2
from the channel's new top-level `models` section, through exactly the Goggles 3 machinery (Keep first, Try second,
Remove / On / Off when installed); Goggles 3 exactly as in 1.8.0.

Rules pinned here: (1) the model only by `getprop ro.build.product` in a shell on the goggles, never by USB strings;
(2) the top-level `firmwares` is Goggles 3 (e3t_zv902) only; (3) `models[product]` present: the Goggles 3 rows driven by
that entry's `modes`, Keep only with the record's `writes` (/system, bootloader, radio never: the record is set aside
for that model), absent: the 1.8.0 row; (4) only over a shell that is already there; no shell: what is needed, nothing
sent. Facts of N3 / Goggles 2 are keyed by model_key (product + bus name), never a Goggles 3 key.
No goggles, no adb: the fakes of tests/test_analog_read.py and tests/test_gui_180_models.py.
"""
import json
from pathlib import Path

import pytest

import test_analog_read as trd
import test_gui_180_models as t180
from fixtures.analog import channel_kit as kit
from gui import analog as an
from gui import analog_channel as ch

G3 = 'e3t_zv902'
N3, G2, INTEGRA = 'e3t_zv300', 'e3t_zv900', 'e3t_zv901'
N3_INC, G2_INC = '900123', '700456'
N3_BUS = 'DJI Goggles N3-1581F6Z'
WRITES = ['/vendor/tinkerglass', '/data/shramko-analog']


def model_version(ver='v0.6.0-alpha', **extra):
    v = kit.version(ver, status='experimental', modes=['permanent', 'temporary'], writes=list(WRITES),
                    tested_live=False)
    v.update(extra)
    return v


def models(n3=None, g2=None, **n3_top):
    m = [{'product': N3, 'name': 'DJI Goggles N3', 'needs': 'root-adb', 'firmwares': [
             {'incremental': N3_INC, 'name': '01.00.0900', 'versions': [n3 or model_version()]}]},
         {'product': G2, 'name': 'DJI Goggles 2', 'needs': 'root-adb-openg2', 'firmwares': [
             {'incremental': G2_INC, 'name': '01.00.0300', 'versions': [g2 or model_version('v0.6.0-g2')]}]}]
    m[0].update(n3_top)
    return m


def doc_with_models(m=None):
    return kit.channel(serial=6, models=m if m is not None else models())


def checked_doc(m=None):
    return ch.validate(doc_with_models(m), 'mainpc-2026-12')


G3_ONLY = ch.validate(kit.channel(serial=6), 'mainpc-2026-12')


# -- the channel ---------------------------------------------------------------------------------------------------------
def test_the_models_section_is_read_by_product_and_the_goggles3_part_is_unchanged():
    got = checked_doc()
    assert got['firmwares'] == G3_ONLY['firmwares'] and G3_ONLY['models'] == {} and set(got['models']) == {N3, G2}
    v0 = got['models'][N3]['firmwares'][N3_INC]['versions'][0]
    assert got['models'][N3]['needs'] == 'root-adb' and v0['status'] == 'experimental' and v0['tested_live'] is False
    for inc in ('38460', '32055'):
        assert trd.view(doc_with_models()).for_goggles(G3, inc) == trd.view(kit.channel(serial=6)).for_goggles(G3, inc)


def test_the_top_level_firmwares_are_goggles3_only_and_models_never_lists_goggles3():
    doc = kit.channel(serial=6, models=[dict(models()[0], product=G3)])
    doc['firmwares'].append({'device': N3, 'name': '01.00.0900', 'incremental': N3_INC, 'versions': [model_version()]})
    got = ch.validate(doc, 'mainpc-2026-12')
    assert not any(k.startswith(N3) for k in got['firmwares']) and got['models'] == {}
    v = trd.view(doc)
    assert v.for_goggles(N3, N3_INC)['known'] is False and not v.model_listed(N3) and not v.model_listed(G3)
    assert v.for_goggles(G3, '38460') == trd.view(kit.channel(serial=6)).for_goggles(G3, '38460')


@pytest.mark.parametrize('bad', [{'product': 'Goggles N3'}, {'product': None}, {'firmwares': 'x'},
                                 {'firmwares': [{'incremental': 'abc', 'versions': []}]},
                                 {'firmwares': [{'incremental': N3_INC, 'versions': [{'status': 'experimental'}]}]}])
def test_a_models_entry_that_does_not_pass_is_set_aside_and_goggles3_keeps_working(bad):
    got = checked_doc(models(**bad))
    assert set(got['models']) == {G2} and got['firmwares'] == G3_ONLY['firmwares']


def test_a_product_listed_twice_is_set_aside():
    m = models()
    assert set(checked_doc([m[0], m[0], m[1]])['models']) == {G2}


@pytest.mark.parametrize('where, path', [('version', '/system/bin/analog'), ('version', '/dev/block/by-name/boot'),
                                         ('version', '/data/bootloader.img'), ('model', '/vendor/firmware/radio.bin'),
                                         ('model', '/system')])
def test_system_bootloader_or_radio_in_the_writes_sets_the_model_aside_and_goggles3_is_untouched(where, path):
    m = models(n3=model_version(writes=WRITES + [path])) if where == 'version' else \
        models(n3={k: v for k, v in model_version().items() if k != 'writes'}, writes=WRITES + [path])
    got = checked_doc(m)
    assert set(got['models']) == {G2} and got['firmwares'] == G3_ONLY['firmwares']


TEMP_FWS = [{'name': '01.00.1600', 'incremental': '38460', 'versions': [kit.version('v0.5.2-alpha', modes=['temporary'])]}]


def test_signer_rule_and_withdrawals_cover_the_models_versions():
    ch.validate(kit.channel(serial=6, fws=TEMP_FWS), 'laptop-2026-12')    # Goggles 3 Temporary only: the laptop may
    with pytest.raises(ch.ChannelError) as e:
        ch.validate(kit.channel(serial=6, fws=TEMP_FWS, models=models()), 'laptop-2026-12')    # a Keep of N3: not
    assert e.value.why == 'signature'
    temp = model_version(modes=['temporary'])
    gone = models(n3=temp, g2=model_version('v0.6.0-g2', status='withdrawn', modes=['temporary']))
    got = ch.validate(kit.channel(serial=6, fws=TEMP_FWS, models=gone), 'laptop-2026-12')
    assert kit.sha('v0.6.0-g2') in got['withdrawn']
    assert trd.view(doc_with_models(gone)).for_goggles(G2, G2_INC)['main'] is None


def test_n3_and_goggles2_get_keep_and_try_from_their_modes():
    v = trd.view(doc_with_models())
    for product, inc, needs in ((N3, N3_INC, 'root-adb'), (G2, G2_INC, 'root-adb-openg2')):
        g = v.for_goggles(product, inc)
        assert g['known'] and g['key'] == '%s/%s' % (product, inc) and g['model']['needs'] == needs
        assert sorted(g['main']['cards']) == ['permanent', 'temporary'] and g['main']['writes'] == WRITES
    assert v.for_goggles(N3, '1')['known'] is False and v.for_goggles(N3, '1')['fw_list'] == ['01.00.0900']


def test_the_model_writes_come_from_the_record_version_else_model():
    m = models(n3={k: v for k, v in model_version().items() if k != 'writes'}, writes=['/vendor/bin/n3_analog'])
    g = trd.view(doc_with_models(m)).for_goggles(N3, N3_INC)
    assert g['main']['writes'] == ['/vendor/bin/n3_analog'] and 'permanent' in g['main']['cards']


@pytest.mark.parametrize('n3, cards', [
    (model_version(writes=[]), ['temporary']),                              # no writes: no Keep, Try stays
    (model_version(writes=[], modes=['permanent']), []),                     # no writes, no Try in modes: nothing
    (model_version(modes=['permanent']), ['permanent']),                     # Try missing: only Keep
    (model_version(writes=['/etc/analog']), []),                             # outside /vendor and /data: no button
    (model_version(writes=['/data/local/tmp/eyepiece_bridge']), []),         # Goggles Link's own file
])
def test_keep_only_with_listed_writes_and_try_only_with_temporary(n3, cards):
    g = trd.view(doc_with_models(models(n3=n3))).for_goggles(N3, N3_INC)
    assert sorted(g['main']['cards']) == cards, g['main']['why_not']


def test_keep_needs_a_channel_from_the_last_24_hours_as_on_goggles3():
    v = trd.view(doc_with_models())
    v.validated_at = v.now - ch.INSTALL_FRESH_S - 60
    assert v.for_goggles(N3, N3_INC)['main']['cards'] == ['temporary']


# -- the panel ------------------------------------------------------------------------------------------------------------
def n3_adb(product=N3, device=N3, inc=N3_INC):
    adb = trd.FakeAdb(device=device + '\r\n', incremental=inc + '\r\n')
    adb.answers['getprop'] = t180.listing('01.00.0900')
    if product is not None:
        adb.answers['ro.build.product'] = product + '\r\n'
    return adb


def checked(tmp_path, adb, doc=None):
    w = t180.e3.world(tmp_path, t180.N3_ADB, adb=adb)
    w.chan = trd.view(doc or doc_with_models())
    w.api.open()
    return w, w.api.check()


def shells(w):
    return [c[2] for c in w.adb.calls if c[0] == 'shell']


@pytest.mark.parametrize('product, inc, needs', [(N3, N3_INC, 'root-adb'), (G2, G2_INC, 'root-adb-openg2')])
def test_a_listed_model_gets_the_goggles3_ready_row_keep_first_try_second(tmp_path, product, inc, needs):
    w, r = checked(tmp_path, n3_adb(product, product, inc))
    row, read = r['row'], r['read']
    assert row['row'] == 'ready' and row['primary'] == 'install' and row['actions'][:2] == ['install', 'start'], row
    assert read['model']['needs'] == needs and read['device'] == product and read['main_fw'] is True
    assert read['bus_key'] == an.model_key(product, N3_BUS) and read['bus_key'] != an.bus_key(N3_BUS)
    assert 'getprop ro.build.product' in shells(w) and all(s.startswith('getprop') for s in shells(w))
    assert w.reached == [] and w.ask.calls == [] and w.fp.verbs == ['status']


@pytest.mark.parametrize('product, device', [(G2, N3), (None, N3), (INTEGRA, INTEGRA)])
def test_a_wrong_missing_or_unlisted_product_keeps_the_180_row(tmp_path, product, device):
    w, r = checked(tmp_path, n3_adb(product=product, device=device))
    assert r['row']['row'] == 'other_goggles' and r['row']['primary'] == 'ask_analog'
    assert w.fp.verbs == [] and not w.api.install(consent=True)['ok'] and not w.api.start(consent=True)['ok']
    assert w.fp.verbs == []


def test_n3_without_a_models_entry_keeps_the_180_row(tmp_path):
    w, r = checked(tmp_path, n3_adb(), doc=kit.channel(serial=6))
    assert r['row']['row'] == 'other_goggles' and r['row']['params']['status'] == 'n3_fw' and w.fp.verbs == []


def test_no_shell_says_what_is_needed_and_sends_nothing(tmp_path):
    w = t180.e3.world(tmp_path, t180.N3_STOCK)
    w.chan = trd.view(doc_with_models())
    row = w.api.open()['row']
    assert row['row'] == 'model_no_shell' and row['primary'] is None and row['actions'] == []
    assert row['params']['needs'] == ['root-adb', 'root-adb-openg2']
    assert not w.api.check()['ok'] and not w.api.install(consent=True)['ok']
    assert w.adb.calls == [] and w.ask.calls == [] and w.reached == [] and w.fp.verbs == []


def argv_of(w, verb):
    return next(a for a, _kw in w.fp.calls if a[len(kit_program()) + 1] == verb)


def kit_program():
    import test_analog_runner as tr
    return tr.FAKE_PROGRAM


def test_keep_on_n3_installs_after_consent_with_no_usb_off_and_its_own_key(tmp_path):
    w, r = checked(tmp_path, n3_adb())
    no = w.api.install(consent=False)
    assert not no['ok'] and no['code'] == 'consent' and w.fp.verbs == ['status']
    yes = w.api.install(consent=True)
    assert yes['ok'], yes
    w.wait_state('installed', 'error', 'not_restored', 'not_as_declared')
    assert w.api.snapshot()['state'] == 'installed', w.api.snapshot()
    assert w.fp.verbs == ['status', 'status', 'install'], w.fp.verbs       # no usb-off on N3
    argv = argv_of(w, 'install')
    assert '--accept-risk' in argv and argv[argv.index('--expect-device') + 1] == trd.SERIAL
    assert argv[argv.index('--expect-incremental') + 1] == N3_INC
    saved = json.loads((Path(w.api._base) / an.PANEL_STATE).read_text(encoding='utf-8')) \
        if hasattr(w.api, '_base') else w.api._saved
    keys = saved.get(an.KEEP_FACTS) or []
    assert an.model_key(N3, N3_BUS) in keys and an.bus_key(N3_BUS) not in keys


def test_try_on_goggles2_runs_status_then_try_after_consent(tmp_path):
    w, r = checked(tmp_path, n3_adb(G2, G2, G2_INC))
    assert not w.api.start(consent=False)['ok'] and w.fp.verbs == ['status']
    res = w.api.start(consent=True)
    assert res['ok'], res
    w.wait_state('running', 'error', 'idle')
    assert w.fp.verbs[:3] == ['status', 'status', 'try'], w.fp.verbs


def test_installed_n3_shows_remove_and_on_off_and_no_update(tmp_path):
    w, r = checked(tmp_path, n3_adb())
    assert w.api.install(consent=True)['ok']
    w.wait_state('installed', 'error')
    row = w.api.check()['row']
    assert row['row'] == 'installed' and set(row['actions']) >= {'remove', 'boot_switch'} and 'update' not in row['actions']


def test_a_press_is_refused_when_the_goggles_changed_since_the_check(tmp_path):
    adb = n3_adb()
    w, r = checked(tmp_path, adb)
    adb.answers['ro.build.product'] = G2 + '\r\n'
    res = w.api.install(consent=True)
    assert not res['ok'] and res['code'] == 'changed' and w.fp.verbs == ['status']


def test_a_press_is_refused_when_the_offer_was_withdrawn_since_the_check(tmp_path):
    w, r = checked(tmp_path, n3_adb())
    w.chan = trd.view(doc_with_models(models(n3=model_version(status='withdrawn'))))
    res = w.api.install(consent=True)
    assert not res['ok'] and w.fp.verbs == ['status']


# -- texts ---------------------------------------------------------------------------------------------------------------
KEYS = ('analog.row.model_no_shell', 'analog.model_note', 'analog.needs.root_adb', 'analog.needs.root_adb_openg2')


def test_the_texts_are_in_all_14_languages_with_their_values():
    folder = Path(an.__file__).parent / 'ui' / 'i18n'
    files = sorted(folder.glob('*.json'))
    assert len(files) == 14
    en = json.loads((folder / 'en.json').read_text(encoding='utf-8'))
    assert 'not checked live by us' in en['analog.model_note']
    for f in files:
        t = json.loads(f.read_text(encoding='utf-8'))
        for k in KEYS:
            assert t.get(k), (f.name, k)
            for var in ('{model}', '{need}'):
                assert (var in en[k]) == (var in t[k]), (f.name, k, var)
