# SPDX-License-Identifier: AGPL-3.0-or-later
"""Review of stage 7o (lane 171-analog, D13-D17): failing tests for the fixer. No adb, no goggles."""
import test_analog_read as trd
import test_analog_runner as tr
from gui import analog as an
from test_analog_facts_1412b import _status
from test_analog_keep_per_goggles import A, SwitchAdb, nodes_of


def test_d15_keeps_the_guard_of_the_read_in_the_row(tmp_path):
    """D15's second USB look (check(), b00b76a) replaces self._usb from the USB census and drops the guard that
    tinkerglass_guard.present() gave the read (_read_goggles sets self._usb['guard']); the row then is 'installed'
    with its actions instead of 'guard' (usb_off, Remove only). Passes on e201631, fails on b00b76a..HEAD."""
    fin = tr.final('status', 'on_at_power_on', tinkerglass_usb={'now': False, 'at_power_on': False})
    w = trd.World(tmp_path, trd.G3, script={'status': {'final': fin}}, guard=True)
    r = w.api.check()
    assert r['ok'] and w.api._read.get('guard') is True
    assert r['row']['row'] == 'guard' and r['row']['actions'] == ['remove']


def test_d13_a_check_that_reads_the_analog_in_memory_records_analog_seen(tmp_path):
    """D13's fail-closed rule needs `analog_seen` on a PC whose panel saw the analog. A Check that reads the folder
    gone but the analog still running from this power-on (needs_power_cycle true, stock_now false) records nothing
    today (_note_keep only counts states other than not_installed), so a later cut TG_STATE read gives 'today'."""
    w = trd.World(tmp_path, nodes=nodes_of(A), adb=SwitchAdb())
    _status(w, stock_now=False, needs_power_cycle=True)
    assert w.api.check()['ok']
    assert w.api._read.get('needs_power_cycle') is True
    assert w.api._saved.get(an.ANALOG_SEEN) is True
