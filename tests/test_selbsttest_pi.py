"""Selbsttest auf dem Pi (ABI 2026-12-20): Sandbox-Ergebnis richtig lesen, cargo in ~/.cargo/bin finden."""
import os

import rust_builder as R
import selftest as S
import win_pfade


def test_run_ok_liest_englische_kopfzeile():
    r = "Python: exit code 0, 0.3 s\n--- Output ---\n42"
    assert S.run_ok(r, "42")
    assert S.run_ok("Python: Exit-Code 0, 0.3 s\n--- Output ---\n42", "42")


def test_run_ok_erkennt_fehler():
    assert not S.run_ok("Python: exit code 1, 0.1 s\n--- Output ---\n42", "42")
    assert not S.run_ok("Python: exit code 0, 0.1 s\n--- Output ---\n41", "42")
    assert not S.run_ok("Python: exit code 0, 0.1 s\n--- Output ---\nbwrap: setting up uid map: Permission denied", "42")
    assert not S.run_ok("", "42")


def test_linux_haengt_cargo_bin_an(tmp_path):
    (tmp_path / ".cargo" / "bin").mkdir(parents=True)
    (tmp_path / ".local" / "bin").mkdir(parents=True)
    env = {"PATH": "/usr/bin", "HOME": str(tmp_path)}
    neu = win_pfade.erweitern(env, windows=False)
    assert neu == [str(tmp_path / ".cargo" / "bin"), str(tmp_path / ".local" / "bin")]
    assert env["PATH"].split(os.pathsep)[0] == "/usr/bin"
    assert win_pfade.erweitern(env, windows=False) == []  # kein doppelter Eintrag


def test_linux_ohne_ordner_aendert_nichts(tmp_path):
    env = {"PATH": "/usr/bin", "HOME": str(tmp_path)}
    assert win_pfade.erweitern(env, windows=False) == []
    assert env["PATH"] == "/usr/bin"


def test_falscher_cargo_pfad_sucht_weiter(tmp_path, monkeypatch):
    cb = tmp_path / ".cargo" / "bin"
    cb.mkdir(parents=True)
    (cb / "cargo").write_text("#!/bin/sh\n")
    monkeypatch.setenv("PCL_CARGO_PATH", "/home/pi/.cargo/bin/cargo-gibt-es-nicht")
    monkeypatch.setenv("CARGO_HOME", str(tmp_path / ".cargo"))
    monkeypatch.setattr(R.shutil, "which", lambda *a, **k: None)
    assert R.cargo_path() == str(cb / "cargo")
