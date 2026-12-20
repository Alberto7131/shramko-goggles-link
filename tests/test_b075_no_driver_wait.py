"""B-075 (1.8.4): goggles on USB without the interface this program talks to (no MI_04) never wait for ever.

Seen live: winpnp.describe said "parent driver=(none) problem=1" and listed no MI_xx; step 2 looped every 3 s with
"Pull the USB-C cable out ..." until the person gave up. Now: its own text (another USB port on the PC itself, the
goggles off and on, then a restart of the PC), one line per NO_DRIVER_REMIND_S, a Fatal after NO_DRIVER_LIMIT_S, and
the window's step follows those lines ('no_driver' with its own hint). No goggles, no USB: everything is faked.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT, ROOT / 'orchestrator'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import goggles_usb  # noqa: E402
import shramko_goggles_link as sl  # noqa: E402
import tinkerglass_guard  # noqa: E402
import winpnp  # noqa: E402

PARENT_ONLY = [{'id': 'USB\\VID_2CA3&PID_0020\\SYNTHSERIAL01', 'vid': 0x2CA3, 'pid': 0x20, 'mi': None, 'service': '',
                'cls': '', 'name': 'Goggles3-SYNTHSERIAL01', 'bus_name': 'Goggles3-SYNTHSERIAL01', 'problem': 1,
                'parent': None, 'location': '', 'hwids': []}]
HALF_BUILT = PARENT_ONLY[:1] + [dict(PARENT_ONLY[0], id='USB\\VID_2CA3&PID_0020&MI_00\\7&1&0&0000', mi=0,
                                     service='usbstor', problem=0, parent=PARENT_ONLY[0]['id'])]
HALF_BUILT[0] = dict(HALF_BUILT[0], service='usbccgp', problem=0)


class Adb:
    def find_goggles(self):
        return False

    def kill_server(self):
        pass


@pytest.fixture
def run(monkeypatch):
    said, clock = [], [0.0]

    def go(nodes):
        def sleep(s):
            clock[0] += s
            if clock[0] > 1000:
                raise AssertionError('still waiting after 1000 s')

        def no_driver(*a, **k):
            raise goggles_usb.NoDriver(None, 'no MI_04 interface', 'unknown')
        for name in ('park_if_deadman_stopping', 'reach_total', 'assistant_gate', 'reach_clock', 'reach_silent'):
            monkeypatch.setattr(sl, name, lambda *a, **k: None)
        monkeypatch.setattr(sl, 'say', lambda text='', mark=True: said.append(str(text)))
        monkeypatch.setattr(sl, 'log_only', lambda text: None)
        monkeypatch.setattr(tinkerglass_guard, 'present', lambda *a, **k: False)
        monkeypatch.setattr(winpnp, 'list_goggles', lambda *a, **k: list(nodes))
        monkeypatch.setattr(winpnp, 'mode', lambda n: 'stock')
        monkeypatch.setattr(winpnp, 'describe', lambda n: 'parent driver=(none) problem=1')
        monkeypatch.setattr(goggles_usb.Goggles, 'open', staticmethod(no_driver))
        monkeypatch.setattr(sl, 'setup_winusb', lambda *a: pytest.fail('never a driver setup in this state'))
        with monkeypatch.context() as m:
            m.setattr(sl.time, 'sleep', sleep)
            m.setattr(sl.time, 'monotonic', lambda: clock[0])
            with pytest.raises(sl.Fatal) as e:
                sl.reach_service_mode(Adb())
        return str(e.value), said, clock[0]
    return go


def test_parent_without_driver_stops_with_its_own_text_in_time(run):
    fatal, said, t = run(PARENT_ONLY)
    assert sl.NO_DRIVER_LIMIT_S < t <= sl.NO_DRIVER_LIMIT_S + 5
    assert fatal == sl.NO_DRIVER_FATAL_TEXT % sl.NO_DRIVER_LIMIT_S
    assert sl.NO_DRIVER_TEXT in said and sl.NO_INTERFACE_TEXT not in said
    for words in ('another USB port on the PC itself', 'off and on', 'restart the PC'):
        assert words in sl.NO_DRIVER_TEXT and words in fatal
    still = [s for s in said if s.startswith('Still waiting for Windows to set up')]
    assert 1 <= len(still) <= 3, said                    # the line stays current, never a flood


def test_other_missing_interface_keeps_its_text_and_stops_too(run):
    fatal, said, t = run(HALF_BUILT)
    assert sl.NO_INTERFACE_TEXT in said and sl.NO_DRIVER_TEXT not in said
    assert t <= sl.NO_DRIVER_LIMIT_S + 5 and 'restart the PC' in fatal


def test_parent_without_driver_reads_only_that_state():
    assert sl.parent_without_driver(PARENT_ONLY)
    assert not sl.parent_without_driver(HALF_BUILT)
    assert not sl.parent_without_driver([dict(PARENT_ONLY[0], service='usbccgp', problem=0)])
    assert not sl.parent_without_driver([])


def test_window_step_follows_the_lines():
    import gui.stream as st
    for text in (sl.NO_DRIVER_TEXT, sl.NO_INTERFACE_TEXT, sl.NO_DRIVER_STILL_TEXT % '1 min'):
        assert [sid for pre, sid in st.LINE_STEPS if text.strip().startswith(pre)] == ['no_driver'], text
    assert st.STEPS['no_driver'][1] == st.STEPS['service'][1]          # still step 2 of the start
    assert st.STEP_HINT['no_driver'] == st.NO_DRIVER_HINT and st.STEP_USUAL_S['no_driver'] == 1
    for words in ('another USB port on the PC itself', 'off and on', 'restart the PC'):
        assert words in st.NO_DRIVER_HINT
