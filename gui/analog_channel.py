"""The analog channel: the signed list of Shramko Analog FPV Link versions per goggles firmware (1.7.1 spec A0).

A new analog version reaches this program as a new signed `analog-channel.json` on the `channel` branch of the analog
repository, with no new Goggles Link release. This module fetches it (raw.githubusercontent.com, else jsDelivr),
checks it in the contract's order and keeps the last good copy. It never downloads a package and never runs anything:
the package part (download, zip rules, hash list, Startable allowlists) is stage 3 of the lane, the runner stage 4.

Checks, in order; the serial and the cache are written only after all of them pass:
1. bytes: at most MAX_FILE; Ed25519 over SIG_PREFIX + the bytes exactly as fetched, by one of TRUSTED_KEYS; the
   `.sig` file is the 64 raw signature bytes;
2. JSON: ASCII only (so no BOM), duplicate keys and NaN/Infinity refused;
3. `type`, `contract` (a newer one asks for a newer program and is not used), every field typed, texts capped,
   `zip_url` and `notes_url` only under the analog repository; a channel with a non-withdrawn `permanent` version is
   accepted only when signed by a key in PERMANENT_SIGNERS (the laptop key: Temporary versions and withdrawals);
4. `serial`: a whole number of at most 10 digits. Higher than stored: used. Equal: only if byte-identical to the
   stored copy. Lower (also below the built-in copy's serial, the floor of a fresh install): refused, cache used.
A sha256 once seen `withdrawn` joins a per-PC sticky set and is never offered again, whatever a later channel says.
Install needs a channel validated online in the last 24 h; Try may use the cache. The copy built into a release
gives texts only: it never authorises a download or a run.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from gui import _ed25519

ANALOG_REPO_URL = 'https://github.com/AndriiShramko/shramko-analog-fpv-link'
CHANNEL_URLS = (
    ('raw', 'https://raw.githubusercontent.com/AndriiShramko/shramko-analog-fpv-link/channel/analog-channel.json'),
    ('jsdelivr', 'https://cdn.jsdelivr.net/gh/AndriiShramko/shramko-analog-fpv-link@channel/analog-channel.json'),
)
SIG_PREFIX = b'shramko-analog-channel/1\n'
# Public keys from the contract (raw 32 bytes, hex). A new key set means a new `contract` number.
TRUSTED_KEYS = {
    'mainpc-2026-12': bytes.fromhex('e0ccf3d058580853d959675e989da6e4b1081f663fe6afdb6ba32a33be1a3071'),
    'laptop-2026-12': bytes.fromhex('a4e84f41879d8f2e76a616d1dd4efe615136be3a72c770658a84e0ff20b05400'),
}
PERMANENT_SIGNERS = frozenset({'mainpc-2026-12'})   # spec A0.1 / A8 q11: Keep only under the main PC's key
CHANNEL_TYPE = 'shramko-analog-channel'
CONTRACT = 1
MAX_FILE = 256 * 1024
SIG_LEN = 64
MAX_SERIAL_DIGITS = 10
FETCH_TIMEOUT_S = 20
INSTALL_FRESH_S = 24 * 3600
DEFAULT_DEVICE = 'e3t_zv902'                        # contract 1 covers DJI Goggles 3 only
ZIP_URL_PREFIX = ANALOG_REPO_URL + '/releases/download/'
NOTES_URL_PREFIX = ANALOG_REPO_URL + '/'
STATUSES = ('recommended', 'test', 'old', 'withdrawn')
MODES = ('temporary', 'permanent')                  # Try first, always
MAX_ZIP_SIZE = 512 * 1024 * 1024
RUNNABLE_KIND, RUNNABLE_PROTOCOL = 'python', 'menu-cli/1'
BUILTIN_COPY = Path(__file__).with_name('analog_channel_builtin.json')

_SHA256 = re.compile(r'[0-9a-f]{64}\Z')
_INCREMENTAL = re.compile(r'[0-9]{1,12}\Z')
_DEVICE = re.compile(r'[a-z0-9_]{1,40}\Z')
_PLAIN = re.compile(r'[A-Za-z0-9._-]+\Z')
_GGL_VERSION = re.compile(r'[0-9]{1,4}(\.[0-9]{1,4}){0,3}\Z')


class ChannelError(ValueError):
    """A channel that failed a check. `why` is one short word for the log: size, signature, json, contract_newer,
    field, serial."""

    def __init__(self, why, detail=''):
        super().__init__('%s: %s' % (why, detail) if detail else why)
        self.why = why


# -- check 1: the bytes ---------------------------------------------------------------------------------------------
def signer_of(data, sig, keys=None):
    """The name of the trusted key whose signature `sig` is over SIG_PREFIX + data, else None."""
    if not isinstance(data, (bytes, bytearray)) or not isinstance(sig, (bytes, bytearray)) or len(sig) != SIG_LEN:
        return None
    msg = SIG_PREFIX + bytes(data)
    for name, pub in (TRUSTED_KEYS if keys is None else keys).items():
        if _ed25519.verify(pub, msg, bytes(sig)):
            return name
    return None


# -- check 2: strict JSON -------------------------------------------------------------------------------------------
def _no_duplicates(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ChannelError('json', 'duplicate key %r' % k)
        out[k] = v
    return out


def _no_constant(name):
    raise ChannelError('json', '%s is not JSON' % name)


def parse_strict(data):
    if bytes(data[:3]) == b'\xef\xbb\xbf':
        raise ChannelError('json', 'byte order mark')
    try:
        text = bytes(data).decode('ascii')
    except UnicodeDecodeError:
        raise ChannelError('json', 'not ASCII') from None
    try:
        return json.loads(text, object_pairs_hook=_no_duplicates, parse_constant=_no_constant)
    except ChannelError:
        raise
    except ValueError as e:
        raise ChannelError('json', str(e)[:120]) from None


# -- check 3: type, contract, fields --------------------------------------------------------------------------------
def _need(cond, detail):
    if not cond:
        raise ChannelError('field', detail)


def _int(v):
    return type(v) is int


def _text(v, cap, where):
    _need(isinstance(v, str) and len(v) <= cap, '%s: text of at most %d characters' % (where, cap))
    _need(not any(ord(c) < 32 or ord(c) == 127 for c in v), '%s: control character' % where)
    return v


def _lines(v, n, cap, where):
    _need(isinstance(v, list) and len(v) <= n, '%s: at most %d lines' % (where, n))
    return [_text(x, cap, where) for x in v]


def _repo_path_ok(rest, allow_anchor):
    path, _, anchor = rest.partition('#') if allow_anchor else (rest, '', '')
    if anchor and not _PLAIN.match(anchor):
        return False
    parts = path.split('/')
    if parts and parts[-1] == '':
        parts = parts[:-1]
    return all(p and p not in ('.', '..') and _PLAIN.match(p) for p in parts)


def notes_url_ok(url):
    return (isinstance(url, str) and len(url) <= 300 and url.startswith(NOTES_URL_PREFIX)
            and _repo_path_ok(url[len(NOTES_URL_PREFIX):], allow_anchor=True))


def zip_url_ok(url):
    if not (isinstance(url, str) and len(url) <= 300 and url.startswith(ZIP_URL_PREFIX)):
        return False
    rest = url[len(ZIP_URL_PREFIX):]
    parts = rest.split('/')
    return (len(parts) == 2 and parts[1].endswith('.zip') and _repo_path_ok(rest, allow_anchor=False))


def _version_entry(v, signer, where):
    _need(isinstance(v, dict), where + ': not an object')
    out = {}
    out['version'] = _text(v.get('version'), 40, where + '.version')
    _need(out['version'] != '', where + '.version empty')
    out['status'] = v.get('status')
    _need(out['status'] in STATUSES, where + '.status')
    modes = v.get('modes')
    _need(isinstance(modes, list) and modes and all(m in MODES for m in modes) and len(set(modes)) == len(modes),
          where + '.modes')
    out['modes'] = [m for m in MODES if m in modes]
    _need(zip_url_ok(v.get('zip_url')), where + '.zip_url outside the analog releases')
    out['zip_url'] = v['zip_url']
    _need(_int(v.get('zip_size')) and 0 < v['zip_size'] <= MAX_ZIP_SIZE, where + '.zip_size')
    out['zip_size'] = v['zip_size']
    _need(isinstance(v.get('zip_sha256'), str) and _SHA256.match(v['zip_sha256']), where + '.zip_sha256')
    out['zip_sha256'] = v['zip_sha256']
    entry = v.get('entry')
    _need(isinstance(entry, dict), where + '.entry')
    out['entry'] = {k: _text(entry.get(k), cap, where + '.entry.' + k)
                    for k, cap in (('kind', 20), ('path', 200), ('protocol', 40))}
    out['headline'] = _text(v.get('headline', ''), 120, where + '.headline')
    out['status_text'] = _text(v.get('status_text', ''), 300, where + '.status_text')
    out['limits'] = _lines(v.get('limits', []), 6, 200, where + '.limits')
    out['use'] = _lines(v.get('use', []), 8, 200, where + '.use')
    out['reason'] = _text(v.get('reason', ''), 300, where + '.reason')
    changes = v.get('changes', {})
    _need(isinstance(changes, dict) and all(k in MODES for k in changes), where + '.changes')
    out['changes'] = {k: _lines(changes[k], 6, 200, where + '.changes.' + k) for k in changes}
    if 'colour' in v:
        _need(isinstance(v['colour'], bool), where + '.colour')
    out['colour'] = v.get('colour')
    if 'notes_url' in v:
        _need(notes_url_ok(v['notes_url']), where + '.notes_url outside the analog repository')
    out['notes_url'] = v.get('notes_url')
    if 'min_ggl_version' in v:
        _need(isinstance(v['min_ggl_version'], str) and _GGL_VERSION.match(v['min_ggl_version']),
              where + '.min_ggl_version')
    out['min_ggl_version'] = v.get('min_ggl_version')
    if 'adb_version' in v:
        _text(v['adb_version'], 40, where + '.adb_version')
    out['adb_version'] = v.get('adb_version')
    if 'writes' in v:
        _lines(v['writes'], 20, 200, where + '.writes')
    out['writes'] = list(v.get('writes', []))
    if 'needs_channel' in v:
        _need(isinstance(v['needs_channel'], bool), where + '.needs_channel')
    out['needs_channel'] = bool(v.get('needs_channel', False))
    return out


def validate(doc, signer):
    """The checked, normalised channel, or ChannelError. `signer` is the key name from check 1; None only for the
    built-in copy, which gives texts and never authorises anything, so the Keep signer rule does not apply to it."""
    if not isinstance(doc, dict) or doc.get('type') != CHANNEL_TYPE:
        raise ChannelError('field', 'type is not %s' % CHANNEL_TYPE)
    contract = doc.get('contract')
    _need(_int(contract) and contract >= 1, 'contract')
    if contract > CONTRACT:
        raise ChannelError('contract_newer', 'contract %d' % contract)
    serial = doc.get('serial')
    if not (_int(serial) and 1 <= serial and len(str(serial)) <= MAX_SERIAL_DIGITS):
        raise ChannelError('serial', 'not a whole number of at most %d digits' % MAX_SERIAL_DIGITS)
    published = _text(doc.get('published', ''), 40, 'published')
    questions = _lines(doc.get('questions', []), 3, 300, 'questions')
    fws = doc.get('firmwares')
    _need(isinstance(fws, list) and len(fws) <= 20, 'firmwares')
    firmwares = {}
    for i, fw in enumerate(fws):
        where = 'firmwares[%d]' % i
        _need(isinstance(fw, dict), where)
        name = _text(fw.get('name'), 40, where + '.name')
        inc = fw.get('incremental')
        _need(isinstance(inc, str) and _INCREMENTAL.match(inc), where + '.incremental')
        device = fw.get('device', DEFAULT_DEVICE)
        _need(isinstance(device, str) and _DEVICE.match(device), where + '.device')
        key = '%s/%s' % (device, inc)
        _need(key not in firmwares, where + ': %s listed twice' % key)
        vs = fw.get('versions')
        _need(isinstance(vs, list) and len(vs) <= 30, where + '.versions')
        firmwares[key] = {'key': key, 'name': name, 'device': device, 'incremental': inc,
                          'versions': [_version_entry(v, signer, '%s.versions[%d]' % (where, j))
                                       for j, v in enumerate(vs)]}
    if signer is not None and signer not in PERMANENT_SIGNERS:
        # contract (analog lead 13.12 ~16:00): a channel offering a non-withdrawn `permanent` version is accepted
        # only under mainpc-2026-12; the laptop key may publish Temporary versions and withdrawals only.
        if any('permanent' in v['modes'] and v['status'] != 'withdrawn'
               for fw in firmwares.values() for v in fw['versions']):
            raise ChannelError('signature', 'a permanent version signed by %s, not by the main PC' % signer)
    return {'contract': contract, 'serial': serial, 'published': published, 'questions': questions,
            'firmwares': firmwares, 'signer': signer}


def check_bytes(data, sig, keys=None):
    """Checks 1-3 on fetched bytes; the serial rule (check 4) needs the store."""
    if not isinstance(data, (bytes, bytearray)) or not 0 < len(data) <= MAX_FILE:
        raise ChannelError('size')
    signer = signer_of(data, sig, keys)
    if signer is None:
        raise ChannelError('signature')
    return validate(parse_strict(data), signer)


# -- what the panel reads ----------------------------------------------------------------------------------------------
def _version_tuple(v):
    return tuple(int(p) for p in str(v).split('.')) if v and _GGL_VERSION.match(str(v)) else (0,)


def _program_version():
    try:
        import shramko_goggles_link as sl
        return str(getattr(sl, '__version__', '0') or '0')
    except Exception:  # noqa: BLE001 - a missing version only means "assume the oldest program"
        return '0'


class ChannelView:
    """One answer of the store: where the list came from, what went wrong, and what it allows."""

    def __init__(self, source, channel, problem=None, validated_at=0.0, now=0.0, withdrawn=(), ggl_version=None):
        self.source = source            # 'online' | 'cache' | 'builtin' | None
        self.channel = channel          # validated channel or None
        self.problem = problem          # None | 'offline' | 'check_failed' | 'contract_newer'
        self.validated_at = float(validated_at or 0)
        self.now = float(now or 0)
        self.withdrawn = frozenset(withdrawn)
        self.ggl_version = ggl_version

    @property
    def serial(self):
        return self.channel['serial'] if self.channel else None

    @property
    def downloads_allowed(self):
        return self.source in ('online', 'cache')

    @property
    def install_allowed(self):
        return (self.downloads_allowed and self.validated_at > 0
                and 0 <= self.now - self.validated_at <= INSTALL_FRESH_S)

    @property
    def date(self):
        """UTC day of the last online validation, for "Using the list from {date}"."""
        return time.strftime('%Y-%m-%d', time.gmtime(self.validated_at)) if self.validated_at else ''

    def known_firmware_names(self, device=DEFAULT_DEVICE):
        """Firmware names of this device in the channel, newest first (by incremental)."""
        fws = [fw for fw in (self.channel or {}).get('firmwares', {}).values() if fw['device'] == device]
        return [fw['name'] for fw in sorted(fws, key=lambda f: int(f['incremental']), reverse=True)]

    def _is_withdrawn(self, v):
        return v['status'] == 'withdrawn' or v['zip_sha256'] in self.withdrawn

    def _offer(self, v, main):
        e = dict(v)
        e['entry'] = dict(v['entry'])
        protocol_ok = (v['entry']['kind'] == RUNNABLE_KIND and v['entry']['protocol'] == RUNNABLE_PROTOCOL)
        newer = self.ggl_version if self.ggl_version is not None else _program_version()
        e['needs_newer_program'] = _version_tuple(v['min_ggl_version']) > _version_tuple(newer)
        e['can_download'] = self.downloads_allowed and not e['needs_newer_program']
        e['protocol_ok'] = protocol_ok
        if main:
            cards = list(v['modes'])
        elif v['status'] == 'test':
            cards = ['temporary'] if v['modes'] == ['temporary'] else []   # contract: a test button only for Try
        else:
            cards = ['temporary'] if 'temporary' in v['modes'] else []
        if not self.install_allowed:
            cards = [c for c in cards if c != 'permanent']               # Install needs a channel from the last 24 h
        e['cards'] = cards if e['can_download'] else []
        # Stage 2 of the lane: only the protocol part of the Startable rule; stage 3 adds adb_version, the permanent
        # allowlist and the writes lists.
        e['startable'] = bool(e['cards']) and protocol_ok
        return e

    def for_goggles(self, device, incremental):
        """What the panel lists for goggles that answered `device` and `incremental`."""
        key = '%s/%s' % (device, incremental)
        fw = (self.channel or {}).get('firmwares', {}).get(key)
        if fw is None:
            return {'known': False, 'key': key, 'fw_list': self.known_firmware_names(device)}
        live = [v for v in fw['versions'] if not self._is_withdrawn(v)]
        main = next((v for v in live if v['status'] == 'recommended'), None)
        others = [v for v in live if v is not main and v['status'] in ('test', 'old')]
        return {'known': True, 'key': key, 'fw_name': fw['name'],
                'main': self._offer(main, True) if main else None,
                'others': [self._offer(v, False) for v in others]}

    def maintenance_entry(self, device, incremental):
        """The entry that runs status, end, remove, boot-off and usb-off on these goggles: the firmware's recommended
        menu-cli/1 version (contract). None: the cached package that made the install does it (stage 3)."""
        g = self.for_goggles(device, incremental)
        return g['main'] if g['known'] and g['main'] is not None and g['main']['protocol_ok'] else None

    def installed_withdrawn(self, device, incremental, installed_sha256):
        """For goggles whose installed package `installed_sha256` is withdrawn: the reason, the entry that removes
        it (maintenance_entry, None = the cached installing package) and the version to install after. None when
        that package is not withdrawn."""
        fw = (self.channel or {}).get('firmwares', {}).get('%s/%s' % (device, incremental))
        if fw is None:
            return None
        mine = next((v for v in fw['versions'] if v['zip_sha256'] == installed_sha256), None)
        if installed_sha256 not in self.withdrawn and (mine is None or mine['status'] != 'withdrawn'):
            return None
        main = self.for_goggles(device, incremental)['main']
        return {'reason': mine['reason'] if mine else '', 'remover': self.maintenance_entry(device, incremental),
                'next_version': main['version'] if main else None}


# -- the store ---------------------------------------------------------------------------------------------------------
def default_dir():
    root = os.environ.get('LOCALAPPDATA') or str(Path.home())
    return Path(root) / 'ShramkoGogglesLink' / 'analog' / 'channel'


def _write_atomic(path, data):
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class ChannelStore:
    """The channel cache of this PC: the last good file and signature, the highest serial with the sha256 of its
    bytes and the time of its last online validation, and the sticky withdrawn set."""

    def __init__(self, base_dir=None, *, keys=None, urlopen=None, clock=None, builtin_path=BUILTIN_COPY,
                 ggl_version=None):
        self.dir = Path(base_dir) if base_dir is not None else default_dir()
        self.keys = TRUSTED_KEYS if keys is None else keys
        self._urlopen = urlopen or urllib.request.urlopen
        self._clock = clock or time.time
        self._builtin_path = builtin_path
        self._ggl_version = ggl_version
        self.errors = []                # [(host, why)] of the last refresh, for the log and the report

    # files
    @property
    def _json(self):
        return self.dir / 'analog-channel.json'

    @property
    def _sig(self):
        return self.dir / 'analog-channel.json.sig'

    @property
    def _state_path(self):
        return self.dir / 'channel-state.json'

    @property
    def _withdrawn_path(self):
        return self.dir / 'withdrawn.json'

    def _read_json_file(self, path):
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None

    def state(self):
        st = self._read_json_file(self._state_path)
        return st if isinstance(st, dict) else {}

    def withdrawn(self):
        doc = self._read_json_file(self._withdrawn_path)
        shas = doc.get('sha256') if isinstance(doc, dict) else None
        return frozenset(s for s in (shas or []) if isinstance(s, str) and _SHA256.match(s))

    def _builtin(self):
        """(channel, sha256 of its bytes) of the copy built into this release, or (None, None)."""
        if self._builtin_path is None:
            return None, None
        try:
            data = Path(self._builtin_path).read_bytes()
            return validate(parse_strict(data), None), hashlib.sha256(data).hexdigest()
        except (OSError, ChannelError):
            return None, None

    def _serial_seen(self):
        """(highest serial seen, sha256 of those bytes): this PC's store, never below the built-in copy's serial
        (the floor of a fresh install, so a replayed old channel cannot bring back what it withdrew)."""
        st = self.state()
        b, b_sha = self._builtin()
        mine = _int(st.get('serial')) and st.get('contract') == CONTRACT      # the serial is kept per contract
        own = (st['serial'], st.get('sha256')) if mine else (0, None)
        floor = (b['serial'], b_sha) if b else (0, None)
        return max(own, floor, key=lambda p: p[0])

    def stored_serial(self):
        return self._serial_seen()[0]

    def _view(self, source, channel, problem, validated_at=0.0):
        return ChannelView(source, channel, problem, validated_at, self._clock(), self.withdrawn(), self._ggl_version)

    # reading
    def _fetch(self, url):
        with self._urlopen(url, timeout=FETCH_TIMEOUT_S) as r:
            data = r.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise ChannelError('size')
        return data

    def refresh(self):
        """Fetch the channel (raw, else jsDelivr) and keep it if it passes every check; else the cache."""
        self.errors = []
        kinds = []
        for host, url in CHANNEL_URLS:
            try:
                data = self._fetch(url)
                sig = self._fetch(url + '.sig')
            except ChannelError as e:
                self.errors.append((host, e.why))
                kinds.append('check_failed')
                continue
            except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as e:
                # HTTPError is a URLError; timeouts and resets are OSError; a cut answer is an HTTPException
                self.errors.append((host, 'network: %s' % type(e).__name__))
                kinds.append('offline')
                continue
            try:
                channel = self._accept(data, sig)
            except ChannelError as e:
                self.errors.append((host, e.why))
                kinds.append('contract_newer' if e.why == 'contract_newer' else 'check_failed')
                continue
            return self._view('online', channel, None, self.state().get('validated_at', 0))
        problem = ('contract_newer' if 'contract_newer' in kinds
                   else 'check_failed' if 'check_failed' in kinds else 'offline')
        return self.cached(problem)

    def _accept(self, data, sig):
        channel = check_bytes(data, sig, self.keys)
        sha = hashlib.sha256(bytes(data)).hexdigest()
        stored, stored_sha = self._serial_seen()
        if channel['serial'] < stored:
            raise ChannelError('serial', 'serial %d is lower than %d seen before' % (channel['serial'], stored))
        if channel['serial'] == stored and stored_sha != sha:
            raise ChannelError('serial', 'serial %d was seen before with other bytes' % stored)
        # every check passed: now the sticky set, the cache and the serial
        self.dir.mkdir(parents=True, exist_ok=True)
        gone = {v['zip_sha256'] for fw in channel['firmwares'].values() for v in fw['versions']
                if v['status'] == 'withdrawn'}
        if not gone <= self.withdrawn():
            _write_atomic(self._withdrawn_path, json.dumps(
                {'sha256': sorted(self.withdrawn() | gone)}, indent=1).encode('ascii'))
        _write_atomic(self._json, bytes(data))
        _write_atomic(self._sig, bytes(sig))
        _write_atomic(self._state_path, json.dumps(
            {'serial': channel['serial'], 'sha256': sha, 'validated_at': self._clock(),
             'contract': channel['contract']}, indent=1).encode('ascii'))
        return channel

    def cached(self, problem=None):
        """The last good channel from disk (checked again), else the built-in copy (texts only), else nothing."""
        try:
            data, sig = self._json.read_bytes(), self._sig.read_bytes()
            channel = check_bytes(data, sig, self.keys)
            st = self.state()
            fresh = st.get('validated_at', 0) if st.get('sha256') == hashlib.sha256(data).hexdigest() else 0
            return self._view('cache', channel, problem, fresh)
        except (OSError, ChannelError):
            pass
        b, _sha = self._builtin()
        if b is not None:
            return self._view('builtin', b, problem or 'offline')
        return self._view(None, None, problem or 'offline')
