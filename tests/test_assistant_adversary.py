"""Adversary of lane 171-assistant (13.12.2026), after PR #342: two holes of the rule "DJI Assistant 2 is never ended
by force, and nothing reaches the goggles while it runs". Fakes only: no USB device, no process list of this PC, no
goggles-bridge engine (a stand-in engine drives the real run_bridge in its simulated mode).

- the Goggles 2 / Integra path checks for Assistant once (bridge_path); the engine's reconnect then reopens the goggles
  and sends the identity request and the stream again, while the Goggles 3 path checks at every round;
- DJI Assistant 2's own program with a window that does not show (IsWindowVisible) counts as "no window left", and
  the second yes ends it with TerminateProcess: close, then kill.
"""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'orchestrator'))
sys.path.insert(0, str(ROOT / 'eyepiece-pc'))
sys.path.insert(0, str(ROOT))

import bridge_goggles2 as bridge  # noqa: E402
import duml  # noqa: E402
import shramko_goggles_link as sl  # noqa: E402
import winpnp  # noqa: E402

FLAG = '--experimental-bridge'
ASSISTANT = [(4321, 'DJI Assistant 2.exe', 'C:/Program Files (x86)/DJI Product/DJI Assistant 2/DJI Assistant 2.exe')]


def dev():
    return dict(bus_name='e3t', instance_id='USB\\VID_2CA3&PID_0020\\SIM', port='Port_#0003.Hub_#0002', code=None,
                verdict='not_zv902', layout={4: 'ff/43/01'}, nodes=[{'id': 'SIM-MI04', 'mi': 4}])


def reply(text, seq):
    body = bytes([0x3C, 0x2A, seq & 0xFF, seq >> 8, 0xC0, 0x00, 0xFF, 0x00]) + text
    return bytes(duml.frame(body))


class Link:
    """A fake inner transport: records writes, answers each identity request with ZV901 (Integra: no consent)."""

    def __init__(self):
        self.writes, self.pending, self.closed = [], [], False

    def write(self, data):
        data = bytes(data)
        self.writes.append(data)
        if data[9:11] == b'\x00\xff':
            self.pending.append(reply(b'E3T ZV901 AC', data[6] | data[7] << 8))

    def read(self, timeout_ms=100):
        return self.pending.pop(0) if self.pending else b''

    def close(self):
        self.closed = True


class UsbError(Exception):
    """Stands for goggles_bridge.usb_transport.UsbTransportError (the engine retries it)."""


def test_a_bridge_reconnect_opens_nothing_once_assistant_runs(monkeypatch, tmp_path):
    """The Goggles 3 path asks winpnp at the top of every reach_service_mode round ("it may have been opened after
    the start, to update the goggles"). The bridge path asks once, before run_bridge; every reconnect of the engine
    (a replug, a power cycle) then opens the goggles again and sends the identity request, heartbeats, simulator mode
    and video, with DJI Assistant 2 running. A reconnect after Assistant was opened must open nothing."""
    import device_profiles
    running = []
    monkeypatch.setattr(winpnp, 'dji_assistant_processes', lambda: list(running))
    monkeypatch.setattr(winpnp, 'dji_devices', lambda *a: [dev()])
    monkeypatch.setattr(winpnp, 'close_dji_assistant', lambda *a, **k: pytest.fail('nothing is closed on this path'))
    monkeypatch.setattr(sl, 'say', lambda text='': None)
    monkeypatch.setattr(sl, 'log_only', lambda text: None)
    monkeypatch.setattr(sl, 'environment_report', lambda: '')
    monkeypatch.setattr(bridge, 'wait_for_device', lambda *a, **k: dev())
    monkeypatch.setattr(device_profiles, 'dispatch', lambda code, verdict, experimental=False: 'bridge')
    monkeypatch.setitem(sys.modules, 'eyepiece_pc', types.SimpleNamespace(find_ffmpeg=lambda: 'C:/ff/ffmpeg.exe'))
    links, seen = [], {}

    def open_link(dll):
        links.append(Link())
        return links[-1]

    class Engine:
        """The upstream engine as far as this test needs it: a session, the goggles drop, it reconnects."""

        def __init__(self, settings, log_path, stop_event=None, **kw):
            self.open = kw['transport_factory']

        def run(self):
            self.open('x.dll')                     # the first open of the session: no Assistant
            running.extend(ASSISTANT)              # the person opens Assistant to update these goggles
            try:
                self.open('x.dll')                 # the engine's reconnect after a replug
            except Exception as e:  # noqa: BLE001 - a refusal is the expected answer
                seen['refused'] = e
    up = types.SimpleNamespace(root=Path('.'), usb=types.SimpleNamespace(UsbTransportError=UsbError),
                               session=types.SimpleNamespace(SessionError=type('SE', (Exception,), {})))
    up.engine = types.SimpleNamespace(
        BridgeEngine=Engine,
        BridgeSettings=lambda dll, ffmpeg, **kw: types.SimpleNamespace(windows=True, fps=60, bitrate_mbps=16,
                                                                       capture='gfxcapture', encoder='nvenc'),
        encoder_command=lambda s: ['ffmpeg', '-c:v', 'h264_nvenc', '-bf', '0', '-bufsize', '100000'])
    real_run = bridge.run_bridge

    def run_bridge(d, argv, say, log_only, **kw):       # bridge_path's own arguments, plus the simulated upstream
        kw.update(log_dir=tmp_path, up=up, transport=open_link, console_close=lambda on_close: (lambda: None))
        return real_run(d, argv, say, log_only, **kw)
    monkeypatch.setattr(bridge, 'run_bridge', run_bridge)
    try:
        sl.bridge_path([FLAG])
    except sl.Fatal:
        pass                                            # stopping the run is an answer too
    assert len(links) >= 1 and links[0].writes, 'the first open did not happen: the rig is broken'
    assert len(links) == 1, 'the reconnect opened the goggles and sent the identity request while DJI Assistant 2 ran'


class Clock:
    def __init__(self):
        self.t = 0.0

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.t += s


@pytest.fixture
def hidden_window(monkeypatch):
    """DJI Assistant 2's own program runs, its window does not show (in the tray, or hidden by its close handler
    while an update finishes): _windows_of() lists only visible windows."""
    ended = []
    monkeypatch.setattr(winpnp, 'time', Clock())
    monkeypatch.setattr(winpnp, 'dji_assistant_processes', lambda: list(ASSISTANT))
    monkeypatch.setattr(winpnp, '_windows_of', lambda pids: [])
    monkeypatch.setattr(winpnp, '_post_wm_close', lambda pids: 0)
    monkeypatch.setattr(winpnp, '_terminate', lambda pid: ended.append(pid) or True)
    monkeypatch.setattr(sl, 'say', lambda text='': None)
    monkeypatch.setattr(sl, 'log_only', lambda text: None)
    return ended


def test_two_yeses_at_the_console_never_end_assistants_own_program(hidden_window):
    with pytest.raises(sl.AssistantOpen):
        sl.assistant_gate(lambda question: True)       # yes to "Close it?", yes to "End it?"
    assert hidden_window == [], 'DJI Assistant 2.exe was ended with TerminateProcess (close, then kill)'


def test_two_yeses_in_the_window_never_end_assistants_own_program(hidden_window):
    from gui import home
    api = home.HomeApi(types.SimpleNamespace(busy=lambda: False), types.SimpleNamespace(last={}, emit=lambda *a: None))
    api.close_assistant(False)
    api.close_assistant(True)
    assert hidden_window == [], 'DJI Assistant 2.exe was ended with TerminateProcess (close, then kill)'
