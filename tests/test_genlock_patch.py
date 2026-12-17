"""Display sync (genlock) stays off the shipped receivers, and its logic keeps its limits (simulated panel)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

MODS = Path(__file__).resolve().parent.parent / "goggles-mods"
GENLOCK = MODS / "patches-genlock"
PATCH = GENLOCK / "0002-eyepiece-display-sync-genlock-off-unless-EYEPIECE_GENLOCK-1.patch"


def _added_file(name):
    """The lines of a file the patch creates."""
    out, inside = [], False
    for line in PATCH.read_text(encoding="utf-8").split("\n"):
        if line.startswith("diff --git "):
            inside = line.endswith("/" + name)
        elif inside and line.startswith("+") and not line.startswith("+++ "):
            out.append(line[1:])
    assert out, name
    return "\n".join(out) + "\n"


def test_genlock_is_only_in_its_own_folder():
    assert [p.name for p in GENLOCK.glob("*.patch")] == [PATCH.name]
    for folder in (MODS / "patches" / "natartos-f51ba1d-fixes", MODS / "patches-n3"):
        assert not [p.name for p in folder.glob("*.patch") if "genlock" in p.name]
    for binary in (MODS / "dist" / "eyepiece_bridge", MODS / "dist-n3" / "eyepiece_bridge"):
        assert b"EYEPIECE_GENLOCK" not in binary.read_bytes(), binary


def test_build_script_has_a_separate_genlock_path():
    script = (MODS / "build.sh").read_text(encoding="utf-8")
    assert "patches-genlock" in script
    assert "dist-genlock" in script


def test_genlock_logic_on_a_simulated_panel(tmp_path):
    cc = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
    if not cc or sys.platform == "win32":
        pytest.skip("needs a POSIX C compiler")
    (tmp_path / "genlock.inc").write_text(_added_file("genlock.inc"), encoding="utf-8")
    exe = tmp_path / "test_genlock"
    subprocess.run([cc, "-O1", "-Wall", "-I", str(tmp_path), str(GENLOCK / "test_genlock.c"),
                    "-o", str(exe), "-lm", "-lpthread"], check=True)
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr[-4000:]
    assert run.stdout.endswith("ok\n")
