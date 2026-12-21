"""Lane 185-safety (G8 1.8.4, 21.12.2026, Goggles 3, sim1 02:32): a new process took the watchdog-first (1.5.0) order
under enforcing a minute after the last session's closed-path watchdog had finished ('acting' trace, probe write
passed). Its watchdog passed _watchdog_survives (2 s), the PC wrote SELinux permissive, and the cgroup read right after
it found the pid file but no process (cg_noread). The session went on with no watchdog; its stop left SELinux
permissive and the CLI ended with "Stopped.".

F1 (fix a): a watchdog known gone after the SELinux write is started again the closed-folder way (SELinux is
permissive already); if it does not start, or is gone again at the next read, the run ends through deploy's unwind and
says so. Rule A (only the watchdog writes SELinux back, the PC only when no watchdog of the session ever watched) is
unchanged. Fake adb only."""
import os
import re
import sys
import types

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import deploy_goggles3 as dg
import notices
import shramko_goggles_link as sl
from test_360stop_182 import PC_SELINUX_WRITE, AfterSession, permissive_writes, starts
from test_fix_tmp_order import fresh
from test_fix_tmp_order_r3 import START, assert_clean_end, run

WD_PROC = dg.WD_PROC


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv('SHRAMKO_SELINUX_SCAN', raising=False)
    monkeypatch.delenv('SHRAMKO_RX_METRICS', raising=False)
    monkeypatch.setattr(dg, 'SESSION', fresh())
    monkeypatch.setattr(notices, 'RECOVERY', 'RECOVERY-TEXT power-cycle')
    monkeypatch.setattr(notices, 'UNINSTALL_DONE', 'UNINSTALL-DONE-TEXT')
    monkeypatch.setattr(dg.time, 'sleep', lambda s: None)


class LateDeath(AfterSession):
    """sim1: as AfterSession (closed-folder goggles, a few-second leftover after our watchdog's restore), but the
    watchdog started in the leftover lives through _watchdog_survives and is gone by the cgroup read after [1/6]: the
    PC's permissive write ends it (pid file kept, no process, cg_noread, deaf to the stop request).
    then='ok': a watchdog started after that lives; 'not_started': no later start reports 'watching'; 'gone_again':
    the next start reports 'watching' and is gone at once as well."""

    def __init__(self, then='ok', **kw):
        super().__init__(**kw)
        self.then, self.late, self.died = then, False, False

    def shell(self, cmd, check=False, timeout=60):
        if self.leftover and self.shut() and START in cmd:
            self.calls.append(cmd)
            self.wd_env = re.search(r'((?:WD_\w+=\S+ )*)setsid', cmd).group(1)
            self.wd_starts += 1
            self.dead_starts += 1
            self.watchdog, self.wd_proc, self.late = 'watching', True, True
            return ''
        if self.late and PC_SELINUX_WRITE.match(cmd):
            out = super().shell(cmd, check=check, timeout=timeout)
            self.late, self.wd_proc, self.wd_dead, self.died = False, False, True, True
            if self.then == 'not_started':
                self.watchdog_fails = True
            return out
        out = super().shell(cmd, check=check, timeout=timeout)
        if START in cmd and self.died and self.then == 'gone_again' and self.watchdog == 'watching':
            self.wd_proc, self.wd_dead = False, True
        return out


def sim1(then='ok'):
    """The last session (closed order, clean), then a new process right after its restore."""
    adb = LateDeath(then=then)
    assert_clean_end(adb, run(adb, 'deploy'))
    assert adb.leftover and adb.watchdog == 'acting'
    return adb


def test_sim1_watchdog_gone_after_the_selinux_write_is_started_again_the_closed_way():
    adb = sim1()
    n = len(adb.calls)
    text = run(adb, 'deploy')
    assert_clean_end(adb, text)                                    # 1.8.4: did not finish the stop, SELinux permissive
    assert adb.dead_starts == 1 and 'ended within its first seconds' not in text, text     # the survive check passed
    assert dg.WD_LOST_LINE in text, text
    c, write = adb.calls, permissive_writes(adb, n)[0]
    gone = c.index(dg.WD_CGROUP_CMD, write)
    again = starts(adb, write)
    assert again and gone < c.index(WD_PROC, gone) < c.index(dg.WD_STOP, gone) < again[0], c[write:]
    assert again[0] < next(i for i, x in enumerate(c) if i > n and 'remount' in x)    # guarded before /vendor rw
    assert adb.wd_env.startswith('WD_CLOSED=deploy ') and dg.SESSION['closed_tmp'] and dg.SESSION['closed_seen']
    assert len(permissive_writes(adb, n)) == 1                     # no second SELinux write; the watchdog set it back
    assert not [x for x in c[n:] if PC_SELINUX_WRITE.match(x) and x.endswith(' 0x01')]  # the PC never wrote enforcing


@pytest.mark.parametrize('then', ['not_started', 'gone_again'])
def test_a_watchdog_that_cannot_be_kept_ends_the_run_before_anything_is_installed(then):
    adb = sim1(then)
    dg.SESSION.clear()
    dg.SESSION.update(fresh())
    lines = []
    n = len(adb.calls)
    with pytest.raises(SystemExit) as e:                           # 1.8.4: streamed on with no watchdog
        dg.deploy(adb, log=lines.append, warn=lines.append)
    text = '\n'.join(lines)
    assert e.value.code == dg.WD_LOST_TEXT, text
    assert '[2/6]' not in text and not [x for x in adb.calls[n:] if 'remount' in x], text
    assert 'RECOVERY-TEXT' in text and dg.SESSION['stop_doubt'], text   # the stop says so: power cycle
    # rule A unchanged: this session's watchdog watched and owed the restore, so the PC writes nothing back
    assert not [x for x in adb.calls[n:] if PC_SELINUX_WRITE.match(x) and x.endswith(' 0x01')], text
    assert sl.stop_unconfirmed(), text                             # the window's and the CLI's end read this verdict


@pytest.mark.parametrize('cg, why, proc, lost', [
    ('outside', '', '', False),                                    # its group was read: it ran
    ('inside', '', '', False),
    ('unknown', 'cg_noread', 'wd_check=done\n', True),             # pid file there, no process: gone
    ('unknown', 'cg_noread', 'wd=4242\nwd_check=done\n', False),   # the process runs: the stream goes on
    ('unknown', 'cg_noread', '', True),                            # doubt after a goggles answer: never guarded
    ('unknown', 'no pid file', '', True),
    ('unknown', 'no answer', '', False),                           # silent: as before, its line says so
    ('unknown', 'the goggles did not answer in time', 'wd_check=done\n', True),
])
def test_watchdog_lost_decides_by_the_group_read_and_the_process_read(cg, why, proc, lost):
    asked = []

    def shell(cmd, timeout=60):
        asked.append(cmd)
        return proc
    dg.SESSION.update(wd_cgroup=cg, wd_cgroup_why=why)
    assert dg.watchdog_lost(types.SimpleNamespace(shell=shell)) is lost
    assert asked == ([WD_PROC] if cg == 'unknown' else [])         # read-only, one read


# -- item 2: the end of a run whose stop left SELinux permissive ---------------------------------------------------

def permissive_stop():
    """The 1.8.4 sim1 stop on these fakes: the session's watchdog is gone, the stop finds SELinux permissive, the PC
    writes nothing (RECOVERY). Returns the stop's text."""
    adb = sim1('not_started')
    dg.SESSION.clear()
    dg.SESSION.update(fresh())
    lines = []
    with pytest.raises(SystemExit):
        dg.deploy(adb, log=lines.append, warn=lines.append)
    assert not adb._enforcing() and 'RECOVERY-TEXT' in '\n'.join(lines)
    return '\n'.join(lines)


@pytest.fixture
def console(monkeypatch):
    out = []
    monkeypatch.setattr(sl, 'FB', dict(sl.FB, stop_open=False, stop_doubt=''))
    monkeypatch.setattr(sl, 'say', lambda text='', mark=True: out.append(text))
    monkeypatch.setattr(sl, 'log_only', lambda *a, **k: None)

    def ctrl_c():
        raise KeyboardInterrupt
    monkeypatch.setattr(sl, 'main', ctrl_c)
    return out


def test_cli_after_a_stop_that_left_selinux_permissive_ends_with_the_unconfirmed_sentence(console):
    permissive_stop()
    assert sl._run_main() == 0
    assert console == ['\n' + sl.STOP_UNCONFIRMED_TEXT]            # 1.8.4: "\nStopped." under the advice block
    assert 'could not confirm' in console[0] and 'off and on' in console[0]


def test_cli_control_a_confirmed_stop_still_ends_with_stopped(console):
    assert sl._run_main() == 0
    assert console == ['\nStopped.']


def test_window_end_on_the_same_path_says_the_same(monkeypatch):
    from gui import stream
    monkeypatch.setattr(sl, 'FB', dict(sl.FB, stop_open=False, stop_doubt=''))
    monkeypatch.setattr(sl, 'log_only', lambda *a, **k: None)
    permissive_stop()
    assert stream.LauncherCore(guard='g', launcher=sl).stop_end() == (1, stream.STOP_UNCONFIRMED_TEXT)
    assert stream.STOP_UNCONFIRMED_TEXT == sl.STOP_UNCONFIRMED_TEXT   # one sentence for the console and the window


# -- item 3: an unreadable watchdog log at a blind stop -----------------------------------------------------------

def blind_stop(log_lines=None):
    """restore_stock_ui under enforcing with nothing visible (rule E). log_lines None: the watchdog's folder is closed
    to the PC, so tail fails (its Permission denied goes to /dev/null) and only a `|| echo` marker would show it."""
    from fake_adb import FakeAdb
    from test_blind_stop import BLIND, LOG_RX

    def log_read(m):
        if log_lines is not None:
            return ''.join(ln + '\n' for ln in log_lines)
        tail = re.search(r'\|\|\s*echo (\S+)\s*$', m.string)       # the shell runs the `||` branch of a failed tail
        return tail.group(1) + '\n' if tail else ''
    adb = FakeAdb(ui=dict(BLIND))
    adb.handlers.append((LOG_RX, log_read))
    lines, said = [], []
    ok = dg.restore_stock_ui(adb, log=lines.append, warn=said.append)
    return ok, '\n'.join(lines), '\n'.join(said)


def test_unreadable_watchdog_log_says_could_not_read_and_keeps_the_doubt():
    ok, out, said = blind_stop()
    assert ok is False
    assert "could not read their watchdog's log" in out and "could not read their watchdog's log" in said, out
    assert dg.BLIND_UNKNOWN not in out + said, out                 # 1.8.4: "no result in the log" for a log never read
    assert 'RECOVERY' not in out + said and dg.BLIND_BAD not in out + said     # no problem that nobody saw
    assert 'could not read' in dg.SESSION['stop_doubt']            # and no confirmed stop either: a real one stays seen


@pytest.mark.parametrize('log_lines, want', [
    ([], 'unknown'),                                               # readable, no act: the 183 text, unchanged
    (['07:45:00 acting: stop request from the PC', '07:45:02 the goggles run their own dji_glasses again'], 'ok'),
])
def test_control_a_readable_log_keeps_its_verdict(log_lines, want):
    ok, out, said = blind_stop(log_lines)
    assert ok is (want == 'ok')
    assert (dg.BLIND_UNKNOWN in out) is (want == 'unknown') and 'could not read their' not in out
