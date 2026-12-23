"""Gemeinsame Testumgebung: eigene Datenbank und eigener Arbeitsordner, Anbieter 'mock' (ohne Internet, ohne Keys)."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

_TMP = tempfile.mkdtemp(prefix="pcl-test-")


def _hermetic_env():
    """Host-Umgebung und .env duerfen die Tests nicht beeinflussen: Bild-/Claude-Einstellungen und Konnektoren raus."""
    for k in list(os.environ):
        if k.startswith(("IMAGE_", "CLAUDE", "PCL_CANVA_")) or k in ("PCL_TOKENS_DIR", "PCL_CLAUDE_MCP", "PCL_CLAUDE_CONNECTORS"):
            del os.environ[k]
        elif not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):  # kaputte Namen (Kommentarzeile aus .env.example ohne '#') sind nie echt
            del os.environ[k]
    os.environ["PCL_TOKENS_DIR"] = f"{_TMP}/tokens"  # Temp-Ordner statt echtem tokens/ (setdefault in load_env laesst ihn stehen)


_hermetic_env()
os.environ.update(PCL_DB=f"{_TMP}/test.db", PCL_WORKSPACE=f"{_TMP}/ws", PCL_WORKERS="3", PCL_SELF_CHECKS="0", PCL_TRANSLATE="0",
                  APP_TOKEN="", TELEGRAM_BOT_TOKEN="", PCL_LLM_RETRIES="0")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as A  # noqa: E402

_hermetic_env()  # load_env() hat beim Import evtl. IMAGE_*/CLAUDE* aus einer .env gesetzt: wieder entfernen (werden zur Laufzeit gelesen)

A.tools.canva_bruecke.RUN = None  # Tests starten nie die echte Claude-CLI fuer Canva
A.init_db()
TABLES = ("tasks", "agents", "projects", "approvals", "goals", "llm_calls", "usage", "settings", "schedules", "chats", "audit",
          "connections", "firm_links", "skills", "skill_agents")


@pytest.fixture(autouse=True)
def fresh():
    for t in TABLES:
        A.ex(f"DELETE FROM {t}")
    yield


@pytest.fixture
def client():
    A.app.testing = True
    c = A.app.test_client()
    c.environ_base["HTTP_X_PCL"] = "1"
    return c


def make_project(name="Testfirma"):
    pid = A.ex("INSERT INTO projects(name,goal,created) VALUES(?,?,0)", (name, "Testziel"))
    A.assign_folder(pid, name)
    return pid


def make_agent(pid, name, parent=None, provider="mock", **perms):
    p = dict(A.DEFAULT_PERMS, **perms)
    return A.ex("INSERT INTO agents(project_id,name,role,provider,parent_id,perms,created) VALUES(?,?,?,?,?,?,0)",
                (pid, name, name, provider, parent, json.dumps(p)))


def make_task(pid, aid, title="Auftrag", status="queued", goal_id=0):
    return A.ex("INSERT INTO tasks(project_id,agent_id,title,status,created,updated,goal_id) VALUES(?,?,?,?,0,0,?)",
                (pid, aid, title, status, goal_id))


def drain(limit=60):
    """Arbeitet die Warteschlange synchron ab (wie die Worker, nur ohne Threads)."""
    for _ in range(limit):
        tid = A.claim_next()
        if not tid:
            return
        A.run_claimed(tid)


def task(tid):
    return A.q1("SELECT * FROM tasks WHERE id=?", (tid,))


class Echo:
    """Kleiner HTTP-Server fuer Verbindungs-Tests: merkt sich jede Anfrage und antwortet mit JSON."""

    def __init__(self):
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        self.hits = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def _do(self):
                n = int(self.headers.get("Content-Length") or 0)
                outer.hits.append({"method": self.command, "path": self.path, "headers": dict(self.headers),
                                   "body": self.rfile.read(n).decode() if n else ""})
                out = json.dumps({"ok": True, "kunde": "angelegt"}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
            do_GET = do_POST = do_PUT = _do

            def log_message(self, *a):
                pass
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}/hook"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()


@pytest.fixture
def echo():
    e = Echo()
    yield e
    e.close()
