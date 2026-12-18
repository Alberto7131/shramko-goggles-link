"""1.8.1 (Andrii 18.12, analog v0.6.0): Analog FPV Try on DJI Goggles N3 and DJI Goggles 2 from the channel's new
top-level `models` section, Goggles 3 exactly as in 1.8.0.

Rules of 18.12 pinned here: (1) the model only by `getprop ro.build.product` in a shell on the goggles, never by USB
strings; (2) the top-level `firmwares` is Goggles 3 (e3t_zv902) only; (3) `models[product]` present: a Try card with its
own consent and the `needs` line, absent: the 1.8.0 row; never Keep / Install / Remove on N3 / Goggles 2; (4) Try only
over a shell that is already there (N3 root ADB of 01.00.0900, Goggles 2 root ADB from OpenG2); no shell: what is
needed, nothing sent. No goggles, no adb: the fakes of tests/test_analog_read.py and tests/test_gui_180_models.py.
"""
import copy
import json
from pathlib import Path

import pytest

import test_analog_read as trd
import test_gui_180_models as t180
from fixtures.analog import channel_kit as kit
from gui import analog as an
from gui import analog_channel as ch

N3, G2, INTEGRA = 'e3t_zv300', 'e3t_zv900', 'e3t_zv901'
N3_INC, G2_INC = '900123', '700456'
NEVER_ON_OTHERS = {'install', 'start', 'update', 'remove', 'clean_up', 'boot_switch', 'retry_restore', 'usb_off'}


def model_version(ver='v0.6.0-alpha', **extra):
    v = kit.version(ver, status='experimental', modes=['temporary'], writes=['/data/tinkerglass'], tested_live=False)
    v.update(extra)
    return v


def models(n3=None, g2=None):
    return [{'product': N3, 'name': 'DJI Goggles N3', 'needs': 'root-adb', 'firmwares': [
                {'incremental': N3_INC, 'name': '01.00.0900', 'versions': [n3 or model_version()]}]},
            {'product': G2, 'name': 'DJI Goggles 2', 'needs': 'root-adb-openg2', 'firmwares': [
                {'incremental': G2_INC, 'name': '01.00.0300', 'versions': [g2 or model_version('v0.6.0-g2')]}]}]


def doc_with_models(**kw):
    return kit.channel(serial=6, models=kw.pop('models', models()), **kw)


def view_of(doc, signer='mainpc-2026-12'):
    return trd.view(doc) if signer == 'mainpc-2026-12' else ch.ChannelView('online', ch.validate(doc, signer))


# -- the channel ---------------------------------------------------------------------------------------------------------
def test_the_models_section_is_read_by_product_and_the_goggles3_part_is_unchanged():
    with_m, without = ch.validate(doc_with_models(), 'mainpc-2026-12'), ch.validate(kit.channel(serial=6), 'mainpc-2026-12')
    assert with_m['firmwares'] == without['firmwares'] and without['models'] == {}
    assert set(with_m['models']) == {N3, G2}
    n3 = with_m['models'][N3]
    assert n3['needs'] == 'root-adb' and n3['firmwares'][N3_INC]['versions'][0]['status'] == 'experimental'
    assert n3['firmwares'][N3_INC]['versions'][0]['tested_live'] is False
    v = view_of(doc_with_models())
    assert v.for_goggles(kit_g3(), '38460') == view_of(kit.channel(serial=6)).for_goggles(kit_g3(), '38460')


def kit_g3():
    return 'e3t_zv902'


def test_the_top_level_firmwares_are_goggles3_only_and_models_never_lists_goggles3():
    doc = kit.channel(serial=6, models=[dict(models()[0], product='e3t_zv902')])
    doc['firmwares'].append({'device': N3, 'name': '01.00.0900', 'incremental': N3_INC, 'versions': [model_version()]})
    got = ch.validate(doc, 'mainpc-2026-12')
    assert not any(k.startswith(N3) for k in got['firmwares']) and got['models'] == {}
    v = view_of(doc)
    assert v.for_model(N3, N3_INC) == {'listed': False, 'product': N3}
    assert v.for_model('e3t_zv902', '38460') == {'listed': False, 'product': 'e3t_zv902'}


@pytest.mark.parametrize('bad', [{'product': 'Goggles N3'}, {'product': None}, {'firmwares': 'x'},
                                 {'firmwares': [{'incremental': 'abc', 'versions': []}]},
                                 {'firmwares': [{'incremental': N3_INC, 'versions': [{'status': 'experimental'}]}]}])
def test_a_models_entry_that_does_not_pass_is_set_aside_and_goggles3_keeps_working(bad):
    m = models()
    m[0] = dict(m[0], **bad)
    got = ch.validate(doc_with_models(models=m), 'mainpc-2026-12')
    assert set(got['models']) == {G2} and got['firmwares'] == ch.validate(kit.channel(serial=6), 'mainpc-2026-12')['firmwares']


def test_a_product_listed_twice_is_set_aside():
    m = models()
    got = ch.validate(doc_with_models(models=[m[0], m[0], m[1]]), 'mainpc-2026-12')
    assert set(got['models']) == {G2}


def test_signer_rule_and_withdrawals_cover_the_models_versions():
    keep = models(n3=model_version(modes=['temporary', 'permanent']))
    with pytest.raises(ch.ChannelError) as e:
        ch.validate(doc_with_models(models=keep), 'laptop-2026-12')
    assert e.value.why == 'signature'
    gone = models(g2=model_version('v0.6.0-g2', status='withdrawn'))
    got = ch.validate(doc_with_models(models=gone), 'laptop-2026-12')
    assert kit.sha('v0.6.0-g2') in got['withdrawn']
    assert view_of(doc_with_models(models=gone), 'laptop-2026-12').for_model(G2, G2_INC)['try'] is None


def test_the_try_offer_is_temporary_only_with_its_needs_and_never_keep():
    v = view_of(doc_with_models())
    n3 = v.for_model(N3, N3_INC)
    assert n3['listed'] and n3['known'] and n3['needs'] == 'root-adb' and n3['fw_name'] == '01.00.0900'
    assert n3['try']['cards'] == ['temporary'] and n3['try']['tested_live'] is False
    g2 = v.for_model(G2, G2_INC)
    assert g2['needs'] == 'root-adb-openg2' and g2['try']['cards'] == ['temporary']
    assert v.for_model(N3, '1')['known'] is False and v.for_model(N3, '1')['fw_list'] == ['01.00.0900']


@pytest.mark.parametrize('n3, why', [
    (model_version(writes=['/vendor/tinkerglass']), 'writes_model'),
    (model_version(modes=['temporary', 'permanent']), 'modes'),
    (model_version(protocol='oneclick/1'), 'protocol'),
])
def test_an_n3_offer_that_writes_to_vendor_or_asks_for_keep_has_no_button(n3, why):
    t = view_of(doc_with_models(models=models(n3=n3))).for_model(N3, N3_INC)['try']
    assert t['cards'] == [] and why in t['why_not']


def test_a_need_this_program_cannot_name_gives_no_button():
    m = models()
    m[0]['needs'] = 'jtag'
    t = view_of(doc_with_models(models=m)).for_model(N3, N3_INC)['try']
    assert t['cards'] == [] and 'needs' in t['why_not']


# -- the panel: the model by ro.build.product, in a shell ---------------------------------------------------------------
def n3_adb(product=N3, device='e3t_zv300', inc=N3_INC):
    adb = trd.FakeAdb(device=device + '\r\n', incremental=inc + '\r\n')
    adb.answers['getprop'] = t180.listing('01.00.0900')
    if product is not None:
        adb.answers['ro.build.product'] = product + '\r\n'
    return adb


def checked(tmp_path, adb, doc=None, nodes=None):
    w = t180.e3.world(tmp_path, nodes or t180.N3_ADB, adb=adb)
    w.chan = trd.view(doc or doc_with_models())
    w.api.open()
    return w, w.api.check()


def test_n3_listed_in_models_gets_a_try_card_with_its_needs_and_nothing_else(tmp_path):
    w, r = checked(tmp_path, n3_adb())
    row = r['row']
    assert row['row'] == 'model_try' and row['primary'] == 'try_model', row
    assert row['params']['needs'] == 'root-adb' and row['params']['model'] == 'DJI Goggles N3'
    assert not NEVER_ON_OTHERS & set(row['actions'])
    shells = [c[2] for c in w.adb.calls if c[0] == 'shell']
    assert 'getprop ro.build.product' in shells and all(s.startswith('getprop') for s in shells)
    assert w.reached == [] and w.ask.calls == [] and w.fp.verbs == []


def test_goggles2_with_root_adb_gets_the_openg2_needs_line(tmp_path):
    w, r = checked(tmp_path, n3_adb(product=G2, device=G2, inc=G2_INC))
    assert r['row']['row'] == 'model_try' and r['row']['params']['needs'] == 'root-adb-openg2'


@pytest.mark.parametrize('product, device', [(G2, N3), (None, N3), (INTEGRA, INTEGRA)])
def test_a_wrong_missing_or_unlisted_product_keeps_the_180_row(tmp_path, product, device):
    w, r = checked(tmp_path, n3_adb(product=product, device=device))
    assert r['row']['row'] == 'other_goggles' and r['row']['primary'] == 'ask_analog'
    assert w.fp.verbs == [] and not w.api.try_model(consent=True)['ok']


def test_n3_without_a_models_entry_keeps_the_180_row(tmp_path):
    w, r = checked(tmp_path, n3_adb(), doc=kit.channel(serial=6))
    assert r['row']['row'] == 'other_goggles' and r['row']['params']['status'] == 'n3_fw'


def test_no_shell_says_what_is_needed_and_sends_nothing(tmp_path):
    w = t180.e3.world(tmp_path, t180.N3_STOCK)
    w.chan = trd.view(doc_with_models())
    row = w.api.open()['row']
    assert row['row'] == 'model_no_shell' and row['primary'] is None and row['actions'] == []
    assert row['params']['needs'] == ['root-adb', 'root-adb-openg2']
    assert not w.api.check()['ok'] and not w.api.try_model(consent=True)['ok']
    assert w.adb.calls == [] and w.ask.calls == [] and w.reached == [] and w.fp.verbs == []


# -- the panel: Try ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('product, inc', [(N3, N3_INC), (G2, G2_INC)])
def test_try_runs_status_then_try_only_after_consent_on_the_read_device(tmp_path, product, inc):
    w, r = checked(tmp_path, n3_adb(product=product, device=product, inc=inc))
    assert r['row']['row'] == 'model_try'
    no = w.api.try_model(consent=False)
    assert not no['ok'] and no['code'] == 'consent' and w.fp.verbs == []
    yes = w.api.try_model(consent=True)
    assert yes['ok'], yes
    w.wait_state('running', 'restored', 'error', 'idle')
    assert w.fp.verbs[:2] == ['status', 'try'], w.fp.verbs
    assert all(s.startswith('getprop') for s in (c[2] for c in w.adb.calls if c[0] == 'shell'))
    assert w.api.snapshot()['row']['row'] in ('model_running', 'model_try')


def test_try_is_refused_when_the_goggles_changed_since_the_check(tmp_path):
    adb = n3_adb()
    w, r = checked(tmp_path, adb)
    adb.answers['ro.build.product'] = G2 + '\r\n'
    res = w.api.try_model(consent=True)
    assert not res['ok'] and res['code'] == 'changed' and w.fp.verbs == []


def test_try_is_refused_when_the_offer_was_withdrawn_since_the_check(tmp_path):
    w, r = checked(tmp_path, n3_adb())
    w.chan = trd.view(doc_with_models(models=models(n3=model_version(status='withdrawn'))))
    res = w.api.try_model(consent=True)
    assert not res['ok'] and res['code'] == 'offer_changed' and w.fp.verbs == []


def test_the_goggles3_start_never_takes_the_model_path(tmp_path):
    w, r = checked(tmp_path, n3_adb())
    res = w.api.start(consent=True)
    assert not res['ok'] and w.fp.verbs == []


# -- texts -------------------------------------------------------------------------------------------------------------
KEYS = ('analog.row.model_try', 'analog.row.model_fw_other', 'analog.row.model_not_startable',
        'analog.row.model_running', 'analog.row.model_no_shell', 'analog.model_t', 'analog.model_what',
        'analog.model_consent', 'analog.needs.root_adb', 'analog.needs.root_adb_openg2', 'analog.btn.try_model')


def test_the_texts_are_in_all_14_languages_with_their_values():
    folder = Path(an.__file__).parent / 'ui' / 'i18n'
    files = sorted(folder.glob('*.json'))
    assert len(files) == 14
    en = json.loads((folder / 'en.json').read_text(encoding='utf-8'))
    assert 'not checked live by us' in en['analog.model_what']
    for f in files:
        t = json.loads(f.read_text(encoding='utf-8'))
        for k in KEYS:
            assert t.get(k), (f.name, k)
            for var in ('{model}', '{fw}', '{fw_list}'):
                assert (var in en[k]) == (var in t[k]), (f.name, k, var)
