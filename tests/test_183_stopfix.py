"""Lane 183-stopfix (Goggles Link 1.8.3): three stop bugs the live A/B of 1.8.2 found on Goggles 3 (20.12.2026), all
already in 1.8.1, plus two small review items. No goggles, no adb, no USB: the real launcher through the real window
core (the rig of tests/test_stop_reconnect_182.py) or deploy_goggles3 against the fake units of the 360stop tests.

3b  After a drop the lost path stops the receiver ('bridge stopped'), the reconnect brings the picture back, but the
    window stayed at "Stopping ... Step 3 of 3" without Stop (LINE_STEPS mapped the line to the stop step 'selinux').
R1  A drop that leaves adb offline: Stop said "Stopped. The goggles are back to their own state." while the run log
    said "receiver not stopped ... switch the goggles off and on before flying" (run() mapped every Ctrl+C to it).
5c  Analog FPV's Try leaves SELinux permissive; a picture session, then DeoVR: the 360 session took the open order and
    in 1 of 3 runs lost its watchdog; its screen said "Stopped" while SELinux stayed permissive.
4   FB['stop_open'] was never reset at run start; stop trace lines wrote a step's error text as it was.
"""
import io
import os
import re
import sys
import time
import types

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gui.jsapi as js
import shramko_goggles_link as sl
from gui import host, stream

import deploy_goggles3 as dg  # noqa: E402,I001 - on sys.path once the launcher is imported
import eyepiece_pc  # noqa: E402
import notices  # noqa: E402
from test_360stop_182 import PC_SELINUX_WRITE, AfterSession, one_session  # noqa: E402
from test_fix_tmp_order import fresh  # noqa: E402
from test_fix_tmp_order_r3 import START, assert_clean_end, run  # noqa: E402
from test_stop_reconnect_182 import BOUND_S, JOIN_S, rig  # noqa: E402,F401 - rig is the fixture

REAL_SLEEP = time.sleep
REAL_STOP_RECEIVER = dg.stop_receiver
RECOVERY_LINE = 'SELinux: the watchdog on the goggles did not set it back; the PC writes nothing.'


class Rec:
    def __init__(self):
        self.events = []

    def __call__(self, name, payload):
        self.events.append((name, payload))

    def statuses(self):
        return [p for n, p in self.events if n == 'status']

    def steps(self):
        return [p.get('step_id') for p in self.statuses()]


class KeptLog(io.StringIO):
    def close(self):
        self.kept = self.getvalue()
        super().close()


def _start(kind='picture'):
    bus, seen = host.Bus(), Rec()
    bus.sinks.append(seen)
    session = stream.Session(stream.LauncherCore(guard='held-by-window'), emit=bus.emit, join_s=JOIN_S)
    assert session.run_session(kind, ['--preset', 'fps']) == js.ok(kind=kind)
    return bus, seen, session


def _wait(cond, s=10.0):
    end = time.monotonic() + s
    while time.monotonic() < end:
        if cond():
            return True
        REAL_SLEEP(0.02)
    return False


@pytest.fixture
def lost_path(rig, monkeypatch):  # noqa: F811
    """The rig plus the real lost path of 1.8.2: the launcher's milestone lines reach the window through the run log's
    tap, eyepiece_pc.run calls the stop hook in its finally (as the real one does on GogglesLost), and that stop logs
    'bridge stopped' (deploy_goggles3.stop_receiver's line) while stream_rounds goes on to reconnect."""
    rec, marks, rounds = rig
    log = KeptLog()
    monkeypatch.setattr(sl, 'LOG', {'path': None, 'fh': None, 'console': None})
    monkeypatch.setattr(sl, 'start_log', lambda *a, **k: sl.LOG.update(fh=log))
    monkeypatch.setattr(sl, 'say', lambda text='', mark=True: (rec.append(('say', text)), sl.log_only(text, mark=False)))
    session_dict = dg.SESSION

    def stop_receiver(adb, log=None, warn=None, **kw):
        rec.append('stop_receiver')
        log('      bridge stopped')
        session_dict['receiver_started'] = session_dict['selinux_wrote'] = False

    def run(args, log=None):
        rounds['run'] += 1
        rec.append('run')
        try:
            args.on_picture('ddagrab', 'h264_nvenc', 100, {'shown': 3, 'dropped': 0})
            if rounds['run'] == 1:
                marks['lost'].set()
                raise eyepiece_pc.GogglesLost('timed out')
            marks['stream2'].set()
            n = 0
            while True:
                REAL_SLEEP(0.005)
                n += 1
                if n % 10 == 0:
                    args.on_stats('send 100.0 fps avg | shown %d dropped 0' % n)
        finally:
            args.on_stop()                       # eyepiece_pc.run: the stop hook once before it returns or raises

    monkeypatch.setattr(dg, 'stop_receiver', stop_receiver)
    monkeypatch.setattr(eyepiece_pc, 'run', run)
    return rec, marks, log


# -- 3b: Stop after a reconnect ----------------------------------------------------------------------------------

def test_3b_after_a_lost_path_stop_the_reconnect_shows_the_live_session_and_stop_works(lost_path):
    rec, marks, log = lost_path
    bus, seen, session = _start()
    assert marks['stream2'].wait(10), rec

    def reconnected():
        st = seen.steps()
        return st.count('confirmed') >= 2 and st[-1] == 'confirmed'
    _wait(reconnected, 5)
    st = seen.steps()
    first = st.index('confirmed')
    assert rec.count('stop_receiver') == 1 and 'bridge stopped' in log.getvalue(), rec   # the lost path's stop ran
    assert 'selinux' not in st[first:], st                       # 1.8.2: 'selinux' here, then nothing reached the window
    assert st[first + 1:] == ['install', 'picture', 'confirmed'], st
    assert seen.statuses()[-1]['state'] == 'picture'            # the live session: the page shows Stop again
    t0 = time.monotonic()
    result = session.clean_stop('button')
    assert time.monotonic() - t0 < BOUND_S
    assert result == js.ok(clean=True, text=stream.STOPPED_TEXT), (result, rec)
    assert seen.steps()[-4:] == ['request', 'receiver', 'selinux', None], seen.steps()
    assert bus.last['status']['state'] == 'ended'


def test_3b_guard_stop_pressed_during_the_reconnect_after_a_lost_path_stop_still_works(lost_path):
    rec, marks, log = lost_path
    bus, seen, session = _start()
    assert marks['pause'].wait(10), rec                          # the reconnect pause, after the lost path's stop
    assert rec.count('stop_receiver') == 1, rec
    assert bus.last['status']['state'] != 'stopping', bus.last['status']   # Stop is there during the reconnect
    t0 = time.monotonic()
    result = session.clean_stop('button')
    assert time.monotonic() - t0 < BOUND_S
    assert result == js.ok(clean=True, text=stream.STOPPED_TEXT), (result, rec)
    assert seen.steps()[-3:] == ['request', 'receiver', None] and bus.last['status']['state'] == 'ended'
    at = len(rec)
    REAL_SLEEP(0.3)
    assert rec[at:] == [] and rec.count('run') == 1, rec        # no install, no stream after the stop answered


def _events(phase):
    rec = Rec()
    core = types.SimpleNamespace(phase=phase)
    ev = stream.Events(stream.Session(core=core, emit=rec), 'picture')
    ev.checks_passed()
    return ev, rec, core


RECONNECT_LINES = ('The goggles are back on USB (Goggles3).', 'Service mode is on. Installing the receiver in the '
                   'goggles...', 'Receiver is running. Starting the picture...')


def test_3b_unit_the_lost_path_line_is_no_stop_step_while_the_rounds_run():
    ev, rec, _ = _events('stream')
    ev.line('Receiver is running. Starting the picture...')
    ev.status('confirmed')
    ev.line('      bridge stopped')                              # eyepiece_pc.run's finally on GogglesLost
    for ln in RECONNECT_LINES:
        ev.line(ln)
    ev.status('confirmed')
    assert rec.steps() == ['looking', 'picture', 'confirmed', 'service', 'install', 'picture', 'confirmed'], \
        rec.steps()


@pytest.mark.parametrize('how', ['window_stop', 'main_finally'])
def test_3b_guard_a_real_stop_is_not_overwritten_by_late_launcher_lines(how):
    ev, rec, core = _events('stream')
    ev.line('Receiver is running. Starting the picture...')
    ev.status('confirmed')
    if how == 'window_stop':                                     # Session._stop: request, receiver, then the line
        ev.status('request')
        ev.status('receiver')
        want = ['looking', 'picture', 'confirmed', 'request', 'receiver', 'selinux']
    else:                                                        # the session ended by itself: main()'s own stop
        core.phase = 'stop'
        want = ['looking', 'picture', 'confirmed', 'selinux']
    ev.line('      bridge stopped')
    for ln in RECONNECT_LINES:                                   # late lines of the launcher never come back
        ev.line(ln)
    ev.status('confirmed')
    assert rec.steps() == want, rec.steps()
    assert rec.statuses()[-1]['state'] == 'stopping'


# -- R1: adb offline at the stop -----------------------------------------------------------------------------------

def test_r1_stop_with_adb_offline_says_switch_off_and_on_not_back_to_their_own_state(rig, monkeypatch):  # noqa: F811
    rec, marks, rounds = rig
    monkeypatch.setattr(dg, 'stop_receiver', REAL_STOP_RECEIVER)     # the real stop; FakeAdb answers nothing
    bus, seen, session = _start()
    assert marks['stream2'].wait(10), rec
    result = session.clean_stop('button')
    assert result['clean'] is False and result['text'] != stream.shown(stream.STOPPED_TEXT), result   # 1.8.2: Stopped
    assert result == js.ok(clean=False, text=stream.shown(stream.STOP_UNCONFIRMED_TEXT)), result
    assert 'off and on' in stream.STOP_UNCONFIRMED_TEXT and 'back to their own state' not in result['text'][:60]
    assert bus.last['status']['state'] == 'error' and bus.last['session_end']['clean'] is False
    assert 'receiver not stopped' in sl.stop_unconfirmed() and dg.NO_ANSWER_CHANGED in dg.SESSION['stop_doubt']


def test_r1_core_verdict_words():
    def core(verdict):
        launcher = types.SimpleNamespace(log_only=lambda text, mark=True: None)
        if verdict is not None:
            launcher.stop_unconfirmed = lambda: verdict
        return stream.LauncherCore(guard='g', launcher=launcher)
    assert core('adb did not answer').stop_end() == (1, stream.STOP_UNCONFIRMED_TEXT)
    assert core('').stop_end() == (0, stream.STOPPED_TEXT)
    assert core(None).stop_end() == (0, stream.STOPPED_TEXT)     # a launcher without the verdict: the old words


# -- 5c: a session that began permissive ---------------------------------------------------------------------------

def test_5c_window_never_says_stopped_when_the_stop_read_selinux_permissive(rig, monkeypatch):  # noqa: F811
    rec, marks, rounds = rig
    session_dict = dg.SESSION

    def stop_receiver(adb, log=None, warn=None, **kw):          # the 5c stop: no watchdog finished, permissive read
        session_dict['stop_doubt'] = ''
        rec.append('stop_receiver')
        log('      the watchdog on the goggles did not finish the stop; the PC goes on')
        dg._recovery(log, warn, RECOVERY_LINE)
        session_dict['receiver_started'] = False

    monkeypatch.setattr(dg, 'stop_receiver', stop_receiver)
    bus, seen, session = _start()
    assert marks['stream2'].wait(10), rec
    result = session.clean_stop('button')
    assert result['clean'] is False and result['text'] != stream.shown(stream.STOPPED_TEXT), result   # 1.8.2: Stopped
    assert result == js.ok(clean=False, text=stream.shown(stream.STOP_UNCONFIRMED_TEXT)), result
    assert bus.last['status']['state'] == 'error'


@pytest.fixture
def unit_env(monkeypatch):
    monkeypatch.delenv('SHRAMKO_SELINUX_SCAN', raising=False)
    monkeypatch.delenv('SHRAMKO_RX_METRICS', raising=False)
    monkeypatch.setattr(dg, 'SESSION', fresh())
    monkeypatch.setattr(notices, 'RECOVERY', 'RECOVERY-TEXT power-cycle')
    monkeypatch.setattr(notices, 'UNINSTALL_DONE', 'UNINSTALL-DONE-TEXT')
    monkeypatch.setattr(dg.time, 'sleep', lambda s: None)


class LateDeath(AfterSession):
    """5c's unit: as AfterSession (closed folder, a few-second leftover after our watchdog's restore), but the watchdog
    started in the leftover is still seen running through 182-360stop's 2-s check (WD_SURVIVE_S, an estimate) and ends
    only when the leftover ends at the PC's SELinux write, so the stop finds no watchdog and SELinux permissive."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.late = False

    def shell(self, cmd, check=False, timeout=60):
        if self.leftover and self.shut() and START in cmd:
            self.calls.append(cmd)
            self.wd_env = re.search(r'((?:WD_\w+=\S+ )*)setsid', cmd).group(1)
            self.wd_starts += 1
            self.dead_starts += 1
            self.watchdog, self.wd_proc, self.late = 'watching', True, True
            return ''
        out = super().shell(cmd, check=check, timeout=timeout)
        if self.late and PC_SELINUX_WRITE.match(cmd):
            self.late, self.wd_proc, self.wd_dead = False, False, True
        return out


def test_5c_permissive_start_then_360_right_after_the_restore_keeps_the_closed_order(unit_env):
    adb = LateDeath()
    adb.mem[dg.KNOWN_BUILDS['01.00.1400'] + 1] = 0               # Analog FPV's Try left SELinux permissive
    first = one_session(adb)                                     # the picture session: the closed order (permissive)
    assert_clean_end(adb, first)
    assert dg.SESSION['closed_tmp'] and adb.leftover, first
    text = one_session(adb)                                      # DeoVR at once: the 360 session
    assert_clean_end(adb, text)                                  # 1.8.2: RECOVERY, did not finish the stop
    assert adb.dead_starts == 0 and adb.wd_env.startswith('WD_CLOSED=deploy '), text
    assert 'found these goggles permissive at an earlier start' in text
    assert dg.SESSION['stop_doubt'] == ''


def test_5c_a_watchdog_that_dies_after_the_check_gives_the_stop_a_doubt(unit_env):
    """A new window process has no memory, only the 'acting' trace; a watchdog that outlives the 2-s check and dies
    later still leaves SELinux permissive (not prevented here: no new goggles write). The stop's own verdict says so,
    so the window shows STOP_UNCONFIRMED_TEXT, never "Stopped"."""
    adb = LateDeath()
    assert_clean_end(adb, run(adb, 'deploy'))
    text = run(adb, 'deploy')
    assert adb.dead_starts == 1 and 'did not finish the stop' in text, text
    assert RECOVERY_LINE in (dg.SESSION.get('stop_doubt') or ''), dg.SESSION.get('stop_doubt')


# -- item 4: stop_open at run start, masked stop trace -------------------------------------------------------------

def test_item4_the_stop_verdict_of_an_earlier_run_is_reset_at_run_start(monkeypatch):
    monkeypatch.setattr(sl, 'FB', dict(sl.FB, stop_open=True, stop_doubt='old', receiver_left=True,
                                       stop_unfinished=True))
    monkeypatch.setattr(sl, 'say', lambda text='', mark=True: None)
    with pytest.raises(SystemExit):
        sl.main(['--no-such-option-183'], hooks=object())
    assert (sl.FB['stop_open'], sl.FB['stop_doubt'], sl.FB['receiver_left'], sl.FB['stop_unfinished']) == (
        False, '', False, False)
    assert sl.stop_unconfirmed() == '' and sl.stop_trouble() == []


SERIAL, USER, PC = '7XNBK9R00A1234', 'alicetester', 'RIGPC183'
ERR = 'adb -s %s failed: C:\\Users\\%s\\AppData\\Roaming\\x\\adb.log on %s' % (SERIAL, USER, PC)


@pytest.fixture
def mask_env(monkeypatch):
    monkeypatch.setenv('USERNAME', USER)
    monkeypatch.setenv('USERPROFILE', 'C:\\Users\\' + USER)
    monkeypatch.setenv('COMPUTERNAME', PC)
    monkeypatch.setattr(stream, '_MASK', {}, raising=False)


def _clean(line):
    return SERIAL not in line and USER not in line and PC not in line


def test_item4_stop_trace_lines_mask_serials_user_paths_and_the_pc_name(mask_env):
    lines = []

    def boom():
        raise RuntimeError(ERR)
    core = types.SimpleNamespace(_log=lines.append)
    session = stream.Session(core=core, emit=lambda name, payload: None)
    session.note('step 1 request_stop: end: %s' % (session._call(boom),))
    assert len(lines) == 1 and 'step 1 request_stop: end: failed:' in lines[0], lines
    assert _clean(lines[0]), lines[0]


def test_item4_the_dead_man_request_line_masks_its_error(mask_env):
    lines = []

    def boom(adb, timeout):
        raise RuntimeError(ERR)
    core = stream.LauncherCore(guard='g', launcher=types.SimpleNamespace(log_only=lambda text, mark=True:
                                                                          lines.append(text)))
    core.adb, core.deploy = 'adb', types.SimpleNamespace(request_stop=boom, SESSION={})
    core.active = lambda: True
    assert core.request_stop() == 'failed'
    assert len(lines) == 1 and 'not taken' in lines[0] and _clean(lines[0]), lines
