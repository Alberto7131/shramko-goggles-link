"""1.7.1 analog lane, lead decisions 14.12 (2): D7, a Check with a known bus key.

A Check whose read of the same goggles (same bus key) says not installed, stock_now true and nothing in memory
(needs_power_cycle false) clears every fact of that key (Keep, power cycle) and try_up when the Try ran on that key.
A Check under the unknown key (no bus name: layout REV_0540, trd.G3_TG) clears nothing; a Check of goggles B leaves
every fact of goggles A. No goggles, no adb, no network: the stage-5 World of tests/test_analog_read.py.
"""
import test_analog_read as trd
import test_analog_runner as tr
from gui import analog as an
from test_analog_keep_per_goggles import A, B, SwitchAdb, _keep_on_a, nodes_of, plug


def _status(w, **kw):
    """The goggles' next status reads: not installed, with these read-back fields."""
    fin = tr.final('status', 'not_installed', **kw)
    for k in [k for k, v in kw.items() if v is None]:
        del fin[k]                                  # a field the read-back did not carry
    w.fp.state = 'not_installed'
    w.fp.script['status'] = {'final': fin}


def _stock(w):
    _status(w, stock_now=True, needs_power_cycle=False)     # after the power cycle: nothing of ours, nothing running


def _facts_of(w):
    s = w.api._saved
    return (sorted(s.get(an.KEEP_FACTS) or []), sorted(s.get(an.POWER_CYCLE_FACTS) or []), bool(s.get('try_up')),
            s.get('try_on'), bool(s.get('keep')))


def _try_on_a(tmp_path):
    w = trd.World(tmp_path, nodes=nodes_of(A), adb=SwitchAdb())
    w.api.check()
    assert w.api.start(consent=True)['ok']
    w.wait_state('running')
    assert w.api.pc_screen_gate(A) == 'after_try'
    assert _facts_of(w) == ([], [an.bus_key(A)], True, an.bus_key(A), False)
    return w


def test_a_check_after_the_power_cycle_of_the_goggles_that_ran_the_try_opens_the_gate(tmp_path):
    w = _try_on_a(tmp_path)
    _stock(w)
    w.api.check()
    r = w.api._read
    assert r['ok'] and r['bus_key'] == an.bus_key(A) and r['stock_now'] is True and r['nothing_in_memory'] is True
    assert _facts_of(w) == ([], [], False, None, False)
    assert w.api.pc_screen_gate(A) is None and w.api.pc_screen_gate() is None
    assert not w.api.facts()['held'] and 'remove' not in w.api.snapshot()['row']['actions']


def test_a_check_that_reads_keep_gone_and_nothing_in_memory_clears_the_keep_of_those_goggles(tmp_path):
    w = _keep_on_a(tmp_path)
    assert _facts_of(w)[0] == [an.bus_key(A)]
    _stock(w)
    w.api.check()
    assert _facts_of(w) == ([], [], False, None, False)
    assert w.api.pc_screen_gate(A) is None and w.api.pc_screen_gate(B) is None and w.api.pc_screen_gate() is None


def test_a_check_that_reads_something_in_memory_or_no_answer_on_it_clears_nothing(tmp_path):
    w = _try_on_a(tmp_path)
    before = _facts_of(w)
    for kw in (dict(stock_now=True, needs_power_cycle=True), dict(stock_now=True, needs_power_cycle=None),
               dict(stock_now=False, needs_power_cycle=False), dict(stock_now=None, needs_power_cycle=False)):
        _status(w, **kw)
        w.api.check()
        assert w.api._read['ok'] and w.api._read['state'] == 'not_installed', kw
        assert _facts_of(w) == before, kw
        assert w.api.pc_screen_gate(A) == 'after_try', kw
    w.fp.state = 'on_at_power_on'                   # installed meanwhile: a Check adds Keep, never clears
    w.fp.script.pop('status')
    w.api.check()
    assert _facts_of(w)[0] == [an.bus_key(A)] and _facts_of(w)[1:] == before[1:]


def test_a_check_under_the_unknown_key_clears_nothing(tmp_path):
    w = _try_on_a(tmp_path)
    w.api._save(**{an.KEEP_FACTS: [an.bus_key(A)]})
    before = _facts_of(w)
    w.nodes = list(trd.G3_TG)                       # the guard layout: no bus name, the key is unknown
    _stock(w)
    w.api.check()
    r = w.api._read
    assert r['ok'] and r['bus_key'] is None and r['stock_now'] is True and r['nothing_in_memory'] is True
    assert _facts_of(w) == before
    assert w.api.pc_screen_gate(A) == 'after_try' and w.api.pc_screen_gate() == 'after_try'     # try_up first


def test_a_check_of_goggles_b_leaves_every_fact_of_goggles_a(tmp_path):
    w = trd.World(tmp_path, nodes=nodes_of(B), adb=SwitchAdb())
    ka = an.bus_key(A)
    w.api._save(**{an.KEEP_FACTS: [ka], an.POWER_CYCLE_FACTS: [ka], 'try_up': True, 'try_on': ka})
    before = _facts_of(w)
    _stock(w)
    w.api.check()
    assert w.api._read['bus_key'] == an.bus_key(B) != ka and w.api._read['nothing_in_memory'] is True
    assert _facts_of(w) == before                   # B's stock read says nothing about A
    assert w.api.pc_screen_gate(A) == 'after_try' and w.api.pc_screen_gate(B) == 'after_try'    # try_up first
    assert an.keep_gate(w.api._saved, A) == 'keep' and an.keep_gate(w.api._saved, B) == 'after_try'
    plug(w, A)                                      # now A itself, after its power cycle
    w.api.check()
    assert w.api._read['bus_key'] == ka
    assert _facts_of(w) == ([], [], False, None, False)
    assert w.api.pc_screen_gate(A) is None and w.api.pc_screen_gate(B) is None and w.api.pc_screen_gate() is None
