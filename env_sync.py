#!/usr/bin/env python3
"""Ergaenzt fehlende Schluessel in .env aus der Vorlage (Wunsch ABI 2026-12-13).

Aufruf (im Hauptordner, z. B. per SSH):
    python3 env_sync.py            # nur Vorschau, aendert nichts
    python3 env_sync.py --write    # Sicherung .env.bak-<zeit> anlegen, dann fehlende Zeilen anhaengen

Regeln:
- Vorlage ist die Referenz: `.env.example` (lokal/Pi) oder `deploy/cloud/env.example` (Cloud-Server). Ohne `--template`
  waehlt das Skript die Vorlage, deren Schluessel in der .env haeufiger vorkommen.
- Ein Schluessel gilt als vorhanden, wenn er in der .env aktiv ODER auskommentiert (`# NAME=`) steht. Vorhandene Zeilen
  werden nie geaendert, nur neue Zeilen am Ende angehaengt.
- Ergaenzt wird in derselben Form wie in der Vorlage: aktive Zeile bleibt aktiv, auskommentierte bleibt auskommentiert
  (sonst wuerde z. B. docker `env_file` leere Werte als gesetzt weitergeben).
- Geheimnisse (Name enthaelt KEY/TOKEN/SECRET/PASSWORD ...) bekommen nie einen Wert, nur `NAME=` mit Hinweis.
- Ausgabe nennt nur Namen, nie Werte.
"""
import argparse
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATES = {"local": ROOT / ".env.example", "cloud": ROOT / "deploy" / "cloud" / "env.example"}
# aktive Zeile "NAME=..." bzw. auskommentierte "# NAME=..."
ACTIVE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")
COMMENTED = re.compile(r"^\s*#\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=")
SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWHASH|CREDENTIAL|PRIVATE", re.I)
SECRET_NOTE = "# secret: fill in yourself, never commit"


def is_secret(name):
    return bool(SECRET.search(name))


def read_text(path):
    # -sig: Windows-Editoren schreiben teils ein BOM; newline="": CRLF bleibt erhalten (Windows-.env)
    with open(path, encoding="utf-8-sig", newline="") as f:
        return f.read()


def parse_template(text):
    """Liefert Eintraege in Reihenfolge: {name, active, line, notes} (notes = Kommentarzeilen direkt darueber)."""
    entries, seen, notes = [], {}, []
    for raw in text.splitlines():
        line = raw.rstrip()
        m_act, m_com = ACTIVE.match(line), COMMENTED.match(line)
        if m_act and not line.lstrip().startswith("#"):
            name, active = m_act.group(1), True
        elif m_com:
            name, active = m_com.group(1), False
        else:
            if not line.strip():
                notes = []  # Leerzeile beendet einen Kommentarblock
            elif line.lstrip().startswith("#"):
                notes.append(line)
            continue
        e = {"name": name, "active": active, "line": line, "notes": notes}
        notes = []
        if name in seen:
            # doppelt in der Vorlage: aktive Fassung gewinnt
            if active and not entries[seen[name]]["active"]:
                entries[seen[name]] = e
            continue
        seen[name] = len(entries)
        entries.append(e)
    return entries


def env_names(text):
    """Namen in der .env, aktiv oder auskommentiert."""
    names = set()
    for line in text.splitlines():
        m = ACTIVE.match(line) if not line.lstrip().startswith("#") else COMMENTED.match(line)
        if m:
            names.add(m.group(1))
    return names


def safe_lines(e):
    """Zeilen zum Anhaengen. Geheimnisse ohne Wert (auch wenn die Vorlage einen Platzhalter haette); Hinweis in eigener
    Zeile, weil docker `env_file` Kommentare hinter dem Wert nicht ueberall abschneidet."""
    if not is_secret(e["name"]):
        return [e["line"]]
    return [SECRET_NOTE, ("" if e["active"] else "# ") + e["name"] + "="]


def missing(template_text, env_text):
    have = env_names(env_text)
    return [e for e in parse_template(template_text) if e["name"] not in have]


def build_block(entries, template_label, now=None):
    stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(now))
    out = ["", f"# --- Added by env_sync.py on {stamp} from {template_label} (missing keys) ---"]
    for e in entries:
        notes = [n for n in e["notes"] if not ACTIVE.match(n.lstrip("# "))]
        out.extend(notes)
        out.extend(safe_lines(e))
    return out


def pick_template(env_text):
    have = env_names(env_text)
    best, best_n = "local", -1
    for key in ("local", "cloud"):
        p = TEMPLATES[key]
        if not p.exists():
            continue
        n = len(have & {e["name"] for e in parse_template(read_text(p))})
        if n > best_n:
            best, best_n = key, n
    return best


def write_env(env_path, new_text):
    """Atomar schreiben, Rechte der alten Datei behalten (sonst 600)."""
    mode = (env_path.stat().st_mode & 0o777) if env_path.exists() else 0o600
    fd, tmp = tempfile.mkstemp(prefix=".env.tmp-", dir=str(env_path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(new_text)
        os.chmod(tmp, mode)
        os.replace(tmp, env_path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def backup(env_path):
    dst = env_path.with_name(env_path.name + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
    n = 1
    while dst.exists():
        dst = dst.with_name(dst.name.split("~")[0] + f"~{n}")
        n += 1
    shutil.copy2(env_path, dst)
    os.chmod(dst, 0o600)  # enthaelt Geheimnisse
    return dst


def run(argv=None, out=print):
    ap = argparse.ArgumentParser(description="Add keys that are missing in .env from the template. Preview by default.")
    ap.add_argument("--write", action="store_true", help="really change .env (makes a backup first)")
    ap.add_argument("--env", default=str(ROOT / ".env"), help="path of the .env file (default: .env next to this script)")
    ap.add_argument("--template", default="auto",
                    help="auto | local (.env.example) | cloud (deploy/cloud/env.example) | path to a template")
    a = ap.parse_args(argv)

    env_path = Path(a.env)
    env_text = read_text(env_path) if env_path.exists() else ""
    key = a.template if a.template in ("local", "cloud") else (pick_template(env_text) if a.template == "auto" else None)
    tpl_path = TEMPLATES[key] if key else Path(a.template)
    if not tpl_path.exists():
        out(f"ERROR: template not found: {tpl_path}")
        return 2
    label = os.path.relpath(tpl_path, ROOT) if tpl_path.is_relative_to(ROOT) else tpl_path.name
    tpl_text = read_text(tpl_path)

    out(f"Template: {label}")
    out(f".env: {env_path}" + ("" if env_path.exists() else " (does not exist yet, will be created)"))
    miss = missing(tpl_text, env_text)
    if not miss:
        out("Nothing missing. .env already has every key of the template.")
        return 0

    act = [e for e in miss if e["active"]]
    opt = [e for e in miss if not e["active"]]
    out(f"Missing: {len(miss)} key(s) ({len(act)} active, {len(opt)} optional, added as comment)")
    for e in miss:
        kind = "active  " if e["active"] else "optional"
        sec = "  [secret, added empty]" if is_secret(e["name"]) else ""
        out(f"  + {kind} {e['name']}{sec}")

    if not a.write:
        out("")
        out("Preview only, nothing changed. To apply: python3 env_sync.py --write")
        return 0

    nl = "\r\n" if "\r\n" in env_text else "\n"
    block = nl.join(build_block(miss, label)) + nl
    base = env_text if (not env_text or env_text.endswith(("\n", "\r"))) else env_text + nl
    if env_path.exists():
        bak = backup(env_path)
        out(f"Backup: {bak}")
    write_env(env_path, base + (block if base else block.lstrip("\r\n")))
    out(f"Done: {len(miss)} key(s) added to {env_path}. Existing lines are unchanged.")
    if any(is_secret(e["name"]) and e["active"] for e in miss):
        out("NOTE: secret keys were added empty. Fill them in yourself if you need them.")
    return 0


if __name__ == "__main__":
    sys.exit(run())
