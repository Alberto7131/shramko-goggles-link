"""B-081, review of 595c72f0 #5: the adb of another (older) Goggles Link build still running is not a foreign adb.

Its adb.exe sits at the root of a PyInstaller folder _MEI<digits> beside ours, or in our work folder
%LOCALAPPDATA%\\ShramkoGogglesLink; it must not bring the mirroring-programs sentence. A mirroring program's adb and an
adb in a _MEI folder elsewhere still count as foreign. Fakes only: no adb, no goggles.
"""
import pytest

import shramko_goggles_link as sl
import winpnp

TEMP = 'C:\\Users\\Synth\\AppData\\Local\\Temp\\'
OURS = TEMP + '_MEI41234\\adb.exe'


class Adb:
    adb = OURS


@pytest.mark.parametrize('other, foreign', [
    (TEMP + '_MEI98765\\adb.exe', False),                                   # an older build, unpacked beside ours
    ('C:\\Users\\Synth\\AppData\\Local\\ShramkoGogglesLink\\tools\\adb.exe', False),     # our work folder
    ('C:\\Program Files\\SuperDisplay\\adb.exe', True),                     # a mirroring program's own adb
    ('D:\\Other\\_MEI55555\\adb.exe', True),                                # another PyInstaller program elsewhere
    (TEMP + '_MEI98765\\tools\\adb.exe', True),                             # not at the root of that folder
])
def test_an_older_goggles_link_adb_is_ours(monkeypatch, other, foreign):
    monkeypatch.setenv('LOCALAPPDATA', 'C:\\Users\\Synth\\AppData\\Local')
    monkeypatch.setattr(sl, 'log_only', lambda *a, **k: None)
    monkeypatch.setattr(winpnp, '_processes', lambda: [(7, 'adb.exe'), (9, 'adb.exe')])
    monkeypatch.setattr(winpnp, '_process_path', lambda pid: {7: OURS, 9: other}[pid])
    monkeypatch.setattr('shutil.which', lambda p: None)          # other_adb_running: `ours` is the path as given
    assert sl.other_adb_running(Adb(), winpnp) is foreign
