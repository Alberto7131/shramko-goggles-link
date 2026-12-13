# SPDX-License-Identifier: AGPL-3.0-or-later
"""Goggles 3 with tinkerglass' Analog FPV installed (Permanent mode): read-only detection and refusals.

Design: docs/wip/train-plan/171-analog-coexist.md (sections 2 and 3, Code plan stage C1). Stage C1 ships refusals
only: every state with tinkerglass present is a refusal with zero writes (`TgRefused`), except `today_e` (no live
session, SELinux enforcing: today's path under rule E) and `owner_tg` (our own marker for this power-on). The
handover through `tgd stop` (state `C`) is stage C2; here `C` is refused with text B0.

Everything here that touches the goggles is a read: `cat`, `ls`, `stat`, `getprop`, `pidof`, /proc, `sha256sum`
(TG_STATE), and `tgd status` once per run and only beside a live session (rule R). `VENDOR_RW` is the one command
with a write: the remount of /vendor behind the /vendor lock check (rule V).

The analog lock (rule L) is shared with the analog package's command line (`analog_cli.py`): a directory with a file
`owner`; their takeover parses `analog <token> <token>, pid <P>, ` from its first 90 characters.
"""
import datetime
import os
import re
import sys
import tempfile
from pathlib import Path

TG_ROOT = '/vendor/tinkerglass'
TGD = TG_ROOT + '/current/bin/tgd'
TG_DATA = '/data/tinkerglass'
MARKER = '/data/local/tmp/natartos_tg_paused'     # written by stage C2 only (rule S); read here
WD_SCRIPT = '/data/local/tmp/natartos_watchdog.sh'
EARLY_S = 180.0         # B2b: uptime below this is early in a boot
FRESH_S = 6.0           # T5b: state=viewing at most this old (tinkerglass' STALE_MS, written every 3 s)
DUE_UI_S = 10.0         # analog due: T3's UI younger than this (the resume runs ~5 s after a UI start)
CLK_TCK = 100           # /proc/<pid>/stat field 22 is in clock ticks; 100 on these kernels (not read live)

# One read-only shell command, T1-T10, ending with tg_check=done. Every line is key=value.
TG_STATE = ' '.join((
    f'D={TG_DATA}; T={TG_ROOT};',
    'if [ -x $T/current/bin/tgd ]; then echo t1=1; else echo t1=0; fi;',
    'if [ -e $T ]; then echo t1dir=1; else echo t1dir=0; fi;',
    'ls $D/state >/dev/null 2>&1; echo state_rc=$?;',
    'for f in armed disabled; do if [ -e $D/state/$f ]; then echo $f=1; else echo $f=0; fi; done;',
    'for f in attempts last_boot last_crash; do echo "t4.$f=$(head -n 1 $D/state/$f 2>/dev/null)"; done;',
    'echo "session=$(head -n 1 $D/run/session 2>/dev/null)";',
    'for p in $(pidof tgd); do case "$(cat /proc/$p/cmdline 2>/dev/null)" in *tgdboot*|*tgd?boot*) echo "tgd=$p boot";;',
    '*tgdstart*|*tgd?start*) echo "tgd=$p start";; *) echo "tgd=$p other";; esac; done;',
    'for p in $(pidof dji_glasses); do m=0; o=0; grep -q /vendor/tinkerglass /proc/$p/maps 2>/dev/null && m=1;',
    'grep -q natartos /proc/$p/maps 2>/dev/null && o=1;',
    'echo "ui=$p tg=$m ours=$o start=$(cut -d " " -f 22 /proc/$p/stat 2>/dev/null)"; done;',
    'echo "uptime=$(cut -d " " -f 1 /proc/uptime 2>/dev/null)";',
    'echo "boot_id=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null)";',
    'if [ -r /proc/locks ]; then echo locks_rc=0; while read l; do echo "lock=$l"; done < /proc/locks;',
    'else echo locks_rc=1; fi;',
    'echo "slock_ino=$(stat -c %i $D/run/session.lock 2>/dev/null)";',
    'echo "vendor_ino=$(stat -c %i /vendor 2>/dev/null)";',
    'echo "svlock_ino=$(stat -c %i $D/data/analog/service.lock 2>/dev/null)";',
    'echo "analog_view=$(pidof analog_view)";',
    'sed "s/^/t5a./" $D/run/analog/status 2>/dev/null; echo;',
    'F=$D/data/analog/analog.status; if [ -r $F ]; then echo "t5b=$(head -n 1 $F)";',
    'echo "t5b_age=$(( $(date +%s) - $(stat -c %Y $F) ))"; fi;',
    'sed "s/^/t5d./" $D/data/analog/analog.conf 2>/dev/null; echo;',
    'echo "sel=$(getenforce 2>&1)"; echo "enf=$(cat /sys/fs/selinux/enforce 2>&1)";',
    'echo "p_boot=$(getprop init.svc.tinkerglass_boot)"; echo "p_tg=$(getprop init.svc.tinkerglass)";',
    'echo "p_ui=$(getprop init.svc.dji_glasses)"; echo "p_sdrs=$(getprop init.svc.dji_sdrs_agent)";',
    f'echo "marker=$(head -n 1 {MARKER} 2>/dev/null)";',
    'for p in $(pidof sh); do [ "$p" != "$$" ] && case "$(cat /proc/$p/cmdline 2>/dev/null)" in',
    '*sh/data/local/tmp/natartos_watchdo[g].s[h]|*sh?/data/local/tmp/natartos_watchdo[g].s[h]) echo wd=$p;;',
    'esac; done; echo wd_check=done;',
    f'echo "wd_sha=$(sha256sum {WD_SCRIPT} 2>/dev/null | cut -d " " -f 1)";',
    'echo tg_check=done',
))

# Rule V: the T10 check (a FLOCK line on /vendor's inode, or a check that cannot read, prints REFUSED_B10), again
# right before the remount, in one shell; the remount runs only when both checks are clear.
VENDOR_RW = ('I=$(stat -c %i /vendor 2>/dev/null); '
             'held() { [ -z "$I" ] || [ ! -r /proc/locks ] || grep -Eq "FLOCK.*:$I( |$)" /proc/locks; }; '
             'if held; then echo REFUSED_B10; elif held; then echo REFUSED_B10; '
             'else mount -o remount,rw /vendor; echo VENDOR_RW_RC=$?; fi')
TGD_STATUS = f'ulimit -c 0; {TGD} status'

O4 = "Choose O4 in the goggles' menu, then start the PC screen again. Nothing was changed on the goggles."
SAME = 'Nothing was changed on the goggles.'
TEXTS = {
    'B0': 'Analog FPV (Permanent) runs on these goggles, and this version cannot pause it. ' + SAME,
    'B1': 'Analog FPV is showing its picture now. ' + O4,
    'B1_on': 'Analog FPV is on (searching or waiting for a channel). ' + O4,
    'B1_o4': "Analog FPV is chosen in the goggles' menu. " + O4,
    'B2': 'The goggles are still starting Analog FPV. Wait one minute, then start again. ' + SAME,
    'B2b': 'The goggles are still starting. Wait one minute, then start again. ' + SAME,
    'B3': ('Analog FPV is installed, but this program cannot tell its state. Open the Analog FPV panel (Status, Boot '
           'off or Remove), or switch the goggles off and on, then start again. ' + SAME),
    'B4': 'Analog FPV did not pause when asked, so the PC screen did not start. Switch the goggles off and on.',
    'B6a': ('The Analog FPV panel or its command line is working on the goggles. Start again when it has finished. '
            + SAME),
    'B6g': ('Another Shramko Goggles Link window or command is working on the goggles. Start again when it has '
            'finished. ' + SAME),
    'B6': ('Another program is working on the goggles (the Analog FPV panel or Shramko Goggles Link). Start again '
           'when it has finished. ' + SAME),
    'B7': 'Analog FPV was started from a computer (Temporary). End it in the Analog FPV panel first. Nothing was changed.',
    'B7b': ('Analog FPV was started from a computer. Switch the goggles off and on, then start again. ' + SAME),
    'B8': 'A run of another version of this program is still ending on the goggles. Wait two minutes, then start again.',
    'B10': ('Analog FPV is being installed, updated or started on the goggles. Wait one minute, then start again. '
            + SAME),
    'E2': ('SELinux stays permissive until you switch the goggles off and on: Analog FPV is installed, and this '
           'program does not switch SELinux back while it is.'),
    'LOG_BOOT': ("SELinux was already permissive: tinkerglass' boot start switched it at power-on. This run writes "
                 'nothing to it.'),
    'LOG_MARKER': ('SELinux was already permissive: permissive since this program paused Analog FPV earlier in this '
                   'power-on. This run writes nothing to it.'),
}
REFUSALS = ('B0', 'B1', 'B1_on', 'B1_o4', 'B2', 'B2b', 'B3', 'B4', 'B6', 'B6a', 'B6g', 'B7', 'B7b', 'B8', 'B10')


class TgRefused(RuntimeError):
    """A refusal on goggles with tinkerglass: nothing was written. Terminal: never retried in a later round."""

    def __init__(self, code, text=None):
        self.code = code
        self.text = text if text is not None else TEXTS.get(code, TEXTS['B3'])
        super().__init__(self.text)


# -- T1-T10 -----------------------------------------------------------------------------------------------------------
_FLOCK = re.compile(r'\bFLOCK\b.*?\s[0-9a-fA-F]+:[0-9a-fA-F]+:(\d+)\s')
_KV = re.compile(r'(\w+)=(\S*)')


def _num(v, kind=float):
    try:
        return kind(v)
    except (TypeError, ValueError):
        return None


def _sel(word, enf):
    w = {'enforcing': 'enforcing', 'permissive': 'permissive'}.get((word or '').strip().lower())
    e = {'1': 'enforcing', '0': 'permissive'}.get((enf or '').strip())
    if w and e and w != e:
        return None             # two readings disagree: doubt
    return w or e


def parse_tg_state(text):
    """The answer to TG_STATE as a dict. `doubt` lists what could not be read; it counts only with T1."""
    kv, lists = {}, {'tgd': [], 'ui': [], 'lock': [], 'wd': [], 't5a': [], 't5d': []}
    for raw in (text or '').splitlines():
        line = raw.strip()
        k, sep, v = line.partition('=')
        if not sep:
            continue
        if k.startswith('t5a.') or k.startswith('t5d.'):
            lists[k[:3]].append(line[4:])
        elif k in lists:
            lists[k].append(v.strip())
        else:
            kv.setdefault(k, v.strip())
    st = {'complete': kv.get('tg_check') == 'done', 'doubt': []}
    t1, t1dir = kv.get('t1'), kv.get('t1dir')
    if t1 == '1':
        st['installed'] = True
    elif t1 == '0' and t1dir == '0':
        st['installed'] = False
    else:
        st['installed'] = None              # T1 unread, or a tinkerglass folder without its tgd: doubt
    st['armed'], st['disabled'] = kv.get('armed') == '1', kv.get('disabled') == '1'
    st['t4'] = {f: kv.get('t4.' + f, '') for f in ('attempts', 'last_boot', 'last_crash')}
    st['uptime'] = _num(kv.get('uptime'))
    st['boot_id'] = kv.get('boot_id') or None
    st['sel'] = _sel(kv.get('sel'), kv.get('enf'))
    st['props'] = {k: kv.get(k, '') for k in ('p_boot', 'p_tg', 'p_ui', 'p_sdrs')}
    st['marker'] = kv.get('marker', '')
    st['locks'] = {int(m.group(1)) for m in map(_FLOCK.search, (ln + ' ' for ln in lists['lock'])) if m}
    st['locks_readable'] = kv.get('locks_rc') == '0'
    for k in ('slock_ino', 'vendor_ino', 'svlock_ino'):
        st[k] = _num(kv.get(k), int)
    st['analog_view'] = (kv.get('analog_view') or '').split()
    st['wd'] = [p for p in lists['wd'] if p.isdigit()]
    st['wd_check'] = kv.get('wd_check') == 'done'
    st['wd_sha'] = kv.get('wd_sha') or None
    uis = []
    for v in lists['ui']:
        pid, _, rest = v.partition(' ')
        f = dict(_KV.findall(rest))
        uis.append({'pid': pid, 'tg': f.get('tg') == '1', 'ours': f.get('ours') == '1',
                    'start': _num(f.get('start'), int)})
    st['uis'] = uis
    live_tgd = [v.partition(' ')[0] for v in lists['tgd'] if v.partition(' ')[2] in ('boot', 'start')]
    st['live_tgd'] = live_tgd
    st['live'] = bool(live_tgd) or (st['slock_ino'] is not None and st['slock_ino'] in st['locks'])
    st['session_line'] = kv.get('session', '')
    ses = dict(_KV.findall(st['session_line']))
    st['session'] = ses
    ui = next((u for u in uis if u['pid'] == ses.get('ui')), None)
    # The file's fields count only when live, P is a live tgd and Q maps /vendor/tinkerglass.
    st['session_ok'] = bool(st['live'] and ses.get('tgd') in live_tgd and ui is not None and ui['tg']
                            and ses.get('mode') in ('boot', 'start'))
    st['stale'] = bool(st['session_line']) and not st['live']
    st['ui_age'] = None
    if ui is not None and ui['start'] is not None and st['uptime'] is not None:
        st['ui_age'] = st['uptime'] - ui['start'] / CLK_TCK
    # T5a counts only for T3's UI with its own start time
    t5a = dict(kv_ for line in lists['t5a'] for kv_ in _KV.findall(line))
    st['t5a'] = t5a if (ui is not None and t5a.get('pid') == ui['pid']
                        and _num(t5a.get('start'), int) == ui['start']) else None
    t5b = kv.get('t5b')
    st['t5b_state'] = dict(_KV.findall(t5b)).get('state') if t5b else None
    st['t5b_age'] = _num(kv.get('t5b_age'))
    st['t5d'] = dict(kv_ for line in lists['t5d'] for kv_ in _KV.findall(line))
    st['t5c'] = bool(st['analog_view']) or (st['svlock_ino'] is not None and st['svlock_ino'] in st['locks'])
    for name, bad in (('complete', not st['complete']), ('uptime', st['uptime'] is None),
                      ('boot_id', st['boot_id'] is None), ('selinux', st['sel'] is None),
                      ('locks', not st['locks_readable']), ('state', kv.get('state_rc') != '0'),
                      ('watchdog', not st['wd_check'])):
        if bad:
            st['doubt'].append(name)
    return st


def analog_state(st):
    """'live' (picture), 'on' (service lock held), 'due' (resume pending), 'chosen' (mode=1, nothing resumes it), 'off'."""
    if st['t5c']:
        fresh = st['t5b_state'] == 'viewing' and st['t5b_age'] is not None and -1 <= st['t5b_age'] <= FRESH_S
        return 'live' if fresh else 'on'
    d = st['t5d']

    def on(k):
        return (d.get(k) or '0') != '0'
    if on('mode') and on('locked') and on('freq') and st['ui_age'] is not None and st['ui_age'] < DUE_UI_S:
        return 'due'
    if d.get('mode') == '1':
        return 'chosen'
    return 'off'


RULE_R = {'asked': False, 'ram': None}      # rule R: `tgd status` at most once per run


def tg_status_ram(adb, st):
    """Rule R: `tgd status` field `ram`, only beside a live session, at most once per run. True/False, None = doubt."""
    if not st.get('live'):
        return None
    if RULE_R['asked']:
        return RULE_R['ram']
    RULE_R['asked'] = True
    try:
        out = adb.shell(TGD_STATUS, timeout=15)
    except Exception:  # noqa: BLE001 - doubt
        out = ''
    m = re.search(r'\bram\s*[=:]\s*(true|false|yes|no|1|0)\b', out or '', re.I)
    RULE_R['ram'] = None if m is None else m.group(1).lower() in ('true', 'yes', '1')
    return RULE_R['ram']


def decide(st, wd_sha, ram=None):
    """The T1 decision order (design section 3). `ram`: callable for rule R, called at most once and only with a
    live T3, never before B8 and B2b. Returns 'today', 'today_e', 'owner_tg', 'C' or a refusal code."""
    if st.get('installed') is None:
        return 'B3'
    if not st['installed']:
        return 'today'
    if st['wd'] and (not st['wd_sha'] or not wd_sha or st['wd_sha'] != wd_sha):
        return 'B8'                         # 1. another version's watchdog would start init's UI, write enforcing
    if st['props']['p_boot'] == 'running' or (st['uptime'] is not None and st['uptime'] < EARLY_S):
        return 'B2b'                        # 2. early in a boot
    if st['doubt']:
        return 'B3'
    enforcing = st['sel'] == 'enforcing'
    ses = st['session'] if st['session_ok'] else None
    asked = []

    def ram_now():
        if not asked:
            asked.append(ram() if ram is not None else None)
        return asked[0]
    if st['marker'] and st['marker'].split()[0] == st['boot_id']:      # 3. we paused it earlier this power-on
        if st['live']:
            if ses is None:
                return 'B3'
            if ses['mode'] == 'boot':
                return 'B4'
            r = ram_now()
            return 'B7' if r else ('B7b' if r is False else 'B3')
        return 'B3' if enforcing else 'owner_tg'
    if st['live']:                                                    # 4. a live session
        if ses is None:
            return 'B3'
        r = ram_now()
        if r is None:
            return 'B3'
        if r:
            return 'B7'
        if ses['mode'] == 'start':
            return 'B7b'
        if enforcing or not st['armed'] or st['disabled']:
            return 'B3'
        a = analog_state(st)
        if a in ('live', 'on', 'chosen'):
            return {'live': 'B1', 'on': 'B1_on', 'chosen': 'B1_o4'}[a]
        if ses.get('healthy') != '1' or a == 'due':
            return 'B2'
        return 'C'
    if st['props']['p_tg'] == 'running' or (st['props']['p_ui'] == 'stopped'
                                            and not any(u['ours'] for u in st['uis'])):
        return 'B3'                                                   # 5. no live session
    return 'today_e' if enforcing else 'B3'


def vendor_rw_refused(out):
    """Rule V: True when VENDOR_RW refused (a /vendor lock or a check that could not read)."""
    return 'REFUSED_B10' in (out or '')


# -- lock L -----------------------------------------------------------------------------------------------------------
LOCK_NAME = 'shramko-analog-goggles.lock'
OWNER_RE = re.compile(r'analog \S+ \S+, pid (\d+), ')       # the package's own takeover rule


def lock_path():
    """As the analog CLI resolves it: env ANALOG_LOCK, else TMP, else TEMP + the lock name."""
    env = os.environ.get('ANALOG_LOCK')
    if env:
        return Path(env)
    return Path(os.environ.get('TMP') or os.environ.get('TEMP') or tempfile.gettempdir()) / LOCK_NAME


def pid_alive(pid, kernel32=None):
    """The package's rule: True also for pid <= 0 and for access denied."""
    pid = int(pid)
    if pid <= 0:
        return True
    if sys.platform != 'win32' and kernel32 is None:
        try:
            os.kill(pid, 0)
        except PermissionError:
            return True
        except OSError:
            return False
        return True
    import ctypes
    k = kernel32 or ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return k.GetLastError() == 5            # ERROR_ACCESS_DENIED: alive
    try:
        code = ctypes.c_ulong(0)
        return not k.GetExitCodeProcess(h, ctypes.byref(code)) or code.value == 259     # STILL_ACTIVE
    finally:
        k.CloseHandle(h)


class AnalogLock:
    """Rule L. take() before the first adb or DUML action of the picture run and --uninstall; free() after stop_once."""

    def __init__(self, path=None, pid=None, alive=None, now=None):
        self._path, self.pid = path, pid if pid is not None else os.getpid()
        self.alive = alive or pid_alive
        self.now = now or datetime.datetime.now
        self.held = False

    @property
    def path(self):
        return Path(self._path) if self._path is not None else lock_path()

    def token(self, version):
        return f'goggles-link-{version}'

    def owner_line(self, version):
        return f'analog {self.token(version)} pc-screen, pid {self.pid}, {self.now():%Y-%m-%d %H:%M:%S}'

    def _mine(self, owner):
        return re.match(r'analog goggles-link-\S+ pc-screen, pid %d, ' % self.pid, owner or '') is not None

    def _owner(self):
        try:
            return (self.path / 'owner').read_text(encoding='utf-8', errors='replace')
        except OSError:
            return None

    def _mkdir(self, version):
        try:
            os.mkdir(self.path)
        except FileExistsError:
            return False
        (self.path / 'owner').write_text(self.owner_line(version) + '\n', encoding='utf-8')
        self.held = True
        return True

    def take(self, version):
        """Take the lock or raise TgRefused B6a/B6g/B6. Re-entrant for this process' own line."""
        if self._mkdir(version):
            return True
        for _ in range(2):              # a dead owner's lock is freed and taken once
            owner = self._owner()
            if owner is not None and self._mine(owner):
                self.held = True
                return True
            m = OWNER_RE.match(owner[:90]) if owner is not None else None
            if m is None:
                raise TgRefused('B6')
            if self.alive(int(m.group(1))):
                raise TgRefused('B6g' if owner.split()[1].startswith('goggles-link-') else 'B6a')
            if _ != 0:
                break
            try:
                (self.path / 'owner').unlink()
                os.rmdir(self.path)
            except OSError:
                raise TgRefused('B6') from None
            if self._mkdir(version):
                return True
        raise TgRefused('B6')

    def free(self):
        """Free the lock if this process holds it (its own line still in place)."""
        if not self.held:
            return
        self.held = False
        if self._mine(self._owner()):
            try:
                (self.path / 'owner').unlink()
                os.rmdir(self.path)
            except OSError:
                pass

    def other_live(self):
        """Read-only (no mkdir): True while the lock names a live owner that is not this process, or cannot be read."""
        if not self.path.exists():
            return False
        owner = self._owner()
        if owner is None:
            return True
        if self._mine(owner):
            return False
        m = OWNER_RE.match(owner[:90])
        return True if m is None else bool(self.alive(int(m.group(1))))


LOCK = AnalogLock()
