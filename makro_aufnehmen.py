"""Nimmt ein Browser-Makro fuer das Werkzeug site_macro auf und baut daraus das fertige Skript (Wunsch ABI 2026-12-20: ohne Programmieren).

    ./venv/bin/python makro_aufnehmen.py <name> <https-Adresse>      (auf einem Rechner mit Bildschirm, am Pi: im Desktop ueber Guacamole)

1. Fenster: nur anmelden, dann schliessen. Gespeichert wird nur die Anmeldung (macros/<name>.json), getippte Passwoerter nie.
2. Fenster: einen Auftrag von Hand durchklicken. Ins Textfeld genau HYPERSTEAD schreiben (dort steht spaeter der Text des Agenten), starten,
   warten, herunterladen, Fenster schliessen. Daraus entsteht macros/<name>.py."""
import ast
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

MARK = "HYPERSTEAD"
DIR = Path(__file__).resolve().parent / "macros"

KOPF = '''"""Aufgenommen mit makro_aufnehmen.py. Neu aufnehmen, wenn die Seite sich aendert."""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

PROMPT, OUT, STORAGE = os.environ["PCL_PROMPT"], Path(os.environ["PCL_OUTPUT"]), os.environ["PCL_STORAGE"]
WAIT_MIN = 50  # so lange darf die Seite rechnen (weniger als PCL_MACRO_TIMEOUT, damit bei Fehlern ein Bildschirmfoto entsteht)


def save(d):
    OUT.mkdir(parents=True, exist_ok=True)
    d.save_as(OUT / Path(d.suggested_filename or "download.mp4").name)


with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True, executable_path=os.environ.get("PCL_BROWSER_PATH") or None)
    context = browser.new_context(storage_state=STORAGE if Path(STORAGE).exists() else None, accept_downloads=True,
                                  viewport={"width": 1440, "height": 900})
    context.set_default_timeout(60_000)
    page = context.new_page()
    try:
'''
FUSS = '''        context.storage_state(path=STORAGE)  # verlaengerte Anmeldung merken
        os.chmod(STORAGE, 0o600)
        print("done")
    except Exception:
        page.screenshot(path=str(OUT / "error-screen.png"))
        raise
    finally:
        browser.close()
'''


def umbauen(code):
    """Aufnahme von playwright codegen (python) -> fertiges Makro. Wirft ValueError mit einer verstaendlichen Meldung."""
    try:
        run = next(n for n in ast.parse(code).body if isinstance(n, ast.FunctionDef) and n.name == "run")
    except (SyntaxError, StopIteration):
        raise ValueError("The recording is empty or not readable. Please record again.")
    out, prompt_seen, saved = [], False, False
    for st in run.body:
        src = ast.unparse(st)
        if re.match(r"(browser|context)\b", src) or src == "page = context.new_page()" or src == "page.close()" or re.match(r"page\d*\.close\(\)", src):
            continue
        for n in ast.walk(st):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and MARK in n.value:
                prompt_seen = True
        new = ast.unparse(_Prompt().visit(st))
        out += new.split("\n")
        m = re.match(r"(download\d*) = download\d*_info\.value$", src)
        if m:
            out.append(f"save({m.group(1)})")
            saved = True
        if MARK in src and (".fill(" in src or ".type(" in src or "press_sequentially(" in src):  # ab hier arbeitet die Seite: lange warten duerfen
            out.append("context.set_default_timeout(WAIT_MIN * 60_000)")
    if not prompt_seen:
        raise ValueError(f"The word {MARK} was not typed in the recording. Record again and write exactly {MARK} into the text field.")
    if not saved:
        raise ValueError("No download in the recording. Record again and click the download button before closing the window.")
    text = KOPF + "\n".join("        " + z for z in out) + "\n" + FUSS
    compile(text, "macro", "exec")
    return text


class _Prompt(ast.NodeTransformer):
    """"HYPERSTEAD" nur in Eingaben durch PROMPT ersetzen, Klicks auf Elemente mit diesem Text bleiben lesbar (has_text=PROMPT)."""

    def visit_Constant(self, n):
        return ast.Name("PROMPT", ast.Load()) if n.value == MARK else n


def _codegen(url, *args):
    subprocess.run([sys.executable, "-m", "playwright", "codegen", "--target", "python", *args, url], check=False)


def main(argv):
    if len(argv) != 2 or not re.fullmatch(r"[a-z0-9_-]{2,30}", argv[0]) or argv[0].startswith("vorlage"):
        raise SystemExit("Usage: python makro_aufnehmen.py <name: a-z 0-9 -> <https address>")
    name, url = argv
    if urlparse(url).scheme != "https" or not urlparse(url).hostname:
        raise SystemExit("The address must start with https://")
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        raise SystemExit("No screen found. Run this in a terminal on the desktop (Guacamole), not over SSH.")
    DIR.mkdir(exist_ok=True)
    state, script = DIR / f"{name}.json", DIR / f"{name}.py"
    if script.exists() and input(f"{script.name} exists. Record again and replace it? (y/n) ").strip().lower() not in ("y", "j"):
        return
    with tempfile.TemporaryDirectory() as tmp:
        print("STEP 1 of 2: sign in to the site, then close the browser window. (What you type here is not kept, only the sign-in.)")
        _codegen(url, "--save-storage", str(state), *(["--load-storage", str(state)] if state.exists() else []), "-o", str(Path(tmp) / "login.py"))
        if not state.exists():
            raise SystemExit("The sign-in was not saved. Please try again.")
        os.chmod(state, 0o600)
        print(f"STEP 2 of 2: do one order by hand. Type exactly {MARK} into the text field, start, wait, download, then close the window.")
        rec = Path(tmp) / "rec.py"
        _codegen(url, "--load-storage", str(state), "-o", str(rec))
        try:
            script.write_text(umbauen(rec.read_text(encoding="utf-8") if rec.exists() else ""), encoding="utf-8")
        except ValueError as e:
            raise SystemExit(f"NOT SAVED: {e}")
    print(f"Saved: {script}. Agents with the right 'media' can use it right away: site_macro, site \"{name}\" (needs PCL_MACROS=1 in .env).")


if __name__ == "__main__":
    main(sys.argv[1:])
