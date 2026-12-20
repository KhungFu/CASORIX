"""load_env: Kommentare in .env duerfen nie als Wert enden (E1: '# leer = ...' wurde zum Ordnernamen)."""
import os

import app as A

NAMES = ("A_X", "A_Y", "A_Z", "A_W", "A_Q")


def test_load_env_kommentar_als_wert(tmp_path, monkeypatch):
    for n in NAMES:
        monkeypatch.delenv(n, raising=False)
    (tmp_path / ".env").write_text(
        "A_X=# Kommentar\n"
        "A_Y=wert  # Kommentar\n"
        'A_Z="#kein Kommentar"\n'
        "A_W=plain\n"
        "A_Q=   \n", encoding="utf-8")
    monkeypatch.setattr(A, "BASE", tmp_path)
    try:
        A.load_env()
        assert not os.environ.get("A_X", "").startswith("#")
        assert os.environ.get("A_X", "") == ""
        assert os.environ["A_Y"] == "wert"
        assert os.environ["A_Z"] == "#kein Kommentar"
        assert os.environ["A_W"] == "plain"
        assert os.environ.get("A_Q", "") == ""
    finally:
        for n in NAMES:
            os.environ.pop(n, None)
