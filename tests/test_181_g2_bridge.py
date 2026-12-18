"""Lane 181-g2: a Goggles 2 (ZV900) runs goggles-bridge f153064 as its own users run it on Goggles 2 (upstream
issues #27 + #32, #52, #53): its default capture and its encoder command unchanged; Integra keeps the 1.6.1 tuning.
An FFmpeg named in GOGGLES_FFMPEG comes before the bundled one (goggles-bridge 0.3.1, #54). No goggles, no adb."""
import subprocess
import sys
import types
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'orchestrator'))

import bridge_goggles2 as bridge  # noqa: E402
from test_bridge_161_f1 import FLAG, OLD, Link, dev, fake_up, new_of  # noqa: E402


def test_goggles2_gets_goggles_bridges_own_command_integra_keeps_ours():
    assert bridge.model_mode('new', 'ZV900', {}) == '160'
    assert bridge.model_mode('new', 'ZV901', {}) == 'new'
    assert bridge.model_mode('new', None, {}) == 'new'
    # the owner's explicit test switch still decides
    assert bridge.model_mode('new', 'ZV900', {'SHRAMKO_BRIDGE_ENC': 'new'}) == 'new'


def test_make_settings_leaves_the_capture_to_goggles_bridge_for_goggles2():
    built = []
    up = types.SimpleNamespace(engine=types.SimpleNamespace(
        BridgeSettings=lambda dll, ffmpeg, **kw: built.append(kw) or types.SimpleNamespace(**kw)))
    bridge.make_settings(up, dict(fps=None, capture=None, upstream_capture=True), 'x.dll', 'ffmpeg.exe')
    bridge.make_settings(up, dict(fps=None, capture=None), 'x.dll', 'ffmpeg.exe')
    bridge.make_settings(up, dict(fps=None, capture='gfxcapture', upstream_capture=False), 'x.dll', 'ffmpeg.exe')
    assert built == [{}, {'capture': 'ddagrab'}, {'capture': 'gfxcapture'}]


def test_the_spare_of_goggles_bridges_gfxcapture_is_ddagrab():
    up = types.SimpleNamespace(engine=types.SimpleNamespace(
        BridgeSettings=lambda dll, ffmpeg, **kw: types.SimpleNamespace(**kw)))
    own = types.SimpleNamespace(capture='gfxcapture', encoder='nvenc')
    spares = bridge.prewarm_spares(up, dict(capture=None, upstream_capture=True), 'x.dll', 'f', own, True)
    assert [s.capture for s in spares] == ['ddagrab']
    own = types.SimpleNamespace(capture='ddagrab', encoder='nvenc')     # Integra: unchanged
    spares = bridge.prewarm_spares(up, dict(capture=None), 'x.dll', 'f', own, True)
    assert [s.capture for s in spares] == ['gfxcapture']


def test_goggles_ffmpeg_comes_before_the_bundled_one(tmp_path, monkeypatch):
    bundled, own = tmp_path / 'bundled.exe', tmp_path / 'ffmpeg81.exe'
    bundled.write_bytes(b'')
    own.write_bytes(b'')
    monkeypatch.setattr(bridge._paths, 'bundled_exe', lambda name: str(bundled))
    monkeypatch.delenv('SHRAMKO_FFMPEG', raising=False)
    monkeypatch.setenv('GOGGLES_FFMPEG', str(own))
    assert bridge.find_ffmpeg() == str(own)
    monkeypatch.delenv('GOGGLES_FFMPEG')
    assert bridge.find_ffmpeg() == str(bundled)
    monkeypatch.setenv('SHRAMKO_FFMPEG', str(own))          # the build's variable does not beat the bundle
    assert bridge.find_ffmpeg() == str(bundled)


def run_model(tmp_path, monkeypatch, identity, env=None):
    for k in ('SHRAMKO_BRIDGE_ENC', 'SHRAMKO_BRIDGE_F1'):
        monkeypatch.delenv(k, raising=False)
    for k, v in (env or {}).items():
        monkeypatch.setenv(k, v)
    built, started, logged = [], [], []

    def run(engine):
        engine.kw['process_factory'](up.engine.encoder_command(engine.settings), stdout=subprocess.PIPE)
    up = fake_up(run, built)
    bridge.run_bridge(dev(), [FLAG], lambda t='': None, logged.append, log_dir=tmp_path, up=up,
                      transport=lambda dll: Link(identity), identity_first=True, goggles2_consent=True,
                      process_factory=lambda cmd, **kw: started.append(cmd),
                      console_close=lambda on_close: (lambda: None))
    return started, logged, [kw for kw in built if 'BridgeEngine' not in str(kw) and 'stop_event' not in kw]


def test_a_goggles2_session_starts_goggles_bridges_command_unchanged(tmp_path, monkeypatch):
    started, logged, settings_kw = run_model(tmp_path, monkeypatch, b'E3T ZV900 AC')
    assert started == [OLD]
    assert settings_kw and all('capture' not in kw for kw in settings_kw)
    assert any("Goggles 2 (ZV900): goggles-bridge's own" in t for t in logged)


@pytest.mark.parametrize('identity', [b'E3T ZV901 AC'])
def test_an_integra_session_keeps_the_1_6_1_command(tmp_path, monkeypatch, identity):
    started, logged, settings_kw = run_model(tmp_path, monkeypatch, identity)
    assert started == [new_of(OLD)]
    assert settings_kw and all(kw.get('capture') == 'ddagrab' for kw in settings_kw)
    assert not any('lane 181-g2' in t for t in logged)
