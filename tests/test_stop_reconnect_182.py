"""Lane 182-stopreconnect (G8 train T1, 19.12.2026 22:38): Stop pressed while the program reconnects must end in
Stopped (or a clear message) within a bounded time.

The real launcher (`shramko_goggles_link.main` -> `stream_rounds`) runs through the real window core
(`gui.stream.LauncherCore`, `Session`), with every goggles / USB / adb step replaced by a fake: the first stream
ends with GogglesLost ("timed out"), the launcher pauses and installs the receiver again, and Stop comes at one point
of that reconnect. No goggles, no adb, no USB.
"""
import ctypes
import threading
import time
import types

import pytest

import gui.jsapi as js
import shramko_goggles_link as sl
from gui import host, stream

import deadman  # noqa: E402,I001 - on sys.path once the launcher is imported
import deploy_goggles3  # noqa: E402
import eyepiece_pc  # noqa: E402

JOIN_S = 6.0          # the window's join, short for the test (the real one is 25 s)
BOUND_S = JOIN_S + stream.REQUEST_BUDGET_S + 4.0


class FakeAdb:
    def find_goggles(self):
        return True

    def shell(self, cmd, timeout=60, check=False):
        return ''


@pytest.fixture
def rig(monkeypatch):
    rec = []
    marks = {k: threading.Event() for k in ('lost', 'pause', 'deploy2', 'stream2')}
    monkeypatch.setattr(sl, 'FB', dict(sl.FB))
    monkeypatch.setattr(deploy_goggles3, 'SESSION', {})
    session_dict = deploy_goggles3.SESSION
    for name in ('start_log', 'show_start_notice', 'feedback_start', 'sampler_start', 'sampler_stop', 'keys_stop',
                 'console_status', 'quick_edit_off', 'update_check_at_start', 'display_check_at_start',
                 'remember_device', 'monitor_option', 'setup_lost_evidence'):
        monkeypatch.setattr(sl, name, lambda *a, **k: None)
    monkeypatch.setattr(sl, 'say', lambda text='', mark=True: rec.append(('say', text)))
    monkeypatch.setattr(sl, 'feedback_end', lambda code, trouble: rec.append(('feedback_end', code)))
    monkeypatch.setattr(sl, 'stop_trouble', lambda: [])
    monkeypatch.setattr(sl, 'sender_args', lambda argv, options: types.SimpleNamespace())
    monkeypatch.setattr(sl, 'play360_option', lambda parsed: None)
    monkeypatch.setattr(sl, 'tune_before_goggles', lambda options: options)
    monkeypatch.setattr(sl, 'environment_report', lambda: 'environment')
    monkeypatch.setattr(sl, 'take_instance_guard', lambda argv: rec.append('console_guard'))
    monkeypatch.setattr(sl, 'reach_service_mode', lambda adb, first=True, **kw: rec.append('service_mode'))
    monkeypatch.setattr(sl, 'RECONNECT_PAUSES_S', (1, 1, 1, 1))
    monkeypatch.setattr(ctypes, 'windll', types.SimpleNamespace(
        kernel32=types.SimpleNamespace(SetConsoleTitleW=lambda title: None)), raising=False)
    monkeypatch.setattr(deadman, 'install', lambda *a, **k: None)
    monkeypatch.setattr(deploy_goggles3, 'find_adb', lambda: 'adb.exe')
    monkeypatch.setattr(deploy_goggles3, 'Adb', lambda path: FakeAdb())
    monkeypatch.setattr(deploy_goggles3, 'read_health', lambda adb: {})
    rounds = {'deploy': 0, 'run': 0, 'lose': None}

    def lost_once(where):
        """The stop's one Ctrl+C dropped here (CPython drops an asynchronous exception raised inside a finalizer or
        a callback: "Exception ignored in"); T1 went on installing and streaming after Stop."""
        if rounds['lose'] == where:
            rounds['lose'] = None
            rec.append('ctrl_c_lost')
            return True
        return False

    def deploy(adb, log=None, warn=None, buttons=False, ask=None):
        rounds['deploy'] += 1
        rec.append('deploy')
        if rounds['deploy'] > 1:                 # the reconnect's re-install: a few adb steps, then the receiver
            marks['deploy2'].set()
            for _ in range(40):
                try:
                    time.sleep(0.02)             # one adb command each
                except KeyboardInterrupt:
                    if not lost_once('deploy2'):
                        raise
        session_dict['receiver_started'] = True
        session_dict['selinux_wrote'] = True

    def stop_receiver(adb, log=None, warn=None, **kw):
        rec.append('stop_receiver')
        session_dict['receiver_started'] = session_dict['selinux_wrote'] = False

    real_sleep = time.sleep

    def run(args, log=None):
        rounds['run'] += 1
        rec.append('run')
        args.on_picture('ddagrab', 'h264_nvenc', 100, {'shown': 3, 'dropped': 0})
        if rounds['run'] == 1:
            # the goggles' watchdog ended the receiver (T1 22:38:08): SESSION says nothing of ours runs any more
            session_dict['receiver_started'] = session_dict['selinux_wrote'] = False
            marks['lost'].set()
            raise eyepiece_pc.GogglesLost('timed out')
        marks['stream2'].set()
        n = 0
        while True:
            try:
                real_sleep(0.005)
                n += 1
                if n % 10 == 0:
                    args.on_stats('send 100.0 fps avg | shown %d dropped 0' % n)
            except KeyboardInterrupt:
                if not lost_once('stream2'):
                    raise

    def sleep(s):
        if (threading.current_thread().name == 'ggl-session' and marks['lost'].is_set()
                and not marks['deploy2'].is_set()):
            marks['pause'].set()                 # the reconnect pause of stream_rounds (whole or in slices)
        real_sleep(s)

    monkeypatch.setattr(sl.time, 'sleep', sleep)
    monkeypatch.setattr(deploy_goggles3, 'deploy', deploy)
    monkeypatch.setattr(deploy_goggles3, 'stop_receiver', stop_receiver)
    monkeypatch.setattr(deploy_goggles3, 'request_stop', lambda adb, timeout: rec.append('request_stop'))
    monkeypatch.setattr(eyepiece_pc, 'web360_stop', lambda args: rec.append('web360_stop'))
    monkeypatch.setattr(eyepiece_pc, 'run', run)
    return rec, marks, rounds


def _start(rig_rec):
    bus = host.Bus()
    core = stream.LauncherCore(guard='held-by-window')
    session = stream.Session(core, emit=bus.emit, join_s=JOIN_S)
    assert session.run_session('picture', ['--preset', 'fps']) == js.ok(kind='picture')
    return bus, core, session


@pytest.mark.parametrize('at,lose', [('pause', None), ('deploy2', None), ('stream2', None),
                                     ('deploy2', 'deploy2'), ('stream2', 'stream2')])
def test_stop_during_the_reconnect_ends_in_stopped_within_a_bound(rig, at, lose):
    """T1: Stop during the reconnect's re-install. With the Ctrl+C lost there (lose), 3e176f01 installed and streamed
    on until the window closed; the park points after the install and in the stream end it."""
    rec, marks, rounds = rig
    rounds['lose'] = lose
    bus, core, session = _start(rec)
    assert marks[at].wait(10), 'the fake never reached %s: %r' % (at, rec)
    t0 = time.monotonic()
    result = session.clean_stop('button')
    took = time.monotonic() - t0
    th = session._thread
    assert took < BOUND_S, (took, rec)
    assert result == js.ok(clean=True, text=stream.STOPPED_TEXT), (result, rec)
    assert th is None or not th.is_alive(), rec
    assert bus.last['status']['state'] == 'ended', bus.last['status']
    assert bus.last['session_end']['clean'] is True
    stop_at = len(rec)
    # nothing of the session goes on after the stop answered: no new install, no new stream
    time.sleep(0.3)
    assert rec[stop_at:] == [], rec[stop_at:]
    # main()'s own checked stop, once, when a receiver was installed (in the pause, or a Ctrl+C that ended the
    # install before its receiver, nothing of ours runs: stop_once has nothing to stop)
    assert rec.count('stop_receiver') == (1 if at == 'stream2' or lose else 0), rec
    if lose is not None:
        assert 'ctrl_c_lost' in rec, rec
    if at in ('pause', 'deploy2'):                         # Stop before the second stream: it never starts
        assert rec.count('run') == 1 and rec.count('deploy') <= 2, rec


def test_a_reconnect_pause_looks_at_the_park_point_between_short_slices(monkeypatch):
    calls, slept = [], []
    monkeypatch.setattr(sl.time, 'sleep', lambda s: slept.append(s))

    def park():
        calls.append('park')
        if len(calls) == 3:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        sl.parked_sleep(park, 20, hooks=object())        # the window
    assert len(slept) == 2 and max(slept) <= sl.PARK_STEP_S
    calls[:], slept[:] = [], []
    sl.parked_sleep(lambda: calls.append('park'), 3)    # the console: one sleep, as before
    assert slept == [3] and calls == []


class WdAdb:
    """WD_PROC answers in order: 'run' (a watchdog runs), 'gone' (full answer, none), 'doubt' (no full answer)."""

    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def shell(self, cmd, timeout=60, check=False):
        assert cmd == deploy_goggles3.WD_PROC
        self.calls.append(cmd)
        a = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        return {'run': 'wd=4242\nwd_check=done\n', 'gone': 'wd_check=done\n', 'doubt': ''}[a]


@pytest.mark.parametrize('answers,expect,reads', [
    (['gone'], False, 1),                       # gone at the first read: acts on it at once, no wait before it
    (['run', 'run', 'gone'], False, 3),         # its first tick ended it: the read that shows it decides
    (['run'], True, 5),                         # still running on reads spanning WD_SURVIVE_S
    (['doubt'], False, 5),                      # doubt is never True: the closed order
    (['run', 'run', 'run', 'run', 'doubt'], False, 5),
])
def test_new_window_watchdog_check_acts_on_its_reads_not_on_one_sleep(monkeypatch, answers, expect, reads):
    slept = []
    monkeypatch.setattr(deploy_goggles3.time, 'sleep', lambda s: slept.append(s))
    adb = WdAdb(answers)
    assert deploy_goggles3._watchdog_survives(adb) is expect
    assert len(adb.calls) == reads, adb.calls
    assert sum(slept) == pytest.approx(deploy_goggles3.WD_SURVIVE_STEP_S * (reads - 1))
    if expect:
        assert sum(slept) >= deploy_goggles3.WD_SURVIVE_S
