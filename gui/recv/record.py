"""Recording by copy: the received H.264 goes to a raw .h264 file as it arrives (a crash loses nothing written),
and on stop it is put into an .mp4 without re-encoding (`ffmpeg -r <measured fps> -i x.h264 -c copy x.mp4`).
The .h264 stays only when that remux fails or no ffmpeg is there.

Part of Shramko Goggles Link (AGPL-3.0-or-later).
"""
import os
import subprocess
from datetime import datetime
from pathlib import Path

from gui.recv import h264

#: With no video unit for this long the time is not counted into the picture rate.
GAP_SECONDS = 3.0

#: The longest a remux may take before it is given up (the .h264 stays).
REMUX_TIMEOUT_S = 900


def default_folder():
    """The user's Videos folder (the Windows known folder, also when moved) / Shramko Goggles Link."""
    videos = None
    if os.name == 'nt':
        try:
            import ctypes
            import uuid
            from ctypes import wintypes

            class GUID(ctypes.Structure):
                _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD), ('Data3', wintypes.WORD),
                            ('Data4', ctypes.c_ubyte * 8)]
            raw = uuid.UUID('{18989B1D-99B5-455B-841C-AB7C74E4DDFC}').bytes_le      # FOLDERID_Videos
            guid = GUID.from_buffer_copy(raw)
            out = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(out)) == 0:
                videos = out.value
            ctypes.windll.ole32.CoTaskMemFree(out)
        except Exception:  # noqa: BLE001 - the fallback below
            videos = None
    if not videos:
        videos = os.path.join(os.path.expanduser('~'), 'Videos')
    return os.path.join(videos, 'Shramko Goggles Link')


def new_path(folder, now=None):
    """A new goggles-YYYYMMDD-HHMMSS.h264 in `folder` whose .h264 and .mp4 names are both free."""
    stamp = (now or datetime.now()).strftime('%Y%m%d-%H%M%S')
    folder = Path(folder)
    for n in range(1, 1000):
        stem = 'goggles-%s' % stamp if n == 1 else 'goggles-%s-%d' % (stamp, n)
        if not (folder / (stem + '.h264')).exists() and not (folder / (stem + '.mp4')).exists():
            return folder / (stem + '.h264')
    raise OSError('no free file name in %s' % folder)


def remux_command(ffmpeg, source, target, fps):
    """ffmpeg [-r fps] -i x.h264 -c copy x.mp4 (never over an existing file)."""
    rate = ['-r', '%.3f' % fps] if fps else []
    return [ffmpeg, '-hide_banner', '-loglevel', 'error', '-nostdin', '-n',
            *rate, '-f', 'h264', '-i', str(source), '-map', '0:v:0', '-c', 'copy', str(target)]


class Recording:
    """One recording. Writing starts at the first unit with an SPS, so the file opens in any player."""

    def __init__(self, folder, now=None):
        Path(folder).mkdir(parents=True, exist_ok=True)
        self.path = new_path(folder, now)
        self._file = self.path.open('xb')
        self.bytes = self.units = self.pictures = 0
        self.seconds = 0.0
        self._last = None
        self.started = False

    def write(self, unit, now):
        """Write one unit (OSError when the disk refuses it: the caller ends this recording)."""
        if not self.started:
            if not h264.has_sps(unit):
                return
            self.started = True
        self._file.write(unit)
        self.bytes += len(unit)
        self.units += 1
        self.pictures += h264.pictures(unit)
        if self._last is not None and now - self._last < GAP_SECONDS:
            self.seconds += now - self._last
        self._last = now

    def rate(self):
        """Pictures a second while video arrived, or None when too short to tell."""
        if self.pictures < 2 or self.seconds < 0.5:
            return None
        return (self.pictures - 1) / self.seconds

    def close(self):
        if self._file is not None:
            try:
                self._file.close()
            except OSError:
                pass
            self._file = None

    def finish(self, ffmpeg, fps=None, run=subprocess.run):
        """Close and remux. -> (result, file, detail): result 'saved' (file = the .mp4, or the .h264 without
        ffmpeg), 'failed' (the .h264 kept, detail says why) or 'empty' (nothing came, the file is removed)."""
        self.close()
        if not self.units:
            try:
                self.path.unlink()
            except OSError:
                pass
            return 'empty', '', ''
        if not ffmpeg:
            return 'saved', str(self.path), 'ffmpeg was not found, so the file stays raw H.264'
        target = self.path.with_suffix('.mp4')
        fps = self.rate() or fps
        try:
            done = run(remux_command(ffmpeg, self.path, target, fps), stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=REMUX_TIMEOUT_S)
            code, err = done.returncode, (done.stderr or b'').decode('utf-8', 'replace').strip()
        except (OSError, subprocess.SubprocessError) as error:
            code, err = None, str(error)
        if code == 0 and target.is_file() and target.stat().st_size > 0:
            try:
                self.path.unlink()
            except OSError:
                pass
            return 'saved', str(target), ''
        if target.is_file() and code != 0:
            try:
                target.unlink()             # a half-written MP4 is no recording; the .h264 has everything
            except OSError:
                pass
        why = err.splitlines()[-1] if err else 'ffmpeg exit code %s' % code
        return 'failed', str(self.path), 'the MP4 could not be made (%s); the raw H.264 file is kept' % why
