"""env_sync.py: fehlende .env-Schluessel aus der Vorlage ergaenzen (Wunsch ABI 2026-12-13)."""
import os
import stat

import env_sync as ES

TPL = (
    "# Kopfzeile\n"
    "\n"
    "# Login-Passwort\n"
    "APP_TOKEN=change-me\n"
    "# Port der App\n"
    "PCL_PORT=8787\n"
    "# Weitere Anbieter (optional):\n"
    "# MISTRAL_API_KEY=        # console.mistral.ai\n"
    "# PCL_WORKERS=2   # Worker-Threads\n"
    "PCL_TZ=Europe/Berlin\n"
    "# PCL_TZ=UTC\n"
)


def _run(tmp_path, env_text, *args):
    tpl = tmp_path / "tpl.env"
    tpl.write_text(TPL, encoding="utf-8")
    env = tmp_path / ".env"
    if env_text is not None:
        env.write_text(env_text, encoding="utf-8")
    lines = []
    rc = ES.run(["--env", str(env), "--template", str(tpl), *args], out=lines.append)
    return rc, env, "\n".join(lines)


def test_vorschau_aendert_nichts_und_zeigt_keine_werte(tmp_path):
    rc, env, log = _run(tmp_path, "PCL_PORT=9999\nGEHEIM_WERT=abc\n")
    assert rc == 0
    assert env.read_text(encoding="utf-8") == "PCL_PORT=9999\nGEHEIM_WERT=abc\n"
    assert "APP_TOKEN" in log and "MISTRAL_API_KEY" in log and "PCL_WORKERS" in log and "PCL_TZ" in log
    assert "PCL_PORT" not in log.split("Missing")[1]  # vorhanden -> nicht gemeldet
    for wert in ("change-me", "9999", "abc", "Europe/Berlin", "8787"):
        assert wert not in log
    assert not list(tmp_path.glob(".env.bak-*"))


def test_write_ergaenzt_nur_fehlendes_mit_sicherung(tmp_path):
    alt = "PCL_PORT=9999\n# PCL_WORKERS=4\nEIGEN=1\n"
    rc, env, log = _run(tmp_path, alt, "--write")
    assert rc == 0
    neu = env.read_text(encoding="utf-8")
    assert neu.startswith(alt)  # vorhandene Zeilen unveraendert
    zus = neu[len(alt):].splitlines()
    assert "APP_TOKEN=" in zus  # Geheimnis ohne Wert, auch wenn die Vorlage einen Platzhalter hat
    assert not any("change-me" in z for z in zus)
    assert "# MISTRAL_API_KEY=" in zus  # optionale Zeile bleibt auskommentiert
    assert "PCL_TZ=Europe/Berlin" in zus  # aktive Fassung gewinnt bei Doppel
    assert not any("PCL_WORKERS" in z for z in zus)  # auskommentiert vorhanden = vorhanden
    assert not any(z.startswith("PCL_PORT") for z in zus)
    assert "# Login-Passwort" in zus and "# Port der App" not in zus
    baks = list(tmp_path.glob(".env.bak-*"))
    assert len(baks) == 1 and baks[0].read_text(encoding="utf-8") == alt
    if os.name == "posix":
        assert stat.S_IMODE(baks[0].stat().st_mode) == 0o600
    # zweiter Lauf: nichts mehr zu tun, keine neue Sicherung
    rc, env, log = _run(tmp_path, None, "--write")
    assert "Nothing missing" in log and env.read_text(encoding="utf-8") == neu
    assert len(list(tmp_path.glob(".env.bak-*"))) == 1


def test_crlf_und_fehlender_zeilenumbruch(tmp_path):
    rc, env, _ = _run(tmp_path, "PCL_PORT=1\r\nX=2", "--write")
    t = env.read_bytes().decode("utf-8")
    assert t.startswith("PCL_PORT=1\r\nX=2\r\n")
    assert "\r\nAPP_TOKEN=\r\n" in t and "\n" not in t.replace("\r\n", "")


def test_neue_env_wird_angelegt(tmp_path):
    rc, env, log = _run(tmp_path, None, "--write")
    assert rc == 0 and env.exists() and "Backup" not in log
    assert "APP_TOKEN=" in env.read_text(encoding="utf-8").splitlines()
    if os.name == "posix":
        assert stat.S_IMODE(env.stat().st_mode) == 0o600


def test_auto_waehlt_cloud_vorlage(tmp_path):
    env = tmp_path / ".env"
    env.write_text("PCL_SECRET_KEY=x\nPCL_TRIAL_DAYS=30\nPCL_MAIL_HOST=\n", encoding="utf-8")
    assert ES.pick_template(env.read_text(encoding="utf-8")) == "cloud"
    assert ES.pick_template("ANTHROPIC_API_KEY=\nOPENAI_API_KEY=\nGROQ_API_KEY=\n") == "local"


def test_echte_vorlagen_lesbar():
    for p in ES.TEMPLATES.values():
        names = [e["name"] for e in ES.parse_template(ES.read_text(p))]
        assert len(names) == len(set(names)) and len(names) > 20
