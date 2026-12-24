"""CASORIX-Portal (Cloud, Wunsch ABI 2026-11-12): die oeffentliche Seite der Plattform mit Einrichtungsassistent fuer den Betreiber.
Schritt 1: Betreiber-Konto, oeffentliche Adresse, Mailkonto mit Sende- und Empfangstest. Danach folgen Preisseite/Registrierung (Schritt 2),
Verwalter der Kunden-Instanzen (Schritt 4). Eigene Datenbank (PORTAL_DB), getrennt von den Kunden-Instanzen. Start: python portal.py"""
import base64
import json
import hashlib
import hmac
import io
import html
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, Response, abort, jsonify, redirect, request, send_from_directory, g
from werkzeug.exceptions import HTTPException

import design_review as DR
import anbieter as AN  # dieselbe Anbieterliste wie im Agentenfenster der Instanzen
import bewertung as BW
import google_oauth as GO
import designs as DS
import instances as IN
import konten as KO
import plans as PL
import rangliste as RL
import wertung as WT
import auftrag as AU
import auftragsdateien as OF
import steuer as TAX
import portal_mail as PM
import social as SO
import stripe_api as SA

DB = os.environ.get("PORTAL_DB", "/data/portal.db")
SESSION_DAYS = 7
app = Flask(__name__)


@app.get("/static/logo/hyperstead<path:rest>")
def old_logo(rest):
    """Alte Logo-Adressen von vor der Umbenennung in CASORIX (Lesezeichen, noch nicht erneuerte Instanzen und Skripte)."""
    return send_from_directory(Path(__file__).resolve().parent / "static" / "logo", "casorix" + rest)

SMALL_BODY = 1024 * 1024                    # Formulare und Webhooks sind klein
app.config["MAX_CONTENT_LENGTH"] = 52 * 1024 * 1024  # Obergrenze fuer alles (Design-Studio: ZIP bis 50 MB) (auch ohne Content-Length); grosse Koerper nur auf BIG_BODY_PATHS
BIG_BODY_PATHS = (re.compile(r"/account/requests/[0-9]+/(invoice|files)"), re.compile(r"/api/instance-requests/c[0-9]{1,9}/[0-9]+/files"),
                  re.compile(r"/account/designs(/studio|/[0-9]+/resubmit)?"), re.compile(r"/admin/designs"))  # Welt-Paket: Code (max. DS.MAX_TOTAL) + Bilder
# Werkzeug >= 3.1 begrenzt jedes Formularfeld OHNE Datei auf 500 KB (413). Das Design-JSON (Textfeld "json" bzw. Code-Ansicht "code") enthaelt PNGs als
# data-URL und ist darum oft mehrere MB gross: ohne hoehere Grenze ging jede Welt mit echten Bildern beim Einreichen verloren (Fehler ABI 2026-12-13).
# Nur fuer die Design-Pfade (_body_limit), ueberall sonst bleiben 500 KB je Feld und 1 MB gesamt.
DESIGN_FORM_PATHS = re.compile(r"/account/designs(/studio|/[0-9]+/resubmit)?|/admin/designs")
DESIGN_FIELD_MAX = DS.MAX_TOTAL + 1024 * 1024


@app.before_request
def _body_limit():
    """1 MB fuer alles ausser den Datei-Uploads (Rechnungs-PDF und Auftragsdateien bis 10 MB je Datei)."""
    n = request.content_length
    if n and n > SMALL_BODY and not any(p.fullmatch(request.path) for p in BIG_BODY_PATHS):
        abort(413)
    if DESIGN_FORM_PATHS.fullmatch(request.path):
        request.max_form_memory_size = DESIGN_FIELD_MAX
_lock = threading.Lock()
_login_limit = KO.Limiter()
_setup_limit = KO.Limiter()
_mail_limit = KO.Limiter()
SETUP_TOKEN = {"v": ""}  # gilt nur, solange es keinen Betreiber gibt; steht im Log des Containers


# ---------- Datenbank ----------
def db():
    d = os.path.dirname(DB)
    if d:
        os.makedirs(d, exist_ok=True)
    c = sqlite3.connect(DB, timeout=20)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with _lock, db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS operator(id INTEGER PRIMARY KEY, username TEXT UNIQUE, email TEXT, pw TEXT, created REAL)")
        c.execute("CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY, username TEXT UNIQUE, email TEXT UNIQUE, pw TEXT, verified INTEGER DEFAULT 0,"
                  " vtoken TEXT DEFAULT '', vexp REAL DEFAULT 0, plan TEXT DEFAULT 'trial', wanted TEXT DEFAULT '', created REAL,"
                  " inst TEXT DEFAULT '', inst_note TEXT DEFAULT '', inst_try REAL DEFAULT 0)")
        have = {r["name"] for r in c.execute("PRAGMA table_info(customers)")}
        c.execute("CREATE TABLE IF NOT EXISTS identities(provider TEXT, subject TEXT, customer INTEGER, PRIMARY KEY(provider, subject))")
        c.execute("CREATE TABLE IF NOT EXISTS op_identities(provider TEXT, subject TEXT, PRIMARY KEY(provider, subject))")
        c.execute("CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts REAL, who TEXT, event TEXT, detail TEXT)")  # nur Insert
        c.execute("CREATE TABLE IF NOT EXISTS stripe_events(id TEXT PRIMARY KEY, ts REAL)")
        c.execute("CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY, ts REAL, email TEXT, text TEXT, sent INTEGER DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS designs(id INTEGER PRIMARY KEY, owner INTEGER, name TEXT, descr TEXT, price INTEGER DEFAULT 0, data TEXT, live TEXT DEFAULT '',"
                  " status TEXT, report TEXT DEFAULT '', created REAL, updated REAL)")
        c.execute("CREATE TABLE IF NOT EXISTS licenses(customer INTEGER, design INTEGER, source TEXT, ts REAL, PRIMARY KEY(customer, design))")
        # Firmenverzeichnis (Paket F1): je Instanz-Firma ein Eintrag, nur Profiltexte/Stufe/Logo, volle Liste je Meldung ersetzt die alte
        c.execute("CREATE TABLE IF NOT EXISTS listings(label TEXT, pid INTEGER, customer INTEGER, data TEXT, logo BLOB, website TEXT DEFAULT '',"
                  " stage INTEGER DEFAULT 0, stage_count INTEGER DEFAULT 5, created REAL, updated REAL, PRIMARY KEY(label, pid))")
        # Anfragen an Firmen (Paket F2): nur Text, Absender = Kunde (mit gewaehlter eigener Firma), Empfaenger = Firma eines anderen Kunden
        c.execute("CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY, sender INTEGER, from_label TEXT DEFAULT '', from_pid INTEGER DEFAULT 0,"
                  " from_name TEXT, to_label TEXT, to_pid INTEGER, to_customer INTEGER, to_name TEXT, subject TEXT, body TEXT, wish TEXT DEFAULT '',"
                  " budget TEXT DEFAULT '', status TEXT DEFAULT 'new', reply TEXT DEFAULT '', created REAL, updated REAL, answered REAL DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS request_blocks(owner INTEGER, blocked INTEGER, ts REAL, PRIMARY KEY(owner, blocked))")
        # Monatswertung (Paket F3): Rohzahlen je Firma und Monat (von der Instanz, geprueft), festgeschriebene Plaetze, erledigte Monate
        c.execute("CREATE TABLE IF NOT EXISTS listing_stats(label TEXT, pid INTEGER, month TEXT, data TEXT, updated REAL, PRIMARY KEY(label, pid, month))")
        c.execute("CREATE TABLE IF NOT EXISTS rank_months(month TEXT, label TEXT, pid INTEGER, customer INTEGER, place INTEGER, rated INTEGER,"
                  " sectors TEXT, PRIMARY KEY(month, label, pid))")
        c.execute("CREATE TABLE IF NOT EXISTS rank_frozen(month TEXT PRIMARY KEY, ts REAL, listed INTEGER, rated INTEGER)")
        # Angebot/Auftrag/Rechnung (Paket F3b): ein Auftrag je Anfrage, Rechnungsdaten je Kunde (buyer) bzw. je eigener Firma (seller:<label>:<pid>)
        c.execute("CREATE TABLE IF NOT EXISTS orders(request_id INTEGER PRIMARY KEY, stage TEXT, price INTEGER, currency TEXT, scope TEXT, delivery TEXT,"
                  " terms TEXT, due_days INTEGER, offered REAL, seller TEXT, seller_flag_until REAL DEFAULT 0, buyer TEXT DEFAULT '{}', ordered REAL DEFAULT 0,"
                  " delivery_text TEXT DEFAULT '', delivered REAL DEFAULT 0, rework_count INTEGER DEFAULT 0, rework_note TEXT DEFAULT '', accepted REAL DEFAULT 0,"
                  " invoice_no TEXT DEFAULT '', total INTEGER DEFAULT 0, pdf BLOB, invoiced REAL DEFAULT 0, due REAL DEFAULT 0, paid REAL DEFAULT 0,"
                  " reminded REAL DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS billing(customer INTEGER, scope TEXT, data TEXT, updated REAL, iban_changed REAL DEFAULT 0,"
                  " pending TEXT DEFAULT '', ptoken TEXT DEFAULT '', PRIMARY KEY(customer, scope))")
        # Dateien zum Auftrag (Paket F5): geprueft und neu geschrieben, side buyer|seller
        c.execute("CREATE TABLE IF NOT EXISTS order_files(id INTEGER PRIMARY KEY, request_id INTEGER, side TEXT, name TEXT, kind TEXT, size INTEGER,"
                  " sha TEXT, data BLOB, created REAL, by TEXT)")
        # Kundenbewertungen (Paket F4): eine je Anfrage, nur nach "bezahlt"; status published|check|held|removed
        c.execute("CREATE TABLE IF NOT EXISTS ratings(request_id INTEGER PRIMARY KEY, rater INTEGER, to_label TEXT, to_pid INTEGER, to_customer INTEGER,"
                  " stars INTEGER, text TEXT DEFAULT '', status TEXT, note TEXT DEFAULT '', reply TEXT DEFAULT '', reply_at REAL DEFAULT 0, created REAL, decided REAL DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS rating_reports(id INTEGER PRIMARY KEY, request_id INTEGER, reporter TEXT, reason TEXT, text TEXT DEFAULT '',"
                  " created REAL, handled REAL DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS design_sales(id INTEGER PRIMARY KEY, design INTEGER, designer INTEGER, buyer INTEGER, amount INTEGER, fee INTEGER, ts REAL, session TEXT UNIQUE)")
        for col, ddl in (("inst", "TEXT DEFAULT ''"), ("inst_note", "TEXT DEFAULT ''"), ("inst_try", "REAL DEFAULT 0"),
                         ("stripe_cus", "TEXT DEFAULT ''"), ("stripe_sub", "TEXT DEFAULT ''"), ("pay_note", "TEXT DEFAULT ''"),
                         ("design", "INTEGER DEFAULT 0"), ("rtoken", "TEXT DEFAULT ''"), ("rexp", "REAL DEFAULT 0"),
                         ("deleted", "INTEGER DEFAULT 0"), ("deleting", "INTEGER DEFAULT 0")):
            if col not in have:
                c.execute(f"ALTER TABLE customers ADD COLUMN {col} {ddl}")
        dhave = {r["name"] for r in c.execute("PRAGMA table_info(designs)")}
        for col, ddl in (("reason", "TEXT DEFAULT ''"), ("cust_seen", "REAL DEFAULT 0"), ("delete_after", "REAL DEFAULT 0"), ("reminded", "REAL DEFAULT 0")):  # Grund fuer den Designer, zuletzt gesehen (Wunsch ABI 2026-12-13)
            if col not in dhave:
                c.execute(f"ALTER TABLE designs ADD COLUMN {col} {ddl}")
    apply_live()


def q1(sql, a=()):
    with _lock, db() as c:
        return c.execute(sql, a).fetchone()


def ex(sql, a=()):
    with _lock, db() as c:
        return c.execute(sql, a).lastrowid


def ex_n(sql, a=()):
    """Wie ex, gibt aber die Zahl der geaenderten Zeilen zurueck (fuer bedingte, atomare Statuswechsel)."""
    with _lock, db() as c:
        return c.execute(sql, a).rowcount


def get(k, d=""):
    r = q1("SELECT v FROM settings WHERE k=?", (k,))
    return r["v"] if r else d


def put(k, v):
    ex("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))


# ---------- Schluessel ----------
def secret():
    s = os.environ.get("PCL_SECRET_KEY", "").strip()
    if len(s) < 32:
        raise RuntimeError("PCL_SECRET_KEY is missing or shorter than 32 characters (see .env).")
    return s.encode()


def _fernet():
    from cryptography.fernet import Fernet
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"hyperstead-portal-v1:" + secret()).digest()))


def enc(v):
    return _fernet().encrypt(v.encode()).decode() if v else ""


def dec(v):
    try:
        return _fernet().decrypt(v.encode()).decode() if v else ""
    except Exception:
        return ""


# ---------- Betreiber und Sitzung ----------
def operator():
    return q1("SELECT * FROM operator ORDER BY id LIMIT 1")


def _sig(op, exp):
    return hmac.new(secret() + b"|" + op["pw"].encode(), f"op|{op['id']}|{exp}".encode(), hashlib.sha256).hexdigest()


def cookie_for(op):
    exp = int(time.time()) + SESSION_DAYS * 86400
    return f"{op['id']}.{exp}.{_sig(op, exp)}"


def op_from_cookie():
    try:
        i, exp, sig = (request.cookies.get("pcl_op") or "").split(".", 2)
        op = q1("SELECT * FROM operator WHERE id=?", (int(i),))
        if op and int(exp) > time.time() and hmac.compare_digest(sig, _sig(op, int(exp))):
            return op
    except Exception:
        pass
    return None


def proxy_trusted():
    """X-Forwarded-* nur glauben, wenn Caddy den geheimen Kopf X-PCL-Proxy (PCL_PROXY_KEY) mitschickt. Ohne Schluessel: nie vertrauen (fail-closed)."""
    if os.environ.get("TRUST_PROXY", "0") != "1":
        return False
    key = os.environ.get("PCL_PROXY_KEY", "")
    return bool(key) and hmac.compare_digest(request.headers.get("X-PCL-Proxy", ""), key)


def https():
    return request.is_secure or (proxy_trusted() and request.headers.get("X-Forwarded-Proto", "") == "https")


def client_ip():
    if proxy_trusted():
        return (request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.remote_addr or "?")
    return request.remote_addr or "?"


def csrf():
    """Formular-Schluessel, gebunden an die Sitzung (oder an den Einrichtungscode, solange es noch keine Sitzung gibt)."""
    base = (request.cookies.get("pcl_op") or "") + "|" + (request.cookies.get("pcl_cu") or "") + "|" + SETUP_TOKEN["v"]
    return hmac.new(secret(), b"csrf|" + base.encode(), hashlib.sha256).hexdigest()[:32]


def csrf_ok():
    return hmac.compare_digest(request.form.get("_csrf", ""), csrf())


def start_setup_token():
    """Beim Start: ohne Betreiber gibt es einen Einrichtungscode (PCL_SETUP_CODE oder zufaellig, steht im Log)."""
    if operator():
        SETUP_TOKEN["v"] = ""
        return ""
    SETUP_TOKEN["v"] = os.environ.get("PCL_SETUP_CODE", "").strip() or secrets.token_urlsafe(12)
    return SETUP_TOKEN["v"]


# ---------- Einstellungen ----------
def oauth_cfg():
    """Gmail per Google-Anmeldung (statt Passwort), sonst None."""
    if get("mail_auth") != "oauth":
        return None
    return {"client_id": get("oauth_client_id"), "client_secret": dec(get("oauth_client_secret")), "refresh_token": dec(get("oauth_refresh"))}


def cfg_send():
    h = get("mail_host")
    return {"host": h, "port": int(get("mail_port", "587") or 587), "user": get("mail_user"), "password": dec(get("mail_pass")),
            "from": get("mail_from") or get("mail_user"), "oauth": oauth_cfg()} if h else None


def check_base(u):
    u = (u or "").strip().rstrip("/")
    p = urlparse(u)
    if p.scheme not in ("https", "http") or not p.hostname or p.path not in ("", "/") or p.query or p.fragment or p.username or len(u) > 200:
        raise ValueError("Please enter the address like https://example.com (no path).")
    if not re.match(r"^[A-Za-z0-9.-]+$", p.hostname) or (p.port and not (1 <= p.port <= 65535)):
        raise ValueError("The address has invalid characters.")
    return u


def check_host(h):
    h = (h or "").strip()
    if not re.match(r"^[A-Za-z0-9.-]{3,200}$", h) or "." not in h:
        raise ValueError("Please enter the server name, for example smtp.example.com.")
    return h


def check_port(p, default):
    try:
        n = int((p or "").strip() or default)
    except ValueError:
        raise ValueError("The port must be a number.")
    if not 1 <= n <= 65535:
        raise ValueError("The port must be between 1 and 65535.")
    return n


def state():
    """Fortschritt des Assistenten aus den echten Daten."""
    return {"operator": bool(operator()), "address": bool(get("base_url")), "send": get("send_ok") == "1", "recv": get("recv_ok") == "1",
            "done": get("setup_done") == "1"}


# ---------- Seiten ----------
PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CASORIX – __TITLE__</title><link rel="icon" type="image/png" href="/static/logo/casorix-32.png"><link rel="icon" type="image/svg+xml" href="/static/logo/casorix.svg">
<style>body{margin:0;min-height:100vh;background:#0b0b0c;color:#e8e8ea;font:15px/1.5 system-ui,sans-serif;display:grid;place-items:center;padding:16px;box-sizing:border-box}
.box{background:#111113;border:1px solid #27272b;border-radius:14px;padding:28px;width:min(720px,100%);box-sizing:border-box;min-width:0;overflow-wrap:anywhere}
body{grid-template-columns:minmax(0,1fr)}table{display:block;max-width:100%;overflow-x:auto}img{max-width:100%}
.warn{border:1px solid #ff8a8a;border-radius:8px;padding:8px;margin:8px 0;color:#ffc4c4;font-size:14px}
@media(max-width:600px){body{padding:6px}.box{padding:14px;border-radius:10px}}
.logo{width:48px;height:48px;border-radius:12px;display:block;margin-bottom:10px}h1{font-size:20px;margin:6px 0 12px}
input,select{width:100%;box-sizing:border-box;margin:6px 0;padding:10px;border-radius:8px;border:1px solid #27272b;background:#0b0b0c;color:inherit;font:inherit}
label{font-size:13px;color:#9a9aa2;display:block;margin-top:8px}
button{padding:10px 16px;border:0;border-radius:8px;background:#f97316;color:#fff;font:inherit;cursor:pointer;margin-top:10px}
button.sec{background:#27272b}.err{color:#ff8a8a;font-size:14px}.ok{color:#8ad9a0;font-size:14px}a{color:#f97316}
.steps{display:flex;gap:6px;margin:0 0 14px;padding:0;list-style:none;font-size:12px;color:#9a9aa2;flex-wrap:wrap}
.steps li{padding:3px 9px;border-radius:99px;border:1px solid #27272b}.steps li.on{border-color:#f97316;color:#f97316}.steps li.dn{color:#8ad9a0}
small{color:#9a9aa2;display:block;margin-top:10px}.row{display:grid;grid-template-columns:2fr 1fr;gap:8px}code{background:#0b0b0c;padding:1px 5px;border-radius:4px}</style><script src="/static/voice.js" defer></script></head>
<body><div class="box"><a href="__HOME__" title="Home" aria-label="Home"><img class="logo" src="/static/logo/casorix-192.png" alt=""></a>__BODY__</div></body></html>"""


def home_href():
    """Ziel des Logos: im Betreiberbereich dessen Startseite (Verwalter), sonst die Startseite des Portals."""
    return "/admin" if request.path.startswith("/admin") else "/"


def page(title, body, status=200):
    return Response(PAGE.replace("__TITLE__", title).replace("__HOME__", home_href()).replace("__BODY__", body), status=status, mimetype="text/html")


def e(s):
    return html.escape(str(s or ""), quote=True)


def masked(secret):
    """Gespeicherten Schluessel nur angedeutet zeigen (Wunsch ABI 2026-12-13): die ersten 6 Zeichen, Rest als Punkte. Kurze Werte ganz verdeckt,
    damit nie ein grosser Teil sichtbar wird. Nie den ganzen Wert in HTML, Log oder Meldung."""
    s = str(secret or "")
    if not s:
        return ""
    return (s[:6] if len(s) >= 16 else "") + "\u2022" * 8


def stored_hint(secret):
    """Zeile unter einem Schluesselfeld: zeigt, DASS etwas gespeichert ist."""
    m = masked(secret)
    return f'<small class="ok">Stored: <code>{e(m)}</code> (leave empty to keep it)</small>' if m else '<small>Nothing stored yet.</small>'


STEPS = [("operator", "1 Account"), ("address", "2 Address"), ("send", "3 Send mail"), ("recv", "4 Receive mail"), ("done", "5 Done")]


def current_step():
    s = state()
    for key, _ in STEPS[:-1]:
        if not s[key]:
            return key
    return "done"


def stepbar(cur):
    s = state()
    out = []
    for key, lbl in STEPS:
        cls = "on" if key == cur else ("dn" if (s.get(key) or (key == "done" and s["done"])) else "")
        out.append(f'<li class="{cls}">{e(lbl)}</li>')
    return '<ul class="steps">' + "".join(out) + "</ul>"


def form(step, fields, button, msg="", ok="", extra=""):
    return (f'{stepbar(step)}<form method="post" action="/setup"><input type="hidden" name="_csrf" value="{csrf()}">'
            f'<input type="hidden" name="step" value="{step}">{fields}<div class="err">{e(msg)}</div><div class="ok">{e(ok)}</div>'
            f'<button>{e(button)}</button>{extra}</form>')


def skip_box():
    return (f'<form method="post" action="/setup"><input type="hidden" name="_csrf" value="{csrf()}"><input type="hidden" name="step" value="skip">'
            '<p><small>Only for testing: you can set up e-mail later. Without it, customers are not asked to confirm their e-mail address and '
            '&quot;Forgot password&quot; does not work.</small></p><button class="sec">Skip e-mail for now</button></form>')


def google_box():
    redirect_uri = base_url() + "/oauth/google"
    return ('<h2>Gmail without an app password: sign in with Google</h2>'
            '<p>Alternative to the password. In the <a href="https://console.cloud.google.com/apis/credentials" target="_blank" rel="noopener">Google Cloud Console</a> create an '
            '<b>OAuth client ID</b> of type <b>Web application</b> and enter this as authorized redirect URI:</p>'
            f'<p><code>{e(redirect_uri)}</code></p>'
            '<p><small>Google only accepts https addresses here (step 2). Note: as long as your Google app is in &quot;Testing&quot; mode, Google ends the sign-in after 7 days. '
            'Then you just sign in again here. For permanent use the app must be published and verified by Google, or belong to a Google Workspace organization (type Internal).</small></p>'
            f'<form method="post" action="/setup"><input type="hidden" name="_csrf" value="{csrf()}"><input type="hidden" name="step" value="google">'
            f'<label>Client ID</label><input name="client_id" value="{e(get("oauth_client_id"))}" autocomplete="off">'
            '<label>Client secret</label><input type="password" name="client_secret" autocomplete="new-password">'
            '<button>Sign in with Google</button></form>')


def render_setup(msg="", ok="", status=200):
    op = op_from_cookie()

    def V(name, stored):
        """Nach einem Fehler die getippten Werte behalten (sonst steht wieder der alte gespeicherte Wert da)."""
        return request.form.get(name, stored) if (msg and request.method == "POST") else stored
    if not operator():
        body = ('<h1>Set up your CASORIX platform</h1><p>Step 1: create the operator account. You need the setup code from the server log: '
                '<code>bash deploy/cloud/doctor.sh</code> (run it in the program folder on the server; it prints the code) (or the value of <code>PCL_SETUP_CODE</code> in your <code>.env</code>).</p>'
                + form("operator", '<label>Setup code</label><input name="code" autocomplete="off">'
                       '<label>User name</label><input name="user" autocomplete="username">'
                       '<label>E-mail address</label><input name="email" type="email" autocomplete="email">'
                       f'<label>Password (at least {KO.PW_MIN} characters)</label><input type="password" name="password" autocomplete="new-password">',
                       "Create operator account", msg, ok))
        return page("Setup", body, status)
    if not op:
        return redirect("/admin/login")
    cur = current_step()
    if cur == "done":
        if get("setup_done") != "1":
            put("setup_done", "1")
        return redirect("/admin")
    if cur == "address":
        body = ("<h1>Public address</h1><p>The address under which customers reach your platform, for example <code>https://casorix.example.com</code>. "
                "It is used in e-mail links. HTTPS comes from Caddy or a tunnel in front of this server.</p>"
                + form("address", f'<label>Address</label><input name="base" placeholder="https://" value="{e(V("base", get("base_url")))}" autocomplete="url">'
                       f'<label>Domain for customer instances (optional)</label><input name="idom" placeholder="apps.example.com" value="{e(V("idom", get("instance_domain")))}">'
                       '<small>Each customer gets an address like c1.apps.example.com. This needs a wildcard DNS entry (*.apps.example.com) pointing to this server. You can set it later.</small>',
                       "Save address", msg, ok))
    elif cur == "send":
        body = ("<h1>Mail account: sending</h1><p>This account sends the confirmation e-mails to your customers. You can use your own address for the test. "
                "The password is stored encrypted.</p>"
                + form("send", f'<div class="row"><div><label>Mail server (SMTP)</label><input name="host" value="{e(V("host", get("mail_host")))}" placeholder="smtp.example.com"></div>'
                       f'<div><label>Port</label><input name="port" value="{e(V("port", get("mail_port", "587")))}"></div></div>'
                       f'<label>User name</label><input name="user" value="{e(V("user", get("mail_user")))}" autocomplete="off">'
                       '<label>Password</label><input type="password" name="password" autocomplete="new-password">'
                       f'<label>Sender address</label><input name="from" value="{e(V("from", get("mail_from")))}" placeholder="same as user name">'
                       f'<label>Send the test message to</label><input name="to" type="email" value="{e(V("to", operator()["email"]))}">',
                       "Send test message", msg, ok)
                + google_box() + skip_box())
    else:  # recv
        code = get("test_code")
        body = ("<h1>Mail account: receiving</h1><p>Next the platform checks that it can read the mailbox, so that later your company can read and "
                f"answer e-mails. The test message with code <code>{e(code)}</code> should be in the inbox by now.</p>"
                + form("recv", f'<div class="row"><div><label>Mail server (IMAP)</label><input name="host" value="{e(V("host", get("imap_host")))}" placeholder="imap.example.com"></div>'
                       f'<div><label>Port</label><input name="port" value="{e(V("port", get("imap_port", "993")))}"></div></div>',
                       "Check inbox", msg, ok,
                       '<small>Your user name and password from step 3 are used. If the message is not there yet, wait a minute and try again.</small>') + skip_box())
    return page("Setup", body, status)


_reg_limit = KO.Limiter()
_reg_made = KO.Limiter()
REG_PER_DAY = int(os.environ.get("PCL_REG_PER_DAY", "3") or 3)  # ohne Mailbestaetigung: neue Konten je IP und Tag
_cu_login_limit = KO.Limiter()
_forgot_limit = KO.Limiter()
_feedback_limit = KO.Limiter()
FEEDBACK_MAX = 2000  # Zeichen je Feedback-Nachricht

SITE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CASORIX – __TITLE__</title><meta name="description" content="The operating system for intelligent companies. Build and run a company of AI agents in your own CASORIX workspace. Your own instance, your own keys, 30 days free."><meta name="theme-color" content="#091321"><link rel="icon" href="/static/logo/casorix-32.png"><link rel="icon" type="image/svg+xml" href="/static/logo/casorix.svg">
<style>
:root{color-scheme:dark;--bg:#091321;--card:#101e30;--line:#263b54;--tx:#edf5ff;--mu:#9aadc3;--ac:#55d4e6;--r:18px}*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:80px}body{margin:0;background:radial-gradient(ellipse at 78% 0%,#18294b 0,transparent 34%),var(--bg);color:var(--tx);font:16px/1.6 system-ui,sans-serif}a{color:var(--ac)}a:focus-visible,button:focus-visible,input:focus-visible{outline:2px solid var(--ac);outline-offset:3px}
.w{width:min(1120px,100% - 40px);margin:0 auto}.skip{position:absolute;left:-999px;top:8px;background:var(--ac);color:#071522;padding:9px 14px;border-radius:8px;z-index:30}.skip:focus{left:12px}
header{position:sticky;top:0;z-index:20;background:rgba(9,19,33,.88);backdrop-filter:blur(18px);border-bottom:1px solid #5a779133}header .w{display:flex;align-items:center;gap:12px;padding:13px 0}header img{width:36px;height:36px;border-radius:11px}header b{font-size:17px;letter-spacing:.07em}
nav{margin-left:auto;display:flex;gap:22px;align-items:center;font-size:14px}nav a{text-decoration:none;color:var(--mu)}nav a:hover{color:var(--tx)}
.btn,button{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:11px 19px;border:1px solid transparent;border-radius:10px;background:var(--ac);color:#071522;font:inherit;font-weight:700;cursor:pointer;text-decoration:none;transition:transform .16s,filter .16s}.btn:hover,button:hover{filter:brightness(1.07);transform:translateY(-1px)}.btn.sec,button.sec{background:#ffffff08;border-color:var(--line);color:var(--tx)}
.hero{padding:82px 0 68px;display:grid;grid-template-columns:1.08fr .92fr;gap:46px;align-items:center}.eyebrow{display:inline-flex;align-items:center;gap:8px;padding:6px 11px;border:1px solid #55d4e640;border-radius:99px;color:var(--ac);background:#55d4e612;font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}.eyebrow:before{content:"";width:7px;height:7px;border-radius:50%;background:var(--ac);box-shadow:0 0 12px var(--ac)}
.hero h1{font-size:clamp(38px,5.2vw,64px);line-height:1.04;letter-spacing:-.045em;margin:20px 0 18px}.hero h1 span{background:linear-gradient(100deg,var(--ac),#a8a0ff);-webkit-background-clip:text;background-clip:text;color:transparent}.hero p{color:var(--mu);max-width:580px;margin:0 0 26px;font-size:18px;line-height:1.65}.actions{display:flex;gap:12px;flex-wrap:wrap}.trust{margin-top:18px;color:var(--mu);font-size:13px}
.preview{position:relative;padding:16px;border:1px solid #829fc340;border-radius:22px;background:linear-gradient(145deg,#182b43,#0c192a);box-shadow:0 28px 90px #0005;overflow:hidden}.preview:before{content:"";position:absolute;width:240px;height:240px;border-radius:50%;background:#55d4e61a;filter:blur(55px);right:-80px;top:-120px}.preview-top{display:flex;align-items:center;gap:7px;padding:3px 3px 14px;border-bottom:1px solid #829fc32e;position:relative}.preview-dot{width:7px;height:7px;border-radius:50%;background:#67839f}.preview-name{margin-left:7px;font-size:12px;color:#c7d7e9;font-weight:650;letter-spacing:.04em}
.preview-body{display:grid;grid-template-columns:112px 1fr;gap:13px;padding-top:14px;position:relative}.preview-side{display:flex;flex-direction:column;gap:7px}.preview-side span{font-size:10px;color:#9fb3ca;padding:7px 8px;border-radius:7px;background:#ffffff09}.preview-side span:first-child{background:#55d4e61f;color:#a8f2fb}.preview-main{min-width:0}.preview-label{font-size:11px;color:#9fb3ca;margin-bottom:9px}.preview-org{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.preview-node{min-height:58px;padding:8px 5px;border:1px solid #829fc33d;border-radius:9px;background:#ffffff09;text-align:center;font-size:10px;color:#d9e7f6}.preview-node b{display:block;width:17px;height:17px;border-radius:6px;background:#55d4e62e;color:#8ce9f4;margin:0 auto 5px;font-size:10px;line-height:17px}.preview-node.main{grid-column:2;border-color:#55d4e6;background:#55d4e624;box-shadow:0 0 0 1px #55d4e61f,0 8px 24px #55d4e610}.preview-views,.views{display:flex;flex-wrap:wrap;gap:7px;margin-top:13px}.preview-views span{padding:4px 7px;border:1px solid #829fc333;border-radius:6px;color:#aebfd2;font-size:9px}
section{padding:62px 0}h2{font-size:clamp(26px,3vw,36px);line-height:1.15;letter-spacing:-.025em;margin:0 0 9px}.sub{color:var(--mu);margin:0 0 26px;max-width:650px}.grid{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(225px,1fr))}.card{background:linear-gradient(145deg,var(--card),#101e30b3);border:1px solid var(--line);border-radius:var(--r);padding:22px;transition:border-color .18s,transform .18s}.card:hover{border-color:#55d4e673;transform:translateY(-2px)}.card h3{margin:0 0 7px;font-size:17px}.card p{margin:0;color:var(--mu);font-size:14px}.views span{padding:8px 13px;border:1px solid var(--line);border-radius:9px;background:#ffffff06;font-size:13px;color:#c6d7e8}
.pricing-head{display:flex;justify-content:space-between;align-items:end;gap:20px;margin-bottom:24px}.pricing-head .sub{margin:0}.plan{display:flex;flex-direction:column;gap:10px}.plan.hl{border-color:var(--ac);box-shadow:0 0 0 1px #55d4e638,0 16px 50px #0003}.price{font-size:34px;font-weight:750;letter-spacing:-.03em}.price small{font-size:14px;color:var(--mu);font-weight:400}.plan ul{margin:6px 0 10px;padding:0;list-style:none;font-size:14px;flex:1}.plan li{padding:5px 0 5px 24px;position:relative;color:#c4d3e4}.plan li:before{content:"✓";position:absolute;left:0;color:var(--ac);font-weight:800}.tag{font-size:11px;color:var(--ac);font-weight:750;text-transform:uppercase;letter-spacing:.09em;min-height:18px}.note{color:var(--mu);font-size:13px;margin-top:18px}.section-alt{border-top:1px solid #5a779128;border-bottom:1px solid #5a779128;background:#0f1d2f8c}
footer{margin-top:24px;padding:25px 0;color:var(--mu);font-size:13px;border-top:1px solid #5a779133}footer .w{display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap}footer a{color:var(--mu)}
.form{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:28px;width:min(440px,100%);margin:44px auto}.form h1{font-size:22px;margin:0 0 12px}input{width:100%;margin:6px 0;padding:12px 14px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:inherit;font:inherit}label{font-size:13px;color:var(--mu);display:block;margin-top:8px}.err{color:#ff9b9b;font-size:14px;min-height:18px}.ok{color:#8ad9a0;font-size:14px}.hp{position:absolute;left:-9999px}table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:8px;border-bottom:1px solid var(--line);text-align:left}
.pill{border:1px solid var(--line);border-radius:99px;padding:2px 10px;font-size:12px;color:var(--mu)}.auth{background:linear-gradient(145deg,#14263b,#0f1d2f);border:1px solid var(--line);border-radius:22px;padding:30px 26px;width:min(420px,100% - 24px);margin:36px auto;box-shadow:0 24px 70px #0004}.auth h1{font-size:24px;margin:0 0 6px;text-align:center}.auth .lead{color:var(--mu);font-size:14px;text-align:center;margin:0 0 20px}
.pillbtn{display:flex;align-items:center;justify-content:center;gap:10px;width:100%;margin:10px 0;padding:13px 16px;border-radius:99px;border:1px solid #3b526b;background:#172a40;color:var(--tx);font-weight:550;text-decoration:none}.pillbtn:hover{background:#203750}.pillbtn svg{width:20px;height:20px}.or{display:flex;align-items:center;gap:12px;color:var(--mu);font-size:13px;margin:18px 0 8px}.or:before,.or:after{content:"";flex:1;height:1px;background:var(--line)}.auth input{border-radius:99px;padding:14px 18px;background:#0a1625;border:1px solid #334a63}.auth input:focus{outline:2px solid var(--ac);border-color:transparent}.auth .go{width:100%;margin-top:12px;border-radius:99px;padding:14px;background:var(--ac);color:#071522;font-weight:750}.auth .go:hover{background:#79e4f0}.auth .mail{text-align:center;font-weight:650;margin:0 0 10px;word-break:break-all}.auth .links{text-align:center;font-size:13px;color:var(--mu);margin-top:16px}
@media(max-width:820px){.hero{grid-template-columns:1fr;gap:34px;padding:60px 0 50px}.preview{max-width:620px;width:100%;margin:0 auto}.pricing-head{display:block}.pricing-head .sub{margin-top:8px}}
@media(max-width:600px){.w{width:min(100% - 28px,1120px)}nav{gap:10px}nav a:not(.btn){display:none}nav a:not(.btn):last-child,nav a[href="/login"],nav a[href="/account"]{display:inline}header .w{gap:8px}.btn,button{padding:10px 14px}.hero{padding:48px 0 42px}.hero p{font-size:16px}.preview{padding:12px}.preview-body{grid-template-columns:84px 1fr;gap:8px}.preview-side span{font-size:9px;padding:6px}.preview-node{font-size:9px;min-height:53px}.preview-views span{font-size:8px;padding:4px 5px}section{padding:48px 0}.auth{padding:26px 20px}}
.mnav{display:none}@media(max-width:600px){.mnav{display:block;border-bottom:1px solid #5a779133;background:rgba(9,19,33,.88)}.mnav .w{display:flex;gap:18px;padding:9px 0;font-size:14px;overflow-x:auto}.mnav a{color:var(--mu);text-decoration:none;white-space:nowrap}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}*,*:before,*:after{transition:none!important;animation:none!important}}
</style></head><body><a class="skip" href="#main">Skip to content</a><header><div class="w"><a href="/" title="Home" aria-label="Home" style="display:contents;color:inherit;text-decoration:none"><img src="/static/logo/casorix-192.png" alt=""><b>CASORIX</b></a><nav aria-label="Main navigation"><a href="/#features">Platform</a><a href="/#pricing">Pricing</a><a href="/designs">Designs</a><a href="/ranking">Companies</a>__NAV__</nav></div></header><div class="mnav" role="navigation" aria-label="Sections"><div class="w"><a href="/#features">Platform</a><a href="/#pricing">Pricing</a><a href="/designs">Designs</a><a href="/ranking">Companies</a></div></div><main id="main">__BODY__</main><footer><div class="w"><span>© CASORIX · <span translate="no" lang="en">A world of possibilities</span></span><span>Prices in euro per month, excluding VAT where it applies. <a href="/admin/login">Operator</a></span></div></footer></body></html>"""


def site(title, body, status=200):
    cu = customer_from_cookie()
    nav = ('<a href="/account">Account</a>' if cu else '<a href="/login">Sign in</a><a class="btn" href="/register">Start free trial</a>')
    return Response(SITE.replace("__TITLE__", title).replace("__NAV__", nav).replace("__BODY__", body), status=status, mimetype="text/html")


def plan_cards(link_plan=True, current=""):
    out = []
    for p in PL.PLANS:
        feats = [PL.firms_label(p)] + PL.COMMON + PL.EXTRAS.get(p["key"], [])
        li = "".join(f"<li>{e(f)}</li>" for f in feats)
        per = "" if not p["paid"] else "<small> / month</small>"
        cta = (f'<a class="btn{" sec" if not p.get("highlight") else ""}" href="/register?plan={p["key"]}">{e(p["cta"])}</a>' if link_plan else "")
        out.append(f'<div class="card plan{" hl" if p.get("highlight") else ""}"><span class="tag">{"Most popular" if p.get("highlight") else "&nbsp;"}</span>'
                   f'<h3>{e(p["name"])}</h3><div class="price">{e(PL.price_label(p))}{per}</div><p>{e(p["tagline"])}</p><ul>{li}</ul>{cta}</div>')
    return '<div class="grid">' + "".join(out) + "</div>"


ERR_TXT = {400: ("Something was missing", "The request was not complete. Please go back and try again."),
           403: ("Not allowed", "This page is not open for you, or the form has expired. Please reload the page and try again."),
           404: ("Page not found", "This page does not exist (any more). Nothing is lost: pick where you want to go."),
           405: ("Not possible here", "This address cannot be opened like this. Please use the buttons on the page."),
           413: ("File too large", "The upload is too large. Please make it smaller and try again."),
           429: ("Too many attempts", "Please wait a few minutes and try again."),
           500: ("Something went wrong", "This is our fault. Please try again in a moment.")}


def error_page(code):
    """Keine toten Links (Wunsch ABI 2026-12-07): jede Fehlerseite sagt, was los ist, und bietet Wege weiter. /api/ bekommt JSON."""
    t, x = ERR_TXT.get(code, ERR_TXT[500] if code >= 500 else ERR_TXT[400])
    if request.path.startswith(("/api/", "/hook/")):
        return jsonify({"error": t}), code
    links = '<a class="btn" href="/">Home</a> <a class="btn sec" href="/designs">Design shop</a> <a class="btn sec" href="/ranking">Companies</a>'
    if request.path.startswith("/admin"):
        return page(t, f'<h1>{e(t)}</h1><p>{e(x)}</p><p><a href="/admin">Operator area</a></p>', code)
    body = f'<div class="w"><section><h2>{e(t)}</h2><p class="sub">{e(x)}</p><div class="actions">{links}</div></section></div>'
    try:
        return site(t, body, code)
    except Exception:  # Fehlerseite darf nie selbst scheitern (z. B. Datenbank weg)
        return Response(SITE.replace("__TITLE__", t).replace("__NAV__", "").replace("__BODY__", body), status=code, mimetype="text/html")


@app.errorhandler(HTTPException)
def http_error(ex_):
    if ex_.code is None or ex_.code < 400 or ex_.response is not None:
        return ex_  # Weiterleitungen und fertige Antworten unveraendert
    return error_page(ex_.code)


@app.errorhandler(500)
def server_error(_ex):
    return error_page(500)


@app.get("/")
def home():
    if not state()["done"]:
        return redirect("/setup")
    feats = "".join(f'<div class="card"><h3>{e(a)}</h3><p>{e(b)}</p></div>' for a, b in PL.FEATURES)
    return site("Run a company of AI agents", f'''<div class="w">
<div class="hero"><div><span class="eyebrow" translate="no" lang="en">A world of possibilities</span><h1>Build a team.<br><span>Run a company.</span></h1>
<p><b>The operating system for intelligent companies.</b></p>
<p>Bring AI agents together around real work. Give your company a goal, organize teams, review progress and keep everything in one workspace.</p>
<div class="actions"><a class="btn" href="/register">Start your {KO.TRIAL_DAYS}-day free trial <span aria-hidden="true">→</span></a><a class="btn sec" href="/#pricing">Explore plans</a></div>
<div class="trust">Your own instance · Your own AI keys · No card needed to start</div></div>
<div class="preview" aria-label="Illustration of the CASORIX workspace"><div class="preview-top"><i class="preview-dot"></i><i class="preview-dot"></i><i class="preview-dot"></i><span class="preview-name">CASORIX / WORKSPACE</span></div>
<div class="preview-body"><div class="preview-side"><span>Projects</span><span>Work</span><span>AI team</span><span>Workspace</span><span>Insights</span></div>
<div class="preview-main"><div class="preview-label">Your company · Team structure</div><div class="preview-org"><div class="preview-node main"><b>C</b>CEO</div><div class="preview-node"><b>R</b>Research</div><div class="preview-node"><b>D</b>Development</div><div class="preview-node"><b>M</b>Marketing</div></div><div class="preview-views"><span>Tree</span><span>Outline</span><span>Circle</span><span>Blueprint</span><span>City</span><span>Cosmos</span><span>Molecule</span></div></div></div></div></div>
<section id="features"><h2>One workspace for the whole company</h2><p class="sub">Plan work, coordinate your AI team and understand what is happening — without losing sight of the company as a whole.</p><div class="grid">{feats}</div><div class="views" aria-label="Seven company visualization modes"><span>Tree</span><span>Outline</span><span>Circle</span><span>Blueprint</span><span>City</span><span>Cosmos</span><span>Molecule</span></div></section>
<section id="pricing" class="section-alt"><div class="pricing-head"><div><h2>Simple, transparent pricing</h2><p class="sub">Start with a trial. Choose the company capacity that fits your work.</p></div><span class="pill">All core features included</span></div>{plan_cards()}
<p class="note">{e(PL.SHARED_NOTE)} {e(PL.PRICE_NOTE)} {"You can cancel any time." if stripe_cfg() else "Online payment is not switched on yet: after your trial we activate your plan by hand."}</p></section></div>''')


def _csig(cu, exp):
    return hmac.new(secret() + b"|" + cu["pw"].encode(), f"cu|{cu['id']}|{exp}".encode(), hashlib.sha256).hexdigest()


def customer_cookie(cu):
    exp = int(time.time()) + SESSION_DAYS * 86400
    return f"{cu['id']}.{exp}.{_csig(cu, exp)}"


def customer_from_cookie():
    try:
        i, exp, sig = (request.cookies.get("pcl_cu") or "").split(".", 2)
        cu = q1("SELECT * FROM customers WHERE id=?", (int(i),))
        if cu and not cu["deleted"] and not cu["deleting"] and int(exp) > time.time() and hmac.compare_digest(sig, _csig(cu, int(exp))):
            return cu
    except Exception:
        pass
    return None


def set_cu(resp, cu):
    resp.set_cookie("pcl_cu", customer_cookie(cu), httponly=True, samesite="Strict", secure=https(), max_age=SESSION_DAYS * 86400)
    return resp


def base_url():
    return get("base_url") or request.host_url.rstrip("/")


def auth_card(title, lead, inner, status=200):
    return site(title, f'<div class="auth"><h1>{e(title)}</h1><p class="lead">{lead}</p>{inner}</div>', status)


def entry_form(msg="", email="", plan=""):
    """Eine Seite fuer Anmeldung und Registrierung: soziale Anmeldung, ODER, E-Mail, Weiter (Wunsch ABI 2026-11-16)."""
    inner = (f'{social_buttons()}<form method="post" action="/auth/email"><input type="hidden" name="_csrf" value="{csrf()}">'
             f'<input type="hidden" name="plan" value="{e(plan)}"><input name="email" type="email" value="{e(email)}" placeholder="E-mail address" '
             f'autocomplete="email" required><div class="err">{e(msg)}</div><button class="go">Continue</button></form>'
             f'<p class="links">You get {KO.TRIAL_DAYS} days free. No card needed.<br>Already registered? Enter the same e-mail address or use the same button above to sign in.<br><a href="/forgot">Forgot your password?</a></p>')
    return auth_card("Sign in or register", "Use your e-mail address or an account you already have.", inner, 400 if msg else 200)


def password_form(email, msg=""):
    inner = (f'<p class="mail">{e(email)}</p><form method="post" action="/login"><input type="hidden" name="_csrf" value="{csrf()}">'
             f'<input type="hidden" name="user" value="{e(email)}"><input type="password" name="password" placeholder="Password" autocomplete="current-password" autofocus required>'
             f'<div class="err">{e(msg)}</div><button class="go">Continue</button></form>'
             f'<p class="links"><a href="/forgot">Forgot your password?</a> · <a href="/login">Use another e-mail</a></p>')
    return auth_card("Welcome back", "Enter your password to continue.", inner, 401 if msg else 200)


def login_form(msg="", ident=""):
    return password_form(ident, msg) if "@" in ident else entry_form(msg)


def reg_form(msg="", user="", email="", plan=""):
    plan = plan if PL.by_key(plan) else PL.TRIAL_KEY
    mail_on = bool(cfg_send())
    note = f"You get a {KO.TRIAL_DAYS}-day trial." + (" We send a confirmation link to your e-mail address." if mail_on else "")
    inner = (f'<form method="post" action="/register"><input type="hidden" name="_csrf" value="{csrf()}"><input type="hidden" name="plan" value="{e(plan)}">'
             f'<input type="hidden" name="user" value="{e(user)}"><input name="email" type="email" value="{e(email)}" placeholder="E-mail address" autocomplete="email" required>'
             f'<input type="password" name="password" placeholder="Password (at least {KO.PW_MIN} characters)" autocomplete="new-password" autofocus required>'
             f'<input class="hp" name="website" tabindex="-1" autocomplete="off"><div class="err">{e(msg)}</div><button class="go">Continue</button></form>'
             f'<p class="links">{e(note)} <a href="/login">Back</a></p>')
    return auth_card("Create your account", "Choose a password. You are in your own CASORIX a moment later.", inner, 400 if msg else 200)


@app.post("/auth/email")
def auth_email():
    if not state()["done"]:
        return redirect("/setup")
    if not csrf_ok():
        abort(403)
    if not _cu_login_limit.hit(client_ip(), 20, 600):
        return site("Sign in", '<div class="form"><p>Too many attempts. Please wait a few minutes.</p></div>', 429)
    plan = request.form.get("plan", "")
    try:
        email = KO.check_email(request.form.get("email"))
    except KO.AccountError as ex_:
        return entry_form(str(ex_), request.form.get("email", ""), plan)
    if q1("SELECT 1 FROM customers WHERE email=?", (email,)):
        return password_form(email)
    return reg_form(email=email, plan=plan)


@app.route("/register", methods=["GET", "POST"])
def register():
    if not state()["done"]:
        return redirect("/setup")
    if request.method == "GET":
        return entry_form(plan=request.args.get("plan", ""))
    if not csrf_ok():
        abort(403)
    mail_on = bool(cfg_send())
    if not _reg_limit.hit(client_ip(), 30, 3600):  # Versuche (auch fehlerhafte) zaehlen grosszuegig, nur angelegte Konten zaehlen streng
        return site("Register", '<div class="form"><p>Too many attempts. Please try again later.</p></div>', 429)
    f = request.form
    if f.get("website"):
        return reg_form("Please try again.")
    try:
        email = KO.check_email(f.get("email"))
        user = KO.check_username(f.get("user")) if (f.get("user") or "").strip() else _free_username(email.split("@")[0])
        pw = KO.check_password(f.get("password"), user, email)
    except KO.AccountError as ex_:
        return reg_form(str(ex_), f.get("user", ""), f.get("email", ""), f.get("plan", ""))
    wanted = f.get("plan", "") if PL.by_key(f.get("plan", "")) and PL.by_key(f.get("plan", ""))["paid"] else ""
    if not _reg_made.hit(client_ip(), 5 if mail_on else REG_PER_DAY, 3600 if mail_on else 86400):
        why = ("Too many accounts were created from this address. Please try again later." if mail_on else
               f"Limit reached: at most {REG_PER_DAY} accounts per day can be created from one address while e-mail confirmation is not set up. "
               "Please try again tomorrow, or ask the operator.")
        return reg_form(why, user, email, f.get("plan", ""))
    tok, th = KO.new_token()
    try:
        cid = ex("INSERT INTO customers(username,email,pw,verified,vtoken,vexp,wanted,created) VALUES(?,?,?,?,?,?,?,?)",
                 (user, email, KO.hash_password(pw), 0 if mail_on else 1, th if mail_on else "", time.time() + KO.VERIFY_HOURS * 3600, wanted, time.time()))
    except sqlite3.IntegrityError:
        return entry_form("This e-mail address is already registered. Enter it below and sign in.", email, f.get("plan", ""))
    if not mail_on:
        go = safe_next(request.cookies.get("pcl_next")) or "/open"  # z. B. „Upload your world“ -> direkt ins Studio
        r = set_cu(redirect(go), q1("SELECT * FROM customers WHERE id=?", (cid,)))  # die Instanz entsteht beim Aufruf von /open
        r.delete_cookie("pcl_next")
        return r
    try:
        PM.send(cfg_send(), email, "Confirm your CASORIX account",
                f"Welcome to CASORIX.\n\nPlease confirm your e-mail address (valid {KO.VERIFY_HOURS} hours):\n{base_url()}/verify?t={tok}\n\nIf you did not register, ignore this message.")
    except PM.MailError:
        ex("DELETE FROM customers WHERE id=?", (cid,))
        return reg_form("The confirmation e-mail could not be sent. Please try again later.", user, email, f.get("plan", ""))
    return site("Check your e-mail", f'<div class="form"><h1>Check your e-mail</h1><p>We sent a confirmation link to <b>{e(email)}</b>. It is valid for {KO.VERIFY_HOURS} hours.</p></div>')


@app.get("/verify")
def verify():
    cu = q1("SELECT * FROM customers WHERE vtoken=? AND vtoken!=''", (KO.token_hash(request.args.get("t", "")),))
    if not cu or cu["vexp"] < time.time():
        return site("Confirm", '<div class="form"><p>This link is invalid or has expired. Please register again.</p></div>', 400)
    ex("UPDATE customers SET verified=1, vtoken='' WHERE id=?", (cu["id"],))
    return site("Confirmed", '<div class="form"><h1>E-mail confirmed</h1><p>You can sign in now.</p><a class="btn" href="/login">Sign in</a></div>')


NEXT_OK = ("/account", "/designs")


def safe_next(v):
    """Rueckkehrziel nach der Anmeldung: nur feste Seiten des Portals (kein Weg auf fremde Adressen)."""
    v = (v or "").strip()
    if not v.startswith("/") or v.startswith("//") or "\\" in v or any(ch < " " for ch in v):
        return ""
    return v if v.split("?", 1)[0].rstrip("/") in NEXT_OK or v.split("?", 1)[0].startswith(("/account/", "/designs/")) else ""


@app.route("/login", methods=["GET", "POST"])
def login():
    nxt = safe_next(request.args.get("next"))
    if request.method == "GET":
        if nxt and customer_from_cookie():
            return redirect(nxt)  # schon angemeldet: direkt auf die gewuenschte Seite
        r = login_form()
        if nxt:
            r.set_cookie("pcl_next", nxt, httponly=True, samesite="Lax", secure=https(), max_age=900)
        return r
    if not csrf_ok():
        abort(403)
    if not _cu_login_limit.hit(client_ip(), 10, 600):
        return site("Sign in", '<div class="form"><p>Too many attempts. Please wait a few minutes.</p></div>', 429)
    ident = (request.form.get("user") or "").strip().lower()[:254]
    cu = q1("SELECT * FROM customers WHERE deleted=0 AND (lower(username)=? OR email=?)", (ident, ident))
    good = KO.verify_password(request.form.get("password", ""), cu["pw"] if cu else KO.DUMMY_HASH)
    if cu and good:
        if not cu["verified"]:
            return login_form("Please confirm your e-mail address first (open the link we sent you).", cu["email"])
        go = safe_next(request.cookies.get("pcl_next")) or "/open"
        r = set_cu(redirect(go), cu)
        r.delete_cookie("pcl_next")
        return r
    return login_form("Wrong e-mail address or password.", ident if "@" in ident else (cu["email"] if cu else ""))



# ---------- Kunden-Anmeldung mit Google / Microsoft / Facebook ----------
def social_cfg(prov):
    """(client_id, secret) des Anbieters oder None. Google faellt auf die Zugangsdaten der Mail-Anmeldung zurueck."""
    cid, sec = get(f"social_{prov}_id"), dec(get(f"social_{prov}_secret"))
    if prov == "google" and not (cid and sec):
        cid, sec = get("oauth_client_id"), dec(get("oauth_client_secret"))
    return (cid, sec) if cid and sec else None


_ICONS = {
    "google": '<svg viewBox="0 0 48 48"><path fill="#EA4335" d="M24 9.5c3.5 0 6.6 1.2 9 3.6l6.7-6.7C35.6 2.4 30.2 0 24 0 14.6 0 6.5 5.4 2.6 13.2l7.8 6.1C12.3 13.6 17.7 9.5 24 9.5z"/><path fill="#4285F4" d="M46.5 24.5c0-1.6-.1-3.1-.4-4.5H24v9h12.7c-.6 3-2.3 5.5-4.8 7.2l7.6 5.9c4.4-4.1 7-10.1 7-17.6z"/><path fill="#FBBC05" d="M10.4 28.7A14.5 14.5 0 0 1 9.5 24c0-1.6.3-3.2.9-4.7l-7.8-6.1A24 24 0 0 0 0 24c0 3.9.9 7.5 2.6 10.8l7.8-6.1z"/><path fill="#34A853" d="M24 48c6.2 0 11.4-2 15.2-5.6l-7.6-5.9c-2 1.4-4.7 2.3-7.6 2.3-6.3 0-11.7-4.1-13.6-9.8l-7.8 6.1C6.5 42.6 14.6 48 24 48z"/></svg>',
    "microsoft": '<svg viewBox="0 0 24 24"><path fill="#F25022" d="M1 1h10v10H1z"/><path fill="#7FBA00" d="M13 1h10v10H13z"/><path fill="#00A4EF" d="M1 13h10v10H1z"/><path fill="#FFB900" d="M13 13h10v10H13z"/></svg>',
    "facebook": '<svg viewBox="0 0 24 24"><path fill="#1877F2" d="M24 12a12 12 0 1 0-13.9 11.9v-8.4h-3V12h3V9.4c0-3 1.8-4.7 4.5-4.7 1.3 0 2.7.2 2.7.2v3h-1.5c-1.5 0-2 .9-2 1.9V12h3.4l-.5 3.5h-2.9v8.4A12 12 0 0 0 24 12z"/></svg>',
}


def social_problem(prov):
    """Warum der Knopf eines Anbieters fehlt ('' = er ist da). Nur fuer den Betreiberbereich."""
    if social_cfg(prov):
        return ""
    cid, sec = get(f"social_{prov}_id"), get(f"social_{prov}_secret")
    if prov == "google" and not cid:
        cid, sec = get("oauth_client_id"), get("oauth_client_secret")
    if not cid:
        return ""
    if not sec:
        return "The client secret is missing. Enter it again."
    return ("The saved client secret can no longer be read. This happens when the main key PCL_SECRET_KEY in the .env changed. "
            f"Enter the secret again (or put it into PCL_SOCIAL_{prov.upper()}_SECRET in the .env and restart).")


def social_buttons():
    on = [k for k in SO.ORDER if social_cfg(k)]
    if not on or not base_url().startswith("https://"):
        return ""
    btns = "".join(f'<a class="pillbtn" href="/social/{k}/start">{_ICONS.get(k, "")}Continue with {SO.PROVIDERS[k]["name"]}</a>' for k in on)
    return f'{btns}<div class="or">OR</div>'


def social_redirect(prov):
    return base_url() + f"/social/{prov}/callback"


@app.get("/social/<prov>/start")
def social_start(prov):
    cfg = social_cfg(prov) if prov in SO.PROVIDERS else None
    if not cfg or not base_url().startswith("https://"):
        abort(404)
    if not _cu_login_limit.hit(client_ip(), 20, 600):
        return site("Sign in", '<div class="form"><p>Too many attempts. Please wait a few minutes.</p></div>', 429)
    nonce = secrets.token_urlsafe(24)
    mode = request.args.get("as", "")
    if mode == "link":  # Betreiber verknuepft sein Konto: nur angemeldet, und der Rueckweg prueft den einmaligen Wert (das Strict-Cookie kommt von Google nicht mit)
        if not op_from_cookie():
            abort(403)
        put("op_link_pending", f"{nonce}|{int(time.time())}")
    elif mode == "op":
        if not q1("SELECT 1 FROM op_identities WHERE provider=?", (prov,)):
            abort(404)
    else:
        mode = "customer"
    r = redirect(SO.auth_url(prov, cfg[0], social_redirect(prov), nonce))
    r.set_cookie("pcl_oas", f"{prov}|{nonce}|{mode}", httponly=True, samesite="Lax", secure=https(), max_age=900)  # Lax: kommt beim Rueckweg von Google mit
    return r


def _social_fail(msg):
    return site("Sign in", f'<div class="form"><h1>Sign-in failed</h1><p class="err">{e(msg)}</p><p><a href="/login">Back to sign in</a></p></div>', 400)


def _free_username(base):
    base = re.sub(r"[^a-z0-9._-]", "", base.lower()).lstrip("._-")[:24] or "user"
    if len(base) < 3:
        base += "user"
    name, n = base, 1
    while q1("SELECT 1 FROM customers WHERE lower(username)=?", (name,)):
        n += 1
        name = f"{base}{n}"
    return name


def _social_operator(prov, idn, mode, state):
    # Seiten statt Redirect: das Betreiber-Cookie ist SameSite=Strict und wird nach dem Sprung von Google nicht mitgeschickt.
    go = '<meta http-equiv="refresh" content="0;url=/admin"><p><a href="/admin">Continue</a></p>'
    if mode == "link":
        pend = get("op_link_pending")
        put("op_link_pending", "")
        nonce, _, ts = pend.partition("|")
        if not nonce or not hmac.compare_digest(nonce.encode(), state.encode()) or time.time() - int(ts or 0) > 900:
            return _social_fail("This link request is not valid any more. Please start again in the operator area.")
        ex("INSERT OR IGNORE INTO op_identities(provider,subject) VALUES(?,?)", (prov, idn["id"]))
        return page("Social sign-in", f'<h1>Linked</h1><p class="ok">Your operator account can now sign in with {e(SO.PROVIDERS[prov]["name"])}.</p>{go}')
    if not _login_limit.hit(client_ip(), 10, 600):
        return page("Login", "<p>Too many attempts. Please wait a few minutes.</p>", 429)
    if not q1("SELECT 1 FROM op_identities WHERE provider=? AND subject=?", (prov, idn["id"])) or not operator():
        return _social_fail("This account is not linked to the operator account.")
    r = page("Signed in", f'<h1>Signed in</h1>{go}')
    r.set_cookie("pcl_op", cookie_for(operator()), httponly=True, samesite="Strict", secure=https(), max_age=SESSION_DAYS * 86400)
    return r


@app.get("/social/<prov>/callback")
def social_callback(prov):
    cfg = social_cfg(prov) if prov in SO.PROVIDERS else None
    if not cfg:
        abort(404)
    ck = request.cookies.get("pcl_oas", "")
    parts = (ck.split("|") + ["", "", "customer"])[:3]
    state = request.args.get("state", "")
    mode = parts[2] if parts[2] in ("customer", "link", "op") else "customer"
    resp = lambda r: (r.delete_cookie("pcl_oas") or r)
    if parts[0] != prov or not parts[1] or not hmac.compare_digest(parts[1].encode(), state.encode()):
        return resp(_social_fail("This sign-in link is not valid any more. Please try again."))
    if request.args.get("error") or not request.args.get("code"):
        return resp(_social_fail("The sign-in was cancelled."))
    try:
        idn = SO.identity(prov, cfg[0], cfg[1], request.args["code"], social_redirect(prov))
    except SO.SocialError as ex_:
        return resp(_social_fail(str(ex_)))
    if not idn["id"]:
        return resp(_social_fail("The provider did not identify you."))
    if mode != "customer":
        return resp(_social_operator(prov, idn, mode, state))
    row = q1("SELECT customer FROM identities WHERE provider=? AND subject=?", (prov, idn["id"]))
    cu = q1("SELECT * FROM customers WHERE id=?", (row["customer"],)) if row else None
    if not cu:
        email = idn["email"]
        try:
            email = KO.check_email(email)
        except KO.AccountError:
            return resp(_social_fail(f"{SO.PROVIDERS[prov]['name']} did not share an e-mail address. Please register with e-mail instead."))
        have = q1("SELECT * FROM customers WHERE email=?", (email,))
        if have:
            if not idn["verified"]:
                return resp(_social_fail("An account with this e-mail address exists already. Please sign in with your password."))
            cu = have  # Google hat die Adresse bestaetigt: Konto verknuepfen
            ex("UPDATE customers SET verified=1 WHERE id=?", (cu["id"],))
            cu = q1("SELECT * FROM customers WHERE id=?", (cu["id"],))
        else:
            mail_on = bool(cfg_send())
            need_mail = mail_on and not idn["verified"]
            tok, th = KO.new_token()
            cid = ex("INSERT INTO customers(username,email,pw,verified,vtoken,vexp,created) VALUES(?,?,?,?,?,?,?)",
                     (_free_username(idn["name"].replace(" ", "") or email.split("@")[0]), email, KO.hash_password(secrets.token_urlsafe(24)),
                      0 if need_mail else 1, th if need_mail else "", time.time() + KO.VERIFY_HOURS * 3600, time.time()))
            if need_mail:
                try:
                    PM.send(cfg_send(), email, "Confirm your CASORIX account",
                            f"Welcome to CASORIX.\n\nPlease confirm your e-mail address (valid {KO.VERIFY_HOURS} hours):\n{base_url()}/verify?t={tok}\n")
                except PM.MailError:
                    ex("DELETE FROM customers WHERE id=?", (cid,))
                    return resp(_social_fail("The confirmation e-mail could not be sent. Please try again later."))
                return resp(site("Check your e-mail", f'<div class="form"><h1>Check your e-mail</h1><p>We sent a confirmation link to <b>{e(email)}</b>.</p></div>'))
            cu = q1("SELECT * FROM customers WHERE id=?", (cid,))
        ex("INSERT OR IGNORE INTO identities(provider,subject,customer) VALUES(?,?,?)", (prov, idn["id"], cu["id"]))
    if not cu["verified"]:
        return resp(_social_fail("Please confirm your e-mail address first (open the link we sent you)."))
    # Absichtlich eine Seite statt Redirect: das Kunden-Cookie ist SameSite=Strict. Nach dem Sprung von Google gilt ein Redirect als fremde Anfrage,
    # das Cookie kaeme nicht mit und der Kunde stuende wieder auf der Anmeldeseite.
    r = set_cu(page("Signing in", '<meta http-equiv="refresh" content="0;url=/open"><h1>Signed in</h1><p><a href="/open">Continue to your CASORIX</a></p>'), cu)
    r.delete_cookie("pcl_oas")
    return r


@app.route("/admin/social", methods=["GET", "POST"])
def admin_social():
    if not op_from_cookie():
        return redirect("/admin/login")
    ok = ""
    if request.method == "POST":
        if not csrf_ok():
            abort(403)
        for k in SO.ORDER:
            cid, sec = (request.form.get(f"{k}_id") or "").strip()[:200], request.form.get(f"{k}_secret") or ""
            put(f"social_{k}_id", cid)
            if sec:
                put(f"social_{k}_secret", enc(sec))
            elif not cid:
                put(f"social_{k}_secret", "")
        ok = "Saved."
    https_ok = base_url().startswith("https://")
    blocks = ""
    for k in SO.ORDER:
        pr = SO.PROVIDERS[k]
        on = "ON" if social_cfg(k) else "off"
        why = social_problem(k)
        why = f'<p class="err">{e(why)}</p>' if why else ""
        blocks += (f'<h2>{pr["name"]} ({on})</h2>{why}<p><small>Create an app at <a href="{pr["console"]}" target="_blank" rel="noopener">{pr["name"]}</a> and enter this redirect URI: '
                   f'<code>{e(social_redirect(k))}</code></small></p>'
                   f'<label>Client ID</label><input name="{k}_id" value="{e(get(f"social_{k}_id"))}" autocomplete="off">'
                   f'<label>Client secret</label><input type="password" name="{k}_secret" autocomplete="new-password">{stored_hint(dec(get(f"social_{k}_secret")))}')
    links = ""
    if https_ok:
        for k in SO.ORDER:
            if social_cfg(k):
                done = " (linked)" if q1("SELECT 1 FROM op_identities WHERE provider=?", (k,)) else ""
                links += f'<a class="btn sec" style="display:inline-block;margin:4px 6px 4px 0" href="/social/{k}/start?as=link">Link my operator account with {SO.PROVIDERS[k]["name"]}{done}</a>'
    if links:
        links = ('<h2>Your own sign-in</h2><p><small>Link your operator account once. Then the operator login page offers the button. '
                 'The password login stays available.</small></p>' + links)
    warn = "" if https_ok else '<p class="err">The public address is not https. The buttons stay hidden until it is (providers require https).</p>'
    return page("Social sign-in", f'<h1>Sign in with Google, Microsoft, Facebook</h1><p>Customers see a button for every provider that has ID and secret. '
                f'Google uses the mail sign-in credentials if you leave it empty.</p>{warn}<form method="post" action="/admin/social"><input type="hidden" name="_csrf" value="{csrf()}">'
                f'{blocks}<div class="ok">{e(ok)}</div><button>Save</button></form>{links}<p><a href="/admin">Back</a></p>')


RESET_HOURS = 1


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    """Passwort vergessen: Link per E-Mail. Die Antwort ist immer gleich (verraet nicht, ob es das Konto gibt). Ohne Mailkonto geht es nicht."""
    if not cfg_send():
        return site("Forgot password", '<div class="form"><h1>Forgot your password?</h1><p>Resetting by e-mail does not work on this platform yet, because the operator has not set up e-mail. Please ask the operator to set a new password for you.</p></div>')
    if request.method == "GET":
        return site("Forgot password", f'''<div class="form"><h1>Forgot your password?</h1><form method="post" action="/forgot"><input type="hidden" name="_csrf" value="{csrf()}">
<input name="email" type="email" placeholder="E-mail address" autocomplete="email"><button>Send reset link</button></form></div>''')
    if not csrf_ok():
        abort(403)
    if not _forgot_limit.hit(client_ip(), 5, 3600):
        return site("Forgot password", '<div class="form"><p>Too many attempts. Please try again later.</p></div>', 429)
    mail = (request.form.get("email") or "").strip().lower()[:254]
    cu = q1("SELECT * FROM customers WHERE email=? AND verified=1", (mail,)) if mail else None
    if cu:
        tok_, th = KO.new_token()
        ex("UPDATE customers SET rtoken=?, rexp=? WHERE id=?", (th, time.time() + RESET_HOURS * 3600, cu["id"]))
        try:
            PM.send(cfg_send(), cu["email"], "Reset your CASORIX password",
                    f"Somebody asked to reset the password of your CASORIX account (valid {RESET_HOURS} hour).\n\n{base_url()}/reset?t={tok_}\n\nIf this was not you, ignore this message. Your password stays as it is.")
        except PM.MailError:
            pass
    return site("Check your e-mail", '<div class="form"><h1>Check your e-mail</h1><p>If an account with this address exists, we sent a link to reset the password.</p></div>')


@app.route("/reset", methods=["GET", "POST"])
def reset():
    t = request.values.get("t", "")
    cu = q1("SELECT * FROM customers WHERE rtoken=? AND rtoken!=''", (KO.token_hash(t),)) if t else None
    if not cu or cu["rexp"] < time.time():
        return site("Reset password", '<div class="form"><p>This link is invalid or has expired. Please ask for a new one.</p><a class="btn" href="/forgot">New link</a></div>', 400)
    form = lambda msg="": site("Reset password", f'''<div class="form"><h1>New password</h1><form method="post" action="/reset"><input type="hidden" name="_csrf" value="{csrf()}">
<input type="hidden" name="t" value="{e(t)}"><label>Password (at least {KO.PW_MIN} characters)</label><input type="password" name="password" autocomplete="new-password">
<div class="err">{e(msg)}</div><button>Save password</button></form></div>''', 400 if msg else 200)
    if request.method == "GET":
        return form()
    if not csrf_ok():
        abort(403)
    try:
        pw = KO.check_password(request.form.get("password"), cu["username"], cu["email"])
    except KO.AccountError as ex_:
        return form(str(ex_))
    ex("UPDATE customers SET pw=?, rtoken='', rexp=0 WHERE id=?", (KO.hash_password(pw), cu["id"]))  # alte Sitzungen enden (Cookie haengt am Passwort)
    return site("Password changed", '<div class="form"><h1>Password changed</h1><p>You can sign in with the new password now.</p><a class="btn" href="/login">Sign in</a></div>')


def feedback_form(msg="", ok="", email="", text="", status=200):
    return site("Feedback", f'''<div class="form"><h1>Feedback</h1><p>Tell us what works, what does not, or what you miss. We read every message.</p>
<form method="post" action="/feedback"><input type="hidden" name="_csrf" value="{csrf()}">
<label>Your e-mail (optional, only if we should answer)</label><input name="email" type="email" value="{e(email)}" autocomplete="email">
<label>Your message (max. {FEEDBACK_MAX} characters)</label><textarea name="text" rows="6" maxlength="{FEEDBACK_MAX}">{e(text)}</textarea>
<div class="err">{e(msg)}</div><div class="ok">{e(ok)}</div><button>Send feedback</button></form></div>''', status)


@app.route("/feedback", methods=["GET", "POST"])
def feedback():
    """Feedback-Formular: jede Nachricht wird im Portal gespeichert und an den Betreiber gemailt. Geht die Mail nicht,
    bleibt die Nachricht trotzdem gespeichert (sent=0)."""
    if request.method == "GET":
        return feedback_form()
    if not csrf_ok():
        abort(403)
    if not _feedback_limit.hit(client_ip(), 10, 3600):
        return feedback_form("Too many messages. Please try again later.", status=429)
    mail = (request.form.get("email") or "").strip()[:254].lower()
    text = (request.form.get("text") or "").strip()
    if mail and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", mail):
        return feedback_form("Please check the e-mail address.", email=mail, text=text, status=400)
    if len(text) < 5:
        return feedback_form("Please write at least a few words.", email=mail, text=text, status=400)
    if len(text) > FEEDBACK_MAX:
        return feedback_form(f"Too long: at most {FEEDBACK_MAX} characters.", email=mail, text=text, status=400)
    fid = ex("INSERT INTO feedback(ts, email, text, sent) VALUES(?,?,?,0)", (time.time(), mail, text))
    op, cfg = operator(), cfg_send()
    sent = False
    if op and op["email"] and cfg:
        try:
            PM.send(cfg, op["email"], f"CASORIX feedback #{fid}",
                    f"New feedback from the form.\n\nFrom: {mail or '(no e-mail given)'}\nTime: {time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC\n\n{text}")
            sent = True
        except Exception:  # jede Mailstoerung (auch Verbindungsfehler ausserhalb von MailError): Nachricht bleibt gespeichert
            pass
    ex("UPDATE feedback SET sent=? WHERE id=?", (1 if sent else 0, fid))
    audit("feedback", "feedback", f"#{fid} sent={int(sent)}")  # nur Nummer, kein Text und keine Adresse im Audit
    if sent:
        return feedback_form(ok="Thank you. Your feedback was sent to the operator.")
    return feedback_form(ok="Thank you. Your feedback is saved. The e-mail to the operator could not be sent right now.")


@app.post("/logout")
def logout():
    if not csrf_ok():
        abort(403)
    r = redirect("/")
    r.delete_cookie("pcl_cu")
    return r


def instance_env(cu):
    env = {"PCL_OWNER_USER": cu["username"], "PCL_OWNER_EMAIL": cu["email"], "PCL_OWNER_PWHASH": cu["pw"], "PCL_TZ": os.environ.get("PCL_TZ", "Europe/Berlin")}
    # I-2: kein Mailzugang und kein gemeinsamer Proxy-Schluessel in der Instanz. Mail geht ueber /api/instance-mail/<label>.
    url = IN.instance_url(get("instance_domain"), cu["id"])
    if url:
        env["PCL_BASE_URL"] = url
    env["PCL_FIRM_LIMIT"] = str(firms_of(cu["plan"]))
    if os.environ.get("PCL_TRUST_CF", "0") == "1":
        env["PCL_TRUST_CF"] = "1"  # Betreiber sitzt hinter Cloudflare und hat es ausdruecklich gewollt (I-1)
    if get("base_url"):
        env["PCL_PORTAL_PUBLIC"] = get("base_url")  # damit die Instanz auf den Design-Shop (Kauf) verweisen kann
    return env


def ensure_instance(cu):
    """Instanz des Kunden anlegen (einmal je Minute versuchen). Ohne Verwalter oder bei Fehler bleibt sie 'pending'."""
    if cu["inst"] == "running" or cu["deleted"] or cu["deleting"] or not IN.enabled() or time.time() - (cu["inst_try"] or 0) < 60:
        return cu
    ex("UPDATE customers SET inst_try=? WHERE id=?", (time.time(), cu["id"]))
    try:
        st = IN.create(cu["id"], cu["plan"], instance_env(cu))
        state_, note = ("running" if st.get("state") == "running" else "pending"), ""
    except Exception as err:
        state_, note = "pending", str(err)[:200]
    ex("UPDATE customers SET inst=?, inst_note=? WHERE id=? AND deleted=0 AND deleting=0", (state_, note, cu["id"]))  # wurde er inzwischen entfernt, nichts mehr eintragen
    return q1("SELECT * FROM customers WHERE id=?", (cu["id"],))


@app.get("/account")
def account():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    cu = ensure_instance(cu)
    plan = PL.by_key(cu["plan"]) or PL.by_key(PL.TRIAL_KEY)
    left = KO.trial_days_left(cu["created"])
    status = (f"Trial: {left} of {KO.TRIAL_DAYS} days left" if plan["key"] == PL.TRIAL_KEY else f"Plan: {plan['name']} (active)")
    wanted = PL.by_key(cu["wanted"]) if cu["wanted"] else None
    req = (f'<p class="ok">You asked for {e(wanted["name"])}. We will activate it and contact you.</p>' if wanted else "")
    cfg = stripe_cfg()
    if cfg:
        action, hint = "/account/checkout", "Pay securely with Stripe. You can cancel any time in the billing portal."
        opts = "".join(f'<button class="sec" name="plan" value="{p["key"]}">{e(p["name"])} · {e(PL.price_label(p))}</button> ' for p in PL.PLANS
                       if p["paid"] and p["key"] != cu["plan"] and p["key"] in cfg["prices"])
    else:
        action, hint = "/account/plan", "Payment is not switched on yet. Tell us which plan you want and we activate it."
        opts = "".join(f'<button class="sec" name="plan" value="{p["key"]}">{e(p["name"])} · {e(PL.price_label(p))}</button> ' for p in PL.PLANS if p["paid"] and p["key"] != cu["plan"])
    billing = (f'<form method="post" action="/account/billing"><input type="hidden" name="_csrf" value="{csrf()}"><button class="sec">Manage billing</button></form>'
               if cfg and cu["stripe_cus"] else "")
    paid_msg = '<p class="ok">Thank you. Your plan is activated as soon as Stripe confirms the payment (usually a few seconds). Reload this page.</p>' if request.args.get("paid") else ""
    pay_note = f'<p class="note">{e(cu["pay_note"])}</p>' if cu["pay_note"] and cu["pay_note"] != "paid" else ""
    n_new = q1("SELECT COUNT(*) n FROM requests WHERE to_customer=? AND status='new'", (cu["id"],))["n"]
    reqn = f" ({n_new} new)" if n_new else ""
    design_cleanup()
    dn = design_news(cu["id"])
    dnews = (f'<p class="ok" role="status">News about your uploads: {dn} {"world or design has" if dn == 1 else "worlds or designs have"} a new status. '
             '<a href="/account/designs">See the status</a></p>') if dn else ""
    return site("Account", f'''<div class="w"><section><h2>Your profile</h2><p class="sub">{e(cu["username"])} · {e(cu["email"])}</p><p class="sub">{e(status)}</p>
<div class="card"><h3>Your instance</h3>{inst_html(cu)}</div>
<p style="margin-top:14px"><a class="btn sec" href="/designs">Design shop</a> <a class="btn sec" href="/account/designs">My designs{f" ({dn} new)" if dn else ""}</a> <a class="btn sec" href="/account/requests">Requests{reqn}</a></p>{dnews}
<h2 style="margin-top:28px">Choose a plan</h2><p class="sub">{e(hint)}</p>{paid_msg}{req if not cfg else ""}{pay_note}
<form method="post" action="{action}"><input type="hidden" name="_csrf" value="{csrf()}">{opts}</form>{billing}
<form method="post" action="/logout" style="margin-top:24px"><input type="hidden" name="_csrf" value="{csrf()}"><button class="sec">Sign out</button></form></section></div>''')


def instance_link(cu):
    """Adresse der laufenden Instanz des Kunden (eigene Domain, HTTPS ueber Caddy oder Test-Port) oder ''."""
    url = IN.instance_url(get("instance_domain"), cu["id"])
    if url:
        return url
    tp = IN.tls_port(cu["id"])
    if tp and base_url().startswith("https://"):  # ohne eigene Domain, aber mit HTTPS ueber Caddy
        return f"https://{urlparse(base_url()).hostname}:{tp}"
    port = IN.instance_port(cu["id"])
    if port:  # Test im Heimnetz ohne Domain
        host = urlparse(get("base_url")).hostname if get("base_url") else ""  # nie aus dem Host-Kopf: das Einmal-Ticket ginge sonst an eine erfundene Adresse
        if not host:
            host = request.host.rsplit(":", 1)[0] if not request.host.startswith("[") else request.host.split("]")[0] + "]"
        return f"http://{host}:{port}"
    return ""


def inst_html(cu):
    if cu["inst"] == "running":
        if instance_link(cu):
            return '<p>Your own CASORIX is running.</p><p><a class="btn" href="/open">Open CASORIX</a></p><p class="note">You are signed in automatically.</p>'
        return "<p>Your own CASORIX is running. The address will be shown here as soon as the operator has set it up.</p>"
    if cu["inst_note"]:
        return ("<p>Your own CASORIX could not be started yet. The operator can see the reason and fixes it. "
                "Reload this page in a few minutes to try again.</p>")
    return "<p>Your own CASORIX is being prepared. Reload this page in a minute.</p>"


def wake_instance(cu):
    """Vor dem Oeffnen: Instanz, die nur angelegt und nie gestartet ist ("created", z. B. Verwalter mitten im Update neu angelegt), jetzt
    starten. Sonst zeigte "Open CASORIX" HTTP ERROR 502 (ABI 2026-12-19). Bewusst gestoppte ("exited") bleiben aus. Wirft nie."""
    try:
        if (IN.status(cu["id"]) or {}).get("state") == "created":
            IN.create(cu["id"], cu["plan"], instance_env(cu))  # Verwalter startet eine vorhandene "created"-Instanz (provision)
            time.sleep(3)  # App braucht einen Moment bis zum ersten Antworten
    except Exception as e:
        print(f"WARNING: instance check failed: {e.__class__.__name__}", flush=True)


@app.get("/open")
def open_instance():
    """Nach der Anmeldung direkt in die eigene Instanz: starten falls noetig, warten, dann mit Einmal-Ticket hinein."""
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    cu = ensure_instance(cu)
    if cu["deleted"] or cu["deleting"]:
        return redirect("/login")  # wird gerade entfernt: kein Ticket, keine neue Instanz
    if cu["inst"] == "running" and IN.enabled():
        wake_instance(cu)
    url = instance_link(cu) if cu["inst"] == "running" else ""
    if url:
        tok = IN.sso_make(IN.instance_key(IN.label(cu["id"])))
        return redirect(f"{url}/sso?t={tok}")
    if cu["inst_note"] or not IN.enabled():
        return redirect("/account")  # dort steht der Grund (oder dass der Betreiber es noch einrichten muss)
    return page("Starting", '<meta http-equiv="refresh" content="3"><div class="form"><h1>Starting your CASORIX</h1>'
                '<p>This takes about a minute the first time. You will be taken there automatically.</p></div>', 200)


@app.get("/_domain_ok")
def domain_ok():
    """Fuer Caddy on_demand_tls: nur Adressen, die es wirklich gibt (Portal oder laufende Kunden-Instanz)."""
    d = (request.args.get("domain") or "").lower().strip(".")
    host = urlparse(get("base_url")).hostname or ""
    idom = get("instance_domain")
    if d and d == host:
        return "ok"
    m = re.match(r"^c([0-9]{1,9})\." + re.escape(idom) + "$", d) if idom else None
    if m and q1("SELECT 1 FROM customers WHERE id=? AND inst='running'", (int(m.group(1)),)):
        return "ok"
    abort(404)


@app.post("/account/plan")
def account_plan():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(403)
    p = PL.by_key(request.form.get("plan", ""))
    if p and p["paid"]:
        ex("UPDATE customers SET wanted=? WHERE id=?", (p["key"], cu["id"]))
    return redirect("/account")


def _oauth_page(msg, ok=False):
    # Absichtlich eine Seite statt Redirect: das Betreiber-Cookie ist SameSite=Strict und kaeme nach dem Sprung von Google nicht mit.
    body = (f'<h1>{"Google sign-in done" if ok else "Google sign-in failed"}</h1><p class="{"ok" if ok else "err"}">{e(msg)}</p>'
            '<p><a href="/setup">Continue</a></p>')
    return page("Setup", body, 200 if ok else 400)


@app.get("/oauth/google")
def oauth_google():
    pend = get("oauth_pending")
    put("oauth_pending", "")  # einmalig
    nonce, _, ts = pend.partition("|")
    st = request.args.get("state", "")
    if not nonce or not hmac.compare_digest(st.encode(), nonce.encode()) or time.time() - int(ts or 0) > 900:
        return _oauth_page("This sign-in link is not valid any more. Please start again in the setup.")
    if request.args.get("error"):
        return _oauth_page("Google reported: " + request.args.get("error", "")[:100] + ". Please start again in the setup.")
    try:
        r = GO.exchange(get("oauth_client_id"), dec(get("oauth_client_secret")), request.args.get("code", ""), base_url() + "/oauth/google")
        for k, v in (("oauth_refresh", enc(r["refresh_token"])), ("mail_auth", "oauth"), ("mail_pass", ""), ("mail_host", "smtp.gmail.com"), ("mail_port", "587"),
                     ("mail_user", r["email"]), ("mail_from", r["email"]), ("imap_host", "imap.gmail.com"), ("imap_port", "993")):
            put(k, v)
        op = operator()
        code = PM.send_test(cfg_send(), op["email"] if op else r["email"])
        for k, v in (("test_code", code), ("send_ok", "1"), ("recv_ok", "0")):
            put(k, v)
    except (GO.OAuthError, PM.MailError) as ex_:
        put("mail_auth", "")
        return _oauth_page(str(ex_))
    return _oauth_page(f"Signed in as {r['email']}. A test message was sent to your operator address.", ok=True)


@app.route("/setup", methods=["GET", "POST"])
def setup():
    if request.method == "GET":
        return render_setup()
    ip = client_ip()
    if not _setup_limit.hit(ip, 30, 3600):
        return page("Setup", "<p>Too many attempts. Please try again later.</p>", 429)
    if not csrf_ok():
        abort(403)
    f = request.form
    step = f.get("step", "")
    try:
        if not operator():
            if step != "operator":
                return render_setup()
            if not SETUP_TOKEN["v"] or not hmac.compare_digest((f.get("code") or "").encode(), SETUP_TOKEN["v"].encode()):
                return render_setup("The setup code is wrong.", status=403)
            user, email = KO.check_username(f.get("user")), KO.check_email(f.get("email"))
            pw = KO.check_password(f.get("password"), user, email)
            try:
                ex("INSERT INTO operator(username,email,pw,created) VALUES(?,?,?,?)", (user, email, KO.hash_password(pw), time.time()))
            except sqlite3.IntegrityError:
                return render_setup("An operator account exists already.", status=409)
            SETUP_TOKEN["v"] = ""
            r = redirect("/setup")
            r.set_cookie("pcl_op", cookie_for(operator()), httponly=True, samesite="Strict", secure=https(), max_age=SESSION_DAYS * 86400)
            return r
        if not op_from_cookie():
            return redirect("/admin/login")
        if step == "address":
            put("base_url", check_base(f.get("base")))
            idom = (f.get("idom") or "").strip().lower()
            if idom and not re.match(r"^[a-z0-9]([a-z0-9.-]{0,150}[a-z0-9])?\.[a-z]{2,}$", idom):
                raise ValueError("The instance domain looks wrong. Use a name like apps.example.com (no https://).")
            put("instance_domain", idom)
        elif step == "send":
            host, port = check_host(f.get("host")), check_port(f.get("port"), 587)
            user = (f.get("user") or "").strip()[:254]
            pw = f.get("password") or ""
            if not pw and get("mail_pass") and user == get("mail_user") and host == get("mail_host"):
                pw = dec(get("mail_pass"))  # Feld leer lassen = bisheriges Passwort behalten
            if user and not pw:
                raise ValueError("Please enter the password of the mail account (Gmail: an app password).")
            sender = (f.get("from") or user).strip()
            to = KO.check_email(f.get("to"))
            if not _mail_limit.hit("send", 10, 3600):
                return render_setup("Too many test messages. Please wait a little.", status=429)
            cfg = {"host": host, "port": port, "user": user, "password": pw, "from": sender}
            code = PM.send_test(cfg, to)  # MailError -> unten; cfg["port"] ist danach der Port, der wirklich ging
            port = cfg["port"]
            for k, v in (("mail_host", host), ("mail_port", str(port)), ("mail_user", user), ("mail_pass", enc(pw)), ("mail_from", sender), ("mail_auth", ""),
                         ("test_code", code), ("send_ok", "1"), ("recv_ok", "0")):
                put(k, v)
            if not get("imap_host"):  # sinnvoller Vorschlag: smtp.x -> imap.x
                put("imap_host", re.sub(r"^smtp\.", "imap.", host))
        elif step == "recv":
            host, port = check_host(f.get("host")), check_port(f.get("port"), 993)
            if not _mail_limit.hit("recv", 20, 3600):
                return render_setup("Too many checks. Please wait a little.", status=429)
            cfg = dict(cfg_send() or {}, host=host, port=port)
            _, found, count = PM.imap_check(cfg, get("test_code"))
            put("imap_host", host)
            put("imap_port", str(port))
            if not found:
                return render_setup(f"Login works ({count} messages in the inbox), but the test message is not there yet. Wait a minute and check again.")
            put("recv_ok", "1")
            put("setup_done", "1")
        elif step == "skip":
            if current_step() not in ("send", "recv"):
                return render_setup()
            for k in ("send_ok", "recv_ok", "setup_done", "mail_skipped"):
                put(k, "1")
        elif step == "google":
            cid = (f.get("client_id") or "").strip()[:200]
            sec = f.get("client_secret") or ""
            if not sec and cid == get("oauth_client_id"):
                sec = dec(get("oauth_client_secret"))
            if not cid or not sec:
                raise ValueError("Please enter the client ID and the client secret from Google.")
            if not base_url().startswith("https://"):
                raise ValueError("Google only allows https addresses. Set an https address in step 2 first (domain mode with Caddy, or a tunnel).")
            put("oauth_client_id", cid)
            put("oauth_client_secret", enc(sec))
            nonce = secrets.token_urlsafe(24)
            put("oauth_pending", f"{nonce}|{int(time.time())}")
            return redirect(GO.auth_url(cid, base_url() + "/oauth/google", nonce))
        else:
            return render_setup()
    except (ValueError, KO.AccountError, PM.MailError) as ex_:
        return render_setup(str(ex_), status=400)
    return redirect("/setup")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if not operator():
        return redirect("/setup")
    if request.method == "GET":
        return page("Login", '<h1>Operator login</h1>' + op_social_buttons() + _login_form())
    if not _login_limit.hit(client_ip(), 10, 600):
        return page("Login", "<p>Too many attempts. Please wait a few minutes.</p>", 429)
    if not csrf_ok():
        abort(403)
    ident = (request.form.get("user") or "").strip().lower()[:254]
    op = q1("SELECT * FROM operator WHERE lower(username)=? OR lower(email)=?", (ident, ident))
    good = KO.verify_password(request.form.get("password", ""), op["pw"] if op else KO.DUMMY_HASH)
    if op and good:
        r = redirect("/admin")
        r.set_cookie("pcl_op", cookie_for(op), httponly=True, samesite="Strict", secure=https(), max_age=SESSION_DAYS * 86400)
        return r
    return page("Login", '<h1>Operator login</h1>' + _login_form("Wrong user name or password."), 401)


def op_social_buttons():
    on = [k for k in SO.ORDER if social_cfg(k) and q1("SELECT 1 FROM op_identities WHERE provider=?", (k,))]
    if not on or not base_url().startswith("https://"):
        return ""
    return "".join(f'<a class="btn sec" style="display:block;margin:6px 0;text-align:center" href="/social/{k}/start?as=op">Operator sign-in with {SO.PROVIDERS[k]["name"]}</a>'
                   for k in on) + '<p><small>or with user name and password</small></p>'


def _login_form(msg=""):
    return (f'<form method="post" action="/admin/login"><input type="hidden" name="_csrf" value="{csrf()}">'
            '<input name="user" placeholder="User name or e-mail" autocomplete="username">'
            '<input type="password" name="password" placeholder="Password" autocomplete="current-password">'
            f'<div class="err">{e(msg)}</div><button>Sign in</button></form>')


@app.post("/admin/logout")
def admin_logout():
    if not csrf_ok():
        abort(403)
    r = redirect("/admin/login")
    r.delete_cookie("pcl_op")
    return r


def apply_live():
    """Veroeffentlichte Baukasten-Werte (Stufen, Preise, Texte) laden. Fehlerhafte gespeicherte Werte werden ignoriert (Standardwerte bleiben)."""
    try:
        raw = q1("SELECT v FROM settings WHERE k='site_live'")
        if raw:
            PL.apply(json.loads(raw["v"].replace("Hyperstead", "CASORIX")))  # vor der Umbenennung (2026-12-24) gespeicherte Texte
    except Exception:
        pass


def site_form_values(src):
    """Formular -> Rohwerte fuer PL.normalize."""
    f = src
    raw = {"plans": {}, "extras": {}}
    for p in PL.PLANS:
        k = p["key"]
        raw["plans"][k] = {x: f.get(f"{k}_{x}", "") for x in ("name", "price", "firms", "tagline", "cta") if f"{k}_{x}" in f}
        raw["extras"][k] = f.get(f"{k}_extras", "")
    for x in ("common", "shared_note", "price_note", "fee_pct"):
        if x in f:
            raw[x] = f[x]
    return raw


def site_page(msg="", err="", status=200):
    raw = q1("SELECT v FROM settings WHERE k='site_draft'")
    try:
        cfg = PL.normalize(json.loads(raw["v"].replace("Hyperstead", "CASORIX"))) if raw else PL.current()
    except Exception:
        cfg = PL.current()
    cfg["fee_pct"] = cfg["fee_pct"] if raw else fee_pct()
    live = bool(q1("SELECT v FROM settings WHERE k='site_live'"))
    rows = ""
    for p in PL.PLANS:
        k, c = p["key"], cfg["plans"][p["key"]]
        price = (f'<label>Price per month (EUR)</label><input name="{k}_price" value="{e(c["price"])}">' if p["paid"] else "")
        rows += (f'<div class="card" style="margin-bottom:14px"><h3>{e(k)}{" (dedicated server)" if p["dedicated"] else ""}</h3>'
                 f'<label>Name</label><input name="{k}_name" value="{e(c["name"])}">{price}'
                 f'<label>Companies (0 = unlimited)</label><input name="{k}_firms" value="{e(c["firms"])}">'
                 f'<label>Short description</label><input name="{k}_tagline" value="{e(c["tagline"])}">'
                 f'<label>Button text</label><input name="{k}_cta" value="{e(c["cta"])}">'
                 f'<label>Extra points (one per line)</label><textarea data-voice name="{k}_extras" rows="3">{e(chr(10).join(cfg["extras"].get(k, [])))}</textarea></div>')
    return page("Site builder", f'''<h1>Site builder</h1><p><a href="/admin">Back</a></p>
<p>Set up your plans, prices and texts here. Nothing changes on the public page until you press <b>Publish</b>. {"A published version is online." if live else "The default values are online."}</p>
<p class="note">Stripe has its own prices: after changing a price here, create a matching price in Stripe and enter its Price ID under <a href="/admin/payments">Payments</a>. Running customer instances restart briefly when the number of companies of their plan changes. Taxes are not calculated by the platform: write what applies (for example "Prices include VAT") into the price note.</p>
<p class="ok">{e(msg)}</p><div class="err">{e(err)}</div>
<form method="post" action="/admin/site"><input type="hidden" name="_csrf" value="{csrf()}">{rows}
<div class="card" style="margin-bottom:14px"><h3>Texts and fee</h3>
<label>Included in every plan (one per line)</label><textarea data-voice name="common" rows="6">{e(chr(10).join(cfg["common"]))}</textarea>
<label>Note about shared and dedicated servers</label><textarea data-voice name="shared_note" rows="2">{e(cfg["shared_note"])}</textarea>
<label>Price note (taxes, billing, terms)</label><textarea data-voice name="price_note" rows="2">{e(cfg["price_note"])}</textarea>
<label>Fee on paid design sales in percent</label><input name="fee_pct" value="{e(cfg["fee_pct"])}"></div>
<button name="act" value="save" class="sec">Save draft</button> <button name="act" value="publish">Publish</button> <button name="act" value="reset" class="sec">Back to default values</button></form>''', status)


@app.route("/admin/site", methods=["GET", "POST"])
def admin_site():
    if not op_from_cookie():
        return redirect("/admin/login")
    if request.method == "GET":
        return site_page()
    if not csrf_ok():
        abort(403)
    act = request.form.get("act", "save")
    try:
        if act == "reset":
            ex("DELETE FROM settings WHERE k IN ('site_draft','site_live','design_fee_pct')")
            PL.apply(PL.defaults())
            return site_page("Default values restored and published.")
        cfg = PL.normalize(site_form_values(request.form))
    except PL.ConfigError as err:
        return site_page(err=str(err), status=400)
    put("site_draft", json.dumps(cfg))
    if act != "publish":
        return site_page("Draft saved. It is not public yet.")
    old = {p["key"]: p["firms"] for p in PL.PLANS}
    put("site_live", json.dumps(cfg))
    PL.apply(cfg)
    put("design_fee_pct", str(cfg["fee_pct"]))
    n = 0
    if IN.enabled():
        for p in PL.PLANS:
            if old[p["key"]] != p["firms"]:
                for cu in q_all("SELECT * FROM customers WHERE plan=? AND inst='running'", (p["key"],)):
                    try:
                        IN.set_plan(cu["id"], p["key"], p["firms"])
                        n += 1
                    except Exception as err:
                        ex("UPDATE customers SET inst_note=? WHERE id=?", ("plan change failed: " + str(err)[:150], cu["id"]))
    return site_page("Published." + (f" {n} running instance(s) updated." if n else ""))


def backup_box():
    """Stand der naechtlichen Sicherungen der Kundenvolumen (vom Verwalter). Ohne Verwalter: nichts."""
    if not IN.enabled():
        return ""
    try:
        b = IN.backups()
    except Exception:
        return '<h2>Backups</h2><p>The instance manager is not reachable.</p>'
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(b["time"])) if b.get("time") else "never"
    bad = {k: v for k, v in (b.get("results") or {}).items() if v != "ok"}
    state_ = "running now" if b.get("running") else (f"{len(b.get('results') or {})} instance(s), {len(bad)} failed" if b.get("time") else "")
    errs = "".join(f"<li>{e(k)}: {e(v)}</li>" for k, v in bad.items())
    return (f'<h2 style="margin-top:22px">Backups</h2><p>Last run: <b>{e(when)}</b> {e(state_)}. Every night each customer volume and the portal database are saved and the last 7 copies are kept. For a copy outside this server see deploy/cloud/backup-offsite.sh.</p>'
            + (f"<ul>{errs}</ul>" if errs else "")
            + f'<form method="post" action="/admin/backup" style="margin:0"><input type="hidden" name="_csrf" value="{csrf()}"><button class="sec">Back up now</button></form>')


# ---------- Ueberwachung mit Alarm (Stufe-1-Paket, Wunsch ABI 2026-12-14) ----------
WATCH_MINUTES = max(1, int(os.environ.get("PCL_WATCH_MINUTES", "5") or 5))
WATCH_REPEAT_H = 6  # dieselbe Stoerung hoechstens alle 6 Stunden erneut melden
BACKUP_STALE_H = 26  # so alt darf die letzte Sicherung hoechstens sein


def watch_problems(cap, now=None):
    """Feste Texte (nie Kundendaten) fuer alles, was der Betreiber wissen muss. cap = Antwort von /capacity oder None (Verwalter weg). -> {schluessel: text}."""
    now = now or time.time()
    if cap is None:
        return {"verwalter": "The instance manager does not answer. New customers cannot get an instance and there are no backups."}
    p = {}
    if cap.get("full"):
        p["memory_full"] = f"The server is full ({cap.get('used_pct')}% memory in use, limit {cap.get('max_pct')}%). New customers get no instance until a second server is added."
    elif cap.get("warn"):
        p["memory_warn"] = f"The server is almost full ({cap.get('used_pct')}% memory in use, limit {cap.get('max_pct')}%). Plan a second server."
    ro = cap.get("rollout") or {}
    if ro.get("blocked"):
        p["rollout"] = f"An update stopped: instance {ro.get('failed') or '?'} did not start correctly with the new program version. The other customers keep the old version. Look at its log."
    bad = cap.get("unhealthy")
    if bad:
        p["unhealthy"] = f"{len(bad)} instance(s) do not work: {', '.join(str(x) for x in bad[:10])}."
    bk = cap.get("backups") or {}
    if cap.get("instances", 0) > 0 and not bk.get("running"):
        if not bk.get("time") or now - bk["time"] > BACKUP_STALE_H * 3600:
            p["backup_old"] = "The last backup is older than a day (or there was none yet)."
        errs = [k for k, v in (bk.get("results") or {}).items() if v != "ok"]
        if errs:
            p["backup_err"] = f"Backup failed for: {', '.join(errs[:10])}."
    return p


def watch_tick(now=None):
    """Ein Rundgang: Probleme feststellen, in settings watch_now merken (Dashboard), neue per Mail an den Betreiber. -> gesendete Schluessel."""
    now = now or time.time()
    if not IN.enabled():
        return []
    try:
        cap = IN.capacity()
    except Exception:
        cap = None
    probs = watch_problems(cap, now)
    put("watch_now", json.dumps(probs))
    try:
        sent = json.loads(get("watch_sent") or "{}")
    except ValueError:
        sent = {}
    new = [k for k in probs if now - float(sent.get(k, 0)) > WATCH_REPEAT_H * 3600]
    op, cfg = operator(), cfg_send()
    if new and op and op["email"] and cfg:
        try:
            PM.send(cfg, op["email"], "CASORIX: " + probs[new[0]][:80],
                    "\n\n".join(probs[k] for k in new) + f"\n\nDashboard: {(get('base_url') or '').rstrip('/')}/admin")
            for k in new:
                sent[k] = now
        except Exception:  # Mailstoerung: beim naechsten Rundgang erneut versuchen
            new = []
    else:
        new = []
    sent = {k: v for k, v in sent.items() if k in probs}  # behobene Stoerungen vergessen: tritt sie wieder auf, kommt wieder eine Mail
    put("watch_sent", json.dumps(sent))
    return new


def _watch_loop():
    while True:
        try:
            watch_tick()
        except Exception as err:  # die Ueberwachung darf das Portal nie stoppen
            print(f"WARNING: watch failed: {err.__class__.__name__}", flush=True)
        time.sleep(WATCH_MINUTES * 60)


def watch_now():
    try:
        return json.loads(get("watch_now") or "{}")
    except ValueError:
        return {}


def audit(who, event, detail=""):
    ex("INSERT INTO audit(ts,who,event,detail) VALUES(?,?,?,?)", (time.time(), who, event, detail[:300]))  # nie Passwoerter oder Schluessel


def anonymize_customer(cid):
    """Zeile NICHT löschen, sondern leeren: So wird die Nummer (und damit das Label c<Nummer>) nie wieder vergeben, und kein späterer
    Kunde erbt alte Designs, Lizenzen oder Verkaufszeilen. Benutzername/E-Mail beginnen mit ~ bzw. haben kein @ und können nie eingegeben werden."""
    with _lock, db() as c:
        c.execute("DELETE FROM identities WHERE customer=?", (cid,))
        c.execute("DELETE FROM licenses WHERE customer=?", (cid,))
        c.execute("DELETE FROM listings WHERE customer=?", (cid,))
        c.execute("DELETE FROM orders WHERE request_id IN (SELECT id FROM requests WHERE sender=? OR to_customer=?)", (cid, cid))
        c.execute("DELETE FROM order_files WHERE request_id IN (SELECT id FROM requests WHERE sender=? OR to_customer=?)", (cid, cid))
        c.execute("DELETE FROM billing WHERE customer=?", (cid,))
        c.execute("DELETE FROM requests WHERE sender=? OR to_customer=?", (cid, cid))
        c.execute("DELETE FROM listing_stats WHERE label=?", (f"c{cid}",))
        c.execute("DELETE FROM rank_months WHERE customer=?", (cid,))
        c.execute("DELETE FROM request_blocks WHERE owner=? OR blocked=?", (cid, cid))
        c.execute("DELETE FROM rating_reports WHERE request_id IN (SELECT request_id FROM ratings WHERE rater=? OR to_customer=?)", (cid, cid))
        c.execute("DELETE FROM ratings WHERE rater=? OR to_customer=?", (cid, cid))
        c.execute("UPDATE designs SET status='withdrawn' WHERE owner=?", (cid,))
        c.execute("UPDATE customers SET username=?, email=?, pw='', verified=0, vtoken='', vexp=0, rtoken='', rexp=0, wanted='', inst='', inst_note='',"
                  " stripe_cus='', stripe_sub='', pay_note='', design=0, deleted=1, deleting=0 WHERE id=?", (f"~deleted-{cid}", f"deleted-{cid}", cid))  # designs/design_sales bleiben (Buchhaltung)


@app.post("/admin/delete")
def admin_delete():
    """Kunde endgültig entfernen: nur mit Betreiber-Anmeldung, Formular-Schlüssel und getipptem Benutzernamen.
    Zuerst wird der Kunde gesperrt (kein /open, keine Sitzung, keine neue Instanz), dann die Instanz entfernt (Sicherung, Container, Netz, Volumen),
    dann die Zeile anonymisiert. Scheitert die Instanz, wird die Sperre aufgehoben und der Kunde bleibt wie er war."""
    op = op_from_cookie()
    if not op:
        abort(401)
    if not csrf_ok():
        abort(403)
    try:
        cid = int(request.form.get("id", ""))
    except ValueError:
        abort(400)
    cu = q1("SELECT * FROM customers WHERE id=? AND deleted=0", (cid,))
    if not cu:
        abort(404)
    if (request.form.get("confirm_name") or "").strip() != cu["username"]:
        return page("Operator", '<h1>Not deleted</h1><p class="err">The user name you typed does not match. Nothing was deleted.</p><p><a href="/admin">Back</a></p>', 400)
    drop_backups = request.form.get("drop_backups") == "1"
    no_backup = request.form.get("no_backup") == "1" or drop_backups
    ex("UPDATE customers SET deleting=1 WHERE id=?", (cid,))  # ab hier: kein /open, kein neues Ticket, keine Sitzung
    if IN.enabled() and cu["inst"]:  # '' = nie eine Instanz gehabt
        try:
            IN.purge(cid, no_backup=no_backup, drop_backups=drop_backups)
        except Exception as err:
            ex("UPDATE customers SET deleting=0, inst='pending' WHERE id=?", (cid,))  # der Container kann schon weg sein: beim nächsten /open wird er neu angelegt, die Entfernung lässt sich wiederholen
            audit(op["username"], "customer_delete_failed", f"id={cid} {str(err)[:150]}")
            return page("Operator", f'<h1>Not deleted</h1><p class="err">The instance could not be removed: {e(str(err)[:200])}</p><p>The customer is unchanged and can sign in again. You can repeat the removal.</p><p><a href="/admin">Back</a></p>', 502)
    stripe = f" stripe_sub={cu['stripe_sub']}" if cu["stripe_sub"] else ""
    anonymize_customer(cid)  # damit endet auch jede Sitzung und jedes Ticket
    audit(op["username"], "customer_deleted", f"id={cid} backup={'dropped' if drop_backups else 'no' if no_backup else 'yes'}{stripe}")
    return redirect("/admin")


@app.post("/admin/backup")
def admin_backup():
    if not op_from_cookie():
        abort(401)
    if not csrf_ok():
        abort(403)
    try:
        IN.backup_run()
    except Exception:
        pass
    return redirect("/admin")


OVERRIDE_HTML = ('<div class="warn"><b>The AI check is missing or did not pass.</b> Approve only if you looked at the whole world yourself, pictures included. '
                 'The server rule check (allowed fields, safe SVG, pictures re-drawn) still runs.'
                 '<label style="display:flex;gap:6px;align-items:center;color:inherit"><input type="checkbox" name="confirm" value="1" style="width:auto;margin:0"> I looked at it myself</label>'
                 '<button name="act" value="approve_anyway">Approve anyway</button></div>')

DASH_CSS = """<style>.box{width:min(1040px,100%)}.dtop{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:14px 0 6px}
.tile{display:block;border:1px solid #27272b;border-radius:12px;padding:12px;background:#0b0b0c;color:inherit;text-decoration:none}
.tile b{display:block;font-size:24px;line-height:1.2}.tile span{font-size:13px;color:#9a9aa2}.tile.hot{border-color:#f97316}.tile.bad{border-color:#ff8a8a}.tile.good b{color:#8ad9a0}
.dsec{border-top:1px solid #27272b;margin-top:22px;padding-top:6px}.dsec h2{font-size:17px;margin:10px 0}
.appr{border:1px solid #f97316;border-radius:12px;padding:12px;margin:10px 0}.appr h3{margin:0 0 4px;font-size:16px}
.areas{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}.areas a{display:block;border:1px solid #27272b;border-radius:10px;padding:10px;text-decoration:none}
.areas a small{margin-top:2px}.todo li{margin:4px 0}details>summary{cursor:pointer}
@media(max-width:600px){.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tile b{font-size:20px}.areas{grid-template-columns:minmax(0,1fr)}}</style>"""

DASH_DONE = {"approved": ("ok", "Approved: the design is live in the shop."),
             "rejected": ("ok", "Rejected. The designer gets a message and 14 days to change it, then it is deleted."),
             "recheck": ("ok", "The AI check runs again in the background. It can take a few minutes: reload this page."),
             "confirm": ("err", "Not approved: tick “I looked at it myself” first."),
             "rules": ("err", "Not approved: the design no longer passes the server rule check."),
             "error": ("err", "Not possible: the design was already decided or changed. Look at the list below.")}  # feste Texte, nichts aus der Adresse wird angezeigt


@app.post("/admin/decide")
def admin_decide():
    """Freigeben/Ablehnen direkt vom Dashboard (Wunsch ABI 2026-12-13). Gleiche Regeln wie /admin/designs (design_decide), danach zurueck."""
    op = op_from_cookie()
    if not op:
        abort(401)
    if not csrf_ok():
        abort(403)
    try:
        did, act = int(request.form.get("id", "")), request.form.get("act", "")
        if act == "recheck":  # im Hintergrund: die Kette kann einige Minuten dauern, die Seite soll nicht haengen
            d = q1("SELECT status FROM designs WHERE id=?", (did,))
            if not d or d["status"] not in OVERRIDE_FROM or not ex_n("UPDATE designs SET status='review', updated=? WHERE id=? AND status=?", (time.time(), did, d["status"])):
                raise ValueError("not possible")
            threading.Thread(target=run_review, args=(did,), daemon=True).start()
            done = "recheck"
        else:
            design_decide(did, act, op["username"], request.form.get("reason", ""), request.form.get("confirm") == "1")
            done = "approved" if act.startswith("approve") else "rejected"
    except ValueError as err:
        done = "confirm" if "Tick the box" in str(err) else "error"
    except DS.DesignError:
        done = "rules"
    return redirect(f"/admin?done={done}#approve", 303)


def dash_card(d, tok):
    """Eine Einreichung mit allem, was der Betreiber zum Entscheiden braucht: Vorschau, PNGs, Stand, Bericht, Ja/Nein."""
    green = d["status"] == "ai_pass"
    return (f'<div class="appr"{"" if green else " style=\"border-color:#ff8a8a\""}><h3>#{d["id"]} {e(d["name"])}</h3>'
            f'<small style="margin:0">{e(design_word(d).capitalize())} by {e(design_owner(d))} · {e(eur(d["price"]))}'
            f' · since {e(time.strftime("%Y-%m-%d %H:%M", time.localtime(d["updated"] or d["created"])))}</small>'
            f'<p style="margin:6px 0"><b>{e(STATUS_TXT.get(d["status"], d["status"]))}</b></p><p style="margin:6px 0">{e(d["descr"])}</p>'
            f'{design_preview(d)}{design_rasters(d)}<div style="margin-top:6px">{design_report(d["report"])}</div>'
            f'<form method="post" action="/admin/decide" style="margin:8px 0 0">{tok}<input type="hidden" name="id" value="{d["id"]}">'
            + ('<button name="act" value="approve">Approve and publish</button> ' if green else OVERRIDE_HTML)
            + '<input name="reason" maxlength="300" placeholder="Reason for the designer (only if you reject)" style="width:min(320px,100%)">'
            f'<button class="sec" name="act" value="reject">Reject (designer gets {REJECT_DAYS} days to change it)</button>'
            + ("" if green else '<button class="sec" name="act" value="recheck">Run the AI check again</button>') + '</form>'
            f'<small><a href="/admin/designs#d{d["id"]}">Open in the design shop admin</a></small></div>')


def dash_approvals(tok):
    """Kasten 'Waiting for your decision' (Wunsch ABI 2026-12-13: alles sehen und Ja/Nein entscheiden): zuerst alle gruenen,
    dann alle, deren KI-Pruefung haengt, nicht klar ist oder nicht bestanden hat."""
    green = q_all("SELECT * FROM designs WHERE status='ai_pass' ORDER BY updated ASC LIMIT 50")
    other = q_all("SELECT * FROM designs WHERE status IN (%s) ORDER BY updated ASC LIMIT 50" % ",".join("?" * len(OVERRIDE_FROM)), OVERRIDE_FROM)
    if not green and not other:
        return green, other, '<p>Nothing waits for your decision. Every new world or design shows up here, with or without a finished AI check.</p>'
    out = ""
    if green:
        out += ('<h3 style="margin:10px 0 4px">All green: both review AIs passed these</h3>'
                '<p>Nothing is published until you approve. PNG pictures are not read by the AIs: look at them first.</p>'
                + "".join(dash_card(d, tok) for d in green))
    if other:
        out += ('<h3 style="margin:14px 0 4px">AI check not finished, not clear or not passed</h3>'
                '<p>You can run the check again, reject, or approve anyway after looking at it yourself.</p>'
                + "".join(dash_card(d, tok) for d in other))
    return green, other, out


def dash_recent():
    """Letzte Einreichungen mit Stand, damit nichts still verschwindet (z. B. vom Designer zurueckgezogen)."""
    rows = q_all("SELECT * FROM designs ORDER BY updated DESC LIMIT 12")
    if not rows:
        return "<p>No submissions yet.</p>"
    return ("<table><tr><th>Submission</th><th>Status</th></tr>" + "".join(
        f'<tr><td>#{d["id"]} {e(d["name"])}<br><small>by {e(design_owner(d))}</small></td><td>{e(STATUS_TXT.get(d["status"], d["status"]))}'
        + (f'<br><small>Deleted on {e(day(d["delete_after"]))}</small>' if d["status"] == "rejected" and d["delete_after"] else "")
        + "</td></tr>" for d in rows) + '</table><p><a href="/admin/designs">All submissions</a></p>')


@app.get("/admin")
def admin():
    if not operator():
        return redirect("/setup")
    if not op_from_cookie():
        return redirect("/admin/login")
    s = state()
    if not s["done"]:
        return redirect("/setup")
    tok = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    design_cleanup()
    green, other, appr_html = dash_approvals(tok)
    waiting = green + other
    in_check = q1("SELECT COUNT(*) n FROM designs WHERE status IN ('review','needs_ai','ai_unknown')")["n"]
    live = q1("SELECT COUNT(*) n FROM designs WHERE status='approved'")["n"]
    rate_n = q1("SELECT COUNT(*) n FROM ratings g WHERE g.status IN ('check','held') OR EXISTS(SELECT 1 FROM rating_reports p WHERE p.request_id=g.request_id AND p.handled=0)")["n"]
    with _lock, db() as c:
        cus = c.execute("SELECT * FROM customers WHERE deleted=0 ORDER BY id DESC LIMIT 200").fetchall()
    opts = "".join(f'<option value="{p["key"]}">{e(p["name"])}</option>' for p in PL.PLANS)
    trs = "".join(
        f'<tr><td>{e(u["username"])}<br><small>{e(u["email"])}</small></td><td>{e(u["plan"])}' + (f' <span class="pill">wants {e(u["wanted"])}</span>' if u["wanted"] else "")
        + f'<br><small>instance: {e(u["inst"] or "-")}</small>' + (f'<br><small class="err">{e(u["inst_note"])}</small>' if u["inst_note"] else "")
        + (f'<form method="post" action="/admin/retry" style="margin:4px 0 0"><input type="hidden" name="_csrf" value="{csrf()}"><input type="hidden" name="id" value="{u["id"]}">'
           f'<button class="sec">{"Retry instance" if u["inst"] != "running" else "Apply settings to instance"}</button></form>') + '</td>'
        f'<td><form method="post" action="/admin/activate" style="margin:0"><input type="hidden" name="_csrf" value="{csrf()}"><input type="hidden" name="id" value="{u["id"]}">'
        f'<select name="plan">{opts}</select><button class="sec">Set plan</button></form>'
        f'<form method="post" action="/admin/setpw" style="margin:6px 0 0"><input type="hidden" name="_csrf" value="{csrf()}"><input type="hidden" name="id" value="{u["id"]}">'
        '<input type="text" name="password" placeholder="New password" autocomplete="off" style="width:60%"><button class="sec">Set password</button></form>'
        f'<details style="margin:10px 0 0"><summary>Delete customer…</summary>'
        f'<form method="post" action="/admin/delete" style="margin:6px 0 0"><p class="err">Removes the instance, its data and its database for good. The user name is not freed for reuse of the old data.</p>'
        f'<input type="hidden" name="_csrf" value="{csrf()}"><input type="hidden" name="id" value="{u["id"]}">'
        f'<input type="text" name="confirm_name" placeholder="Type the user name to delete" autocomplete="off" required style="width:60%">'
        f'<label style="display:block"><input type="checkbox" name="no_backup" value="1" style="width:auto"> no final backup (older backups stay)</label>'
        f'<label style="display:block"><input type="checkbox" name="drop_backups" value="1" style="width:auto"> also delete all backups of this customer (no way back)</label>'
        + ('<small class="err">Has a Stripe subscription: cancel it in Stripe yourself.</small>' if u["stripe_sub"] else "") +
        '<button class="sec">Delete customer</button></form></details></td></tr>' for u in cus)
    ais = [review_cfg(1), review_cfg(2)]
    ai_ok = sum(1 for c in ais if c)
    same = bool(ais[0] and ais[1] and DR.same_ai(ais[0], ais[1]))
    wants = sum(1 for u in cus if u["wanted"])
    broken = [u for u in cus if u["inst_note"]]
    pay_on = bool(stripe_cfg())

    def tile(n, label, href, cls=""):
        return f'<a class="tile {cls}" href="{href}"><b>{e(str(n))}</b><span>{e(label)}</span></a>'
    tiles = ('<div class="tiles">'
             + tile(len(waiting), "waiting for your decision", "#approve", "hot" if waiting else "")
             + tile(in_check, "in the AI check or stuck", "#approve", "hot" if in_check else "")
             + tile(live, "live in the shop", "/designs")
             + tile(rate_n, "customer ratings to look at", "/admin/ratings", "hot" if rate_n else "")
             + tile(len(cus), "customers" + (f" ({wants} want a plan)" if wants else ""), "#customers", "hot" if wants else "")
             + tile(f"{ai_ok} of 2", "review AIs ready", "/admin/designs", "bad" if ai_ok < 2 or same else "good")
             + tile("on" if pay_on else "off", "payments (Stripe)", "/admin/payments", "good" if pay_on else "")
             + "</div>")
    todo = []
    if ai_ok < 2:
        todo.append('Set up both review AIs, otherwise no world or design can pass: <a href="/admin/designs">Design shop</a>. ' + e(" ".join(review_summary(n) for n in (1, 2))))
    if other:
        todo.append(f'{len(other)} submission(s) without a finished or passed AI check: decide them under <a href="#approve">Waiting for your decision</a>.')
    if same:
        todo.append('AI 1 and AI 2 are the same model. Choose a different model for AI 2: <a href="/admin/designs">Design shop</a>.')
    if not cfg_send():
        todo.append("No mail server for sending: you and your customers get no e-mails about new statuses.")
    bad = [SO.PROVIDERS[k]["name"] for k in SO.ORDER if social_problem(k)]
    if bad:  # Knopf auf der Anmeldeseite fehlt, obwohl ein Zugang eingetragen ist
        todo.append(f'Sign-in button hidden: {e(", ".join(bad))}. <a href="/admin/social">Social sign-in</a> says why.')
    elif any(social_cfg(k) for k in SO.ORDER) and not base_url().startswith("https://"):
        todo.append("Sign-in buttons hidden: the public address is not https.")
    for txt in watch_now().values():
        todo.append(e(txt))
    for u in broken[:5]:
        todo.append(f'Instance of {e(u["username"])}: {e(u["inst_note"])} (<a href="#customers">Customers</a>)')
    if wants:
        todo.append(f'{wants} customer(s) asked for a plan: <a href="#customers">Customers</a>.')
    todo_html = ('<ul class="todo">' + "".join(f"<li>{x}</li>" for x in todo) + "</ul>") if todo else '<p class="ok">All fine. Nothing else needs you right now.</p>'
    done = DASH_DONE.get(request.args.get("done", ""))
    note = f'<div class="{done[0]}" role="status">{e(done[1])}</div>' if done else ""
    areas = "".join(f'<a href="{h}">{e(t)}<small>{e(x)}</small></a>' for h, t, x in (
        ("/admin/designs", "Design shop", "Review AIs, all submissions, add a world yourself"),
        ("/admin/payments", "Payments (Stripe)", "Keys, prices, webhook"),
        ("/admin/ratings", "Customer ratings", "Held ratings and reports"),
        ("/admin/site", "Site builder", "Plans, prices, texts of the start page"),
        ("/admin/social", "Social sign-in", "Google and other sign-in buttons")))
    rows = [("Operator", operator()["username"]), ("Public address", get("base_url")), ("Mail sending", f'{get("mail_user")} via {get("mail_host")}:{get("mail_port")}'),
            ("Mail receiving", f'{get("imap_host")}:{get("imap_port")}')]
    settings_html = ("".join(f"<p><b>{e(a)}</b><br>{e(b)}</p>" for a, b in rows)
                     + f'<form method="post" action="/admin/address" style="margin:0 0 14px">{tok}'
                     f'<input name="base" value="{e(get("base_url"))}" placeholder="https://example.com" style="width:70%"><button class="sec">Change address</button></form>')
    cust_html = (f'<table><tr><th>Customer</th><th>Plan</th><th></th></tr>{trs}</table>' if cus else "<p>No customers yet.</p>")
    body = (f'{DASH_CSS}<div class="dtop"><h1>Operator dashboard</h1><form method="post" action="/admin/logout" style="margin:0">{tok}<button class="sec" style="margin:0">Sign out</button></form></div>'
            f'{note}{tiles}'
            f'<div class="dsec" id="approve"><h2>Waiting for your decision ({len(waiting)})</h2>{appr_html}</div>'
            f'<div class="dsec"><h2>Latest submissions</h2>{dash_recent()}</div>'
            f'<div class="dsec"><h2>Needs your attention</h2>{todo_html}</div>'
            f'<div class="dsec"><h2>Areas</h2><div class="areas">{areas}</div></div>'
            f'<div class="dsec" id="customers"><details{" open" if len(cus) <= 5 or wants or broken else ""}><summary><h2 style="display:inline">Customers ({len(cus)})</h2></summary>{cust_html}</details></div>'
            + (f'<div class="dsec">{bk}</div>' if (bk := backup_box()) else "")
            + f'<div class="dsec"><details><summary><h2 style="display:inline">Settings</h2></summary>{settings_html}</details></div>')
    return page("Operator", body)



# ---------- Zahlung (Stripe) ----------
def stripe_cfg():
    """Schluessel + Webhook-Geheimnis + Preis-Nummern je Stufe, oder None solange nicht alles eingetragen ist."""
    key, wh = dec(get("stripe_key")), dec(get("stripe_whsec"))
    prices = {p["key"]: get("stripe_price_" + p["key"]) for p in PL.PLANS if p["paid"]}
    if not (SA.valid_key(key) and SA.valid_secret(wh)) or not any(SA.valid_price(v) for v in prices.values()):
        return None
    return {"key": key, "whsec": wh, "prices": {k: v for k, v in prices.items() if SA.valid_price(v)}}


def firms_of(plan_key):
    return (PL.by_key(plan_key) or PL.by_key(PL.TRIAL_KEY))["firms"]


def apply_plan(cid, plan_key, note=""):
    """Stufe eines Kunden setzen und die laufende Instanz anpassen."""
    ex("UPDATE customers SET plan=?, wanted=CASE WHEN wanted=? THEN '' ELSE wanted END, pay_note=? WHERE id=?", (plan_key, plan_key, note, cid))
    cu = q1("SELECT * FROM customers WHERE id=?", (cid,))
    if cu and cu["inst"] == "running" and IN.enabled():
        try:
            IN.set_plan(cid, plan_key, firms_of(plan_key))
            ex("UPDATE customers SET inst_note='' WHERE id=?", (cid,))
        except Exception as err:
            ex("UPDATE customers SET inst_note=? WHERE id=?", ("plan change failed: " + str(err)[:150], cid))


def plan_for_price(cfg, price_id):
    return next((k for k, v in cfg["prices"].items() if v == price_id), "")


def handle_stripe_event(ev, cfg):
    obj = (ev.get("data") or {}).get("object") or {}
    t = ev["type"]
    if t == "checkout.session.completed" and obj.get("mode") == "payment" and (obj.get("metadata") or {}).get("kind") == "design":
        grant_design(obj)
    elif t == "checkout.session.completed":
        if obj.get("mode") != "subscription" or obj.get("payment_status") not in ("paid", "no_payment_required"):
            return
        try:
            cid = int(obj.get("client_reference_id") or 0)
        except ValueError:
            return
        plan = (obj.get("metadata") or {}).get("plan", "")
        pl = PL.by_key(plan)
        if not q1("SELECT 1 FROM customers WHERE id=?", (cid,)) or not pl or not pl["paid"] or plan not in cfg["prices"]:
            return
        ex("UPDATE customers SET stripe_cus=?, stripe_sub=? WHERE id=?", (str(obj.get("customer") or "")[:80], str(obj.get("subscription") or "")[:80], cid))
        apply_plan(cid, plan, "paid")
    elif t in ("customer.subscription.updated", "customer.subscription.deleted"):
        cu = q1("SELECT * FROM customers WHERE stripe_sub=? AND stripe_sub!=''", (str(obj.get("id") or ""),))
        if not cu:
            return
        status = "canceled" if t.endswith("deleted") else obj.get("status", "")
        if status in ("active", "trialing"):
            items = ((obj.get("items") or {}).get("data") or [{}])
            plan = plan_for_price(cfg, (items[0].get("price") or {}).get("id", ""))
            if plan and plan != cu["plan"]:
                apply_plan(cu["id"], plan, "paid")
            else:
                ex("UPDATE customers SET pay_note='paid' WHERE id=?", (cu["id"],))
        elif status in ("canceled", "unpaid", "incomplete_expired"):
            apply_plan(cu["id"], PL.TRIAL_KEY, "subscription ended")  # Daten bleiben, nach der Testzeit ist die Instanz gesperrt
        elif status == "past_due":
            ex("UPDATE customers SET pay_note='payment overdue' WHERE id=?", (cu["id"],))


@app.post("/stripe/webhook")
def stripe_webhook():
    cfg = stripe_cfg()
    if not cfg:
        abort(404)
    try:
        ev = SA.verify(request.get_data(), request.headers.get("Stripe-Signature", ""), cfg["whsec"])
    except SA.StripeError:
        abort(400)
    if q1("SELECT 1 FROM stripe_events WHERE id=?", (str(ev["id"])[:100],)):
        return "ok"  # schon verarbeitet (Stripe wiederholt Ereignisse)
    handle_stripe_event(ev, cfg)
    ex("INSERT OR IGNORE INTO stripe_events(id,ts) VALUES(?,?)", (str(ev["id"])[:100], time.time()))
    return "ok"


@app.post("/account/checkout")
def account_checkout():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(403)
    cfg, p = stripe_cfg(), PL.by_key(request.form.get("plan", ""))
    if not cfg or not p or not p["paid"] or p["key"] not in cfg["prices"]:
        return redirect("/account")
    base = base_url()
    try:
        url = SA.checkout(cfg["key"], cfg["prices"][p["key"]], cu["id"], cu["email"], p["key"], base + "/account?paid=1", base + "/account", cu["stripe_cus"] or "")
    except SA.StripeError as err:
        ex("UPDATE customers SET pay_note=? WHERE id=?", ("checkout failed: " + str(err)[:150], cu["id"]))
        return redirect("/account")
    return redirect(url, 303)


@app.post("/account/billing")
def account_billing():
    cu = customer_from_cookie()
    cfg = stripe_cfg()
    if not cu or not cfg or not cu["stripe_cus"]:
        return redirect("/account")
    if not csrf_ok():
        abort(403)
    try:
        return redirect(SA.portal(cfg["key"], cu["stripe_cus"], base_url() + "/account"), 303)
    except SA.StripeError as err:
        ex("UPDATE customers SET pay_note=? WHERE id=?", ("billing portal failed: " + str(err)[:150], cu["id"]))
        return redirect("/account")


@app.route("/admin/payments", methods=["GET", "POST"])
def admin_payments():
    if not op_from_cookie():
        return redirect("/admin/login")
    msg = ok = ""
    if request.method == "POST":
        if not csrf_ok():
            abort(403)
        f = request.form
        key, wh = (f.get("key") or "").strip(), (f.get("whsec") or "").strip()
        try:
            if key:
                if not SA.valid_key(key):
                    raise ValueError("The secret key looks wrong (it starts with sk_test_ or sk_live_).")
                put("stripe_key", enc(key))
            if wh:
                if not SA.valid_secret(wh):
                    raise ValueError("The webhook secret looks wrong (it starts with whsec_).")
                put("stripe_whsec", enc(wh))
            for p in PL.PLANS:
                if p["paid"]:
                    v = (f.get("price_" + p["key"]) or "").strip()
                    if v and not SA.valid_price(v):
                        raise ValueError(f"The price ID for {p['name']} looks wrong (it starts with price_).")
                    put("stripe_price_" + p["key"], v)
            ok = "Saved."
        except ValueError as err:
            msg = str(err)
    key = dec(get("stripe_key"))
    state_ = "ON (" + SA.mode_of(key) + " mode)" if stripe_cfg() else "OFF (not complete yet)"
    prices = "".join(f'<label>Price ID {e(p["name"])} ({e(PL.price_label(p))} on the page)</label><input name="price_{p["key"]}" value="{e(get("stripe_price_" + p["key"]))}" placeholder="price_...">'
                     for p in PL.PLANS if p["paid"])
    hook = e(base_url() + "/stripe/webhook")
    return page("Payments", f'''<h1>Payments with Stripe</h1><p>Status: <b>{e(state_)}</b></p>
<p>1. In Stripe create one recurring price per plan and enter the price IDs below. The prices must match the prices shown on your page.<br>
2. Add a webhook endpoint with the address <code>{hook}</code> and the events <code>checkout.session.completed</code>, <code>customer.subscription.updated</code>, <code>customer.subscription.deleted</code>, then enter its signing secret.<br>
3. Use test mode first. Leave a field empty to keep the stored value.</p>
<form method="post" action="/admin/payments"><input type="hidden" name="_csrf" value="{csrf()}">
<label>Secret key</label><input type="password" name="key" autocomplete="new-password" placeholder="{e(masked(key) or "sk_test_...")}">{stored_hint(key)}
<label>Webhook signing secret</label><input type="password" name="whsec" autocomplete="new-password" placeholder="{e(masked(dec(get("stripe_whsec"))) or "whsec_...")}">{stored_hint(dec(get("stripe_whsec")))}
{prices}<div class="err">{e(msg)}</div><div class="ok">{e(ok)}</div><button>Save</button> <a class="btn sec" style="padding:10px 16px;border-radius:8px;text-decoration:none;color:#fff" href="/admin">Back</a></form>''')



# ---------- Design-Shop (Schritt 7) ----------
FEE_DEFAULT = 30  # Vermittlungsgebuehr in Prozent: PLATZHALTER, ABI legt sie fest


def fee_pct():
    try:
        return max(0, min(100, int(get("design_fee_pct", str(PL.FEE_PCT)))))
    except ValueError:
        return FEE_DEFAULT


REVIEW_CUSTOM = "custom"  # eigene OpenAI-kompatible Adresse


def _review_providers():
    """Pruef-KIs: dieselben Online-Anbieter wie fuer die Agenten der Kunden (Wunsch ABI 2026-12-13: Gemini, Grok usw.), ohne lokale Modelle,
    CLI-Abos und Plaene nur fuer Programmierwerkzeuge (CLOUD_EXCLUDED), ohne Bedrock/Vertex/Azure (eigene Anmeldung je Region/Projekt)."""
    out = {}
    for pid, c in AN.PROVIDERS.items():
        if pid in AN.CLOUD_EXCLUDED or pid == "mock" or c.get("kind", "openai") not in DR.REVIEW_KINDS or c.get("auth") in ("vertex", "azure") \
                or not str(c.get("url") or "").startswith("https://"):
            continue
        out[pid] = dict(c, native="gemini") if pid == "gemini" else c
    return dict(sorted(out.items(), key=lambda kv: kv[1]["label"].lower()))


REVIEW_PROVIDERS = _review_providers()


def review_choice(n=1):
    """Gespeicherter Anbieter der Pruef-KI n; alte Einstellung 'openai' MIT eigener Adresse = eigene Adresse."""
    pre = "review_" if n == 1 else "review2_"
    prov = get(pre + "provider")
    return REVIEW_CUSTOM if prov == "openai" and get(pre + "base") else prov


def review_cfg(n=1):
    """n=1: Pruef-KI A (Waechter, auch fuer Bewertungen), n=2: zweite, andere KI B (Kurator) nur fuer Designs/Welten (Wunsch ABI 2026-12-13)."""
    pre = "review_" if n == 1 else "review2_"
    prov, key, model, base = review_choice(n), dec(get(pre + "key")), get(pre + "model"), (get(pre + "base") or "").rstrip("/")
    if not key or not model:
        return None
    if prov == REVIEW_CUSTOM:
        if not base.startswith("https://"):
            return None
        return {"provider": REVIEW_CUSTOM, "kind": "openai", "url": base + "/chat/completions", "key": key, "model": model, "base_url": base}
    ent = REVIEW_PROVIDERS.get(prov)
    if not ent:
        return None
    kind = "gemini" if ent.get("native") == "gemini" else ent.get("kind", "openai")  # Gemini ueber die eigene Schnittstelle (neue AQ.-Schluessel)
    return {"provider": prov, "kind": kind, "url": ent["url"], "key": key, "model": model, "auth": ent.get("auth")}


def review_summary(n):
    """Kurzzeile fuer die Meldung nach dem Speichern: Anbieter, Modell, Schluessel nur maskiert."""
    pre = "review_" if n == 1 else "review2_"
    prov = review_choice(n)
    if not prov:
        return f"AI {n}: off."
    label = "own address" if prov == REVIEW_CUSTOM else (REVIEW_PROVIDERS.get(prov) or {}).get("label", prov)
    key = masked(dec(get(pre + "key")))
    state_ = "ready" if review_cfg(n) else "not complete (" + ", ".join(x for x, v in (("model", get(pre + "model")), ("API key", key)) if not v) + " missing)"
    return f"AI {n}: {label}, model {get(pre + 'model') or '-'}, key {key or '-'}, {state_}."


def design_report(rep):
    """Pruefbericht je KI als eigene Zeile (Verwaltungsseite)."""
    parts = [x.strip() for x in re.split(r";\s*(?=AI [12] \()", rep or "") if x.strip()]
    return "<br>".join(f"<small>{e(x)}</small>" for x in parts)


def notify_design_green(d):
    """Betreiber per Mail: beide KIs gruen, Freigabe wartet auf sein OK. Ohne Mailserver steht es nur in /admin/designs. Nie Designinhalt in der Mail."""
    op, cfg = operator(), cfg_send()
    if not (op and op["email"] and cfg):
        return False
    try:
        PM.send(cfg, op["email"], f"All green: design #{d['id']} waits for your OK",
                f"Both review AIs passed the design #{d['id']} \"{d['name'][:60]}\".\n\nNothing is published yet. Look at it and approve or reject it on your dashboard:\n"
                f"{(get('base_url') or '').rstrip('/')}/admin")
        return True
    except Exception:  # Mailstoerung aendert nichts am Status
        return False


def eur(c):
    return f"{c / 100:.2f} €".replace(".", ",") if c else "Free"


def run_review(did):
    """Prueft ein eingereichtes Design mit der Pruef-KI. Nur 'pass' erlaubt dem Betreiber die Freigabe; alles andere nicht."""
    d = q1("SELECT * FROM designs WHERE id=?", (did,))
    if not d:
        return "No such design."
    if d["status"] not in ("review", "needs_ai", "ai_fail", "ai_unknown", "ai_pass"):
        return f"Not checked again: the design is already “{STATUS_TXT.get(d['status'], d['status'])}”."
    cfg, cfg2 = review_cfg(1), review_cfg(2)
    if not cfg or not cfg2:
        rep = "The review AIs are not set up yet (two different AIs are needed). The operator has to set them up first."
        ex("UPDATE designs SET status='needs_ai', report=? WHERE id=?", (rep, did))
        return rep
    try:
        res = DR.review_chain(DS.validate(d["data"]), cfg, cfg2)
        st = "ai_" + res["verdict"]
        rep = res["verdict"].upper() + ": " + ("; ".join(res["findings"]) or "no findings")
    except (DR.ReviewError, DS.DesignError) as err:
        st, rep = "needs_ai", "Review not possible: " + str(err)[:200]
    n = ex_n("UPDATE designs SET status=?, report=?, updated=? WHERE id=? AND status IN ('review','needs_ai','ai_fail','ai_unknown','ai_pass')", (st, rep[:1500], time.time(), did))
    if n and st == "ai_pass" and d["status"] != "ai_pass":  # nur beim Wechsel auf gruen, nicht bei jeder erneuten Pruefung
        notify_design_green(d)
    if n and st in ("ai_pass", "ai_fail") and d["status"] != st:  # Designer bekommt den Stand, nie den KI-Bericht (Wunsch ABI 2026-12-13)
        notify_designer(d, st)
    return rep


# Was der Kunde ueber seine Einreichung sieht (Wunsch ABI 2026-12-13): verstaendlicher Stand, nie interne KI-Pruefdetails
CUSTOMER_STATUS = {"review": ("Received: the automatic safety check is running.", ""),
                   "needs_ai": ("Received: waiting for the automatic safety check.", ""),
                   "ai_unknown": ("Received: the check is not finished yet. We look at it.", ""),
                   "ai_pass": ("Passed the automatic safety check. CASORIX gives the final OK next.", "ok"),
                   "ai_fail": ("Not accepted: it did not pass the automatic safety check. Nothing was published. Please change it and upload it again.", "err"),
                   "approved": ("Live in the shop.", "ok"),
                   "rejected": ("Not accepted by CASORIX. Nothing was published. You can change it and submit it again.", "err"),
                   "withdrawn": ("Withdrawn by you.", "")}
DESIGN_NEWS = ("ai_pass", "ai_fail", "approved", "rejected")  # Staende, die als neue Nachricht zaehlen
REJECT_DAYS = 14  # Wunsch ABI 2026-12-13: nach "Nein" 14 Tage Zeit zum Aendern, dann wird die Einreichung geloescht
REMIND_DAYS = 7   # Erinnerung, wenn noch so viele Tage bleiben
OVERRIDE_FROM = ("review", "needs_ai", "ai_unknown", "ai_fail")  # Betreiber darf ohne fertige KI-Pruefung entscheiden (Warnung + Haken)
FIXABLE = ("rejected", "ai_fail")  # Designer darf eine geaenderte Fassung derselben Einreichung schicken


def day(ts):
    return time.strftime("%Y-%m-%d", time.localtime(ts)) if ts else ""


def clean_reason(txt):
    """Grund fuer den Designer: eine Zeile Klartext, ohne Steuerzeichen, max. 300 Zeichen."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", str(txt or ""))).strip()[:300]


def design_word(d):
    return "world" if design_is_world(d) else "design"


def notify_designer(d, st, reason=""):
    """Mail an den Designer ueber den neuen Stand (nur Kunden, nur mit Mailserver). Name nur gekuerzt, nie Bericht oder Inhalt."""
    if not d["owner"] or st not in DESIGN_NEWS:
        return False
    cu, cfg = q1("SELECT * FROM customers WHERE id=? AND deleted=0", (d["owner"],)), cfg_send()
    if not (cu and cu["email"] and cu["verified"] and cfg):
        return False
    w, name = design_word(d), clean_reason(d["name"])[:60]
    head = {"ai_pass": f"Your {w} “{name}” passed the check", "ai_fail": f"Your {w} “{name}” was not accepted",
            "approved": f"Your {w} “{name}” is live in the shop", "rejected": f"Your {w} “{name}” was not accepted"}[st]
    body = CUSTOMER_STATUS[st][0] + (f"\n\nReason: {clean_reason(reason)}" if st == "rejected" and clean_reason(reason) else "")
    if st == "rejected" and d["delete_after"]:
        body += f"\n\nYou have until {day(d['delete_after'])} to change it and submit it again. After that it is deleted."
    if st == "ai_pass":
        body += " You get another message then."
    if st in ("ai_fail", "rejected"):
        body += f"\n\nHow to make a {w} that passes: {(get('base_url') or '').rstrip('/')}/designs/guide"
    try:
        PM.send(cfg, cu["email"], head, body + f"\n\nSee the status of all your uploads: {(get('base_url') or '').rstrip('/')}/account/designs")
        return True
    except Exception:  # Mailstoerung aendert nichts am Stand, er steht im Kundenbereich
        return False


def design_decide(did, act, who, reason="", confirm=False):
    """Freigeben/ablehnen, gemeinsam fuer das Dashboard /admin und /admin/designs. Bedingtes UPDATE: nie zwei Entscheidungen. -> Meldung
    approve = nach gruener Pruefkette; approve_anyway = ohne fertige/bestandene KI-Pruefung, nur mit Haken (Wunsch ABI 2026-12-13: er entscheidet Ja/Nein selbst).
    reject = 14 Tage zum Aendern (delete_after), danach loescht design_cleanup die Einreichung."""
    d = q1("SELECT * FROM designs WHERE id=?", (did,))
    if not d:
        raise ValueError("No such design.")
    reason, now = clean_reason(reason), time.time()
    if act in ("approve", "approve_anyway"):
        allowed = ("ai_pass",) if act == "approve" else ("ai_pass",) + OVERRIDE_FROM
        if d["status"] not in allowed:
            raise ValueError("Only designs that passed the AI check can be approved." if act == "approve" else "This design cannot be approved in its current state.")
        if act == "approve_anyway" and d["status"] != "ai_pass" and not confirm:
            raise ValueError("Tick the box to confirm that you looked at it yourself: the AI check is missing or did not pass.")
        live = json.dumps(DS.validate(d["data"]))  # Schnappschuss + erneute Regelpruefung des Servers: spaetere Uploads aendern nichts am Freigegebenen
        if not ex_n("UPDATE designs SET status='approved', live=?, reason='', delete_after=0, updated=? WHERE id=? AND status=?", (live, now, did, d["status"])):
            raise ValueError("The design changed in the meantime. Nothing was approved.")
        audit(who, "design_approved" if d["status"] == "ai_pass" else "design_approved_without_ai", f"#{did} from {d['status']}")
        notify_designer(d, "approved")
        return f"Approved: #{did} “{d['name']}” is live in the shop."
    if act == "reject":
        if d["status"] in ("rejected", "withdrawn"):
            raise ValueError("This design is already rejected or withdrawn.")
        until = now + REJECT_DAYS * 86400
        if not ex_n("UPDATE designs SET status='rejected', live='', reason=?, delete_after=?, reminded=0, updated=? WHERE id=? AND status NOT IN ('rejected','withdrawn')",
                    (reason, until, now, did)):
            raise ValueError("The design changed in the meantime. Nothing was rejected.")
        audit(who, "design_rejected", f"#{did}")
        notify_designer(q1("SELECT * FROM designs WHERE id=?", (did,)), "rejected", reason)
        return f"Rejected: #{did} “{d['name']}”." + (f" The designer can change it until {day(until)}, then it is deleted." if d["owner"] else f" It is deleted on {day(until)}.")
    raise ValueError("Unknown action.")


_cleanup_at = [0.0]


def design_cleanup(now=None, force=False):
    """Abgelehnte Einreichungen nach Ablauf der 14 Tage loeschen, vorher einmal erinnern (nur mit Mailserver). Laeuft beim Aufruf von
    /admin, /account und /account/designs (hoechstens alle 10 Minuten). Gekaufte Designs (Lizenzen/Verkaeufe) werden nie geloescht."""
    now = time.time() if now is None else now
    if not force and now - _cleanup_at[0] < 600:
        return
    _cleanup_at[0] = now
    for d in q_all("SELECT * FROM designs WHERE status='rejected' AND delete_after>0 AND delete_after<?", (now,)):
        if q1("SELECT 1 FROM licenses WHERE design=?", (d["id"],)) or q1("SELECT 1 FROM design_sales WHERE design=?", (d["id"],)):
            ex("UPDATE designs SET delete_after=0 WHERE id=?", (d["id"],))  # Kaeufer behalten ihre Zeile, nichts loeschen
            continue
        if ex_n("DELETE FROM designs WHERE id=? AND status='rejected' AND delete_after>0 AND delete_after<?", (d["id"], now)):
            audit("system", "design_deleted_after_reject", f"#{d['id']}")
    cfg = cfg_send()
    for d in q_all("SELECT * FROM designs WHERE status='rejected' AND delete_after>? AND delete_after<? AND reminded=0 AND owner>0",
                   (now, now + REMIND_DAYS * 86400)):
        if not ex_n("UPDATE designs SET reminded=? WHERE id=? AND reminded=0", (now, d["id"])):
            continue
        cu = q1("SELECT * FROM customers WHERE id=? AND deleted=0", (d["owner"],))
        if cfg and cu and cu["email"] and cu["verified"]:
            try:
                PM.send(cfg, cu["email"], f"Reminder: your {design_word(d)} “{clean_reason(d['name'])[:60]}” is deleted on {day(d['delete_after'])}",
                        f"It was not accepted. You can still change it and submit it again until {day(d['delete_after'])}.\n\n"
                        f"{(get('base_url') or '').rstrip('/')}/account/designs")
            except Exception:
                pass


STATUS_TXT = {"review": "In review", "needs_ai": "Waiting for the review AI", "ai_pass": "All green: both AIs passed it, waiting for the operator's OK", "ai_fail": "Did not pass the AI check",
              "ai_unknown": "The AI check was not clear", "approved": "Live in the shop", "rejected": "Rejected", "withdrawn": "Withdrawn"}


def design_preview(d):
    """Vorschau als <img> (Skripte laufen in Bildern nie) oder Farbfelder."""
    try:
        v = DS.validate(d["data"])
    except DS.DesignError:
        return ""
    sw = "".join(f'<span style="display:inline-block;width:22px;height:22px;border-radius:6px;margin-right:4px;background:{c}"></span>' for k, c in list(v.get("colors", {}).items())[:8]
                 if k in ("bg", "panel", "accent", "accent2", "text"))
    bg = ""
    if v.get("background_svg"):
        b64 = base64.b64encode(v["background_svg"].encode()).decode()
        bg = f'<img alt="" style="width:100%;height:120px;object-fit:cover;border-radius:10px;border:1px solid var(--line)" src="data:image/svg+xml;base64,{b64}">'
    return bg + f'<div style="margin-top:8px">{sw}</div>'


def design_rasters(d):
    """Betreiber: alle PNG-Bilder eines Designs sichtbar machen (die Pruef-KIs lesen nur Text und sehen sie nicht)."""
    try:
        w = DS.validate(d["data"]).get("world") or {}
    except DS.DesignError:
        return ""
    pics = [(k, v) for k, v in (w.get("figures") or {}).items() if DS.is_raster(v)]
    pics += [(f'stage {x.get("name", "")}', x.get("figure")) for x in w.get("levels") or [] if DS.is_raster(x.get("figure"))]
    pics += [(x.get("name", ""), x.get("figure")) for x in w.get("buildings") or [] if DS.is_raster(x.get("figure"))]
    if not pics:
        return ""
    return ('<details style="margin-top:8px"><summary>' + str(len(pics)) + ' PNG pictures: please look at them yourself (the review AI cannot see pictures)</summary><div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px">'
            + "".join(f'<figure style="margin:0;width:96px;text-align:center"><img alt="" src="{e(v)}" style="width:96px;height:96px;object-fit:contain;background:#888;border-radius:6px"><figcaption style="font-size:11px">{e(k)}</figcaption></figure>' for k, v in pics)
            + "</div></details>")


def design_owner(d):
    """Name des Designers; owner 0 = vom Betreiber selbst eingestellt (Verwaltungsseite)."""
    if not d["owner"]:
        return "CASORIX"
    own = q1("SELECT username FROM customers WHERE id=?", (d["owner"],))
    return own["username"] if own else "?"


def design_card(d, cu=None):
    return (f'<div class="card">{design_preview(d)}<h3 style="margin-top:10px">{e(d["name"])}</h3><p>{e(d["descr"])}</p>'
            f'<p class="note">by {e(design_owner(d))} · {e(eur(d["price"]))}</p><a class="btn sec" href="/designs/{d["id"]}">Open</a></div>')


def plan_allows_design(cu, d):
    """Starter hat 1 Design; weitere nur gegen Aufpreis (gekaufte Designs). Gratis-Designs bleiben anderen Stufen."""
    if cu["plan"] == "starter" and not d["price"]:
        return False
    return True


def has_license(cu, did):
    return bool(q1("SELECT 1 FROM licenses WHERE customer=? AND design=?", (cu["id"], did)))


def may_use_design(cu, d):
    """Darf der Kunde das freigegebene Design aktivieren? Eigene Designs immer (Wunsch ABI 2026-12-13: eigene Welt aussuchen),
    sonst Lizenz oder Gratis-Design im passenden Tarif."""
    return bool(d["owner"] == cu["id"] or has_license(cu, d["id"]) or (not d["price"] and plan_allows_design(cu, d)))


VIEW_TXT = {"rotate": "Visitors may turn the world around (off: the world always stays straight)",
            "tilt": "Visitors may tilt the world back (off: the world is always seen flat from above)"}
WORLD_HOWTO = ("Open your CASORIX, click the view menu at the top (the button left of the zoom) and choose "
               "MODERN → ✨ {name} (all companies). It shows up within about two minutes, or at once after reloading the page. "
               "Right after an update of CASORIX it can take up to five minutes more.")


@app.after_request
def design_csp(resp):
    if request.path.startswith(("/designs", "/account/designs", "/admin/designs")) and resp.mimetype == "text/html":
        resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
    return resp


SHOP_KINDS = {"all": "All", "worlds": "Worlds", "looks": "Looks"}  # Welten = Design mit Feld world, Looks = nur Farben/Schrift/Bilder


def design_is_world(d):
    try:
        return bool(DS.validate(d["data"]).get("world"))
    except DS.DesignError:
        return False


def world_name(d):
    """Name der Welt, wie er im App-Menue steht: der Name im Shop (Wunsch ABI 2026-12-13: ein Name, nicht words.world)."""
    return str(d["name"] or "")[:40] if design_is_world(d) else ""


@app.get("/designs")
def designs_list():
    """Shop wie ein Marktplatz (Wunsch ABI 2026-12-07): oben immer „Upload your world“, Ablauf in 4 Schritten,
    leerer Shop sagt ehrlich, dass er im Aufbau ist, und fuehrt zum Hochladen statt ins Leere."""
    if not state()["done"]:
        return redirect("/setup")
    kind = request.args.get("kind", "all")
    kind = kind if kind in SHOP_KINDS else "all"
    rows = q_all("SELECT * FROM designs WHERE status='approved' ORDER BY id DESC LIMIT 100")
    if kind != "all":
        rows = [d for d in rows if design_is_world(d) == (kind == "worlds")]
    waiting = (q1("SELECT COUNT(*) AS n FROM designs WHERE status IN ('review','needs_ai','ai_pass','ai_unknown')") or {"n": 0})["n"]
    tabs = " ".join(f'<a class="btn{"" if k == kind else " sec"}" href="/designs{"" if k == "all" else "?kind=" + k}"{" aria-current=page" if k == kind else ""}>{v}</a>'
                    for k, v in SHOP_KINDS.items())
    cards = "".join(design_card(d) for d in rows)
    if not cards:
        what = {"worlds": "worlds", "looks": "looks"}.get(kind, "designs")
        more = f" {waiting} submission{'s are' if waiting != 1 else ' is'} being checked right now." if waiting else ""
        cards = (f'<div class="card" style="grid-column:1/-1;text-align:center;padding:34px"><h3>The shop is being built up</h3>'
                 f'<p>There are no approved {what} yet.{e(more)} Be one of the first: upload your world and it will appear here after the check.</p>'
                 f'<p><a class="btn" href="/designs/upload">Upload your world</a> <a class="btn sec" href="#how">How it works</a></p></div>')
    steps = "".join(f'<div class="card"><h3>{i}. {t}</h3><p>{x}</p></div>' for i, (t, x) in enumerate([
        ("Build or upload", "Open the design studio. Upload your SVG pictures or a ZIP, or start from an example. No code needed."),
        ("Name and price", "Write a name and a short description. Give it away for free or set a price."),
        ("We check it", "Two AIs check every upload for safety, then we approve it by hand. You see the status under My designs."),
        ("In the shop", "Approved designs and worlds appear here. Every CASORIX customer can use or buy them."),
    ], 1))
    return site("Designs", f'''<div class="w"><section><div class="pricing-head"><div><h2>Design shop</h2><p class="sub">Worlds and looks for your CASORIX, made by the community. Every upload is checked by AI and approved by us before it appears here.</p></div>
<div class="actions"><a class="btn" href="/designs/upload">Upload your world</a><a class="btn sec" href="/designs/guide">How to make a world</a><a class="btn sec" href="/account/designs">My designs</a></div></div>
<nav aria-label="Filter" class="actions" style="margin-bottom:18px">{tabs}</nav><div class="grid">{cards}</div></section>
<section id="how"><h2>How uploading works</h2><p class="sub">Like a market for indicators or themes, only without code: you upload pictures and texts, CASORIX does the rest.</p><div class="grid">{steps}</div>
<div class="card" style="margin-top:18px"><h3>For designers: make your world come alive</h3><p>Which pictures you need, how to name them, how they move and grow,
a settings file <code>world.json</code> to control every picture, ready-made ideas (desert oasis, cosmos, forest of birds, harbour town) and a text for ChatGPT or Canva.</p>
<a class="btn sec" href="/designs/guide">Open the designer guide</a></div>
<p style="margin-top:18px"><a class="btn" href="/designs/upload">Start now</a></p></section></div>''')


@app.get("/designs/upload")
def designs_upload():
    """Einstieg zum Hochladen: angemeldet direkt ins Studio, sonst erklaeren und zur Anmeldung mit Rueckweg."""
    if not state()["done"]:
        return redirect("/setup")
    if customer_from_cookie():
        return redirect("/account/designs/studio")
    nxt = "/account/designs/studio"
    return site("Upload your world", f'''<div class="w"><section><h2>Upload your world</h2><p class="sub">To upload a world or a look you need a CASORIX account. It is free for 30 days.
After signing in you go straight to the design studio: drop your SVG files or a ZIP there, CASORIX sorts them by itself.</p>
<div class="actions"><a class="btn" href="/login?next={nxt}">Sign in or create a free account</a><a class="btn sec" href="/designs/guide">How to make a world</a><a class="btn sec" href="/designs">Back to the shop</a></div></section></div>''')


# ------------------------------------------------ Anleitung fuer Welten (Wunsch ABI 2026-12-13: Muster im Design-Shop, an das sich Programmierer und Bild-KIs halten)
# Alles aus den echten Listen in designs.py gebaut, damit die Seite nie etwas anderes sagt als die Pruefung. Beispiel-JSON besteht DS.validate (Test).
_G_SVG = {"lead": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="50" r="40" fill="#d9a441"/></svg>',
          "team": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="15" y="30" width="70" height="55" fill="#2f9c9a"/></svg>',
          "member": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="30" y="40" width="40" height="40" fill="#e9d5b2"/></svg>'}
GUIDE_EXAMPLE = {
    "name": "Harbour Town", "description": "Every company is a small town on the coast that grows into a big port.", "price_cents": 0, "version": 1, "font": "serif",
    "colors": {"bg": "#17243a", "text": "#e9d5b2", "accent": "#d9a441", "accent2": "#2f9c9a"},
    "world": {"layout": "row", "figures": dict(_G_SVG),
              "motion": {"lead": "pulse", "team": "sway", "member": "sway", "messenger": "pause"},
              "words": {"world": "Harbour Town", "company": "Town", "lead": "Town hall", "team": "Quarter", "member": "House"},
              "levels": [{"name": "Village", "points": 0}, {"name": "Market town", "points": 100}, {"name": "Port city", "points": 300}],
              "buildings": [{"name": "Warehouse", "points": 300, "place": "back", "size": "medium", "count": 2, "sectors": [], "figure": _G_SVG["team"]}]}}
GUIDE_PLAN = {  # Muster der Einstelldatei world.json (Wunsch ABI 2026-12-13), besteht DS.parse_plan (Test)
    "name": "Desert Caravan", "description": "Every company is an oasis town. Caravans travel between partners.", "layout": "row",
    "words": {"world": "Desert", "company": "Oasis town", "lead": "Well", "team": "Tent camp", "member": "Camel", "messenger": "Caravan"},
    "pictures": {"well.png": {"role": "lead", "motion": "pulse"}, "tent.png": {"role": "team", "motion": "sway"},
                 "camel.png": {"role": "member", "motion": "circle"}, "caravan.png": {"role": "messenger", "motion": "pause"},
                 "dunes.png": {"role": "scenery"}, "sand-island.png": {"role": "ground"},
                 "spring.png": {"role": "stage", "name": "Spring", "points": 0}, "pond.png": {"role": "stage", "name": "Pond", "points": 100},
                 "oasis.png": {"role": "stage", "name": "Oasis", "points": 300},
                 "palm.png": {"role": "building", "name": "Palm", "points": 100, "place": "left", "size": "small", "count": 3, "motion": "sway"},
                 "market.png": {"role": "building", "name": "Market", "points": 700, "place": "back", "size": "large", "count": 1},
                 "preview.png": {"role": "skip"}}}
GUIDE_ROLE_TXT = DS.ROLE_TXT  # eine Begriffsliste in designs.py


def guide_terms():
    """Die EINE Begriffsliste (Wunsch ABI 2026-12-13) als Tabelle, direkt aus designs.py gebaut, dazu Beispiele fuer zugeordnete Woerter."""
    def other(kind, canon):
        xs = [k for k, v in DS.SYNONYMS[kind].items() if v == canon][:7]
        return e(", ".join(xs)) if xs else "–"
    who = {m: ", ".join(r for r, ms in DS.MOTIONS.items() if m in ms) + (", building" if m in DS.BUILD_MOTIONS else "") for m in DS.MOTION_TXT}
    rows = [("Layout", "where the pictures stand", [(k, t.split(": ", 1)[-1], other("layout", k)) for k, t in DS.LAYOUTS.items()]),
            ("Role", "what a picture is", [(k, DS.ROLE_TXT[k], other("role", k)) for k in DS.ROLES]),
            ("Motion", "how a picture moves", [(k, f"{t} (for {who[k].strip(', ')})", other("motion", k)) for k, t in DS.MOTION_TXT.items()]),
            ("Place", "where a building stands", [(k, t, other("place", k)) for k, t in DS.PLACES.items()]),
            ("Size", "how big a building is", [(k, f"{v} px", other("size", k)) for k, v in DS.SIZES.items()]),
            ("Word", "your own name shown in the app", [(k, f"what you call the {k}", other("word", k)) for k in DS.WORDS])]
    body = "".join(f'<tr><th colspan="3" style="text-align:left;padding-top:12px">{e(h)} <span class="sub">({e(sub)})</span></th></tr>'
                   + "".join(f"<tr><td><code>{e(k)}</code></td><td>{e(t)}</td><td class=\"sub\">{o}</td></tr>" for k, t, o in items) for h, sub, items in rows)
    return (f'<h2 id="terms" style="margin-top:26px">The terms: one list for every world</h2>'
            f'<p>Every world, every file and every message in CASORIX uses only these words. They are neutral, so they fit a harbour as well as a forest or the cosmos: '
            f'your own names (Town, Oasis, Planet …) go into <code>words</code>. Common other words in the right column are understood and translated to the term; CASORIX tells you when it did that.</p>'
            f'<table><tr><th>Term</th><th>Meaning</th><th>Also understood</th></tr>{body}</table>')


@app.get("/designs/guide")
def designs_guide():
    """Musteranleitung: Weg A nur Bilder mit Dateinamen (empfohlen, keine JSON), Weg B JSON fuer Programmierer, haeufige Fehler."""
    if not state()["done"]:
        return redirect("/setup")
    roles = dict(DS.AUTO_ROLES)
    order = ("lead", "team", "member", "stage", "messenger", "scenery", "ground")
    role_rows = "".join(f'<tr><td><b>{r}</b>{" (required)" if r in DS.FIGURES_NEEDED else ""}</td><td>{e(GUIDE_ROLE_TXT[r])}</td>'
                        f'<td><code>{e(", ".join(roles[r][:6]))}</code></td></tr>' for r in order)
    pts = ", ".join(str(p) for p in DS.AUTO_POINTS)
    prompt = ("Create single PNG pictures for a CASORIX world. Every picture on a transparent or plain white background, square, "
              "same style and light from the top left, no text or letters in the pictures. Name the files exactly like this: "
              "lead-palace.png (main building of a company), team-bazaar.png (a department), member-house.png (a small house for one employee), "
              "messenger-boat.png (a boat or bird travelling between companies), background-city.png (wide scenery 16:9, may be fully painted), "
              "optional ground-island.png, growth stages stage-01-village.png, stage-02-market-town.png, stage-03-port-city.png "
              "(the same main building from small to big) and further buildings with any name such as harbor.png or warehouse.png. "
              "No preview pictures, no JSON file. Put everything into one ZIP file.")
    lay_rows = "".join(f"<tr><td><code>{k}</code></td><td>{e(t)}</td></tr>" for k, t in DS.LAYOUTS.items())
    terms_html = guide_terms()
    mot = "; ".join(f'<code>{k}</code>: {", ".join(v)}' for k, v in DS.MOTIONS.items())
    example = e(json.dumps(GUIDE_EXAMPLE, ensure_ascii=False, indent=1))
    return site("Designer guide: how to make a world", f'''<div class="w"><section><h2>Designer guide: how to make a world</h2>
<nav class="actions" aria-label="Contents" style="margin-bottom:12px"><a class="btn sec" href="#terms">The terms</a><a class="btn sec" href="#way-a">Just pictures</a><a class="btn sec" href="#settings">world.json</a><a class="btn sec" href="#alive">Make it alive</a><a class="btn sec" href="#way-b">JSON for programmers</a></nav>
<p class="sub">A guide for designers, programmers and AI image tools such as ChatGPT or Canva. Good pictures from any program can be used, and the world grows with the reward points of each company.</p>
<div class="card"><h3>Do I need a JSON file?</h3><p><b>No.</b> The easy way needs only pictures with the right file names (way A). CASORIX builds the JSON file itself.
A JSON file is only for programmers who want to set every detail by hand (way B). A settings file made by a chatbot often uses other words: CASORIX translates them to the terms below and tells you how it read them.</p></div>
{terms_html}
<h2 id="way-a" style="margin-top:26px">Way A: just pictures (recommended)</h2>
<ol><li>Make the pictures (SVG, PNG, WebP or JPEG). PNG pictures on a plain white or grey ground are cut out by themselves. No text inside the pictures.</li>
<li>Name the files by their role. A file name only has to <i>contain</i> one of these words (English, German or Turkish); a number or a second word may follow, e.g. <code>lead-palace.png</code>.</li>
<li>Put them into one ZIP (up to {QUICK_ZIP_MAX // 1024 // 1024} MB, at most {DS.AUTO_MAX_FILES} pictures). Files called preview, cover, thumbnail or screenshot are left out.</li>
<li>Optional: add a settings file <code>world.json</code> to the ZIP to say exactly what each picture is and how it moves (see below).</li>
<li>Open the <a href="/designs/upload">design studio</a>, choose the ZIP under “⚡ The easy way”, press “Build my world”, look at the preview and press <b>“Submit to the shop”</b>. Only then it goes to the check.</li></ol>
<table><tr><th>Role</th><th>What it is</th><th>Words that work in the file name</th></tr>{role_rows}</table>
<p class="note">Growth: stage pictures are sorted by their number and reached at {e(pts)} points. All other pictures become buildings that appear one after the other as the points grow. The same points always give the same picture, buildings never disappear again.
Missing required pictures are filled in from the others. The layout is chosen from the file names (ship/harbour → row, sun/planet → circle, atom/cell → network, house/city → grid, otherwise tree), or you pick it in the studio.</p>
<h3>Text for ChatGPT, Canva or another image AI</h3><p>Copy this and change the things in it (palace, bazaar …) to your theme:</p>
<textarea readonly rows="7" style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font:inherit">{e(prompt)}</textarea>
<h2 id="settings" style="margin-top:26px">The settings file world.json (optional)</h2>
<p>A small text file inside the ZIP, next to the pictures. In it the designer says for each picture what it is, how it moves and from how many points it appears.
Pictures are named by their plain file name in the same ZIP (no folders, no paths). Pictures the file does not name are sorted by their file names as above.
Without this file everything works as before.</p>
<table><tr><th>Field</th><th>Value</th></tr>
<tr><td><code>name</code>, <code>description</code></td><td>name and text for the shop (the name field in the studio wins)</td></tr>
<tr><td><code>layout</code></td><td>{e(", ".join(DS.LAYOUTS))}</td></tr>
<tr><td><code>words</code></td><td>{e(", ".join(DS.WORDS))}</td></tr>
<tr><td><code>motion</code></td><td>motion for each role, like in way B</td></tr>
<tr><td><code>view</code></td><td><code>{{"rotate": true, "tilt": true}}</code> lets visitors turn and tilt the world; leave it out and the world always stays straight and flat. Zoom is always on and needs no setting.</td></tr>
<tr><td><code>pictures</code></td><td><code>{{"file.png": {{"role": …}}}}</code>; role: {e(", ".join(DS.PLAN_ROLES))} (skip = leave the picture out)</td></tr>
<tr><td>lead, team, member, messenger</td><td><code>motion</code> (same choices as above)</td></tr>
<tr><td>stage</td><td><code>name</code>, <code>points</code> (give every stage its points; they must rise)</td></tr>
<tr><td>building</td><td><code>name</code>, <code>points</code>, <code>place</code>, <code>size</code>, <code>count</code>, <code>sectors</code>, <code>motion</code> ({e(", ".join(DS.BUILD_MOTIONS))})</td></tr></table>
<p>As soon as the file names a stage or a building, CASORIX adds no automatic growth of its own: the world grows exactly as the file says.
Use the <a href="#terms">terms</a>. Other words are translated to them (for example <code>city</code> → <code>grid</code>, <code>dock</code> → <code>pause</code>, <code>assets</code> → <code>pictures</code>, a path like <code>assets/palm.png</code> → <code>palm.png</code>).
Things CASORIX does not know (for example <code>palette</code>) and file names that are not in the ZIP are left out. After “Build my world” the studio lists exactly how it read your file. The finished world goes through the same check as every other.</p>
<p><a class="btn sec" href="/designs/guide/world.json">Download this example</a></p>
<pre style="white-space:pre-wrap;overflow-x:auto;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px;font-size:12px">{e(json.dumps(GUIDE_PLAN, ensure_ascii=False, indent=1))}</pre>
<h2 style="margin-top:26px">How a world moves and grows</h2>
<p>A world is not a film: it shows each company, and it changes with what the company really does. These are the things CASORIX can do today. You choose them in the studio (or in the JSON under <code>motion</code>, <code>levels</code> and <code>buildings</code>).</p>
<table><tr><th>What</th><th>How it works</th><th>Options</th></tr>
<tr><td><b>Motion of the pictures</b></td><td>Lead, teams and members can move all the time (off when the viewer has switched motion off).</td><td>lead: {e(", ".join(DS.MOTIONS["lead"]))}; team and member: {e(", ".join(DS.MOTIONS["team"]))} (circle = circles its lead or team)</td></tr>
<tr><td><b>Messenger</b></td><td>Travels on a route between two companies that are partners. More work between them = more and faster messengers; quiet partners = one slow one. No partners = no messenger.</td><td>{e(", ".join(DS.MOTIONS["messenger"]))} (pause = stops at both ends, like a ship in a port or a caravan at an oasis)</td></tr>
<tr><td><b>Growth stages</b></td><td>The picture of the lead changes when the company reaches more reward points (from small to big). Points come from good work, never from money.</td><td>up to {DS.LEVELS_MAX} stages, each with a name and points; with a picture or without</td></tr>
<tr><td><b>Buildings that appear</b></td><td>From a number of points a building appears at a fixed place and stays for good. It is built up with a short animation the first time someone sees it. Each building can move on its own (e.g. palms sway, a lighthouse pulses).</td><td>up to {DS.BUILDINGS_MAX}; place: {e(", ".join(DS.PLACES))}; size: {e(", ".join(DS.SIZES))}; count 1 to {DS.BUILD_COUNT_MAX}; only for some sectors if you like; motion: {e(", ".join(DS.BUILD_MOTIONS))}</td></tr>
<tr><td><b>Busy or calm</b></td><td>Routes between partners glow while they work together right now.</td><td>automatic</td></tr>
<tr><td><b>Scenery and ground</b></td><td>The background and the ground under each company stand still.</td><td>one picture each</td></tr>
<tr><td><b>Turning, tilting, zooming</b></td><td>By default the world stays straight: nobody can turn or tilt it. Zooming in and out always works and is not an option.</td><td>tick “turn” and/or “tilt” when you submit (studio or quick upload), or in the JSON <code>view</code>: {e(", ".join(DS.VIEW_OPTIONS))}</td></tr></table>
<h2 id="alive" style="margin-top:26px">Make it feel alive: a checklist for designers</h2>
<p>A world looks like a living landscape when something moves at every level and the place keeps changing as the company works. Give it these layers:</p>
<ol><li><b>A wide scenery</b> (16:9) and a <b>ground</b> under each company, so every company stands in its own piece of landscape.</li>
<li><b>Something that always moves</b>: lead with <code>pulse</code> or <code>spin</code>, teams and members with <code>sway</code> or <code>circle</code>. Calm worlds need only one moving layer.</li>
<li><b>Small life between the houses</b>: buildings with their own motion, e.g. palms or flags that <code>sway</code>, a lighthouse or a fire that <code>pulses</code>, a windmill that <code>spins</code>. Use <code>count</code> for several of them.</li>
<li><b>Traffic between partners</b>: a messenger picture (caravan, ship, bird, comet) with <code>travel</code> or <code>pause</code>. It appears as soon as two companies are partners and gets busier when they work together.</li>
<li><b>Growth</b>: 3 to 6 stages of the lead from small to big, and buildings from 100, 300, 700, 1500 points, so the place changes for months and every new building gets a short build animation.</li>
<li><b>Sectors</b>: a few buildings only for some sectors (e.g. a lab for software, a stage for media), so two companies in the same world still look different.</li></ol>
<table><tr><th>World</th><th>Scenery and ground</th><th>Moves all the time</th><th>Grows with points</th><th>Messenger</th></tr>
<tr><td>Desert oasis</td><td>dunes; island of sand</td><td>well pulses, tents and palms sway</td><td>spring → pond → oasis; palms 100, market 700, caravanserai 1500</td><td>caravan, pause</td></tr>
<tr><td>Cosmos</td><td>starfield; none</td><td>sun spins, planets and moons circle</td><td>dust cloud → star → galaxy; space station 300 (spin), nebula 1500 (pulse)</td><td>comet or rocket, travel</td></tr>
<tr><td>Forest of birds</td><td>sky and hills; meadow</td><td>tree sways, leaves sway</td><td>twigs → small nest → big nest; eggs 100 (pulse), more nests 300</td><td>bird, travel</td></tr>
<tr><td>Harbour town</td><td>sea and coast; island</td><td>lighthouse pulses, flags sway</td><td>village → market town → port city; piers 300 at the edge, walls 1500 in a ring</td><td>ship, pause</td></tr></table>
<p>Tip for image AIs (ChatGPT, Canva and others): ask for every picture in the same style and light, on a transparent or plain white background, without text, and give the files the names from your world.json.</p>
<h3>Ideas and how to build them</h3>
<table><tr><th>Idea</th><th>How to build it today</th></tr>
<tr><td>Caravans cross the desert</td><td>Layout <code>row</code> or <code>grid</code>, a camel caravan as <b>messenger</b> with motion <code>travel</code> (or <code>pause</code> so it rests at each oasis town). It walks between partner companies.</td></tr>
<tr><td>An oasis rises</td><td><b>Stages</b>: <code>stage-01-spring.png</code>, <code>stage-02-pond.png</code>, <code>stage-03-oasis.png</code>; <b>buildings</b> such as palms (motion <code>sway</code>) and tents that appear with more points; sand as <b>scenery</b>, an island of sand as <b>ground</b>. The example world.json above builds exactly this.</td></tr>
<tr><td>Galaxies form</td><td>Layout <code>circle</code>; stages from a dust cloud to a spiral galaxy as the lead; teams and members as stars with motion <code>circle</code>; a comet as messenger.</td></tr>
<tr><td>Birds build their nests</td><td>Layout <code>tree</code>; stages from a few twigs to a big nest; buildings such as more nests or eggs from more points; a bird as messenger flying to partner trees; leaves with motion <code>sway</code>.</td></tr></table>
<h3>Not possible yet (wishes we have noted)</h3>
<ul><li>Moving parts <i>inside</i> a picture (animated GIF, SVG animation, several frames): every picture is one still image; it can only move as a whole.</li>
<li>Free walks across the map, e.g. a caravan that wanders without a partner company, or animals walking between the buildings of one company.</li>
<li>Your own motion paths, speeds or timing, day and night, weather, sounds.</li>
<li>Pictures that change for anything other than reward points and sectors (e.g. the season or the number of open tasks).</li></ul>
<h2 id="way-b" style="margin-top:26px">Way B: a JSON file (for programmers)</h2>
<ul><li>One single JSON file. Pictures are <b>inside</b> the file: SVG as text, PNG/WebP/JPEG as <code>data:image/png;base64,…</code>. <b>Never a file path</b> like <code>assets/palace.png</code>.</li>
<li>Only the fields below. Every other field is rejected (“Unknown field”).</li>
<li>Whole file up to {DS.MAX_TOTAL // 1_000_000} MB, without the PNG/WebP/JPEG pictures up to {DS.MAX_JSON // 1000} KB. SVG up to {DS.MAX_SVG // 1000} KB each, simple shapes only (no text, no scripts, no links).
PNG/WebP/JPEG only inside <code>world</code>; logo and app background stay SVG.</li>
<li>Upload it under <a href="/account/designs">My designs</a> (paste or choose the file) or paste it in the studio under “For experts”.</li></ul>
<table><tr><th>Field</th><th>Value</th></tr>
<tr><td><code>name</code> (required)</td><td>3 to 50 characters: letters, digits, spaces and <code>. _ &amp; ' -</code></td></tr>
<tr><td><code>description</code></td><td>text for the shop, up to 400 characters</td></tr>
<tr><td><code>price_cents</code></td><td>0 = free, otherwise 100 to 99900</td></tr>
<tr><td><code>font</code></td><td>{e(", ".join(DS.FONTS))}</td></tr>
<tr><td><code>colors</code>, <code>colors_light</code></td><td>colour name → <code>#rrggbb</code>, e.g. bg, panel, text, mute, accent, accent2, line, edge</td></tr>
<tr><td><code>logo_svg</code>, <code>background_svg</code></td><td>SVG text only</td></tr>
<tr><td><code>world.layout</code></td><td>one of the layouts below</td></tr>
<tr><td><code>world.figures</code></td><td>{e(", ".join(DS.FIGURES))} (lead, team and member required)</td></tr>
<tr><td><code>world.motion</code></td><td>{mot}</td></tr>
<tr><td><code>world.words</code></td><td>{e(", ".join(DS.WORDS))}, up to 24 characters each, no links</td></tr>
<tr><td><code>world.levels</code></td><td>up to {DS.LEVELS_MAX}: <code>{{"name", "points", "figure"}}</code>, points rising; figure (optional) replaces the lead from this stage</td></tr>
<tr><td><code>world.buildings</code></td><td>up to {DS.BUILDINGS_MAX}: <code>{{"name", "points", "place", "size", "count", "sectors", "figure", "motion"}}</code>; motion (optional): {e(", ".join(DS.BUILD_MOTIONS))}; place: {e(", ".join(DS.PLACES))}; size: {e(", ".join(DS.SIZES))}; count 1 to {DS.BUILD_COUNT_MAX}; sectors: empty = all, or {e(", ".join(DS.SECTORS))}</td></tr></table>
<h3>Layouts</h3><table>{lay_rows}</table>
<h3>A complete example that passes the check</h3><p><a class="btn sec" href="/designs/guide/example.json">Download the example</a></p>
<pre style="white-space:pre-wrap;overflow-x:auto;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px;font-size:12px">{example}</pre>
<h3>Common mistakes (seen in files made by chatbots)</h3>
<ul><li>Other words than the <a href="#terms">terms</a> (<code>city</code>, <code>harbour</code>, <code>dock</code> …) are translated, but write the terms themselves to be sure.</li>
<li>File paths such as <code>"lead": "assets/palace.png"</code> or a field <code>assets</code>: the pictures must be inside the file.</li>
<li>Invented fields such as <code>theme_id</code>, <code>palette</code>, <code>rendering</code>, <code>mapping</code>: remove them (colours are set with <code>colors</code>).</li>
<li>Several JSON files: a design is always one file.</li></ul>
<p style="margin-top:18px"><a class="btn" href="/designs/upload">Upload your world</a> <a class="btn sec" href="/designs">Back to the shop</a></p></section></div>''')


@app.get("/designs/guide/world.json")
def designs_guide_plan():
    return Response(json.dumps(GUIDE_PLAN, ensure_ascii=False, indent=2), mimetype="application/json",
                    headers={"Content-Disposition": 'attachment; filename="world.json"', "X-Content-Type-Options": "nosniff"})


@app.get("/designs/guide/example.json")
def designs_guide_example():
    return Response(json.dumps(GUIDE_EXAMPLE, ensure_ascii=False, indent=2), mimetype="application/json",
                    headers={"Content-Disposition": 'attachment; filename="casorix-world-example.json"', "X-Content-Type-Options": "nosniff"})


def q_all(sql, a=()):
    with _lock, db() as c:
        return c.execute(sql, a).fetchall()


@app.get("/designs/<int:did>")
def design_detail(did):
    d = q1("SELECT * FROM designs WHERE id=? AND status='approved'", (did,))
    if not d:
        abort(404)
    cu = customer_from_cookie()
    act = ""
    if cu:
        tok_ = f'<input type="hidden" name="_csrf" value="{csrf()}">'
        can = may_use_design(cu, d)
        world = design_is_world(d)
        wname = (world_name(d) or d["name"]) if world else ""
        if cu["design"] == did:
            act = (f'<p class="ok">This is your active {"world" if world else "design"}.</p>'
                   + (f'<p class="note">{e(WORLD_HOWTO.format(name=wname))}</p>' if world else ""))
        elif can:
            act = (f'<form method="post" action="/designs/{did}/use">{tok_}<button>{"Use this world" if world else "Use this design"}</button></form>'
                   + ('<p class="note">Only one design or world is active at a time. Using this one replaces your current design.</p>' if world else ""))
        elif d["price"]:
            act = (f'<form method="post" action="/designs/{did}/buy">{tok_}<button>Buy for {e(eur(d["price"]))}</button></form>' if stripe_cfg()
                   else '<p class="note">Online payment is not switched on yet.</p>')
        else:
            act = '<p class="note">On the Starter plan, changing the design is an extra. Please upgrade your plan or choose a paid design.</p>'
    else:
        act = '<a class="btn" href="/register">Start free trial</a> <a class="btn sec" href="/login">Sign in</a>'
    return site(d["name"], f'<div class="w"><section><div class="card" style="max-width:560px">{design_preview(d)}<h2 style="margin-top:12px">{e(d["name"])}</h2><p>{e(d["descr"])}</p>'
                           f'<p class="note">by {e(design_owner(d))} · {e(eur(d["price"]))}</p>{act}</div></section></div>')


@app.post("/designs/<int:did>/use")
def design_use(did):
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(403)
    d = q1("SELECT * FROM designs WHERE id=? AND status='approved'", (did,))
    if not d or not may_use_design(cu, d):
        abort(403)
    ex("UPDATE customers SET design=? WHERE id=?", (did, cu["id"]))
    ex("INSERT OR IGNORE INTO licenses(customer,design,source,ts) VALUES(?,?,?,?)", (cu["id"], did, "paid" if d["price"] else "free", time.time()))
    return redirect(f"/designs/{did}")


@app.post("/designs/default")
def design_default():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(403)
    ex("UPDATE customers SET design=0 WHERE id=?", (cu["id"],))
    return redirect("/account")


@app.post("/designs/<int:did>/buy")
def design_buy(did):
    cu = customer_from_cookie()
    cfg = stripe_cfg()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(403)
    d = q1("SELECT * FROM designs WHERE id=? AND status='approved' AND price>0", (did,))
    if not d or not cfg or has_license(cu, did):
        return redirect("/designs")
    base = base_url()
    try:
        return redirect(SA.checkout_once(cfg["key"], d["name"], d["price"], cu["id"], did, base + "/account?design=1", base + f"/designs/{did}", cu["email"]), 303)
    except SA.StripeError as err:
        ex("UPDATE customers SET pay_note=? WHERE id=?", ("checkout failed: " + str(err)[:150], cu["id"]))
        return redirect("/account")


def grant_design(session):
    """checkout.session.completed fuer ein Design: Lizenz + Buchung (Betrag und Gebuehr). Nur wenn Betrag und Stufe zum Eintrag passen."""
    md = session.get("metadata") or {}
    try:
        did, cid = int(md.get("design_id", 0)), int(md.get("customer_id", 0))
    except ValueError:
        return
    d = q1("SELECT * FROM designs WHERE id=? AND status='approved'", (did,))
    if not d or not q1("SELECT 1 FROM customers WHERE id=?", (cid,)) or session.get("payment_status") != "paid":
        return
    if int(session.get("amount_total") or 0) != d["price"] or str(session.get("currency", "")).lower() != "eur":
        return
    fee = d["price"] * fee_pct() // 100
    try:
        ex("INSERT INTO design_sales(design,designer,buyer,amount,fee,ts,session) VALUES(?,?,?,?,?,?,?)", (did, d["owner"], cid, d["price"], fee, time.time(), str(session.get("id", ""))[:100]))
    except sqlite3.IntegrityError:
        return
    ex("INSERT OR IGNORE INTO licenses(customer,design,source,ts) VALUES(?,?,?,?)", (cid, did, "paid", time.time()))


def submit_design(cu, raw):
    """Ein Design einreichen (Hochladen, Design-Studio, Verwaltungsseite mit cu=None = Betreiber, owner 0). -> (Fehlertext, Erfolgstext).
    Prueft immer mit DS.validate und startet die Pruefkette; auch Betreiber-Designs gehen erst nach beiden KIs und seinem OK live."""
    if cu is None:
        try:
            v = DS.validate(raw)
        except DS.DesignError as err:
            return "Not accepted: " + " | ".join(err.problems[:6]), ""
        did = ex("INSERT INTO designs(owner,name,descr,price,data,status,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                 (0, v["name"], v["description"], v["price_cents"], json.dumps(v), "review", time.time(), time.time()))
        threading.Thread(target=run_review, args=(did,), daemon=True).start()
        return "", f"Added as #{did}. The AI check starts now."
    if not _upload_limit.hit(str(cu["id"]), 10, 3600):
        return "Too many uploads. Please wait a little.", ""
    if (q1("SELECT COUNT(*) AS n FROM designs WHERE owner=? AND status NOT IN ('withdrawn','rejected')", (cu["id"],)) or {"n": 0})["n"] >= 10:
        return "You can have at most 10 designs.", ""
    try:
        v = DS.validate(raw)
    except DS.DesignError as err:
        return "Not accepted: " + " | ".join(err.problems[:6]), ""
    did = ex("INSERT INTO designs(owner,name,descr,price,data,status,created,updated) VALUES(?,?,?,?,?,?,?,?)",
             (cu["id"], v["name"], v["description"], v["price_cents"], json.dumps(v), "review", time.time(), time.time()))
    threading.Thread(target=run_review, args=(did,), daemon=True).start()
    return "", "Received. The AI check starts now, then we look at it."


@app.route("/account/designs", methods=["GET", "POST"])
def account_designs():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    msg = ok = ""
    if request.method == "POST":
        if not csrf_ok():
            abort(403)
        raw = (request.files["file"].read(DS.MAX_TOTAL + 1) if request.files.get("file") else (request.form.get("json") or "").encode()).strip()
        msg, ok = submit_design(cu, raw)
    return _designs_page(cu, msg, ok)


def _designs_page(cu, msg, ok):
    design_cleanup()
    mine = q_all("SELECT * FROM designs WHERE owner=? ORDER BY id DESC", (cu["id"],))
    ex("UPDATE designs SET cust_seen=? WHERE owner=?", (time.time(), cu["id"]))  # Stand gelesen: Zaehler auf /account leert sich
    rows = "".join(f'<tr><td>{e(d["name"])}<br><small>{e(eur(d["price"]))}</small></td><td>{customer_status_html(d)}</td>'
                   f'<td>{"" if d["status"] in ("withdrawn", "rejected") else f"<form method=post action=/account/designs/{d["id"]}/withdraw style=margin:0><input type=hidden name=_csrf value={csrf()}><button class=sec>Withdraw</button></form>"}</td></tr>' for d in mine)
    sample = e(json.dumps({"name": "My design", "description": "Calm green", "price_cents": 0, "colors": {"accent": "#2e8b57", "bg": "#0b120c"}, "font": "system"}, indent=1))
    return site("My designs", f'''<div class="w"><section><h2>My designs</h2><p><a class="btn" href="/account/designs/studio">Open the design studio (no code needed)</a> <a class="btn sec" href="/designs/guide">How to make a world</a></p><p class="sub">A design is data only: colours, a font from a fixed list and optional SVG graphics (logo, background).
No scripts, no links, no external files. Every design is checked by an AI and approved by us. Free or paid; we keep a fee of {fee_pct()} % of paid sales.</p>
<form method="post" action="/account/designs" enctype="multipart/form-data"><input type="hidden" name="_csrf" value="{csrf()}">
<label>Paste the design (JSON) or choose a file</label><textarea name="json" rows="9" style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font-family:monospace">{sample}</textarea>
<input type="file" name="file" accept=".json,application/json"><div class="err">{e(msg)}</div><div class="ok">{e(ok)}</div><button>Submit design</button></form>
<h2 style="margin-top:28px">Your submissions</h2><table>{rows or "<tr><td>None yet.</td></tr>"}</table></section></div>''')


def customer_status_html(d):
    """Stand fuer den Designer: Klartext, bei Ablehnung der Grund des Betreibers, nie der KI-Bericht (Wunsch ABI 2026-12-13)."""
    txt, cls = CUSTOMER_STATUS.get(d["status"], ("In progress.", ""))
    new = d["status"] in DESIGN_NEWS and (d["updated"] or 0) > (d["cust_seen"] or 0)
    out = (f'<b class="{cls}">{e(txt)}</b>' if cls else e(txt)) + (' <span class="pill">new</span>' if new else "")
    if d["status"] == "rejected" and d["reason"]:
        out += f'<br><small>Reason: {e(d["reason"])}</small>'
    if d["status"] == "rejected" and d["delete_after"]:
        out += f'<br><small class="err">Change it until {e(day(d["delete_after"]))}. After that it is deleted.</small>'
    if d["status"] in FIXABLE:
        out += (f'<details style="margin-top:6px"><summary>Send a changed version</summary>'
                f'<p class="sub"><a href="/account/designs/{d["id"]}/download">Download the current version</a> (JSON), change it, for example in the '
                '<a href="/account/designs/studio">design studio</a>, and upload it here. Or upload your changed pictures/ZIP.</p>'
                f'<form method="post" action="/account/designs/{d["id"]}/resubmit" enctype="multipart/form-data"><input type="hidden" name="_csrf" value="{csrf()}">'
                '<label>Pictures or one ZIP</label><input type="file" name="q_files" multiple accept=".svg,.png,.webp,.jpg,.jpeg,.zip,.json">'
                f'<input type="hidden" name="q_name" value="{e(d["name"])}"><input type="hidden" name="q_motion" value="1">'
                '<label>Or a JSON file</label><input type="file" name="file" accept=".json,application/json"><button>Submit the changed version</button></form></details>')
    if d["status"] == "approved":
        out += f'<br><small><a href="/designs/{d["id"]}">Open it in the shop and use it</a></small>'
    if d["status"] in ("ai_fail", "rejected"):
        out += '<br><small><a href="/designs/guide">How to make it pass</a></small>'
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(d["updated"])) if d["updated"] else ""
    return out + (f"<br><small>{e(when)}</small>" if when else "")


def design_news(cid):
    """Anzahl neuer Staende (gruen, nicht bestanden, live, abgelehnt), die der Kunde noch nicht auf /account/designs gesehen hat."""
    return q1("SELECT COUNT(*) n FROM designs WHERE owner=? AND status IN (%s) AND updated > COALESCE(cust_seen,0)" % ",".join("?" * len(DESIGN_NEWS)),
              (cid, *DESIGN_NEWS))["n"]


@app.get("/account/designs/<int:did>/download")
def account_design_download(did):
    """Eigene Einreichung als JSON (zum Aendern nach einer Ablehnung). Nur der Besitzer, nur als Datei-Download."""
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    d = q1("SELECT * FROM designs WHERE id=? AND owner=?", (did, cu["id"]))
    if not d:
        abort(404)
    fn = re.sub(r"[^a-z0-9]+", "-", str(d["name"]).lower()).strip("-")[:40] or "design"
    return Response(d["data"], mimetype="application/json", headers={"Content-Disposition": f'attachment; filename="{fn}.json"', "X-Content-Type-Options": "nosniff"})


@app.post("/account/designs/<int:did>/resubmit")
def account_design_resubmit(did):
    """Geaenderte Fassung derselben Einreichung (nach Ablehnung innerhalb der 14 Tage oder nach nicht bestandener KI-Pruefung).
    Gleiche Regeln wie beim ersten Hochladen, danach startet die Pruefkette neu; der Betreiber entscheidet wieder."""
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(403)
    d = q1("SELECT * FROM designs WHERE id=? AND owner=?", (did, cu["id"]))
    if not d or d["status"] not in FIXABLE:
        abort(404)
    if not _upload_limit.hit(str(cu["id"]), 10, 3600):
        return _designs_page(cu, "Too many uploads. Please wait a little.", "")
    try:
        if any(x and x.filename for x in request.files.getlist("q_files")):
            raw, probs = studio_quick(request.form)
            if not raw.get("world"):
                raise DS.DesignError(probs[:6] or ["No pictures found."])
        elif request.files.get("file") and request.files["file"].filename:
            raw = request.files["file"].read(DS.MAX_TOTAL + 1)
        else:
            return _designs_page(cu, "Choose pictures, a ZIP or a JSON file.", "")
        v = DS.validate(raw if isinstance(raw, (str, bytes)) else json.dumps(raw))
    except DS.DesignError as err:
        return _designs_page(cu, "Not accepted: " + " | ".join(err.problems[:6]), "")
    if not ex_n("UPDATE designs SET name=?, descr=?, price=?, data=?, status='review', report='', reason='', delete_after=0, reminded=0, live='', updated=?"
                " WHERE id=? AND owner=? AND status IN ('rejected','ai_fail')", (v["name"], v["description"], v["price_cents"], json.dumps(v), time.time(), did, cu["id"])):
        abort(409)
    audit(f"customer:{cu['id']}", "design_resubmitted", f"#{did}")
    threading.Thread(target=run_review, args=(did,), daemon=True).start()
    return _designs_page(cu, "", "Received. The AI check starts now, then CASORIX decides again.")


@app.post("/account/designs/<int:did>/withdraw")
def account_design_withdraw(did):
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(403)
    ex("UPDATE designs SET status='withdrawn', updated=? WHERE id=? AND owner=? AND status!='rejected'", (time.time(), did, cu["id"]))
    return redirect("/account/designs")

# ------------------------------------------------ Design-Studio (Wunsch ABI 2026-12-04: Kunden bauen ihre Welt ohne Code, schreiben die Texte und verkaufen im Shop)
# Nur Formular + Server, kein Skript (CSP der Designseiten). Ergebnis ist immer dasselbe Design-JSON wie beim Hochladen und laeuft durch DS.validate.
STUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "design-shop", "catalog")
STUDIO_COLORS = (("bg", "Background"), ("panel", "Panels"), ("text", "Text"), ("mute", "Quiet text"), ("accent", "Main colour (buttons)"),
                 ("accent2", "Second colour"), ("line", "Lines and borders"), ("edge", "Connections between cards"))
STUDIO_BASE = {"dark": {"bg": "#0b0b0c", "panel": "#111113", "panel2": "#17171a", "line": "#27272b", "text": "#e8e8ea", "mute": "#8b8b93", "accent": "#f97316",
                        "accent2": "#7c3aed", "chip": "#1f1f24", "edge": "#6b6b78"},
               # wie static/index.html: im hellen Modus gewinnen diese Standardwerte ueber "colors", alles andere (accent ...) kommt aus "colors"
               "light": {"bg": "#f5f6f8", "panel": "#ffffff", "panel2": "#f0f2f5", "line": "#dde1e7", "text": "#1b1f27", "mute": "#667085",
                         "chip": "#e8ebf0", "edge": "#9aa3b2"}}
_studio_limit = KO.Limiter()


def studio_templates():
    """Vorlagen aus design-shop/catalog (nur was die echte Pruefung besteht). -> {schluessel: design}"""
    out = {}
    try:
        names = sorted(os.listdir(STUDIO_DIR))
    except OSError:
        return out
    for fn in names:
        if fn.endswith(".json") and re.fullmatch(r"[a-z0-9-]{1,40}\.json", fn):
            try:
                with open(os.path.join(STUDIO_DIR, fn), encoding="utf-8") as fh:
                    out[fn[:-5]] = DS.validate(fh.read(DS.MAX_TOTAL + 1))
            except (OSError, DS.DesignError):
                continue
    return out


def _hex6(v):
    """Farbe fuer <input type=color> (#rrggbb). Andere Schreibweisen -> '' (dann zeigt das Feld Schwarz, aendert aber nichts)."""
    v = str(v or "")
    if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v.lower()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", v):
        return "#" + "".join(c * 2 for c in v[1:]).lower()
    if re.fullmatch(r"#[0-9a-fA-F]{8}", v):
        return v[:7].lower()
    return ""


def _euro_cents(txt):
    t = str(txt or "").strip().replace("€", "").replace(" ", "").replace(",", ".")
    if not t:
        return 0
    if not re.fullmatch(r"[0-9]{1,4}(\.[0-9]{1,2})?", t):
        raise ValueError
    return int(round(float(t) * 100))


def _svg_upload(name):
    f = request.files.get(name)
    if not f or not f.filename:
        return None
    data = f.read(DS.MAX_SVG + 1)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "\x00"  # faellt in DS.validate sicher durch


def _pic_upload(name):
    """Bild einer Welt: SVG als Text, PNG/WebP/JPEG (nach Magic Bytes) als data-URL. Neu gerechnet wird in DS.validate."""
    f = request.files.get(name)
    if not f or not f.filename:
        return None
    data = f.read(DS.RASTER_IN_MAX + 1)
    kind = DS.raster_kind(data)
    if kind:
        return f"data:image/{kind};base64," + base64.b64encode(data).decode()
    if len(data) > DS.MAX_SVG:
        return "\x00"
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "\x00"  # faellt in DS.validate sicher durch


QUICK_ZIP_MAX = 50 * 1024 * 1024  # mit PNG-Bildern (Wunsch ABI 2026-12-07, 2026-12-08 von 15 auf 50 MB); globale Grenze 52 MB je Anfrage
QUICK_RASTER_TOTAL = 60 * 1024 * 1024  # alle PNG/WebP/JPEG zusammen, vor dem Neurechnen
PIC_EXT = (".svg", ".png", ".webp", ".jpg", ".jpeg")


def _quick_files():
    """Hochgeladene Bilder (SVG, PNG, WebP, JPEG) und ZIPs -> ({name: svg-text oder bild-bytes}, probleme). ZIP wird nur im Speicher gelesen
    (nie entpackt auf die Platte), nur Bild-Eintraege, Groessen vor dem Lesen geprueft (keine Zip-Bombe), Ordner im ZIP werden ignoriert."""
    import zipfile
    out, probs, total, rtotal = {}, [], 0, 0
    plan = {}  # Einstelldatei world.json (Wunsch ABI 2026-12-13); wird spaeter von DS.parse_plan streng geprueft

    def add(name, data):
        nonlocal total, rtotal
        name = name.replace("\\", "/").rsplit("/", 1)[-1]
        if name.lower() in DS.PLAN_NAMES:
            if "data" in plan:
                probs.append(f"{name}: only one settings file (world.json) per upload.")
            else:
                plan["data"] = data
            return
        if not name.lower().endswith(PIC_EXT) or name.startswith("."):
            return
        if len(out) >= DS.AUTO_MAX_FILES:
            probs.append(f"At most {DS.AUTO_MAX_FILES} pictures at once; the rest was left out.")
            return
        if DS.raster_kind(data):
            rtotal += len(data)
            if len(data) > DS.RASTER_IN_MAX or rtotal > QUICK_RASTER_TOTAL:
                probs.append(f"{name}: too large (each PNG/WebP/JPEG at most {DS.RASTER_IN_MAX // 1_000_000} MB, all together {QUICK_RASTER_TOTAL // 1024 // 1024} MB).")
                return
            out[name] = data  # DS.auto_world rechnet es neu
            return
        if not name.lower().endswith(".svg"):
            probs.append(f"{name}: this is not a real PNG, WebP or JPEG picture.")
            return
        total += len(data)
        if len(data) > DS.MAX_SVG or total > DS.MAX_JSON:
            probs.append(f"{name}: too large (each picture at most {DS.MAX_SVG // 1000} KB, all together {DS.MAX_JSON // 1000} KB).")
            return
        try:
            out[name] = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            probs.append(f"{name}: this is not a text SVG file.")
    for f in request.files.getlist("q_files"):
        if not f or not f.filename:
            continue
        if f.filename.lower().endswith(".zip"):
            data = f.read(QUICK_ZIP_MAX + 1)
            if len(data) > QUICK_ZIP_MAX:
                probs.append(f"{f.filename}: the ZIP is larger than {QUICK_ZIP_MAX // 1024 // 1024} MB.")
                continue
            try:
                z = zipfile.ZipFile(io.BytesIO(data))
                for info in z.infolist()[:500]:
                    low = info.filename.lower()
                    if info.is_dir() or "__MACOSX" in info.filename:
                        continue
                    if low.rsplit("/", 1)[-1] in DS.PLAN_NAMES:
                        if info.file_size <= DS.PLAN_MAX:
                            with z.open(info) as fh:
                                add(info.filename, fh.read(DS.PLAN_MAX + 1))
                        else:
                            probs.append(f"world.json: at most {DS.PLAN_MAX // 1000} KB.")
                        continue
                    if not low.endswith(PIC_EXT):
                        continue
                    lim = DS.MAX_SVG if low.endswith(".svg") else DS.RASTER_IN_MAX
                    if info.file_size > lim:
                        probs.append(f"{info.filename.rsplit('/', 1)[-1]}: too large (at most {lim // 1000} KB).")
                        continue
                    with z.open(info) as fh:
                        add(info.filename, fh.read(lim + 1))
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, ValueError):
                probs.append(f"{f.filename}: this ZIP cannot be opened (maybe broken or with a password).")
        elif f.filename.rsplit("/", 1)[-1].lower() in DS.PLAN_NAMES:
            add(f.filename, f.read(DS.PLAN_MAX + 1))
        else:
            add(f.filename, f.read((DS.MAX_SVG if f.filename.lower().endswith(".svg") else DS.RASTER_IN_MAX) + 1))
    return out, probs, plan.get("data")


def studio_quick(form):
    """"Nur hochladen": Bilder/ZIP -> fertiges Design mit Welt. Name aus dem Feld oder dem ZIP, Farben vom Studio, Kulisse auch als App-Hintergrund."""
    files, probs, plan_raw = _quick_files()
    plan, notes = None, []
    g.term_notes = notes  # wie CASORIX andere Woerter zugeordnet hat (Hinweise, kein Fehler), Anzeige im Studio
    if plan_raw is not None:
        try:
            plan = DS.parse_plan(plan_raw, notes)
        except DS.DesignError as e:
            return {"name": "My world", "price_cents": 0, "colors": dict(STUDIO_BASE["dark"])}, probs + e.problems
    zipname = next((re.sub(r"\.zip$", "", f.filename, flags=re.I) for f in request.files.getlist("q_files") if f and f.filename and f.filename.lower().endswith(".zip")), "")
    name = (form.get("q_name") or "").strip() or str((plan or {}).get("name") or "").strip()[:50] or re.sub(r"[^A-Za-z0-9 ._&'-]+", " ", zipname.replace("_", " ")).strip()[:50] or "My world"
    if not DS.NAME_RE.match(name):
        name = "My world"
    raw = {"name": name, "description": (form.get("q_description") or "").strip() or str((plan or {}).get("description") or "").strip()[:400]
           or f"{name}: a world that grows with the reward points of each company.",
           "price_cents": 0, "version": 1, "colors": dict(STUDIO_BASE["dark"])}
    try:
        raw["world"] = DS.auto_world(files, motion=bool(form.get("q_motion")), layout=form.get("q_layout", ""), name=name, plan=plan, notes=notes,
                                     rotate=bool(form.get("q_rotate")), tilt=bool(form.get("q_tilt")))
    except DS.DesignError as e:
        return raw, probs + e.problems
    if raw["world"]["figures"].get("scenery") and not DS.is_raster(raw["world"]["figures"]["scenery"]):  # App-Hintergrund bleibt SVG
        raw["background_svg"] = raw["world"]["figures"]["scenery"]
    return raw, probs


def _studio_rasters(raw, v):
    """Code-Ansicht: hochgeladene PNG/WebP/JPEG durch die gepruefte, neu gerechnete PNG-Fassung ersetzen (kleiner, ohne Metadaten)."""
    rw, vw = raw.get("world") if isinstance(raw, dict) else None, (v or {}).get("world")
    if not isinstance(rw, dict) or not vw:
        return
    for k, val in (vw.get("figures") or {}).items():
        if DS.is_raster(val) and isinstance(rw.get("figures"), dict):
            rw["figures"][k] = val
    for key in ("levels", "buildings"):
        a, b = rw.get(key), vw.get(key) or []
        if isinstance(a, list) and len(a) == len(b):
            for x, y in zip(a, b):
                if isinstance(x, dict) and DS.is_raster(y.get("figure")):
                    x["figure"] = y["figure"]


def studio_state(form):
    """Formular -> (rohes Design als dict, Probleme). 'code' = Code-Ansicht allein, sonst Code als Grundlage + Formularfelder darueber."""
    act = form.get("act", "")
    probs = []
    if act == "quick":
        return studio_quick(form)
    if act == "start":
        tpl = studio_templates().get(form.get("tpl", ""))
        return (json.loads(json.dumps(tpl)) if tpl else {"name": "My world", "description": "", "price_cents": 0, "colors": dict(STUDIO_BASE["dark"])}), []
    if len(form.get("code") or "") > DS.MAX_TOTAL:
        return {}, [f"The code is larger than {DS.MAX_TOTAL // 1_000_000} MB."]
    try:
        raw = json.loads(form.get("code") or "{}")
        if not isinstance(raw, dict):
            raise ValueError
    except ValueError:
        return {}, ["The code is not valid JSON. Check commas and quotation marks, or start again from an example."]
    if act == "code":
        return raw, []
    raw["name"] = (form.get("name") or "").strip()
    raw["description"] = (form.get("description") or "").strip()
    try:
        raw["price_cents"] = _euro_cents(form.get("price"))
    except ValueError:
        probs.append("Price: write a number like 0 or 4,99.")
    if form.get("font") in DS.FONTS:
        raw["font"] = form["font"]
    for mode, key in (("d", "colors"), ("l", "colors_light")):
        cm = raw.get(key) if isinstance(raw.get(key), dict) else {}
        for var, _ in STUDIO_COLORS:
            new, old = form.get(f"{mode}_{var}", ""), form.get(f"o{mode}_{var}", "")
            if new and new != old:  # nur wirklich geaenderte Farben uebernehmen (rgba usw. bleibt sonst erhalten)
                cm[var] = new
        if cm:
            raw[key] = cm
    for fld, field in (("logo", "logo_svg"), ("bg", "background_svg")):
        up = _svg_upload(fld + "_file")
        if form.get("drop_" + fld):
            raw.pop(field, None)
        elif up is not None:
            raw[field] = up
    if form.get("world_on"):  # Welt-Paket: Anordnung, Bilder je Rolle, Bewegung, Woerter
        w = raw.get("world") if isinstance(raw.get("world"), dict) else {}
        w["layout"] = form.get("w_layout", "")
        figs = w.get("figures") if isinstance(w.get("figures"), dict) else {}
        for k in DS.FIGURES:
            up = _pic_upload("wf_" + k)
            if form.get("wdrop_" + k):
                figs.pop(k, None)
            elif up is not None:
                figs[k] = up
        w["figures"] = figs
        w["motion"] = {k: form.get("wm_" + k) for k in DS.MOTIONS if form.get("wm_" + k)}
        w["words"] = {k: (form.get("ww_" + k) or "").strip() for k in DS.WORDS if (form.get("ww_" + k) or "").strip()}
        view = {k: True for k in DS.VIEW_OPTIONS if form.get("wv_" + k)}  # Drehen/Neigen nur mit Haken (Wunsch ABI 2026-12-19), Zoom immer an
        if view:
            w["view"] = view
        else:
            w.pop("view", None)
        if "growth_shown" in form:
            _studio_growth(form, w)
        raw["world"] = w
    elif "world_shown" in form:
        raw.pop("world", None)
    return raw, probs


def _num(v):
    v = (v or "").strip()
    return int(v) if re.fullmatch(r"\d{1,9}", v) else v


def _studio_growth(form, w):
    """Abschnitt 11: Stufen und Gebaeude aus den Formularzeilen (Bilder per Upload, alles andere aus festen Listen). Pruefen macht DS.validate."""
    old_lv = w.get("levels") if isinstance(w.get("levels"), list) else []
    lv = []
    for i in range(DS.LEVELS_MAX):
        name, pts = (form.get(f"lv_name_{i}") or "").strip(), (form.get(f"lv_pts_{i}") or "").strip()
        if not name and not pts:
            continue
        x = {"name": name, "points": _num(pts)}
        old = old_lv[i] if i < len(old_lv) and isinstance(old_lv[i], dict) else {}
        up = _pic_upload(f"lv_fig_{i}")
        if up is not None:
            x["figure"] = up
        elif old.get("figure") and not form.get(f"lvdrop_{i}"):
            x["figure"] = old["figure"]
        lv.append(x)
    old_b = w.get("buildings") if isinstance(w.get("buildings"), list) else []
    bl = []
    try:
        rows = max(0, min(DS.BUILDINGS_MAX + 3, int(form.get("b_rows") or 0)))
    except ValueError:
        rows = 0
    for i in range(rows):
        if form.get(f"b_del_{i}"):
            continue
        old = old_b[i] if i < len(old_b) and isinstance(old_b[i], dict) else {}
        up = _pic_upload(f"b_fig_{i}")
        fig = up if up is not None else old.get("figure")
        name = (form.get(f"b_name_{i}") or "").strip()
        if not fig and not name:
            continue
        nb = {"name": name, "points": _num(form.get(f"b_pts_{i}") or "0"), "place": form.get(f"b_place_{i}", "front"),
              "size": form.get(f"b_size_{i}", "medium"), "count": _num(form.get(f"b_count_{i}") or "1"),
              "sectors": [x for x in form.getlist(f"b_sec_{i}") if x], "figure": fig or ""}
        mot = form.get(f"b_motion_{i}", old.get("motion", "none"))
        if mot and mot != "none":
            nb["motion"] = mot  # DS.validate prueft gegen DS.BUILD_MOTIONS
        bl.append(nb)
    for k, v in (("levels", lv), ("buildings", bl)):
        if v:
            w[k] = v
        else:
            w.pop(k, None)


def _img(svg, style):
    if DS.is_raster(svg):  # schon geprueftes, neu gerechnetes PNG (DS.validate)
        return f'<img alt="" style="{style}" src="{e(svg)}">'
    return f'<img alt="" style="{style}" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}">' if svg else ""


def studio_mock(v, light=False):
    """Kleine Nachbildung der App mit den Farben des Designs. Nur gepruefte Werte (DS.validate), alle Texte maskiert."""
    c = dict(STUDIO_BASE["dark"])
    c.update(v.get("colors") or {})
    if light:
        c.update(STUDIO_BASE["light"])
        c.update(v.get("colors_light") or {})
    font = DS.FONTS.get(v.get("font", ""), DS.FONTS["system"])
    bg = v.get("background_svg", "")
    bgcss = f"background:{c['bg']} url(data:image/svg+xml;base64,{base64.b64encode(bg.encode()).decode()}) center/cover" if bg else f"background:{c['bg']}"
    card = lambda t, s: (f'<div style="background:{c["panel"]};border:1px solid {c["line"]};border-radius:9px;padding:6px 9px;font-size:12px;min-width:84px;text-align:center">'
                         f'<b style="color:{c["text"]}">{e(t)}</b><br><span style="color:{c["mute"]};font-size:11px">{e(s)}</span></div>')
    logo = _img(v.get("logo_svg", ""), "width:26px;height:26px;border-radius:6px;vertical-align:middle;margin-right:6px")
    side = "".join(f'<div style="padding:4px 6px;border-radius:6px;{"background:" + c["chip"] if i == 0 else ""};color:{c["text"] if i == 0 else c["mute"]}">{e(t)}</div>'
                   for i, t in enumerate(("Projects", "Work", "AI team", "Files")))
    return (f'<div style="font-family:{e(font)};color:{c["text"]};border:1px solid {c["line"]};border-radius:12px;overflow:hidden;display:flex;height:250px;margin-bottom:12px">'
            f'<div style="width:118px;flex:none;background:{c["panel"]};border-right:1px solid {c["line"]};padding:10px;font-size:12px">'
            f'<div style="font-weight:700;margin-bottom:10px">{logo}{e(v.get("name", "")[:14])}</div>{side}</div>'
            f'<div style="flex:1;{bgcss};position:relative;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:0">'
            f'{card("CEO", "Leads the company")}<div style="width:2px;height:20px;background:{c["edge"]}"></div>'
            f'<div style="width:50%;height:2px;background:{c["edge"]}"></div><div style="display:flex;gap:28%;width:72%;justify-content:center">'
            f'<div style="width:2px;height:16px;background:{c["edge"]}"></div><div style="width:2px;height:16px;background:{c["edge"]}"></div></div>'
            f'<div style="display:flex;gap:16px">{card("Research", "Finds facts")}{card("Marketing", "Tells the world")}</div>'
            f'<span style="position:absolute;right:10px;bottom:10px;background:{c["accent"]};color:#fff;border-radius:8px;padding:5px 10px;font-size:12px">+ New task</span>'
            f'<span style="position:absolute;left:10px;bottom:10px;background:{c["accent2"]};color:#fff;border-radius:8px;padding:5px 10px;font-size:12px">Team</span>'
            f'</div></div>')


def studio_world(v):
    """Vorschau der Welt: eine Beispielfirma (Leitung, 3 Teams mit je 2 Mitgliedern) in der gewaehlten Anordnung. Nur gepruefte Bilder als <img>."""
    w = v.get("world")
    if not w:
        return ""
    figs, words, lay = w.get("figures", {}), w.get("words", {}), w.get("layout")
    c = dict(STUDIO_BASE["dark"])
    c.update(v.get("colors") or {})
    W, H, items, lines = 520, 320, [], []

    def put(kind, x, y, size, label=""):
        items.append(_img(figs.get(kind, ""), f"position:absolute;left:{x - size / 2:.0f}px;top:{y - size / 2:.0f}px;width:{size}px;height:{size}px")
                     + (f'<span style="position:absolute;left:{x - 60:.0f}px;top:{y + size / 2 + 2:.0f}px;width:120px;text-align:center;font-size:11px;color:{c["text"]};text-shadow:0 1px 2px #000">{e(label)}</span>' if label else ""))

    def line(x1, y1, x2, y2):
        lines.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{c["edge"]}" stroke-width="2" opacity=".7"/>')
    import math
    lead, team, mem = words.get("lead", "Lead"), words.get("team", "Team"), words.get("member", "Member")
    if lay == "circle":
        put("lead", 260, 160, 70, lead)
        for i in range(3):
            r, a0 = 80 + i * 38, 0.6 + i * 2.2
            lines.append(f'<ellipse cx="260" cy="160" rx="{r}" ry="{r * .45:.0f}" fill="none" stroke="{c["edge"]}" opacity=".5"/>')
            x, y = 260 + r * math.cos(a0), 160 + r * .45 * math.sin(a0)
            put("team", x, y, 34, f"{team} {i + 1}")
            for k in range(2):
                put("member", x + 26 * math.cos(k * 3.1 + 1), y + 12 * math.sin(k * 3.1 + 1), 14)
    elif lay == "grid":
        put("lead", 260, 70, 70, lead)
        for i in range(3):
            x = 130 + i * 130
            put("team", x, 180, 44, f"{team} {i + 1}")
            for k in range(2):
                put("member", x - 18 + k * 36, 260, 22)
    elif lay == "tree":
        put("lead", 260, 60, 64, lead)
        for i in range(3):
            x = 110 + i * 150
            line(260, 92, x, 160)
            put("team", x, 170, 40, f"{team} {i + 1}")
            for k in range(2):
                line(x, 205, x - 25 + k * 50, 252)
                put("member", x - 25 + k * 50, 262, 22)
    elif lay == "row":
        if figs.get("ground"):
            items.append(_img(figs["ground"], "position:absolute;left:60px;top:40px;width:400px;height:230px;object-fit:fill"))
        put("lead", 260, 215, 70, lead)
        for i in range(3):
            a = math.pi + (i + 1) * math.pi / 4
            x, y = 260 + 150 * math.cos(a), 160 + 100 * math.sin(a)
            for k in range(2):
                put("member", x + 40 * math.cos(k * 2.6 + .8), y + 26 * math.sin(k * 2.6 + .8), 24)
            put("team", x, y, 50, f"{team} {i + 1}")
    else:
        put("lead", 260, 160, 64, lead)
        for i in range(3):
            a0 = i * 2.094 - 1.57
            x, y = 260 + 120 * math.cos(a0), 160 + 105 * math.sin(a0)
            line(260, 160, x, y)
            put("team", x, y, 38, f"{team} {i + 1}")
            for k in range(2):
                b = a0 + (k - .5) * 1.1
                mx, my = x + 50 * math.cos(b), y + 42 * math.sin(b)
                line(x, y, mx, my)
                put("member", mx, my, 18)
    if figs.get("messenger") and w.get("motion", {}).get("messenger", "travel") != "none":
        put("messenger", 470, 40, 30, words.get("messenger", ""))
    sc = figs.get("scenery", "")
    bg = (f"background:{c['bg']} url(data:image/svg+xml;base64,{base64.b64encode(sc.encode()).decode()}) center/cover" if sc else f"background:{c['bg']}")
    mot = ", ".join(f"{k}: {m}" for k, m in (w.get("motion") or {}).items()) or "no motion chosen"
    return (f'<h3>{e(words.get("world", "Your world"))}</h3><div style="position:relative;width:{W}px;max-width:100%;height:{H}px;{bg};border:1px solid {c["line"]};border-radius:12px;overflow:hidden">'
            f'<svg width="{W}" height="{H}" style="position:absolute;left:0;top:0">{"".join(lines)}</svg>{"".join(items)}'
            f'<span style="position:absolute;left:10px;top:8px;font-size:12px;color:{c["text"]};text-shadow:0 1px 2px #000">{e(words.get("company", "Company"))}: Sample company</span></div>'
            f'<p class="note">Layout: {e(DS.LAYOUTS.get(lay, ""))}. Motion in the app: {e(mot)}.</p>' + studio_growth_preview(w))


def studio_growth_preview(w):
    """Was eine Firma bei welcher Punktzahl sieht: je Stufe das Stufenbild und alle bis dahin freigeschalteten Gebaeude (nur gepruefte Bilder als <img>)."""
    lv, bl = w.get("levels") or [], w.get("buildings") or []
    if not lv and not bl:
        return ""
    marks = sorted({0, *(x["points"] for x in lv), *(b["points"] for b in bl)})[:8]
    rows = []
    for p in marks:
        cur = [x for x in lv if x["points"] <= p]
        stage = cur[-1]["name"] if cur else ""
        lead = (cur[-1].get("figure") if cur else None) or (w.get("figures") or {}).get("lead", "")  # wie die App: Stufenbild nur auf seiner Stufe
        got = [b for b in bl if b["points"] <= p]
        pics = "".join(_img(b["figure"], "width:30px;height:30px;vertical-align:middle;margin:1px") for b in got[:20])
        rows.append(f'<tr><td style="padding:4px 8px;white-space:nowrap"><b>{p}</b> points</td><td style="padding:4px 8px">{e(stage)}</td>'
                    f'<td style="padding:4px 8px">{_img(lead, "width:40px;height:40px;vertical-align:middle")}</td><td style="padding:4px 8px">{pics}'
                    f'<br><small>{e(", ".join(dict.fromkeys(b["name"] + (" (" + "/".join(b["sectors"]) + ")" if b["sectors"] else "") for b in got)))}</small></td></tr>')
    return ('<h3>Growth with points</h3><p class="note">The same points always give the same picture. Buildings with a sector only appear for companies of that sector.</p>'
            f'<table style="border-collapse:collapse;font-size:13px">{"".join(rows)}</table>')


@app.route("/account/designs/studio", methods=["GET", "POST"])
def design_studio():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login?next=/account/designs/studio")
    tpls = studio_templates()
    probs, ok, v = [], "", None
    if request.method == "POST":
        if not csrf_ok():
            abort(403)
        if not _studio_limit.hit(str(cu["id"]), 200, 3600):
            return site("Design studio", '<div class="w"><section><p class="err">Too many steps in a short time. Please wait a little.</p></section></div>', 429)
        raw, probs = studio_state(request.form)
        act = request.form.get("act", "")
        if not probs or (act == "quick" and raw.get("world")):  # Hinweise beim Hochladen (z. B. ein Bild zu gross) blockieren den Rest nicht
            try:
                v = DS.validate(raw)
            except DS.DesignError as err:
                probs = err.problems
        if v and act == "download":
            fn = re.sub(r"[^a-z0-9]+", "-", v["name"].lower()).strip("-") or "design"
            return Response(json.dumps(v, ensure_ascii=False, indent=2), mimetype="application/json",
                            headers={"Content-Disposition": f'attachment; filename="{fn}.json"', "X-Content-Type-Options": "nosniff"})
        if v and act == "submit":
            msg, ok = submit_design(cu, json.dumps(v))
            if msg:
                probs = [msg]
    else:
        raw = json.loads(json.dumps(tpls.get("tree") or {"name": "My world", "description": "", "price_cents": 0, "colors": dict(STUDIO_BASE["dark"])}))
        try:
            v = DS.validate(raw)
        except DS.DesignError as err:
            probs = err.problems
    tok_ = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    tpl_opts = "".join(f'<option value="{e(k)}"{" selected" if k == "tree" else ""}>{e(d["name"])}</option>' for k, d in tpls.items()) + '<option value="">Empty (start from scratch)</option>'
    font_opts = "".join(f'<option value="{k}"{" selected" if raw.get("font", "system") == k else ""}>{k}</option>' for k in DS.FONTS)

    def color_rows(mode, key):
        cm = raw.get(key) if isinstance(raw.get(key), dict) else {}
        dark = raw.get("colors") if isinstance(raw.get("colors"), dict) else {}
        out = []
        for var, label in STUDIO_COLORS:
            if mode == "d" or var not in STUDIO_BASE["light"]:
                fall = _hex6(dark.get(var)) or STUDIO_BASE["dark"][var]
            else:
                fall = STUDIO_BASE["light"][var]
            cur = _hex6(cm.get(var)) or fall
            out.append(f'<label style="display:flex;align-items:center;gap:8px;margin:2px 0"><input type="color" name="{mode}_{var}" value="{e(cur)}" style="width:44px;height:30px;padding:0;margin:0">'
                       f'<input type="hidden" name="o{mode}_{var}" value="{e(cur)}"><span>{e(label)}</span></label>')
        return "".join(out)

    price = raw.get("price_cents", 0) if isinstance(raw.get("price_cents", 0), int) else 0
    has_logo, has_bg = bool(raw.get("logo_svg")), bool(raw.get("background_svg"))
    err_html = ('<div class="err"><b>Please fix this:</b><ul>' + "".join(f"<li>{e(p)}</li>" for p in probs[:12]) + "</ul></div>") if probs else ""
    ok_html = f'<div class="ok">{e(ok)} <a href="/account/designs">See your submissions</a></div>' if ok else ""
    tn = getattr(g, "term_notes", None) or []
    note_html = ('<div class="ok"><b>How CASORIX read your settings file</b> (see <a href="/designs/guide#terms">the terms</a>):<ul>'
                 + "".join(f"<li>{e(n)}</li>" for n in tn[:20]) + "</ul></div>") if tn else ""
    if not ok and v and request.method == "POST" and request.form.get("act") in ("quick", "start", "code", "preview"):  # noch nicht eingereicht: klar sagen
        ok_html = ('<div class="ok"><b>Not submitted yet.</b> Check the preview, change what you like, then press <b>“Submit to the shop”</b> at the bottom of the form. '
                   'Only then it goes to the check and appears under <a href="/account/designs">My designs</a>.</div>')
    prev = (f'{studio_world(v)}<h3>Dark</h3>{studio_mock(v)}<h3>Light</h3>{studio_mock(v, True)}<p class="note">This is a small copy of the app. The real app looks the same with your colours, logo and background.</p>'
            if v else '<p class="note">The preview appears as soon as the check finds no problems.</p>')
    _studio_rasters(raw, v)
    code = e(json.dumps(raw, ensure_ascii=False, indent=1))
    fee = fee_pct()
    W = raw.get("world") if isinstance(raw.get("world"), dict) else {}
    wf = W.get("figures") if isinstance(W.get("figures"), dict) else {}
    wm = W.get("motion") if isinstance(W.get("motion"), dict) else {}
    ww = W.get("words") if isinstance(W.get("words"), dict) else {}
    SEL = 'style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font:inherit;margin:6px 0"'
    lay_opts = "".join(f'<option value="{k}"{" selected" if DS.term("layout", W.get("layout", "circle")) == k else ""}>{e(k)}: {e(t.split(": ", 1)[-1])}</option>' for k, t in DS.LAYOUTS.items())
    FIG_TXT = {"lead": "Lead (the boss, e.g. a sun or a trunk), required", "team": "Team (a department, e.g. a planet or a branch), required",
               "member": "Member (one AI agent, e.g. a moon or a leaf), required", "messenger": "Messenger between partner companies (e.g. a spaceship or a bird), optional",
               "scenery": "Scenery behind everything (wide, like 16:10), optional",
               "ground": "Ground under each company (e.g. an island or a meadow, stretched to the size of the company), optional"}
    fig_rows = "".join(f'<label>{e(FIG_TXT[k])}{" · you have one" if wf.get(k) else ""}</label><input type="file" name="wf_{k}" accept=".svg,.png,.webp,.jpg,.jpeg,image/svg+xml,image/png,image/webp,image/jpeg">'
                       + (f'<label><input type="checkbox" name="wdrop_{k}" value="1" style="width:auto"> Remove this picture</label>' if wf.get(k) else "") for k in DS.FIGURES)
    MOT_TXT = {m: f"{m}: {t}" for m, t in DS.MOTION_TXT.items()}  # eine Begriffsliste (designs.py), Wunsch ABI 2026-12-13
    mot_rows = "".join(f'<label>Motion: {k}</label><select name="wm_{k}" {SEL}>' + "".join(f'<option value="{m}"{" selected" if (DS.term("motion", wm.get(k)) or DS.MOTIONS[k][0]) == m else ""}>{e(MOT_TXT[m])}</option>' for m in DS.MOTIONS[k]) + "</select>" for k in DS.MOTIONS)
    WORD_TXT = {"world": "Name of the world (e.g. Forest)", "company": "Word for a company (e.g. Tree)", "lead": "Word for the lead (e.g. Trunk)",
                "team": "Word for a team (e.g. Branch)", "member": "Word for a member (e.g. Leaf)", "messenger": "Word for the messenger (e.g. Bird)"}
    wv = W.get("view") if isinstance(W.get("view"), dict) else {}
    view_rows = ('<label>Turning and tilting (zoom is always on)</label>' + "".join(
        f'<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" name="wv_{k}" value="1" style="width:auto"{" checked" if wv.get(k) else ""}> {e(VIEW_TXT[k])}</label>'
        for k in DS.VIEW_OPTIONS))
    word_rows = "".join(f'<label>{e(WORD_TXT[k])}</label><input name="ww_{k}" maxlength="24" value="{e(ww.get(k, ""))}">' for k in DS.WORDS)
    lvs = W.get("levels") if isinstance(W.get("levels"), list) else []
    lv_rows = "".join(
        (lambda x: f'<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:4px 0"><input name="lv_name_{i}" maxlength="24" placeholder="Stage {i + 1} name (e.g. Seedling)" value="{e(x.get("name", ""))}" style="flex:2;min-width:140px">'
                   f'<input name="lv_pts_{i}" inputmode="numeric" placeholder="from points" value="{e(str(x.get("points", "")))}" style="flex:1;min-width:90px">'
                   f'<label style="flex:2;min-width:160px">Picture for the lead from this stage (optional){" · you have one" if x.get("figure") else ""}<input type="file" name="lv_fig_{i}" accept=".svg,.png,.webp,.jpg,.jpeg,image/svg+xml,image/png,image/webp,image/jpeg"></label>'
                   + (f'<label><input type="checkbox" name="lvdrop_{i}" value="1" style="width:auto"> remove picture</label>' if x.get("figure") else "") + '</div>')(
            lvs[i] if i < len(lvs) and isinstance(lvs[i], dict) else {}) for i in range(DS.LEVELS_MAX))
    bls = [b for b in (W.get("buildings") if isinstance(W.get("buildings"), list) else []) if isinstance(b, dict)]
    n_rows = min(DS.BUILDINGS_MAX, len(bls) + 3)

    def b_row(i, b):
        place = "".join(f'<option value="{k}"{" selected" if DS.term("place", b.get("place", "front")) == k else ""}>{e(k)}: {e(t)}</option>' for k, t in DS.PLACES.items())
        size = "".join(f'<option value="{k}"{" selected" if DS.term("size", b.get("size", "medium")) == k else ""}>{k}</option>' for k in DS.SIZES)
        secs = b.get("sectors") or []
        bmot = "".join(f'<option value="{m}"{" selected" if DS.term("motion", b.get("motion", "none")) == m else ""}>{e(MOT_TXT[m])}</option>' for m in DS.BUILD_MOTIONS)
        sec = "".join(f'<option value="{k}"{" selected" if k in secs else ""}>{e(k)}</option>' for k in DS.SECTORS)
        return (f'<div style="border:1px solid var(--line);border-radius:8px;padding:8px;margin:6px 0"><div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center">'
                f'<input name="b_name_{i}" maxlength="24" placeholder="Name (e.g. Warehouse)" value="{e(b.get("name", ""))}" style="flex:2;min-width:140px">'
                f'<input name="b_pts_{i}" inputmode="numeric" placeholder="from points" value="{e(str(b.get("points", "")))}" style="flex:1;min-width:80px">'
                f'<input name="b_count_{i}" inputmode="numeric" placeholder="how many" value="{e(str(b.get("count", 1)))}" style="width:70px" title="How many of this building">'
                f'<select name="b_place_{i}" style="flex:2;min-width:150px;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:8px">{place}</select><select name="b_size_{i}" style="width:110px;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:8px">{size}</select>'
                f'<select name="b_motion_{i}" title="How this building moves" style="width:130px;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:8px">{bmot}</select></div>'
                f'<label>Picture{" · you have one" if b.get("figure") else ""}</label><input type="file" name="b_fig_{i}" accept=".svg,.png,.webp,.jpg,.jpeg,image/svg+xml,image/png,image/webp,image/jpeg">'
                f'<label>Only for these sectors (none selected = every company; hold Ctrl to pick several)</label><select name="b_sec_{i}" multiple size="3" {SEL}>{sec}</select>'
                + (f'<label><input type="checkbox" name="b_del_{i}" value="1" style="width:auto"> Remove this building</label>' if b.get("figure") else "") + '</div>')
    growth_box = f'''<details style="margin-top:14px"{" open" if (lvs or bls) else ""}><summary><b>11. Growth with points</b> (stages and buildings, optional)</summary>
<input type="hidden" name="growth_shown" value="1"><input type="hidden" name="b_rows" value="{n_rows}">
<p class="note">Companies earn reward points for good work. Here you decide what their place looks like at which points: a stage name (and if you like a new picture for the lead, e.g. seedling, young tree, tree) and buildings that appear from a number of points (e.g. warehouse from 300). The same points always give the same picture, and buildings never disappear again. Points only change the picture, never the team.</p>
<h4 style="margin:10px 0 4px">Stages (up to {DS.LEVELS_MAX}, each needs more points than the one before)</h4>{lv_rows}
<h4 style="margin:10px 0 4px">Buildings (up to {DS.BUILDINGS_MAX}; three empty rows for new ones, save to get more)</h4>{"".join(b_row(i, bls[i] if i < len(bls) else {}) for i in range(n_rows))}</details>'''
    world_box = f'''<details style="margin-top:14px"{" open" if W else ""}><summary><b>10. Your own world</b> (pictures, layout, motion and words, no code)</summary>
<input type="hidden" name="world_shown" value="1"><label style="display:flex;gap:8px;align-items:center"><input type="checkbox" name="world_on" value="1" style="width:auto"{" checked" if W else ""}> This design brings its own world for “All companies”</label>
<label>Layout (where the pictures stand)</label><select name="w_layout" {SEL}>{lay_opts}</select>
{fig_rows}{mot_rows}{view_rows}{word_rows}</details>{growth_box}'''
    return site("Design studio", f'''<div class="w"><section><h2>Design studio</h2>
<p class="sub">Build your own CASORIX world without writing code: choose an example, write the name and the text for the shop, pick colours, add a logo, a background and pictures for your world, choose layout and motion, set a price and submit.
Every design is checked by two AIs and approved by us before it appears in the <a href="/designs">shop</a>. Paid designs: we keep {fee} %.</p>
<form method="post" action="/account/designs/studio" enctype="multipart/form-data" style="margin-bottom:18px;border:2px solid var(--accent);border-radius:12px;padding:14px">{tok_}
<h3 style="margin-top:0">⚡ The easy way: just upload your pictures</h3>
<p class="note" style="margin-top:0">Choose your pictures (SVG, PNG, WebP or JPEG) or one ZIP with them (up to {QUICK_ZIP_MAX // 1024 // 1024} MB). PNG pictures on a plain white or grey ground are cut out by themselves; files called preview or cover are left out. CASORIX does the rest: it finds out from the file names which picture is the lead, a team, a member, the messenger, the background and the growth stages (e.g. <i>lead.svg</i>, <i>team.svg</i>, <i>member.svg</i>, <i>bird.svg</i>, <i>background.svg</i>, <i>stage-01-seedling.svg</i>, <i>stage-02-young-tree.svg</i>; German and Turkish names work too). Missing pictures are filled in from the others, and the world grows with the points by itself. Afterwards you see everything below and can still change it. You do not need a JSON file. <a href="/designs/guide">Guide: file names, text for ChatGPT or Canva, JSON for programmers</a>.</p>
<label>Your pictures (SVG, PNG, WebP or JPEG) or a ZIP, optionally with a settings file <i>world.json</i> (roles, motion and growth for each picture, see the guide)</label><input type="file" name="q_files" multiple accept=".svg,.png,.webp,.jpg,.jpeg,.zip,.json,image/svg+xml,image/png,image/webp,image/jpeg,application/zip,application/json">
<label>Name of your world (optional)</label><input name="q_name" maxlength="50" placeholder="e.g. Ecosystem">
<label>Layout</label><select name="q_layout" style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font:inherit;margin:6px 0"><option value="">Let CASORIX choose</option>{"".join(f'<option value="{k}">{e(t)}</option>' for k, t in DS.LAYOUTS.items())}</select>
<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" name="q_motion" value="1" checked style="width:auto"> With motion (things sway, circle and travel; untick for a calm world)</label>
<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" name="q_rotate" value="1" style="width:auto"> {e(VIEW_TXT["rotate"])}</label>
<label style="display:flex;gap:8px;align-items:center"><input type="checkbox" name="q_tilt" value="1" style="width:auto"> {e(VIEW_TXT["tilt"])}</label>
<small class="note">Without these ticks the world always stays straight. Zooming in and out always works.</small>
<button name="act" value="quick" style="margin-top:8px">⚡ Build my world</button></form>
<form method="post" action="/account/designs/studio" style="margin-bottom:18px">{tok_}<label>1. Or start from an example</label>
<div style="display:flex;gap:8px"><select name="tpl" style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font:inherit;margin:6px 0">{tpl_opts}</select><button name="act" value="start" class="sec">Start</button></div>
<small class="note">Starting again replaces what you have now. Download your work first if you want to keep it.</small></form>
{err_html}{note_html}{ok_html}
<form method="post" action="/account/designs/studio" enctype="multipart/form-data">{tok_}
<div style="display:flex;flex-wrap:wrap;gap:22px" class="studio">
<div style="flex:1 1 340px;min-width:0">
<label>2. Name in the shop (3 to 50 characters)</label><input name="name" maxlength="50" value="{e(raw.get("name", ""))}">
<label>3. Text for the shop (what makes your world special, up to 400 characters)</label><textarea name="description" rows="4" maxlength="400" style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font:inherit;margin:6px 0">{e(raw.get("description", ""))}</textarea>
<label>4. Price in euro (0 = free, otherwise 1 to 999)</label><input name="price" value="{e(f"{price / 100:.2f}".replace(".", ",") if price else "0")}">
<label>5. Font</label><select name="font" style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font:inherit;margin:6px 0">{font_opts}</select>
<label>6. Colours, dark mode</label>{color_rows("d", "colors")}
<label style="margin-top:10px">7. Colours, light mode</label>{color_rows("l", "colors_light")}
<label style="margin-top:10px">8. Logo (SVG file){" · you have one" if has_logo else ""}</label><input type="file" name="logo_file" accept=".svg,image/svg+xml">
{'<label><input type="checkbox" name="drop_logo" value="1" style="width:auto"> Remove the logo</label>' if has_logo else ""}
<label>9. Background picture (SVG file, wide like 16:10){" · you have one" if has_bg else ""}</label><input type="file" name="bg_file" accept=".svg,image/svg+xml">
{'<label><input type="checkbox" name="drop_bg" value="1" style="width:auto"> Remove the background</label>' if has_bg else ""}
{world_box}
<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px"><button name="act" value="preview">Check and preview</button>
<button name="act" value="download" class="sec">Download my design</button><button name="act" value="submit">Submit to the shop</button></div>
<details style="margin-top:18px"><summary>For experts: the code of your design</summary>
<p class="note">Everything above is saved in this code. You can also change it here and press “Use this code”. Allowed fields: name, description, price_cents, font, colors, colors_light, logo_svg, background_svg, version, world (layout, figures, motion, words, levels, buildings).</p>
<textarea name="code" rows="14" style="width:100%;background:var(--bg);color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px;font-family:monospace">{code}</textarea>
<button name="act" value="code" class="sec">Use this code</button></details>
</div>
<div style="flex:1 1 340px;min-width:0"><label>Preview</label>{prev}</div>
</div></form>
<p><a href="/account/designs">My designs</a> · <a href="/designs">Design shop</a></p></section></div>''')



# ------------------------------------------------ Firmenverzeichnis mit Rangliste (Paket F1, Wunsch ABI 2026-12-04)
# Oeffentlich lesbar, ohne Cookies/Skripte. Eintraege kommen NUR von Kunden-Instanzen (Token listing-v1 aus dem Instanzschluessel),
# das Portal prueft jedes Feld selbst noch einmal (RL.clean_profile), rechnet Logos neu und zeigt alles maskiert.
_listing_limit = KO.Limiter()
_dir_limit = KO.Limiter()
LISTING_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"


def _site_host_ok(url):
    """Firmenwebseite nur als https-Adresse mit oeffentlichem Namen (keine IP, kein localhost)."""
    u = RL.clean_website(url)
    if not u:
        return ""
    host = u[8:].split("/", 1)[0]
    if re.fullmatch(r"[0-9.]+", host) or host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        return ""
    return u


@app.post("/api/instance-listing/<label>")
def instance_listing(label):
    """Volle Liste der Verzeichnis-Eintraege einer Instanz. Nur diese Instanz kann fuer sich melden; was fehlt, wird entfernt."""
    m = re.fullmatch(r"c([0-9]{1,9})", label)
    if not m:
        abort(404)
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, RL.listing_token(IN.instance_key(label))):
        abort(401)
    cu = q1("SELECT * FROM customers WHERE id=?", (int(m.group(1)),))
    if not cu or cu["deleted"] or cu["deleting"]:
        abort(404)
    if not _listing_limit.hit(label, 60, 3600):
        return jsonify({"error": "Too many updates, please try again later."}), 429
    b = request.get_json(silent=True) or {}
    firms = b.get("firms") if isinstance(b.get("firms"), list) else []
    limit = PL.firm_limit(cu["plan"]) or RL.FIRMS_MAX
    rows, notes, seen = [], [], set()
    for f in firms[:RL.FIRMS_MAX]:
        if not isinstance(f, dict):
            continue
        try:
            pid = int(f.get("pid"))
        except (TypeError, ValueError):
            continue
        if pid <= 0 or pid in seen:
            continue
        prof, err = RL.clean_profile(f.get("profile"))
        if not prof["on"] or err:
            continue
        if len(rows) >= limit:
            notes.append(f"Your plan allows {limit} listed compan{'y' if limit == 1 else 'ies'}.")
            break
        logo = None
        if prof["show_logo"] and isinstance(f.get("logo"), str) and f["logo"]:
            try:
                logo = RL.logo_png(base64.b64decode(f["logo"][:RL.LOGO_MAX * 2], validate=True))
            except (ValueError, TypeError):
                logo = None
        site_url = _site_host_ok(f.get("website")) if prof["show_website"] else ""
        try:
            stage_count = min(100, max(1, int(f.get("stage_count") or 5)))
            stage = min(stage_count - 1, max(0, int(f.get("stage") or 0)))
        except (TypeError, ValueError):
            stage, stage_count = 0, 5
        seen.add(pid)
        rows.append((pid, json.dumps(prof), logo, site_url, stage, stage_count, f.get("stats") if isinstance(f.get("stats"), dict) else {}))
    now = time.time()
    cur = WT.month_key(now)
    months = [m for m in (cur, WT.prev_month(cur)) if not q1("SELECT 1 FROM rank_frozen WHERE month=?", (m,))]  # festgeschrieben = nie mehr aendern
    with _lock, db() as c:
        old = {r["pid"]: r["created"] for r in c.execute("SELECT pid, created FROM listings WHERE label=?", (label,))}
        c.execute("DELETE FROM listings WHERE label=?", (label,))
        for pid, data, logo, site_url, stage, sc, stats in rows:
            c.execute("INSERT INTO listings(label,pid,customer,data,logo,website,stage,stage_count,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (label, pid, cu["id"], data, logo, site_url, stage, sc, old.get(pid, now), now))
            for m in months:
                if isinstance(stats.get(m), dict):
                    c.execute("INSERT OR REPLACE INTO listing_stats(label,pid,month,data,updated) VALUES(?,?,?,?,?)",
                              (label, pid, m, json.dumps(WT.clean_stats(stats[m], m)), now))
    audit(f"customer:{cu['id']}", "listing_sync", f"{len(rows)} listed")  # ohne Profiltexte
    word = "company" if len(rows) == 1 else "companies"
    return jsonify({"ok": True, "listed": len(rows), "message": f"{len(rows)} {word} in the directory." + (" " + notes[0] if notes else "")})


@app.get("/api/instance-listing/<label>")
def instance_listing_status(label):
    """Stand der eigenen Firmen im Verzeichnis (Platz, Branchenplatz, Sterne, Medaillen) fuer die Leiste der Instanz.
    Nur diese Instanz (Token listing-v1), nur ihre eigenen Firmen, nur was ohnehin oeffentlich auf /ranking steht."""
    m = re.fullmatch(r"c([0-9]{1,9})", label)
    if not m:
        abort(404)
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, RL.listing_token(IN.instance_key(label))):
        abort(401)
    if not _listing_limit.hit(("status", label), 240, 3600):
        return jsonify({"error": "Too many requests, please try again later."}), 429
    rows = _listing_rows()
    n_rated = sum(1 for r in rows if r["rated"])
    n_sec = {}
    for r in rows:
        for s, p in r["sector_places"].items():
            if p:
                n_sec[s] = n_sec.get(s, 0) + 1
    firms = {}
    for x in rows:
        if x["label"] != label:
            continue
        firms[str(x["pid"])] = {
            "place": x["place"] or None, "of": n_rated, "listed": len(rows),
            "sectors": [{"name": RL.SECTORS[s], "place": x["sector_places"].get(s), "of": n_sec.get(s, 0)}
                        for s in x["sectors"] if x["sector_places"].get(s)],
            "stars": x.get("stars_avg"), "ratings": x.get("n_ratings") or 0, "medals": _medal_line(x["medals"]),
            "path": f"/firm/{label}/{int(x['pid'])}"}
    return jsonify({"month": WT.month_key(), "min_accepted": WT.MIN_ACCEPTED, "firms": firms})


def _listed_raw():
    out = []
    for r in q_all("SELECT l.* FROM listings l JOIN customers c ON c.id=l.customer WHERE c.deleted=0 AND c.deleting=0 ORDER BY l.created, l.label, l.pid"):
        try:
            prof, err = RL.clean_profile(json.loads(r["data"] or "{}"))
        except ValueError:
            continue
        if prof["on"] and not err:
            out.append({**prof, "label": r["label"], "pid": r["pid"], "has_logo": bool(r["logo"]), "website": r["website"],
                        "stage": r["stage"], "stage_count": r["stage_count"], "created": r["created"], "customer": r["customer"]})
    return out


def _month_rank(rows, month, now=None):
    """Reihenfolge eines Monats aus den gemeldeten Rohzahlen + Reaktion auf Anfragen (Portal). Aendert rows (place, sector_places, rated)."""
    stats = {(r["label"], r["pid"]): json.loads(r["data"]) for r in q_all("SELECT label, pid, data FROM listing_stats WHERE month=?", (month,))}
    a, b = WT.month_start(month), WT.month_end(month)
    reqs = {}
    for r in q_all("SELECT to_label, to_pid, created, answered FROM requests WHERE created>=? AND created<?", (a, b)):
        reqs.setdefault((r["to_label"], r["to_pid"]), []).append((r["created"], r["answered"] or 0))
    stars = {}
    for r in q_all("SELECT to_label, to_pid, stars FROM ratings WHERE status='published' AND created>=? AND created<?", (b - BW.MONTHS_BACK, b)):
        stars.setdefault((r["to_label"], r["to_pid"]), []).append(r["stars"])
    for x in rows:
        k = (x["label"], x["pid"])
        x["stats"] = WT.clean_stats(stats.get(k), month)
        x["reaction"] = WT.reaction_share(reqs.get(k, []), now)
        x["rating"], x["n_ratings"] = BW.shrunk_mean(stars.get(k, [])), len(stars.get(k, []))  # Kundenurteil (F4), zur Mitte gezogen
        x["stars_avg"] = BW.plain_mean(stars.get(k, []))
    return WT.rank(rows)


def rank_freeze_due(now=None):
    """Plaetze des Vormonats 24 h nach Monatsende festschreiben (einmal, danach nie wieder aendern)."""
    now = time.time() if now is None else now
    m = WT.prev_month(WT.month_key(now))
    if now < WT.month_end(m) + WT.FREEZE_GRACE or q1("SELECT 1 FROM rank_frozen WHERE month=?", (m,)):
        return False
    rows = _month_rank(_listed_raw(), m, now)
    with _lock, db() as c:
        if c.execute("SELECT 1 FROM rank_frozen WHERE month=?", (m,)).fetchone():
            return False
        c.execute("INSERT INTO rank_frozen(month, ts, listed, rated) VALUES(?,?,?,?)", (m, now, len(rows), sum(1 for x in rows if x["rated"])))
        for x in rows:
            c.execute("INSERT OR REPLACE INTO rank_months(month,label,pid,customer,place,rated,sectors) VALUES(?,?,?,?,?,?,?)",
                      (m, x["label"], x["pid"], x["customer"], x["place"], int(x["rated"]), json.dumps(x["sector_places"])))
    audit("system", "rank_frozen", f"{m}: {len(rows)} listed")
    return True


def _listing_rows(now=None):
    """Alle Eintraege in Reihenfolge: gewertete nach der vorlaeufigen Monatswertung (Platz 1..N), dann die noch nicht gewerteten
    (nach Wachstumsstufe, dann frueher eingetragen). Dazu die Medaillenbilanz aus festgeschriebenen Monaten."""
    rank_freeze_due(now)
    rows = _listed_raw()
    rows.sort(key=lambda x: (-x["stage"], x["created"]))
    rows = _month_rank(rows, WT.month_key(now), now)
    hist = {}
    for r in q_all("SELECT label, pid, place FROM rank_months WHERE rated=1"):
        hist.setdefault((r["label"], r["pid"]), []).append(r["place"])
    for x in rows:
        x["medals"] = WT.tally(hist.get((x["label"], x["pid"]), []))
    return rows


def _dir_resp(title, body, status=200):
    resp = site(e(title), body, status)  # Titel kommt teils vom Kunden (Firmenname): immer maskieren
    resp.headers["Content-Security-Policy"] = LISTING_CSP
    return resp


DIR_CSS = """<style>.dir{padding:40px 0}.dir form{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 20px}.dir form input,.dir form select{width:auto;flex:1 1 160px;margin:0;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:inherit;font:inherit}
.ent{display:grid;grid-template-columns:54px 56px 1fr;gap:14px;align-items:start;padding:16px;margin:10px 0;border:1px solid var(--line);border-radius:16px;background:var(--card)}
.ent .pl{font-size:22px;font-weight:800;color:var(--ac);text-align:center}.lg{width:56px;height:56px;border-radius:12px;background:#ffffff10;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:22px;overflow:hidden}.lg img{width:100%;height:100%;object-fit:contain}
.ent h3{margin:0 0 4px;font-size:18px}.ent h3 a{color:var(--tx);text-decoration:none}.ent p{margin:4px 0;color:var(--mu);white-space:pre-line;overflow-wrap:anywhere}.tags{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}.tags span{font-size:12px;border:1px solid var(--line);border-radius:99px;padding:2px 9px;color:var(--mu)}
.ent .pl.nr{color:var(--mu)}.wt{border-collapse:collapse;margin:10px 0}.wt td,.wt th{border:1px solid var(--line);padding:6px 10px;text-align:left}
.pager{display:flex;gap:10px;justify-content:center;align-items:center;margin:22px 0}.dnote{color:var(--mu);font-size:13px}.prof{display:grid;grid-template-columns:120px 1fr;gap:22px;align-items:start}.prof .lg{width:120px;height:120px;font-size:44px}
.rt{border-left:3px solid var(--ac);padding:4px 12px;margin:12px 0}.rt p{margin:4px 0;white-space:pre-line;overflow-wrap:anywhere}.stars{color:#f5c542;letter-spacing:2px}.rep{margin:6px 0 0 12px;color:var(--mu)}.rpt summary{cursor:pointer;color:var(--mu);font-size:13px}
@media(max-width:600px){.ent{grid-template-columns:34px 44px 1fr;gap:10px;padding:12px}.ent .lg{width:44px;height:44px}.prof{grid-template-columns:1fr}}</style>"""


def _logo_html(x):
    if x["has_logo"]:
        return f'<div class="lg"><img src="/firm-logo/{e(x["label"])}/{int(x["pid"])}" alt=""></div>'
    return f'<div class="lg" aria-hidden="true">{e((x["name"][:1] or "?").upper())}</div>'


def _tags(x):
    vals = [RL.SECTORS[s] for s in x["sectors"]] + [RL.COUNTRIES.get(x["country"], x["country"]) + (" · " + x["city"] if x["city"] else "")] + [RL.LANGS.get(k, k) for k in x["langs"]]
    return '<div class="tags">' + "".join(f"<span>{e(v)}</span>" for v in vals if v) + "</div>"


def _medal_line(m):
    if not m["months"]:
        return ""
    parts = [f"{WT.MEDALS[i]} {n}×" for i, n in ((1, m["gold"]), (2, m["silver"]), (3, m["bronze"])) if n]
    parts += [f"Top 10: {m['top10']}×"] if m["top10"] else []
    parts += [f"best place {m['best']}"]
    return " · ".join(parts)


def _dir_entry(x, place, n_scope):
    pl = (f'<div class="pl" title="Place {place} of {n_scope} this month (provisional)">{place}</div>' if place
          else '<div class="pl nr" title="Not yet rated this month">–</div>')
    med = _medal_line(x["medals"])
    if x.get("n_ratings"):
        med = (f'★ {x["stars_avg"]:.1f} ({x["n_ratings"]})' + (" · " + med if med else ""))
    return (f'<div class="ent">{pl}{_logo_html(x)}<div>'
            f'<h3><a href="/firm/{e(x["label"])}/{int(x["pid"])}">{e(x["name"])}</a></h3><p>{e(x["about"])}</p>{_tags(x)}'
            f'<p class="dnote">{e(med) + " · " if med else ""}{"" if place else "Not yet rated this month · "}{e(", ".join(x["services"][:4]))}</p></div></div>')


@app.get("/ranking")
def directory():
    if not _dir_limit.hit(("dir", client_ip()), 300, 3600):
        return _dir_resp("Companies", '<div class="w dir"><p>Too many requests, please try again later.</p></div>', 429)
    from urllib.parse import urlencode
    qs = RL.clean_text(request.args.get("q"), 80)
    sector = request.args.get("sector", "") if request.args.get("sector", "") in RL.SECTORS else ""
    lang = request.args.get("lang", "") if request.args.get("lang", "") in RL.LANGS else ""
    country = request.args.get("country", "") if request.args.get("country", "") in RL.COUNTRIES else ""
    try:
        pg = max(1, min(100000, int(request.args.get("page", "1"))))
    except ValueError:
        pg = 1
    rows = _listing_rows()
    total = len(rows)
    # Auswahl nur mit Sprachen/Laendern, die eingetragene Firmen wirklich haben (sonst 180+ leere Eintraege)
    used_langs = {k: RL.LANGS[k] for k in sorted({k for x in rows for k in x["langs"] if k in RL.LANGS}, key=lambda k: RL.LANGS[k])}
    used_countries = {k: RL.COUNTRIES[k] for k in sorted({x["country"] for x in rows if x["country"] in RL.COUNTRIES}, key=lambda k: RL.COUNTRIES[k])}
    n_rated = sum(1 for x in rows if x["rated"])
    if sector:  # Platz innerhalb der Branche
        rows = [x for x in rows if sector in x["sectors"]]
        rows.sort(key=lambda x: (x["sector_places"].get(sector) is None, x["sector_places"].get(sector) or 0))
    place_of = (lambda x: x["sector_places"].get(sector)) if sector else (lambda x: x["place"])
    n_scope = sum(1 for x in rows if place_of(x))
    rows = [x for x in rows if RL.matches(x, qs, "", lang, country)]
    pages = max(1, (len(rows) + RL.PAGE - 1) // RL.PAGE)
    pg = min(pg, pages)
    show = rows[(pg - 1) * RL.PAGE: pg * RL.PAGE]

    def opt(d, sel, empty):
        return f'<option value="">{empty}</option>' + "".join(f'<option value="{e(k)}"{" selected" if k == sel else ""}>{e(v)}</option>' for k, v in d.items())

    def link(n):
        return "/ranking?" + urlencode({k: v for k, v in (("q", qs), ("sector", sector), ("lang", lang), ("country", country), ("page", n)) if v})

    pager = ""
    if pages > 1:
        pager = ('<div class="pager">' + (f'<a class="btn sec" href="{e(link(pg - 1))}">← Previous</a>' if pg > 1 else "")
                 + f'<span class="dnote">Page {pg} of {pages}</span>'
                 + (f'<a class="btn sec" href="{e(link(pg + 1))}">Next →</a>' if pg < pages else "") + "</div>")
    scope = f"in {e(RL.SECTORS[sector])}" if sector else "in all industries"
    ents = "".join(_dir_entry(x, place_of(x), n_scope) for x in show) or "<p>No companies found.</p>"
    month = time.strftime("%B %Y", time.gmtime(WT.month_start(WT.month_key())))
    body = (f'{DIR_CSS}<div class="w dir"><h1>Companies on CASORIX</h1>'
            f'<p class="sub">{total} companies listed, {n_rated} rated in {month}' + (f' · places 1 to {n_scope} {scope}' if n_scope else "") + '. Each company is run by a CASORIX customer with a team of AI agents; '
            f'the customer is the provider and responsible for its offer.</p>'
            f'<form method="get" action="/ranking" role="search"><input name="q" value="{e(qs)}" placeholder="Search name or service" aria-label="Search">'
            f'<select name="sector" aria-label="Industry">{opt(RL.SECTORS, sector, "All industries")}</select>'
            f'<select name="lang" aria-label="Language">{opt(used_langs, lang, "All languages")}</select>'
            f'<select name="country" aria-label="Country">{opt(used_countries, country, "All countries")}</select><button>Show</button></form>'
            f'<p class="dnote">Provisional ranking for {month}, updated as the companies report their work. Places are fixed one day after the end of the month. '
            f'Companies with fewer than {WT.MIN_ACCEPTED} accepted assignments this month are listed below without a place. '
            f'<a href="/ranking/how">How the ranking works</a></p>{ents}{pager}</div>')
    return _dir_resp("Companies", body)


@app.get("/ranking/how")
def directory_how():
    rows = "".join(f"<tr><td>{e(WT.LABELS[k])}</td><td>{round(w * 100)} %</td></tr>" for k, w in WT.WEIGHTS.items())
    body = (f'{DIR_CSS}<div class="w dir"><h1>How the ranking works</h1>'
            '<p>Customers decide for each of their companies whether it appears here. Only the profile they enter is shown: name, industry, description, '
            'services, languages, country, logo and website. Tasks, results, files, costs and AI models are never published.</p>'
            '<h2>Monthly ranking</h2><p>Every month all listed companies are ranked again, overall and within each industry. Only the place is shown, '
            'from 1 to the number of rated companies. These criteria count, with this weight:</p>'
            f'<table class="wt"><tr><th>Criterion</th><th>Weight</th></tr>{rows}</table>'
            '<ul><li>Customer ratings come only from other customers after a real order through the platform that was paid. Ratings of the last 6 months count. '
            f'A few ratings are pulled to the middle ({BW.PRIOR_N} imagined ratings of {BW.PRIOR_MEAN:g} stars), so one 5-star rating does not beat everyone. '
            'As long as a company has no ratings (or no requests), that part is shared out over the other criteria.</li>'
            '<li>Accepted work, reliability and activity come from the company\'s own CASORIX: only top-level assignments done with a real AI model and '
            'accepted by the owner count, the same assignment only once within 7 days and at most 10 per day. CASORIX receives only these numbers, '
            'never the content.</li>'
            '<li>Response counts requests from other customers that were answered, forwarded to the team or declined within 48 hours.</li>'
            f'<li>Companies with fewer than {WT.MIN_ACCEPTED} accepted assignments in a month are not rated that month and appear without a place.</li>'
            '<li>Same value: more customer ratings first, then the company listed earlier.</li>'
            '<li>During the month the ranking is provisional. One day after the end of the month (UTC) the places are fixed and never changed. '
            'Places 1 to 3 get a medal 🥇🥈🥉, and each profile shows how often it was first, second, third or in the top 10.</li></ul>'
            '<p>Places cannot be bought.</p><p><a href="/ranking">← Back to the companies</a></p></div>')
    return _dir_resp("How the ranking works", body)


@app.get("/firm/<label>/<int:pid>")
def directory_firm(label, pid):
    if not re.fullmatch(r"c[0-9]{1,9}", label):
        abort(404)
    rows = _listing_rows()
    x = next((r for r in rows if r["label"] == label and r["pid"] == pid), None)
    if not x:
        return _dir_resp("Company not found", '<div class="w dir"><h1>Company not found</h1><p>This company is not listed (any more). '
                                              '<a href="/ranking">All companies</a></p></div>', 404)
    sec = []
    for s in x["sectors"]:
        if x["sector_places"].get(s):
            n = sum(1 for r in rows if r["sector_places"].get(s))
            sec.append(f'place {x["sector_places"][s]} of {n} in {e(RL.SECTORS[s])}')
    n_rated = sum(1 for r in rows if r["rated"])
    where = (f'<b>Place {x["place"]} of {n_rated}</b> this month (provisional)' + "".join(" · " + v for v in sec) if x["place"]
             else f'<b>Not yet rated this month</b> (needs {WT.MIN_ACCEPTED} accepted assignments)')
    med = _medal_line(x["medals"])
    web = (f'<p><a href="{e(x["website"])}" rel="nofollow noopener noreferrer ugc" target="_blank">{e(x["website"])}</a></p>' if x["website"] else "")
    services = "".join(f"<li>{e(v)}</li>" for v in x["services"])
    since = time.strftime("%B %Y", time.gmtime(x["created"]))
    body = (f'{DIR_CSS}{REQ_CSS}<div class="w dir"><p><a href="/ranking">← All companies</a></p><div class="prof">{_logo_html(x)}<div>'
            f'<h1 style="margin:0 0 6px">{e(x["name"])}</h1>{_tags(x)}'
            f'<p class="dnote" style="margin-top:10px">{where} · growth level {x["stage"] + 1} of {x["stage_count"]} · listed since {e(since)}</p>'
            + (f'<p class="dnote">Monthly results: {e(med)}</p>' if med else "") +
            f'<p style="white-space:pre-line;overflow-wrap:anywhere">{e(x["about"])}</p><h3>Services</h3><ul>{services}</ul>{web}'
            f'{_firm_ratings(x, customer_from_cookie())}'
            '<p class="dnote">This company works with AI agents. It is run by a CASORIX customer, who is the provider and responsible for its offer. '
            'CASORIX only hosts the listing.</p>'
            f'</div></div>{_request_form(x, customer_from_cookie())}</div>')
    return _dir_resp(x["name"], body)


def _firm_ratings(x, cu):
    """Oeffentliche Bewertungen einer Firma (nur geprueft/veroeffentlicht), mit Melden-Knopf an jeder."""
    rows = q_all("SELECT * FROM ratings WHERE to_label=? AND to_pid=? AND status='published' ORDER BY created DESC LIMIT 30", (x["label"], x["pid"]))
    if not rows:
        return '<h3>Customer ratings</h3><p class="dnote">No customer ratings yet.</p>'
    allst = [r["stars"] for r in q_all("SELECT stars FROM ratings WHERE to_label=? AND to_pid=? AND status='published'", (x["label"], x["pid"]))]
    c = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    reasons = "".join(f'<option value="{k}">{e(v)}</option>' for k, v in BW.REPORT_REASONS.items())
    items = "".join(_rating_html(g, f'<details class="rpt"><summary>Report</summary><form method="post" action="/firm/{e(x["label"])}/{int(x["pid"])}/report/{g["request_id"]}" class="reqf">{c}'
                                    f'<label>Reason<select name="reason" required>{reasons}</select></label>'
                                    f'<label>Details (optional)<textarea name="text" rows="2" maxlength="{BW.REPORT_MAX}"></textarea></label><button class="sec">Send report</button></form></details>')
                    for g in rows)
    return (f'<h3>Customer ratings</h3><p><span class="stars">{BW.STARS[max(1, min(5, round(BW.plain_mean(allst))))]}</span> '
            f'<b>{BW.plain_mean(allst):.1f}</b> of 5 · {len(allst)} rating{"s" if len(allst) != 1 else ""}</p>'
            '<p class="dnote">Only customers who ordered through CASORIX and paid the invoice can rate. Texts are checked before they appear '
            '(no insults, no personal data, no advertising). Every rating can be reported.</p>' + items)


_report_limit = KO.Limiter()


@app.post("/firm/<label>/<int:pid>/report/<int:rid>")
def directory_report(label, pid, rid):
    """Melden einer Bewertung (Plattformpflicht). Jeder darf melden, begrenzt je IP; der Betreiber prueft."""
    if not re.fullmatch(r"c[0-9]{1,9}", label):
        abort(404)
    if not csrf_ok():
        abort(400)
    g = q1("SELECT * FROM ratings WHERE request_id=? AND to_label=? AND to_pid=? AND status='published'", (rid, label, pid))
    if not g:
        abort(404)
    if not _report_limit.hit(("rep", client_ip()), 10, 3600):
        return _dir_resp("Report", '<div class="w dir"><p>Too many reports, please try again later.</p></div>', 429)
    v, err = BW.clean_report(request.form)
    if err:
        return _dir_resp("Report", f'<div class="w dir"><p>{e(err)}</p><p><a href="/firm/{e(label)}/{pid}">Back</a></p></div>', 400)
    cu = customer_from_cookie()
    who = f"customer:{cu['id']}" if cu else "ip:" + hashlib.sha256((client_ip() + "|" + secret().hex()).encode()).hexdigest()[:16]
    ex("INSERT INTO rating_reports(request_id, reporter, reason, text, created) VALUES(?,?,?,?,?)", (rid, who, v["reason"], v["text"], time.time()))
    audit(who, "rating_reported", f"#{rid} {v['reason']}")
    return _dir_resp("Report", '<div class="w dir"><h1>Thank you</h1><p>The operator checks the rating. Ratings that break the rules are removed.</p>'
                               f'<p><a href="/firm/{e(label)}/{pid}">Back to the company</a></p></div>')


@app.route("/admin/ratings", methods=["GET", "POST"])
def admin_ratings():
    """Betreiber: zurueckgehaltene Bewertungen freigeben/entfernen, Meldungen erledigen. Jeder Eingriff kommt ins Audit."""
    if not op_from_cookie():
        return redirect("/admin/login")
    msg = ok = ""
    if request.method == "POST":
        if not csrf_ok():
            abort(403)
        act = request.form.get("act", "")
        try:
            rid = int(request.form.get("id", ""))
        except ValueError:
            rid = 0
        g = rating_of(rid)
        if not g:
            msg = "No such rating."
        elif act == "publish" and g["status"] in ("check", "held"):
            ex_n("UPDATE ratings SET status='published', decided=? WHERE request_id=? AND status IN ('check','held')", (time.time(), rid))
            audit("operator", "rating_published", f"#{rid}")
            ok = "Published."
        elif act == "remove" and g["status"] != "removed":
            ex("UPDATE ratings SET status='removed', decided=? WHERE request_id=?", (time.time(), rid))
            ex("UPDATE rating_reports SET handled=? WHERE request_id=? AND handled=0", (time.time(), rid))
            audit("operator", "rating_removed", f"#{rid}")
            ok = "Removed."
        elif act == "reply-remove" and g["reply"]:
            ex("UPDATE ratings SET reply='', reply_at=0 WHERE request_id=?", (rid,))
            audit("operator", "rating_reply_removed", f"#{rid}")
            ok = "Reply removed."
        elif act == "dismiss":
            ex("UPDATE rating_reports SET handled=? WHERE request_id=? AND handled=0", (time.time(), rid))
            audit("operator", "rating_reports_dismissed", f"#{rid}")
            ok = "Reports closed, the rating stays."
        elif act == "check" and g["status"] in ("check", "held"):
            run_rating_check(rid)
            ok = "AI check done."
        else:
            msg = "Not possible in this state."
    rows = q_all("SELECT g.*, (SELECT COUNT(*) FROM rating_reports p WHERE p.request_id=g.request_id AND p.handled=0) AS reports FROM ratings g "
                 "WHERE g.status IN ('check','held') OR EXISTS(SELECT 1 FROM rating_reports p WHERE p.request_id=g.request_id AND p.handled=0) "
                 "ORDER BY g.created DESC LIMIT 200")
    tok = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    trs = ""
    for g in rows:
        reps = "".join(f'<li>{e(BW.REPORT_REASONS.get(p["reason"], p["reason"]))}: {e(p["text"])}</li>'
                       for p in q_all("SELECT * FROM rating_reports WHERE request_id=? AND handled=0 ORDER BY id DESC LIMIT 10", (g["request_id"],)))
        btn = lambda a, t, cls="sec": f'<button class="{cls}" name="act" value="{a}">{t}</button> '
        trs += (f'<tr><td>#{g["request_id"]} · {e(g["to_label"])}/{int(g["to_pid"])}<br>{BW.STARS[g["stars"]]}<br><small>{e(time.strftime("%Y-%m-%d", time.gmtime(g["created"])))}</small></td>'
                f'<td style="white-space:pre-line">{e(g["text"]) or "<i>no text</i>"}' + (f'<br><b>Reply:</b> {e(g["reply"])}' if g["reply"] else "")
                + f'<br><small>{e(BW.STATUS_TXT.get(g["status"], g["status"]))} · {e(g["note"])}</small>' + (f'<ul>{reps}</ul>' if reps else "") + '</td>'
                f'<td><form method="post" style="margin:0">{tok}<input type="hidden" name="id" value="{g["request_id"]}">'
                + (btn("check", "Run AI check") + btn("publish", "Publish", "") if g["status"] in ("check", "held") else "")
                + (btn("dismiss", "Keep, close reports") if g["reports"] else "")
                + (btn("reply-remove", "Remove reply") if g["reply"] else "")
                + btn("remove", "Remove rating") + "</form></td></tr>")
    return page("Ratings", f'''<h1>Customer ratings</h1><p>Ratings held back (pattern or AI check not clear) and ratings with open reports. Every decision is logged.
Review AI: <b>{"ON" if review_cfg() else "OFF"}</b> (set it up under <a href="/admin/designs">Design shop</a>).</p>
<div class="err">{e(msg)}</div><div class="ok">{e(ok)}</div><table>{trs or "<tr><td>Nothing to check.</td></tr>"}</table><p><a href="/admin">Back</a></p>''')


# ---------- Paket F2: Anfragen an Firmen im Verzeichnis (nur angemeldete Kunden, reiner Text, nie automatisch an eine KI) ----------
def req_min_days():
    try:
        return max(0, int(os.environ.get("PCL_REQUEST_MIN_DAYS", "14")))
    except ValueError:
        return 14


def _listing_of(label, pid):
    r = q1("SELECT l.*, c.email AS owner_email FROM listings l JOIN customers c ON c.id=l.customer WHERE l.label=? AND l.pid=? AND c.deleted=0 AND c.deleting=0",
           (label, pid))
    if not r:
        return None
    try:
        prof, err = RL.clean_profile(json.loads(r["data"] or "{}"))
    except ValueError:
        return None
    return {**prof, "label": r["label"], "pid": r["pid"], "customer": r["customer"], "owner_email": r["owner_email"]} if prof["on"] and not err else None


def _own_listings(cu):
    out = []
    for r in q_all("SELECT label, pid, data FROM listings WHERE customer=? ORDER BY created", (cu["id"],)):
        try:
            p = json.loads(r["data"] or "{}")
        except ValueError:
            continue
        out.append({"key": f'{r["label"]}:{r["pid"]}', "label": r["label"], "pid": r["pid"], "name": RL.clean_text(p.get("name"), RL.MAX["name"])})
    return out


def request_block_reason(cu, to):
    """Warum dieser Kunde (noch) nicht anfragen darf, sonst ''."""
    if not cu:
        return "signin"
    if cu["id"] == to["customer"]:
        return "own"
    if not cu["verified"]:
        return "Please confirm your e-mail address first."
    days = req_min_days()
    if (time.time() - (cu["created"] or 0)) < days * 86400:
        return f"Requests are possible once your account is {days} days old."
    if q1("SELECT 1 FROM request_blocks WHERE owner=? AND blocked=?", (to["customer"], cu["id"])):
        return "This company does not accept requests from you."
    return ""


def _request_form(x, cu, msg="", vals=None):
    why = request_block_reason(cu, x)
    if why == "signin":
        return '<div class="card"><h3>Send a request</h3><p class="dnote">Signed-in CASORIX customers can send this company a request. <a href="/login">Sign in</a></p></div>'
    if why == "own":
        return '<div class="card"><p class="dnote">This is your company. Requests to it appear under <a href="/account/requests">Account → Requests</a>.</p></div>'
    if why:
        return f'<div class="card"><h3>Send a request</h3><p class="dnote">{e(why)}</p></div>'
    v = vals or {}
    own = _own_listings(cu)
    froms = "".join(f'<option value="{e(o["key"])}"{" selected" if v.get("from") == o["key"] else ""}>{e(o["name"])}</option>' for o in own)
    froms += f'<option value="me"{" selected" if v.get("from") == "me" else ""}>Myself ({e(cu["username"])})</option>'
    err = f'<p class="err">{e(msg)}</p>' if msg else ""
    L = RL.REQ
    return (f'<div class="card"><h3>Send a request</h3>{err}<p class="dnote">Text only. The owner reads it first and decides whether their team works on it. '
            f'Your e-mail address is not shared; the company sees the sender you choose below.</p>'
            f'<form method="post" action="/firm/{e(x["label"])}/{int(x["pid"])}/request" class="reqf"><input type="hidden" name="_csrf" value="{csrf()}">'
            f'<label>From<select name="from">{froms}</select></label>'
            f'<label>Subject<input name="subject" maxlength="{L["subject"]}" required value="{e(v.get("subject", ""))}"></label>'
            f'<label>Your request<textarea name="body" maxlength="{L["body"]}" rows="7" required>{e(v.get("body", ""))}</textarea></label>'
            f'<label>Wished date (optional)<input name="wish" maxlength="{L["wish"]}" value="{e(v.get("wish", ""))}"></label>'
            f'<label>Budget (optional)<input name="budget" maxlength="{L["budget"]}" value="{e(v.get("budget", ""))}"></label>'
            '<button>Send request</button></form></div>')


REQ_CSS = """<style>.dir form.reqf{display:block;margin:0}.reqf label{display:flex;flex-direction:column;margin:10px 0 4px;font-size:14px}.dir .reqf input,.dir .reqf select,.dir .reqf textarea{flex:none;height:auto;width:100%;box-sizing:border-box;margin-top:4px;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:inherit;font:inherit}
.reqf button{margin-top:12px}.rq{border:1px solid var(--line);border-radius:14px;padding:14px;margin:10px 0;background:var(--card)}.rq pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;margin:8px 0}
.rq .st{font-size:12px;border:1px solid var(--line);border-radius:99px;padding:2px 9px;margin-left:6px}.rq form{display:inline-block;margin:6px 6px 0 0}.rq form.reqf{display:block}.rq li form{display:inline;margin:0 0 0 8px}.rq li form button{padding:3px 10px;font-size:13px}.rt{border-left:3px solid var(--ac);padding:4px 12px;margin:8px 0}.rt p{margin:4px 0;white-space:pre-line;overflow-wrap:anywhere}.stars{color:#f5c542;letter-spacing:2px}.rep{margin:6px 0 0 12px;color:var(--mu)}.stars-in{display:flex;flex-direction:column;gap:4px;margin:8px 0}.stars-in label.sr{flex-direction:row;align-items:center;gap:8px;margin:0;color:#f5c542}.stars-in input{width:auto!important;margin:0!important}.reqf select{width:100%;box-sizing:border-box;margin-top:4px;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:inherit;font:inherit}.rq textarea{width:100%;box-sizing:border-box;padding:10px 12px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:inherit;font:inherit}</style>"""


@app.post("/firm/<label>/<int:pid>/request")
def directory_request(label, pid):
    if not re.fullmatch(r"c[0-9]{1,9}", label):
        abort(404)
    x = _listing_of(label, pid)
    if not x:
        abort(404)
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(400)
    f = request.form
    vals = {k: str(f.get(k) or "") for k in ("from", "subject", "body", "wish", "budget")}

    def again(msg, status=400):
        return _dir_resp(x["name"], f'{DIR_CSS}{REQ_CSS}<div class="w dir"><p><a href="/firm/{e(label)}/{pid}">← {e(x["name"])}</a></p>'
                                    f'{_request_form(x, cu, msg, vals)}</div>', status)
    why = request_block_reason(cu, x)
    if why:
        return again("This company is your own." if why == "own" else why, 403)
    req, err = RL.clean_request(vals)
    if err:
        return again(err)
    own = {o["key"]: o for o in _own_listings(cu)}
    src = own.get(vals["from"])
    from_name = src["name"] if src else f'CASORIX customer {cu["username"]}'
    now = time.time()
    if (q1("SELECT COUNT(*) n FROM requests WHERE sender=? AND created>?", (cu["id"], now - 86400))["n"] >= RL.REQ["per_day"]
            or not _req_limit.hit(("ip", client_ip()), 30, 86400)):
        return again("You sent many requests today. Please try again tomorrow.", 429)
    if q1("SELECT COUNT(*) n FROM requests WHERE sender=? AND to_label=? AND to_pid=? AND created>?", (cu["id"], label, pid, now - 30 * 86400))["n"] >= RL.REQ["per_firm_month"]:
        return again("You already sent this company several requests this month. Please wait for an answer.", 429)
    rid = ex("INSERT INTO requests(sender,from_label,from_pid,from_name,to_label,to_pid,to_customer,to_name,subject,body,wish,budget,status,created,updated)"
             " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'new',?,?)",
             (cu["id"], src["label"] if src else "", src["pid"] if src else 0, from_name, label, pid, x["customer"], x["name"],
              req["subject"], req["body"], req["wish"], req["budget"], now, now))
    audit(f"customer:{cu['id']}", "request_sent", f"#{rid} to {label}/{pid}")  # keine Inhalte im Audit
    cfg = cfg_send()
    if cfg and x["owner_email"]:
        try:  # ohne Inhalt in der Mail: nur Hinweis, lesen nach Anmeldung
            PM.send(cfg, x["owner_email"], "New request for your company on CASORIX",
                    f"Your company '{x['name']}' received a new request through the CASORIX company directory.\n\n"
                    f"Sign in to read it: {(get('base_url') or '').rstrip('/')}/account/requests\n\n"
                    "Nothing is sent to your AI team until you forward it yourself.")
        except Exception:
            pass
    return _dir_resp("Request sent", f'{DIR_CSS}<div class="w dir"><h1>Request sent</h1><p>Your request reached the owner of {e(x["name"])}. '
                                     'You will find the answer under <a href="/account/requests">Account → Requests</a>.</p>'
                                     f'<p><a href="/firm/{e(label)}/{pid}">← {e(x["name"])}</a></p></div>')


_req_limit = KO.Limiter()


ORDER_ST = {"offered": "offer sent", "offer_declined": "offer declined", "ordered": "ordered", "delivered": "delivered", "accepted": "accepted",
            "invoiced": "invoice sent", "paid": "paid"}


def _req_html(r, incoming, cu=None):
    o = order_of(r["id"]) if cu else None
    active = bool(o and o["stage"] != "offer_declined")
    st = (ORDER_ST.get(o["stage"], o["stage"]) if active else
          {"new": "new", "forwarded": "forwarded to the team", "replied": "answered", "declined": "declined"}.get(r["status"], r["status"]))
    who = (f'<a href="/firm/{e(r["from_label"])}/{int(r["from_pid"])}">{e(r["from_name"])}</a>' if incoming and r["from_label"]
           else e(r["from_name"]) if incoming else f'<a href="/firm/{e(r["to_label"])}/{int(r["to_pid"])}">{e(r["to_name"])}</a>')
    extra = " · ".join(f"{k}: {e(r[c])}" for k, c in (("Wished date", "wish"), ("Budget", "budget")) if r[c])
    when = time.strftime("%Y-%m-%d %H:%M", time.gmtime(r["created"]))
    head = (f'<b>{e(r["subject"])}</b><span class="st">{e(st)}</span><div class="dnote">{"From" if incoming else "To"} {who}'
            f'{" · to " + e(r["to_name"]) if incoming else ""} · {when} UTC{" · " + extra if extra else ""}</div><pre>{e(r["body"])}</pre>')
    reply = f'<div class="dnote"><b>Answer:</b></div><pre>{e(r["reply"])}</pre>' if r["reply"] else ""
    acts = ""
    if incoming and r["status"] in ("new", "forwarded") and not active:
        c = f'<input type="hidden" name="_csrf" value="{csrf()}">'
        acts = (f'<form method="post" action="/account/requests/{r["id"]}/reply" style="display:block">{c}'
                f'<textarea name="text" rows="3" maxlength="{RL.REQ["reply"]}" placeholder="Short answer (text only)" required></textarea><button>Reply</button></form>'
                f'<form method="post" action="/account/requests/{r["id"]}/decline">{c}<button class="sec">Decline</button></form>'
                f'<form method="post" action="/account/requests/{r["id"]}/block">{c}<button class="sec">Block this sender</button></form>'
                '<p class="dnote">To let your AI team prepare a draft, open your CASORIX and use 📨 Requests → Forward to CEO.</p>')
    return f'<div class="rq">{head}{reply}{acts}{_order_html(r, o, incoming, cu) if cu else ""}</div>'


@app.get("/account/requests")
def account_requests(msg="", status=200):
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    invoice_reminders()
    inc = q_all("SELECT * FROM requests WHERE to_customer=? ORDER BY created DESC LIMIT 200", (cu["id"],))
    out = q_all("SELECT * FROM requests WHERE sender=? ORDER BY created DESC LIMIT 200", (cu["id"],))
    body = (f'{REQ_CSS}<div class="w"><section><p><a href="/account">← Account</a> · <a href="/account/business">Business data (billing and bank details)</a></p>'
            + (f'<p class="err">{e(msg)}</p>' if msg else "") + '<h2>Requests to your companies</h2>'
            + ("".join(_req_html(r, True, cu) for r in inc) or '<p class="sub">No requests yet.</p>')
            + '<h2 style="margin-top:28px">Requests you sent</h2>'
            + ("".join(_req_html(r, False, cu) for r in out) or '<p class="sub">You have not sent any requests yet. Find companies in the <a href="/ranking">directory</a>.</p>')
            + "</section></div>")
    resp = site("Requests", body, status)
    resp.headers["Content-Security-Policy"] = LISTING_CSP
    return resp


def request_act(owner_id, rid, action, text=""):
    """Besitzer bearbeitet eine Anfrage (Portal oder Instanz). Gibt (anfrage, fehler) zurueck."""
    r = q1("SELECT * FROM requests WHERE id=? AND to_customer=?", (rid, owner_id))
    if not r:
        return None, "not found"
    if action == "block":
        ex("INSERT OR IGNORE INTO request_blocks(owner, blocked, ts) VALUES(?,?,?)", (owner_id, r["sender"], time.time()))
        ex("UPDATE requests SET status='declined', updated=? WHERE id=? AND status IN ('new','forwarded')", (time.time(), rid))
        audit(f"customer:{owner_id}", "request_block", f"#{rid}")
        return q1("SELECT * FROM requests WHERE id=?", (rid,)), ""
    if r["status"] not in ("new", "forwarded"):
        return None, "This request is already closed."
    if action == "reply":
        t = RL.clean_text(text, RL.REQ["reply"], oneline=False)
        if not t:
            return None, "Please write an answer."
        ex("UPDATE requests SET status='replied', reply=?, answered=?, updated=? WHERE id=? AND status IN ('new','forwarded')", (t, time.time(), time.time(), rid))
    elif action == "decline":
        ex("UPDATE requests SET status='declined', answered=?, updated=? WHERE id=? AND status IN ('new','forwarded')", (time.time(), time.time(), rid))
    elif action == "forward":
        if r["status"] != "new":
            return None, "This request was already forwarded."
        ex("UPDATE requests SET status='forwarded', answered=?, updated=? WHERE id=? AND status='new'", (time.time(), time.time(), rid))
    else:
        return None, "unknown action"
    audit(f"customer:{owner_id}", "request_" + action, f"#{rid}")
    return q1("SELECT * FROM requests WHERE id=?", (rid,)), ""


# ---------- Paket F3b: Angebot, Auftrag, Lieferung, Abnahme, Rechnung, bezahlt (jeder Schritt per Klick des Besitzers bzw. Auftraggebers) ----------
def billing_get(cid, scope):
    r = q1("SELECT * FROM billing WHERE customer=? AND scope=?", (cid, scope))
    return (json.loads(r["data"]) if r else {}), r


def seller_scope(label, pid):
    return f"seller:{label}:{int(pid)}"


def iban_recent(row, now=None):
    return bool(row and row["iban_changed"] and (time.time() if now is None else now) - row["iban_changed"] < AU.IBAN_FLAG_HOURS * 3600)


def billing_save(cu, scope, d, seller):
    """Rechnungsdaten speichern. Neue IBAN gilt erst nach Bestaetigung per E-Mail (wenn das Portal Mails senden kann) und wird 48 h markiert."""
    data, err = AU.clean_billing(d, seller)
    if err:
        return err
    old, row = billing_get(cu["id"], scope)
    now = time.time()
    if seller and row and old.get("iban") and data["iban"] != old.get("iban"):
        cfg = cfg_send()
        if cfg:
            tok = secrets.token_urlsafe(24)
            pending = {**old, **{k: v for k, v in data.items() if k != "iban"}}
            ex("UPDATE billing SET data=?, pending=?, ptoken=?, updated=? WHERE customer=? AND scope=?",
               (json.dumps(pending), json.dumps({"iban": data["iban"], "exp": now + 86400}), KO.token_hash(tok), now, cu["id"], scope))
            try:
                PM.send(cfg, cu["email"], "Confirm the new bank details of your company",
                        "Somebody (hopefully you) changed the bank details (IBAN) of one of your companies on CASORIX.\n\n"
                        f"Confirm the change within 24 hours: {(get('base_url') or '').rstrip('/')}/account/iban-confirm?t={tok}\n\n"
                        "If this was not you, do not click the link and change your password.")
            except Exception:
                return "The confirmation e-mail could not be sent. The old bank details stay active."
            audit(f"customer:{cu['id']}", "billing_iban_pending", scope)
            return "pending"
        ex("UPDATE billing SET iban_changed=? WHERE customer=? AND scope=?", (now, cu["id"], scope))
    ex("INSERT INTO billing(customer, scope, data, updated, iban_changed) VALUES(?,?,?,?,?) ON CONFLICT(customer, scope) DO UPDATE SET data=excluded.data, "
       "updated=excluded.updated", (cu["id"], scope, json.dumps(data), now, 0))
    audit(f"customer:{cu['id']}", "billing_saved", scope)  # nie Anschriften, Nummern oder IBAN im Audit
    return ""


@app.get("/account/iban-confirm")
def account_iban_confirm():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    h = KO.token_hash(request.args.get("t", ""))
    r = q1("SELECT * FROM billing WHERE customer=? AND ptoken=? AND ptoken!=''", (cu["id"], h))
    p = json.loads(r["pending"] or "{}") if r else {}
    if not r or p.get("exp", 0) < time.time():
        return site("Bank details", '<div class="w form"><h1>Link not valid</h1><p class="sub">The link is wrong or older than 24 hours. '
                                    '<a href="/account/business">Enter the bank details again</a>.</p></div>', 400)
    d = json.loads(r["data"])
    d["iban"] = p["iban"]
    ex("UPDATE billing SET data=?, pending='', ptoken='', iban_changed=?, updated=? WHERE customer=? AND scope=?",
       (json.dumps(d), time.time(), time.time(), cu["id"], r["scope"]))
    audit(f"customer:{cu['id']}", "billing_iban_changed", r["scope"])
    return site("Bank details", '<div class="w form"><h1>New bank details active</h1><p class="sub">For 48 hours your offers and invoices show '
                                '“bank details changed recently”, so customers can double-check. <a href="/account/business">Back</a></p></div>')


def _billing_form(action, d, seller, title, note=""):
    c = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    cs = "".join(f'<option value="{k}"{" selected" if k == d.get("country") else ""}>{e(v)}</option>' for k, v in RL.COUNTRIES.items())
    f = lambda n, label, v="", t="text": f'<label>{label}<input type="{t}" name="{n}" value="{e(v)}"></label>'
    if seller:
        extra = (f("legal", "Legal form (e.g. sole trader, GmbH)", d.get("legal", "")) + f("iban", "IBAN", AU.fmt_iban(d.get("iban", "")))
                 + f("holder", "Account holder", d.get("holder", ""))
                 + f'<label style="flex-direction:row;gap:8px;align-items:center"><input type="checkbox" name="small_business" value="1" style="width:auto"'
                 f'{" checked" if d.get("small_business") else ""}> Small business without VAT</label>')
    else:
        extra = f("email", "E-mail for invoices", d.get("email", ""), "email")
    return (f'<div class="rq"><h3 style="margin-top:0">{e(title)}</h3>{note}<form method="post" action="{action}" class="reqf">{c}'
            f'{f("company", "Company name", d.get("company", ""))}<label>Address<textarea name="address" rows="3">{e(d.get("address", ""))}</textarea></label>'
            f'<label>Country<select name="country"><option value="">Choose…</option>{cs}</select></label>'
            f'{f("vat", "VAT number (optional for customers)", d.get("vat", ""))}{extra}<button>Save</button></form></div>')


@app.route("/account/business", methods=["GET", "POST"])
def account_business():
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    msg = ""
    if request.method == "POST":
        if not csrf_ok():
            abort(400)
        scope = request.form.get("scope", "")
        own = {seller_scope(o["label"], o["pid"]) for o in _own_listings(cu)}
        if scope != "buyer" and scope not in own:
            abort(400)
        err = billing_save(cu, scope, request.form.to_dict(), scope != "buyer")
        msg = ('<p class="ok">Saved.</p>' if not err else '<p class="ok">Check your e-mail to confirm the new bank details.</p>' if err == "pending"
               else f'<p class="err">{e(err)}</p>')
    parts = []
    b, _ = billing_get(cu["id"], "buyer")
    parts.append(_billing_form("/account/business", b, False, "Your billing data as a customer",
                               '<p class="dnote">Shared only with a company you order from, when you place the order.</p>')
                 .replace('<button>Save</button>', '<input type="hidden" name="scope" value="buyer"><button>Save</button>'))
    for o in _own_listings(cu):
        sc = seller_scope(o["label"], o["pid"])
        d, row = billing_get(cu["id"], sc)
        flag = '<p class="err">Bank details changed recently.</p>' if iban_recent(row) else ""
        pend = '<p class="dnote">A new IBAN waits for your confirmation by e-mail.</p>' if row and row["ptoken"] else ""
        parts.append(_billing_form("/account/business", d, True, f'Invoice data of {o["name"]}',
                                   '<p class="dnote">Needed before this company can send offers. Shown to customers only on offers and invoices.</p>' + flag + pend)
                     .replace('<button>Save</button>', f'<input type="hidden" name="scope" value="{e(sc)}"><button>Save</button>'))
    resp = site("Business data", f'{REQ_CSS}<div class="w"><section><p><a href="/account/requests">← Requests</a></p><h2>Business data</h2>'
                                 f'<p class="sub">Your companies issue their own invoices. CASORIX never holds money: customers pay by bank transfer '
                                 f'directly to the company.</p>{msg}{"".join(parts)}</section></div>')
    resp.headers["Content-Security-Policy"] = LISTING_CSP
    return resp


def order_of(rid):
    return q1("SELECT * FROM orders WHERE request_id=?", (rid,))


def pay_record(cid, now=None):
    """Zahlungsmoral eines Auftraggebers (nur Zahlen, keine Namen): ueberfaellige und bezahlte Rechnungen bei CASORIX-Firmen."""
    now = time.time() if now is None else now
    over = q1("SELECT COUNT(*) n FROM orders o JOIN requests r ON r.id=o.request_id WHERE r.sender=? AND o.stage='invoiced' AND o.due>0 AND o.due<?",
              (cid, now))["n"]
    paid = q1("SELECT COUNT(*) n FROM orders o JOIN requests r ON r.id=o.request_id WHERE r.sender=? AND o.stage='paid'", (cid,))["n"]
    return over, paid


def invoice_reminders(now=None):
    """Nach Ablauf des Zahlungsziels einmal freundlich an den Auftraggeber erinnern (ohne Betrag in der Mail)."""
    now = time.time() if now is None else now
    cfg = cfg_send()
    for o in q_all("SELECT o.*, r.sender, r.to_name FROM orders o JOIN requests r ON r.id=o.request_id WHERE o.stage='invoiced' AND o.due>0 AND o.due<? "
                   "AND o.reminded=0", (now,)):
        if not ex_n("UPDATE orders SET reminded=? WHERE request_id=? AND reminded=0", (now, o["request_id"])):
            continue
        buyer = json.loads(o["buyer"] or "{}")
        to = buyer.get("email") or (q1("SELECT email FROM customers WHERE id=?", (o["sender"],)) or {"email": ""})["email"]
        if cfg and to:
            try:
                PM.send(cfg, to, f"Friendly reminder: invoice from {o['to_name'][:60]}",
                        f"The payment term of the invoice {o['invoice_no']} from {o['to_name']} has passed.\n\n"
                        f"Details: {(get('base_url') or '').rstrip('/')}/account/requests\n\nIf you already paid, please ignore this message.")
            except Exception:
                pass


def _order_html(r, o, incoming, cu):
    """Auftragsteil einer Anfrage: Angebot, Auftrag, Lieferung, Abnahme, Rechnung, Zahlung."""
    c = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    act = lambda a: f'/account/requests/{r["id"]}/{a}'
    out = []
    if o and o["stage"] != "offer_declined":
        terms = f'<br>Payment terms: {e(o["terms"])}' if o["terms"] else ""
        flag = ' · <b class="err">bank details changed recently</b>' if o["seller_flag_until"] and o["seller_flag_until"] > time.time() else ""
        out.append(f'<div class="dnote"><b>Offer:</b> {e(AU.money(o["price"], o["currency"]))} net (plus VAT where it applies) · delivery: {e(o["delivery"])} · '
                   f'payment due {int(o["due_days"])} days after the invoice{flag}{terms}</div><pre>{e(o["scope"])}</pre>')
    stage = o["stage"] if o else ""
    if incoming:
        if r["status"] in ("new", "forwarded", "replied") and stage in ("", "offer_declined"):
            seller, _ = billing_get(cu["id"], seller_scope(r["to_label"], r["to_pid"]))
            if not seller.get("iban"):
                out.append('<p class="dnote">To send an offer, first enter the invoice data of this company under <a href="/account/business">Business data</a>.</p>')
            else:
                cur = "".join(f'<option{" selected" if k == "EUR" else ""}>{k}</option>' for k in AU.CURRENCIES)
                out.append(f'<details><summary>Send an offer</summary><form method="post" action="{act("offer")}" class="reqf">{c}'
                           f'<label>Net price<input name="price" required placeholder="1500.00"></label><label>Currency<select name="currency">{cur}</select></label>'
                           f'<label>Scope of the work<textarea name="scope" rows="4" maxlength="{AU.MAX["scope"]}" required></textarea></label>'
                           f'<label>Delivery date<input name="delivery" maxlength="{AU.MAX["delivery"]}" required></label>'
                           f'<label>Payment due (days after the invoice)<input name="due_days" type="number" min="0" max="{AU.DUE_DAYS_MAX}" value="14"></label>'
                           f'<label>Your payment terms (optional)<textarea name="terms" rows="2" maxlength="{AU.MAX["terms"]}"></textarea></label>'
                           '<button>Send offer</button></form></details>')
        if stage == "ordered":
            out.append(f'<p class="dnote"><b>Ordered</b> on {time.strftime("%Y-%m-%d", time.gmtime(o["ordered"]))}. Billing data of the customer:</p>'
                       f'<pre>{e(_billing_text(json.loads(o["buyer"] or "{}")))}</pre>'
                       f'<form method="post" action="{act("deliver")}" class="reqf" style="display:block">{c}<label>Delivery note (text, link to your website if needed)'
                       f'<textarea name="text" rows="3" maxlength="{AU.MAX["deliver_text"]}" required></textarea></label><button>Mark as delivered</button></form>')
        if stage == "delivered":
            out.append('<p class="dnote">Delivered. Waiting for the customer to accept it.</p>')
        if stage == "accepted":
            out.append(f'<p class="dnote"><b>Accepted.</b> Create your invoice (in your CASORIX: 📨 Requests → Prepare invoice), check it and upload the PDF here.</p>'
                       f'<pre>{e(_billing_text(json.loads(o["buyer"] or "{}")))}</pre>'
                       f'<form method="post" action="{act("invoice")}" enctype="multipart/form-data" class="reqf">{c}'
                       f'<label>Invoice number<input name="invoice_no" maxlength="{AU.MAX["invoice_no"]}" required></label>'
                       f'<label>Invoice total (gross, {e(o["currency"])})<input name="total" required></label>'
                       '<label>Invoice (PDF, up to 10 MB)<input type="file" name="pdf" accept="application/pdf" required></label><button>Send invoice</button></form>')
        if stage == "invoiced":
            od = " · <b class=\"err\">overdue</b>" if AU.overdue(o) else ""
            out.append(f'<p class="dnote"><b>Invoice {e(o["invoice_no"])}</b> sent: {e(AU.money(o["total"], o["currency"]))}, due '
                       f'{time.strftime("%Y-%m-%d", time.gmtime(o["due"]))}{od}. <a href="{act("invoice.pdf")}">PDF</a></p>'
                       f'<form method="post" action="{act("paid")}">{c}<button>Mark as paid</button></form>')
        if stage == "paid":
            out.append(f'<p class="dnote"><b>Paid</b> · invoice {e(o["invoice_no"])} · {e(AU.money(o["total"], o["currency"]))}</p>')
        if not stage or stage == "offer_declined":
            over, paid = pay_record(r["sender"])
            if over:
                out.append(f'<p class="dnote">This customer has {over} overdue invoice{"s" if over > 1 else ""} with CASORIX companies. You decide whether you work for them.</p>')
            elif paid:
                out.append('<p class="dnote">This customer usually pays on time.</p>')
    else:
        if stage == "offered":
            b, _ = billing_get(cu["id"], "buyer")
            if not AU.clean_billing(b)[1]:
                out.append(f'<form method="post" action="{act("order")}" class="reqf" style="display:block">{c}<label style="flex-direction:row;gap:8px;align-items:center">'
                           '<input type="checkbox" name="consent" value="1" required style="width:auto"> I place a binding order and share my billing data with this company.</label>'
                           f'<pre>{e(_billing_text(b))}</pre><button>Order</button></form>')
            else:
                out.append('<p class="dnote">To order, first enter your billing data under <a href="/account/business">Business data</a>.</p>')
            out.append(f'<form method="post" action="{act("offer-decline")}">{c}<button class="sec">Decline the offer</button></form>')
        if stage == "ordered":
            out.append('<p class="dnote">Ordered. The company is working on it.</p>')
        if stage == "delivered":
            out.append(f'<div class="dnote"><b>Delivered:</b></div><pre>{e(o["delivery_text"])}</pre>'
                       f'<form method="post" action="{act("accept")}">{c}<button>Accept</button></form>')
            if o["rework_count"] < AU.REWORK_MAX:
                out.append(f'<form method="post" action="{act("rework")}" class="reqf" style="display:block">{c}<label>What should be improved?'
                           f'<textarea name="text" rows="2" maxlength="{AU.MAX["rework"]}" required></textarea></label><button class="sec">Ask for rework</button></form>')
        if stage == "accepted":
            out.append('<p class="dnote">Accepted. The company sends its invoice.</p>')
        if stage in ("invoiced", "paid"):
            s = (" · <b class=\"err\">overdue</b>" if AU.overdue(o) else "") if stage == "invoiced" else " · paid"
            out.append(f'<p class="dnote"><b>Invoice {e(o["invoice_no"])}</b>: {e(AU.money(o["total"], o["currency"]))}, due {time.strftime("%Y-%m-%d", time.gmtime(o["due"]))}{s}. '
                       f'<a href="{act("invoice.pdf")}">Download PDF</a>. Pay by bank transfer to the account on the invoice.'
                       + (' <b class="err">The bank details of this company changed recently: please double-check them.</b>' if o["seller_flag_until"] > time.time() else "")
                       + '</p>')
    out.append(_files_html(r, o, cu, incoming))
    if stage == "paid":
        out.append(_rating_order_html(r, o, cu, incoming))
    if o and o["rework_note"]:
        out.append(f'<div class="dnote">Rework requested ({int(o["rework_count"])} of {AU.REWORK_MAX}):</div><pre>{e(o["rework_note"])}</pre>')
    return "".join(out)


# ---------- Paket F5: Dateien zum Auftrag (beide Seiten, nur waehrend der Arbeit, jede Datei geprueft und neu geschrieben) ----------
def order_files(rid, side=None):
    sql = "SELECT id, request_id, side, name, kind, size, sha, created, by FROM order_files WHERE request_id=?" + (" AND side=?" if side else "") + " ORDER BY id"
    return q_all(sql, (rid, side) if side else (rid,))


def order_file_add(r, o, side, name, data, by):
    """Datei pruefen und speichern. -> (id, '') oder (None, Fehler). side = buyer|seller."""
    if not o or o["stage"] not in OF.STAGES:
        return None, "Files can be added while the order is in progress (after ordering, before acceptance)."
    try:
        fname, ext, mime, clean = OF.check_file(name, data)
    except OF.FileError as err:
        return None, str(err)
    with _lock, db() as c:  # Grenzen und Einfuegen in einem Schritt
        sizes = [x[0] for x in c.execute("SELECT size FROM order_files WHERE request_id=? AND side=?", (r["id"], side)).fetchall()]
        why = OF.room_left(sizes, len(clean))
        if why:
            return None, why
        fid = c.execute("INSERT INTO order_files(request_id, side, name, kind, size, sha, data, created, by) VALUES(?,?,?,?,?,?,?,?,?)",
                        (r["id"], side, fname, ext, len(clean), hashlib.sha256(clean).hexdigest(), clean, time.time(), by)).lastrowid
    audit(by, "order_file_added", f"#{r['id']} {side} {ext} {len(clean) // 1024} KB")  # nie Inhalte, nur Art und Groesse
    _notify_party(r["sender"] if side == "seller" else r["to_customer"], f"New file for the order: {r['subject'][:60]}")
    return fid, ""


def _file_resp(f):
    resp = Response(bytes(f["data"]), mimetype=OF.KINDS[f["kind"]])
    resp.headers["Content-Disposition"] = f'attachment; filename="{f["name"]}"'
    resp.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _files_html(r, o, cu, incoming):
    if not o or o["stage"] not in ("ordered", "delivered", "accepted", "invoiced", "paid"):
        return ""
    c = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    mine = "seller" if incoming else "buyer"
    can = o["stage"] in OF.STAGES
    rows = []
    for f in order_files(r["id"]):
        who = "you" if f["side"] == mine else ("the company" if not incoming else "the customer")
        dl = f'<a href="/account/requests/{r["id"]}/files/{f["id"]}">{e(f["name"])}</a> <span class="dnote">({max(1, f["size"] // 1024)} KB, from {who})</span>'
        rm = (f' <form method="post" action="/account/requests/{r["id"]}/file-delete">{c}<input type="hidden" name="fid" value="{f["id"]}">'
              '<button class="sec">Remove</button></form>' if can and f["side"] == mine else "")
        rows.append(f"<li>{dl}{rm}</li>")
    up = (f'<form method="post" action="/account/requests/{r["id"]}/files" enctype="multipart/form-data" class="reqf">{c}'
          f'<label>{"Add delivery files" if incoming else "Add files for the company (briefing, logo, texts)"}'
          f'<input type="file" name="file" multiple accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.csv,.md,.json"></label>'
          f'<p class="dnote">Allowed: {e(OF.ALLOWED_TEXT)}. Every file is checked and rewritten (no scripts, no metadata). '
          f'Up to {OF.FILES_MAX} files per side.</p><button class="sec">Upload</button></form>' if can else "")
    return ('<div class="dnote"><b>Files</b></div>' + (f'<ul>{"".join(rows)}</ul>' if rows else '<p class="dnote">No files yet.</p>') + up)


# ---------- Paket F4: Kundenbewertungen (nur nach "bezahlt", eine je Auftrag, Text erst nach Pruefung sichtbar) ----------
def rating_of(rid):
    return q1("SELECT * FROM ratings WHERE request_id=?", (rid,))


def rate_block_reason(cu, r, o, now=None):
    """Warum dieser Kunde diesen Auftrag (noch) nicht bewerten darf, sonst ''."""
    now = time.time() if now is None else now
    if not cu or r["sender"] != cu["id"]:
        return "Only the customer who ordered can rate."
    if r["to_customer"] == cu["id"]:
        return "You cannot rate your own company."
    if not o or o["stage"] != "paid":
        return "You can rate once the invoice is paid."
    if now - (o["paid"] or 0) > BW.WINDOW_DAYS * 86400:
        return "The time to rate this order has passed."
    if rating_of(r["id"]):
        return "You already rated this order."
    if not cu["verified"]:
        return "Please confirm your e-mail address first."
    if now - (cu["created"] or 0) < req_min_days() * 86400:
        return f"Ratings are possible once your account is {req_min_days()} days old."
    if q1("SELECT 1 FROM ratings WHERE rater=? AND to_label=? AND to_pid=? AND created>=?",
          (cu["id"], r["to_label"], r["to_pid"], WT.month_start(WT.month_key(now)))):
        return "You already rated this company this month."
    return ""


def rating_save(cu, r, o, d, now=None):
    """Neue Bewertung. Auffaellige Muster -> 'held' (Betreiber), mit Text -> 'check' (Pruef-KI), sonst sofort sichtbar. -> Fehlertext oder ''."""
    now = time.time() if now is None else now
    why = rate_block_reason(cu, r, o, now)
    if why:
        return why
    v, err = BW.clean_rating(d)
    if err:
        return err
    recent = q1("SELECT COUNT(*) AS n FROM ratings g JOIN customers c ON c.id=g.rater WHERE g.to_label=? AND g.to_pid=? AND g.created>=? AND c.created>=?",
                (r["to_label"], r["to_pid"], now - BW.BURST_DAYS * 86400, now - BW.NEW_ACCOUNT_DAYS * 86400))["n"]
    mutual = bool(q1("SELECT 1 FROM ratings WHERE rater=? AND to_customer=? AND created>=? AND status!='removed'",
                     (r["to_customer"], cu["id"], now - BW.MUTUAL_DAYS * 86400)))
    hold = BW.hold_reason((now - (cu["created"] or 0)) / 86400, recent, mutual)
    status = "held" if hold else ("check" if v["text"] else "published")
    try:
        ex("INSERT INTO ratings(request_id,rater,to_label,to_pid,to_customer,stars,text,status,note,created) VALUES(?,?,?,?,?,?,?,?,?,?)",
           (r["id"], cu["id"], r["to_label"], r["to_pid"], r["to_customer"], v["stars"], v["text"], status, hold, now))
    except sqlite3.IntegrityError:
        return "You already rated this order."
    audit(f"customer:{cu['id']}", "rating_new", f"#{r['id']} {v['stars']} {status}")
    if status == "check":
        threading.Thread(target=run_rating_check, args=(r["id"],), daemon=True).start()
    _notify_party(r["to_customer"], f"New customer rating for {r['to_name'][:60]}")
    return ""


def run_rating_check(rid):
    """Pruef-KI fuer den Bewertungstext. Nur ein klares 'pass' veroeffentlicht; sonst entscheidet der Betreiber.
    Zurueckgehaltene Bewertungen (Muster) bleiben beim Betreiber, die KI ergaenzt nur den Hinweis."""
    g = rating_of(rid)
    if not g or g["status"] not in ("check", "held"):
        return
    cfg = review_cfg()
    if not cfg:
        ex("UPDATE ratings SET status='held', note=? WHERE request_id=? AND status='check'", ("No review AI is set up: the operator decides.", rid))
        return
    try:
        res = DR.review_text(g["text"], cfg, BW.SYSTEM, BW.prompt)
        note = res["verdict"].upper() + ": " + ("; ".join(res["findings"]) or "no findings")
    except DR.ReviewError as err:
        res, note = {"verdict": "unknown"}, "Check not possible: " + str(err)[:200]
    if g["status"] == "check" and res["verdict"] == "pass":
        ex("UPDATE ratings SET status='published', note=?, decided=? WHERE request_id=? AND status='check'", (note[:1000], time.time(), rid))
    elif g["status"] == "check":
        ex("UPDATE ratings SET status='held', note=? WHERE request_id=? AND status='check'", (note[:1000], rid))
    else:
        ex("UPDATE ratings SET note=? WHERE request_id=? AND status='held'", ((((g["note"] + " · ") if g["note"] else "") + note)[:1000], rid))


def _rating_html(g, reply_form=""):
    when = time.strftime("%B %Y", time.gmtime(g["created"]))
    out = (f'<div class="rt"><div><span class="stars" aria-label="{g["stars"]} of 5 stars">{BW.STARS[g["stars"]]}</span> <span class="dnote">{e(when)}</span></div>'
           + (f'<p>{e(g["text"])}</p>' if g["text"] else ""))
    if g["reply"]:
        out += f'<div class="rep"><b>Reply from the company:</b><p>{e(g["reply"])}</p></div>'
    return out + reply_form + "</div>"


def _rating_order_html(r, o, cu, incoming):
    """Bewertungsteil eines bezahlten Auftrags (Kunde: bewerten; Firma: lesen und einmal antworten)."""
    c = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    g = rating_of(r["id"])
    if incoming:
        if not g or g["status"] == "removed":
            return ""
        if g["status"] != "published":
            return '<p class="dnote">The customer rated this order. The rating is shown once it has been checked.</p>'
        rf = ("" if g["reply"] else
              f'<details><summary>Reply publicly (once)</summary><form method="post" action="/account/requests/{r["id"]}/rating-reply" class="reqf">{c}'
              f'<textarea name="text" rows="3" maxlength="{BW.REPLY_MAX}" required></textarea><button>Publish reply</button></form></details>')
        return '<div class="dnote"><b>Customer rating:</b></div>' + _rating_html(g, rf)
    if g:
        return f'<div class="dnote"><b>Your rating</b> ({e(BW.STATUS_TXT.get(g["status"], g["status"]))}):</div>' + _rating_html(g)
    why = rate_block_reason(cu, r, o)
    if why:
        return "" if why.startswith(("You can rate once", "The time to rate")) else f'<p class="dnote">{e(why)}</p>'
    opts = "".join(f'<label class="sr"><input type="radio" name="stars" value="{n}" required> {BW.STARS[n]}</label>' for n in (5, 4, 3, 2, 1))
    days = int(BW.WINDOW_DAYS - (time.time() - o["paid"]) / 86400)
    return (f'<details open><summary><b>Rate this company</b> (open for {max(days, 0)} more days)</summary>'
            f'<form method="post" action="/account/requests/{r["id"]}/rate" class="reqf">{c}<div class="stars-in">{opts}</div>'
            f'<label>What went well, what not? (optional, plain text, up to {BW.TEXT_MAX} characters)<textarea name="text" rows="3" maxlength="{BW.TEXT_MAX}"></textarea></label>'
            '<p class="dnote">Stars are shown right away. A text is shown after a check (no insults, no personal data, no advertising).</p>'
            '<button>Send rating</button></form></details>')


def _billing_text(d):
    rows = [d.get("company"), d.get("address"), RL.COUNTRIES.get(d.get("country", ""), ""), ("VAT: " + TAX.display(d.get("country"), d.get("vat"))) if d.get("vat") else "",
            ("E-mail: " + d["email"]) if d.get("email") else ""]
    return "\n".join(x for x in rows if x)


@app.post("/account/requests/<int:rid>/<action>")
def account_order_act(rid, action):
    """Ein Schritt im Auftrag. Jeder Schritt prueft, wer ihn darf und in welchem Stand (atomar per bedingtem UPDATE)."""
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not csrf_ok():
        abort(400)
    if action in ("reply", "decline", "block"):
        _, err = request_act(cu["id"], rid, action, request.form.get("text", ""))
        if err == "not found":
            abort(404)
        return redirect("/account/requests")
    r = q1("SELECT * FROM requests WHERE id=?", (rid,))
    if not r:
        abort(404)
    seller_side, buyer_side = r["to_customer"] == cu["id"], r["sender"] == cu["id"]
    o = order_of(rid)
    now = time.time()
    f = request.form
    err = ""
    if action == "offer" and seller_side:
        if r["status"] not in ("new", "forwarded", "replied") or (o and o["stage"] != "offer_declined"):
            err = "An offer was already sent."
        else:
            seller, row = billing_get(cu["id"], seller_scope(r["to_label"], r["to_pid"]))
            off, err = AU.clean_offer(f.to_dict())
            if not err and not seller.get("iban"):
                err = "Enter the invoice data of this company first."
            if not err:
                ex("INSERT OR REPLACE INTO orders(request_id,stage,price,currency,scope,delivery,terms,due_days,offered,seller,seller_flag_until,buyer,"
                   "rework_count,rework_note,delivery_text,total,invoice_no,due,reminded) VALUES(?,'offered',?,?,?,?,?,?,?,?,?,'{}',0,'','',0,'',0,0)",
                   (rid, off["price"], off["currency"], off["scope"], off["delivery"], off["terms"], off["due_days"], now, json.dumps(seller),
                    (row["iban_changed"] + AU.IBAN_FLAG_HOURS * 3600) if iban_recent(row) else 0))
                audit(f"customer:{cu['id']}", "order_offered", f"#{rid} {off['price']} {off['currency']}")
                _notify_party(r["sender"], f"New offer from {r['to_name'][:60]}")
    elif action == "offer-decline" and buyer_side and o and o["stage"] == "offered":
        ex("UPDATE orders SET stage='offer_declined' WHERE request_id=? AND stage='offered'", (rid,))
        audit(f"customer:{cu['id']}", "order_offer_declined", f"#{rid}")
    elif action == "order" and buyer_side and o and o["stage"] == "offered":
        b, _ = billing_get(cu["id"], "buyer")
        data, berr = AU.clean_billing(b)
        if f.get("consent") != "1":
            err = "Please confirm the binding order."
        elif berr:
            err = "Enter your billing data first."
        elif ex_n("UPDATE orders SET stage='ordered', ordered=?, buyer=? WHERE request_id=? AND stage='offered'", (now, json.dumps(data), rid)):
            audit(f"customer:{cu['id']}", "order_placed", f"#{rid} {o['price']} {o['currency']}")
            _notify_party(r["to_customer"], f"New order for {r['to_name'][:60]}")
    elif action == "deliver" and seller_side and o and o["stage"] == "ordered":
        t = RL.clean_text(f.get("text"), AU.MAX["deliver_text"], oneline=False)
        if not t:
            err = "Please write a delivery note."
        elif ex_n("UPDATE orders SET stage='delivered', delivery_text=?, delivered=? WHERE request_id=? AND stage='ordered'", (t, now, rid)):
            audit(f"customer:{cu['id']}", "order_delivered", f"#{rid}")
            _notify_party(r["sender"], f"Delivery from {r['to_name'][:60]}")
    elif action == "accept" and buyer_side and o and o["stage"] == "delivered":
        ex("UPDATE orders SET stage='accepted', accepted=? WHERE request_id=? AND stage='delivered'", (now, rid))
        audit(f"customer:{cu['id']}", "order_accepted", f"#{rid}")
        _notify_party(r["to_customer"], f"Your delivery was accepted: {r['subject'][:60]}")
    elif action == "rework" and buyer_side and o and o["stage"] == "delivered":
        t = RL.clean_text(f.get("text"), AU.MAX["rework"], oneline=False)
        if o["rework_count"] >= AU.REWORK_MAX:
            err = "No more rework rounds for this order."
        elif not t:
            err = "Please describe what should be improved."
        elif ex_n("UPDATE orders SET stage='ordered', rework_count=rework_count+1, rework_note=? WHERE request_id=? AND stage='delivered' AND rework_count<?",
                (t, rid, AU.REWORK_MAX)):
            audit(f"customer:{cu['id']}", "order_rework", f"#{rid}")
            _notify_party(r["to_customer"], f"Rework requested: {r['subject'][:60]}")
    elif action == "invoice" and seller_side and o and o["stage"] == "accepted":
        up = request.files.get("pdf")
        raw = up.read(AU.PDF_MAX + 1) if up else b""
        pdf = AU.sanitize_pdf(raw)
        no = RL.clean_text(f.get("invoice_no"), AU.MAX["invoice_no"])
        total = AU.parse_money(f.get("total"))
        if not no or total is None:
            err = "Please enter the invoice number and total."
        elif not pdf:
            err = "The file is not a valid PDF (up to 10 MB, not encrypted)."
        elif ex_n("UPDATE orders SET stage='invoiced', invoice_no=?, total=?, pdf=?, invoiced=?, due=? WHERE request_id=? AND stage='accepted'",
                (no, total, pdf, now, AU.due_ts(now, o["due_days"]), rid)):
            audit(f"customer:{cu['id']}", "order_invoiced", f"#{rid} {total} {o['currency']}")
            _notify_party(r["sender"], f"Invoice from {r['to_name'][:60]}")
    elif action == "paid" and seller_side and o and o["stage"] == "invoiced":
        if ex_n("UPDATE orders SET stage='paid', paid=? WHERE request_id=? AND stage='invoiced'", (now, rid)):
            audit(f"customer:{cu['id']}", "order_paid", f"#{rid}")
            _notify_party(r["sender"], f"Paid: you can now rate {r['to_name'][:60]}")
    elif action == "files" and (seller_side or buyer_side):
        ups = [u for u in request.files.getlist("file") if u and u.filename]
        if not ups:
            err = "Please choose a file."
        for u in ups:
            _, err = order_file_add(r, o, "seller" if seller_side else "buyer", u.filename, u.read(OF.FILE_MAX + 1), f"customer:{cu['id']}")
            if err:
                err = f"{u.filename[:60]}: {err}"
                break
    elif action == "file-delete" and (seller_side or buyer_side):
        side = "seller" if seller_side else "buyer"
        try:
            fid = int(f.get("fid", ""))
        except ValueError:
            fid = 0
        if not o or o["stage"] not in OF.STAGES:
            err = "Files can no longer be changed."
        elif ex_n("DELETE FROM order_files WHERE id=? AND request_id=? AND side=?", (fid, rid, side)):
            audit(f"customer:{cu['id']}", "order_file_removed", f"#{rid} {side}")
    elif action == "rate" and buyer_side:
        err = rating_save(cu, r, o, f)
    elif action == "rating-reply" and seller_side:
        g = rating_of(rid)
        txt, err = BW.clean_reply(f.get("text", ""))
        if not g or g["status"] != "published" or g["reply"]:
            err = "This rating cannot be answered (any more)."
        elif not err and ex_n("UPDATE ratings SET reply=?, reply_at=? WHERE request_id=? AND status='published' AND reply=''", (txt, now, rid)):
            audit(f"customer:{cu['id']}", "rating_reply", f"#{rid}")
    else:
        abort(404 if not (seller_side or buyer_side) else 400)
    if err:
        return account_requests(err, 400)
    return redirect("/account/requests")


@app.get("/account/requests/<int:rid>/files/<int:fid>")
def account_order_file(rid, fid):
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    if not q1("SELECT 1 FROM requests WHERE id=? AND (sender=? OR to_customer=?)", (rid, cu["id"], cu["id"])):
        abort(404)
    f = q1("SELECT * FROM order_files WHERE id=? AND request_id=?", (fid, rid))
    if not f:
        abort(404)
    return _file_resp(f)


@app.get("/account/requests/<int:rid>/invoice.pdf")
def account_invoice_pdf(rid):
    cu = customer_from_cookie()
    if not cu:
        return redirect("/login")
    r = q1("SELECT * FROM requests WHERE id=? AND (sender=? OR to_customer=?)", (rid, cu["id"], cu["id"]))
    o = order_of(rid) if r else None
    if not o or not o["pdf"]:
        abort(404)
    resp = Response(bytes(o["pdf"]), mimetype="application/pdf")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", o["invoice_no"])[:40] or "invoice"
    resp.headers["Content-Disposition"] = f'attachment; filename="invoice-{name}.pdf"'  # nie im Portal oeffnen
    resp.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _notify_party(cid, subject):
    """Kurzer Hinweis per E-Mail ohne Inhalte (lesen nach Anmeldung)."""
    cfg = cfg_send()
    u = q1("SELECT email FROM customers WHERE id=? AND deleted=0", (cid,))
    if cfg and u and u["email"]:
        try:
            PM.send(cfg, u["email"], subject[:140], f"Sign in to see the details: {(get('base_url') or '').rstrip('/')}/account/requests")
        except Exception:
            pass


def _lead_auth(label):
    m = re.fullmatch(r"c([0-9]{1,9})", label)
    if not m:
        abort(404)
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, RL.lead_token(IN.instance_key(label))):
        abort(401)
    cu = q1("SELECT * FROM customers WHERE id=?", (int(m.group(1)),))
    if not cu or cu["deleted"] or cu["deleting"]:
        abort(404)
    return cu


def _req_json(r):
    out = {k: r[k] for k in ("id", "from_name", "to_pid", "to_name", "subject", "body", "wish", "budget", "status", "reply", "created")}
    o = order_of(r["id"])
    out["order"] = ({"stage": o["stage"], "price": o["price"], "currency": o["currency"], "invoice_no": o["invoice_no"], "due": o["due"],
                     "files": {s: len(order_files(r["id"], s)) for s in ("buyer", "seller")}} if o else None)
    return out


@app.get("/api/instance-requests/<label>")
def instance_requests(label):
    """Fuer die Instanz: Anfragen an die Firmen dieser Instanz (nur an die eigenen, nur mit dem Anfrage-Token)."""
    cu = _lead_auth(label)
    rows = q_all("SELECT * FROM requests WHERE to_customer=? AND to_label=? ORDER BY created DESC LIMIT 200", (cu["id"], label))
    return jsonify({"requests": [_req_json(r) for r in rows]})


@app.post("/api/instance-requests/<label>/<int:rid>")
def instance_request_act(label, rid):
    cu = _lead_auth(label)
    b = request.get_json(silent=True) or {}
    action = str(b.get("action", ""))
    if action not in ("forward", "reply", "decline", "invoice_data"):
        abort(400)
    req = q1("SELECT * FROM requests WHERE id=? AND to_customer=? AND to_label=?", (rid, cu["id"], label))
    if not req:
        abort(404)
    if action == "invoice_data":  # nur lesen: Daten fuer den Rechnungsauftrag an den eigenen CEO (erst nach der Abnahme)
        o = order_of(rid)
        if not o or o["stage"] not in ("accepted", "invoiced", "paid"):
            return jsonify({"error": "The order is not accepted yet."}), 400
        seller, _ = billing_get(cu["id"], seller_scope(req["to_label"], req["to_pid"]))
        order = {k: o[k] for k in ("price", "currency", "scope", "delivery", "terms", "due_days")}
        return jsonify({"ok": True, "to_pid": req["to_pid"], "order": {**order, "subject": req["subject"]},
                        "seller": seller or json.loads(o["seller"] or "{}"), "buyer": json.loads(o["buyer"] or "{}")})
    r, err = request_act(cu["id"], rid, action, str(b.get("text", "")))
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "request": _req_json(r)})


@app.get("/api/instance-requests/<label>/<int:rid>/files")
def instance_order_files(label, rid):
    """Fuer die Instanz der beauftragten Firma: Liste der Dateien (beide Seiten), ohne Inhalt."""
    cu = _lead_auth(label)
    if not q1("SELECT 1 FROM requests WHERE id=? AND to_customer=? AND to_label=?", (rid, cu["id"], label)):
        abort(404)
    return jsonify({"files": [{k: f[k] for k in ("id", "side", "name", "kind", "size", "sha", "created")} for f in order_files(rid)]})


@app.get("/api/instance-requests/<label>/<int:rid>/files/<int:fid>")
def instance_order_file(label, rid, fid):
    cu = _lead_auth(label)
    if not q1("SELECT 1 FROM requests WHERE id=? AND to_customer=? AND to_label=?", (rid, cu["id"], label)):
        abort(404)
    f = q1("SELECT * FROM order_files WHERE id=? AND request_id=?", (fid, rid))
    if not f:
        abort(404)
    return _file_resp(f)


@app.post("/api/instance-requests/<label>/<int:rid>/files")
def instance_order_file_add(label, rid):
    """Die Instanz der beauftragten Firma liefert eine Datei (nur auf Klick des Besitzers dort). Gleiche Pruefung wie im Portal."""
    cu = _lead_auth(label)
    r = q1("SELECT * FROM requests WHERE id=? AND to_customer=? AND to_label=?", (rid, cu["id"], label))
    if not r:
        abort(404)
    b = request.get_json(silent=True) or {}
    try:
        data = base64.b64decode(str(b.get("data", "")), validate=True)
    except ValueError:
        return jsonify({"error": "The file data is not valid."}), 400
    fid, err = order_file_add(r, order_of(rid), "seller", str(b.get("name", ""))[:200], data, f"instance:{label}")
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"ok": True, "id": fid})


@app.get("/firm-logo/<label>/<int:pid>")
def directory_logo(label, pid):
    r = (q1("SELECT l.logo FROM listings l JOIN customers c ON c.id=l.customer WHERE l.label=? AND l.pid=? AND c.deleted=0", (label, pid))
         if re.fullmatch(r"c[0-9]{1,9}", label) else None)
    if not r or not r["logo"]:
        abort(404)
    resp = Response(bytes(r["logo"]), mimetype="image/png")
    resp.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return resp


@app.get("/api/instance-design/<label>")
def instance_design(label):
    """Fuer eine Kunden-Instanz: ihr aktives, freigegebenes Design. Token = HMAC aus dem Schluessel der Instanz (nur diese Instanz kann es abrufen)."""
    m = re.fullmatch(r"c([0-9]{1,9})", label)
    if not m:
        abort(404)
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, IN.design_token(IN.instance_key(label))):
        abort(401)
    cu = q1("SELECT design, plan FROM customers WHERE id=?", (int(m.group(1)),))
    d = q1("SELECT * FROM designs WHERE id=? AND status='approved' AND live!=''", (cu["design"],)) if cu and cu["design"] else None
    if d and (d["price"] and not q1("SELECT 1 FROM licenses WHERE customer=? AND design=?", (int(m.group(1)), d["id"]))):
        d = None  # bezahltes Design ohne Lizenz wird nie ausgeliefert
    return jsonify({"design": json.loads(d["live"]) if d else None})


def _inst_auth(label):
    m = re.fullmatch(r"c([0-9]{1,9})", label)
    if not m:
        abort(404)
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, IN.design_token(IN.instance_key(label))):
        abort(401)
    cu = q1("SELECT * FROM customers WHERE id=?", (int(m.group(1)),))
    if not cu:
        abort(404)
    return cu


_inst_mail_limit = KO.Limiter()


@app.post("/api/instance-mail/<label>")
def instance_mail(label):
    """Schmaler Mailweg fuer Kunden-Instanzen (I-2): die Instanz hat keinen Mailzugang. Geht NUR an die E-Mail-Adresse des eigenen Besitzers,
    mit Token aus dem Instanzschluessel (anderer Zweck als das Design-Token), Laengengrenzen und Tageslimit je Instanz."""
    m = re.fullmatch(r"c([0-9]{1,9})", label)
    if not m:
        abort(404)
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, IN.mail_token(IN.instance_key(label))):
        abort(401)
    cu = q1("SELECT * FROM customers WHERE id=?", (int(m.group(1)),))
    cfg = cfg_send()
    if not cu or not cfg:
        abort(404)
    b = request.get_json(silent=True) or {}
    to, subject, text = str(b.get("to", "")).strip().lower(), str(b.get("subject", "")), str(b.get("text", ""))
    if to != (cu["email"] or "").strip().lower():
        abort(403)  # nur an den eigenen Besitzer
    if not subject or len(subject) > 150 or "\n" in subject or "\r" in subject or not text or len(text) > 4000:
        abort(400)
    if not _inst_mail_limit.hit(label, 30, 86400):
        return jsonify({"error": "Too many messages today."}), 429
    try:
        PM.send(cfg, cu["email"], subject, text)
    except PM.MailError:
        return jsonify({"error": "The e-mail could not be sent."}), 502
    return jsonify({"ok": True})


@app.get("/api/instance-designs/<label>")
def instance_designs(label):
    """Fuer die Design-Auswahl IN der Instanz: alle freigegebenen Designs mit Farbfeldern, ob der Kunde sie nutzen darf und welches aktiv ist."""
    cu = _inst_auth(label)
    out = []
    for d in q_all("SELECT * FROM designs WHERE status='approved' AND live!='' ORDER BY id DESC LIMIT 100"):
        try:
            cols = DS.validate(d["data"]).get("colors", {})
        except DS.DesignError:
            continue
        out.append({"id": d["id"], "name": d["name"], "descr": d["descr"], "price": d["price"], "price_label": eur(d["price"]),
                    "colors": [cols[k] for k in ("bg", "panel", "accent", "accent2", "text") if k in cols],
                    "allowed": may_use_design(cu, d), "active": cu["design"] == d["id"],
                    "world": (world_name(d) or d["name"]) if design_is_world(d) else "", "mine": d["owner"] == cu["id"],
                    "owned": bool(d["owner"] == cu["id"] or has_license(cu, d["id"]))})  # gekauft/eigen -> erscheint im Grafik-Menue der Instanz
    return jsonify({"designs": out, "default_active": not cu["design"], "shop": base_url() + "/designs"})


@app.post("/api/instance-designs/<label>/select")
def instance_design_select(label):
    cu = _inst_auth(label)
    try:
        did = int((request.get_json(silent=True) or {}).get("id", 0))
    except (TypeError, ValueError):
        abort(400)
    if did == 0:
        ex("UPDATE customers SET design=0 WHERE id=?", (cu["id"],))
        return jsonify({"ok": True})
    d = q1("SELECT * FROM designs WHERE id=? AND status='approved' AND live!=''", (did,))
    if not d:
        abort(404)
    if not may_use_design(cu, d):
        return jsonify({"error": "This design needs a purchase or a higher plan.", "shop": f"{base_url()}/designs/{did}"}), 403
    ex("UPDATE customers SET design=? WHERE id=?", (did, cu["id"]))
    ex("INSERT OR IGNORE INTO licenses(customer,design,source,ts) VALUES(?,?,?,?)", (cu["id"], did, "paid" if d["price"] else "free", time.time()))
    return jsonify({"ok": True})


@app.route("/admin/designs", methods=["GET", "POST"])
def admin_designs():
    if not op_from_cookie():
        return redirect("/admin/login")
    msg = ok = ""
    if request.method == "POST":
        if not csrf_ok():
            abort(403)
        f = request.form
        act = f.get("act", "")
        try:
            if act == "config":
                for n, pre in ((1, "review_"), (2, "review2_")):  # KI 1 = Waechter, KI 2 = andere KI, die bestaetigt
                    sfx = "" if n == 1 else "2"
                    prov = f.get("provider" + sfx, "")
                    if prov not in ("", REVIEW_CUSTOM) and prov not in REVIEW_PROVIDERS:
                        raise ValueError("Unknown provider.")
                    base = (f.get("base" + sfx) or "").strip() if prov == REVIEW_CUSTOM else ""
                    if prov == REVIEW_CUSTOM and not base.startswith("https://"):
                        raise ValueError("Own address: it must start with https://.")
                    typed, pick = (f.get("model" + sfx) or "").strip(), (f.get("pick" + sfx) or "").strip()
                    model = (pick if pick and pick != get(pre + "model") else typed or pick)[:200]  # neu Gewaehltes oder neu Getipptes gilt
                    if model and not DR.MODEL_RE.match(model):
                        raise ValueError("The model name has characters that are not allowed.")
                    if prov != review_choice(n) and not (f.get("key" + sfx) or "").strip():
                        put(pre + "key", "")  # anderer Anbieter: alter Schluessel gehoert nicht dorthin
                    put(pre + "provider", prov)
                    put(pre + "model", model)
                    put(pre + "base", base[:200])
                    if (f.get("key" + sfx) or "").strip():
                        put(pre + "key", enc(f["key" + sfx].strip()))
                c1, c2 = review_cfg(1), review_cfg(2)
                unknown = []
                if not f.get("load"):  # gewaehltes Modell gegen die Liste des Anbieters pruefen (Wunsch ABI 2026-12-13)
                    for n, c in ((1, c1), (2, c2)):
                        ent = REVIEW_PROVIDERS.get((c or {}).get("provider", ""))
                        if c and ent and ent.get("models_url"):
                            names, hint = DR.list_models(ent, c["key"])
                            if names and not hint and c["model"] not in names and c["model"].removeprefix("models/") not in names:
                                unknown.append(f"AI {n}: the model “{c['model']}” is not in the model list of {ent['label']}. Press “Save and load the models” and choose one from the list.")
                if c1 and c2 and DR.same_ai(c1, c2):
                    raise ValueError("Saved, but AI 2 is the same model as AI 1. Please choose a different model for AI 2, otherwise nothing passes the check.")
                pct = (f.get("fee") or "").strip()
                if pct:
                    if not pct.isdigit() or not 0 <= int(pct) <= 100:
                        raise ValueError("The fee is a whole number from 0 to 100.")
                    put("design_fee_pct", pct)
                ok = "Saved. " + " ".join(review_summary(n) for n in (1, 2))
                if unknown:
                    msg = "Please check: " + " ".join(unknown)
                if f.get("load") in ("1", "2"):  # Modellliste beim Anbieter holen, wie im Agentenfenster
                    n = int(f["load"])
                    pre = "review_" if n == 1 else "review2_"
                    ent = REVIEW_PROVIDERS.get(review_choice(n))
                    if not ent:
                        raise ValueError("Choose a provider from the list first (an own address has no model list).")
                    names, hint = DR.list_models(ent, dec(get(pre + "key")))
                    g.review_models = {n: names}
                    ok += f" Loaded {len(names)} models of {ent['label']} for AI {n}: choose one and save." + (f" {hint}" if hint else "")
            elif act == "add":  # Betreiber stellt selbst eine Welt/ein Design ein: JSON (Feld oder Datei) oder Bilder/ZIP wie "Nur hochladen"
                if any(x and x.filename for x in request.files.getlist("q_files")):
                    raw, probs = studio_quick(f)
                    if not raw.get("world"):
                        raise ValueError(" | ".join(probs[:6]) or "No pictures found.")
                    raw = json.dumps(raw)
                elif request.files.get("file") and request.files["file"].filename:
                    raw = request.files["file"].read(DS.MAX_TOTAL + 1)
                else:
                    raw = (f.get("json") or "").strip()
                if not raw:
                    raise ValueError("Paste a design, choose a JSON file or choose pictures/a ZIP.")
                err_, ok = submit_design(None, raw)
                if err_:
                    raise ValueError(err_)
                if getattr(g, "term_notes", None):
                    ok += " How the settings file was read: " + " | ".join(g.term_notes[:8])
            else:
                did = int(f.get("id", ""))
                d = q1("SELECT * FROM designs WHERE id=?", (did,))
                if not d:
                    raise ValueError("No such design.")
                if act == "review":  # Rueckmeldung, was geschehen ist (Wunsch ABI 2026-12-13)
                    rep = run_review(did) or ""
                    now = q1("SELECT status FROM designs WHERE id=?", (did,))["status"]
                    line = f"AI check of #{did} “{d['name']}” finished: {STATUS_TXT.get(now, now)}. " + rep[:600]
                    g.checked = did
                    if now == "ai_pass":
                        ok = line + " Press “Approve” to put it into the shop."
                    else:
                        msg = line
                elif act in ("approve", "approve_anyway", "reject"):
                    ok = design_decide(did, act, op_from_cookie()["username"], f.get("reason", ""), f.get("confirm") == "1")
        except (ValueError, DS.DesignError) as err:
            msg = str(err)
    design_cleanup()
    rows = q_all("SELECT * FROM designs ORDER BY (status='ai_pass') DESC, (status IN ('review','needs_ai','ai_unknown','ai_fail')) DESC, id DESC LIMIT 100")
    tok = f'<input type="hidden" name="_csrf" value="{csrf()}">'
    hit = getattr(g, "checked", None)
    trs = "".join(f'<tr id="d{d["id"]}"{" style=\"outline:2px solid #3b82f6\"" if d["id"] == hit else ""}><td>#{d["id"]} {e(d["name"])}<br><small>by {e(design_owner(d))} · {e(eur(d["price"]))}</small>{design_preview(d)}{design_rasters(d)}</td><td>{e(STATUS_TXT.get(d["status"], d["status"]))}<br>{design_report(d["report"])}</td>'
                  f'<td><form method="post" style="margin:0">{tok}<input type="hidden" name="id" value="{d["id"]}">'
                  '<button class="sec" name="act" value="review" title="Runs AI 1, then AI 2. Takes up to a minute, the page answers when it is done.">Run AI check</button> '
                  + ('<button name="act" value="approve">Approve</button> ' if d["status"] == "ai_pass" else "")
                  + (OVERRIDE_HTML if d["status"] in OVERRIDE_FROM else "")
                  + (f'<br><small>Deleted on {e(day(d["delete_after"]))} unless the designer sends a changed version.</small>' if d["status"] == "rejected" and d["delete_after"] else "")
                  + ('<input name="reason" maxlength="300" placeholder="Reason for the designer (if you reject)"><button class="sec" name="act" value="reject">Reject</button>' if d["status"] not in ("rejected", "withdrawn") else "") + "</form></td></tr>" for d in rows)
    owed = q_all("SELECT designer, SUM(amount-fee) AS due, SUM(fee) AS fee FROM design_sales GROUP BY designer")
    owed_html = "".join(f'<tr><td>{e((q1("SELECT username FROM customers WHERE id=?", (o["designer"],)) or {"username": "?"})["username"])}</td><td>{e(eur(o["due"] or 0))} to pay out</td><td>{e(eur(o["fee"] or 0))} our fee</td></tr>' for o in owed)
    c1, c2 = review_cfg(1), review_cfg(2)
    same = bool(c1 and c2 and DR.same_ai(c1, c2))
    mail_ok = bool(cfg_send() and (operator() or {"email": ""})["email"])

    def ai_box(n, title, hint):
        pre, sfx = ("review_", "") if n == 1 else ("review2_", "2")
        on = (c1 if n == 1 else c2) is not None
        cur, model = review_choice(n), get(pre + "model")
        opts = "".join(f'<option value="{e(k)}"{" selected" if cur == k else ""}>{e(c["label"])}</option>' for k, c in REVIEW_PROVIDERS.items())
        ent = REVIEW_PROVIDERS.get(cur) or {}
        loaded = (getattr(g, "review_models", None) or {}).get(n)
        known = loaded or list(dict.fromkeys([m for m in [ent.get("model")] + list(ent.get("models") or []) if m]))
        pick = (f'<label>Choose a model ({len(loaded)} from {e(ent.get("label", ""))})</label><select name="pick{sfx}"><option value="">keep the model below</option>'
                + "".join(f'<option value="{e(m)}"{" selected" if m == model else ""}>{e(m)}</option>' for m in loaded) + "</select>") if loaded else ""
        return (f'<fieldset style="border:1px solid #ccc;border-radius:8px;padding:10px;margin:8px 0"><legend><b>{title}</b>: {"ON" if on else "OFF"}</legend><p style="margin:0 0 6px">{hint}</p>'
                f'<label>Provider (the same online AIs your customers can choose)</label><select name="provider{sfx}"><option value="">off</option>{opts}'
                f'<option value="{REVIEW_CUSTOM}"{" selected" if cur == REVIEW_CUSTOM else ""}>Other: own OpenAI-compatible address</option></select>{pick}'
                f'<label>Model{" (default of this provider: " + e(ent["model"]) + ")" if ent.get("model") else ""}</label>'
                f'<input name="model{sfx}" value="{e(model)}" placeholder="model name" list="models{sfx}"><datalist id="models{sfx}">'
                + "".join(f'<option value="{e(m)}">' for m in known[:1000]) + '</datalist>'
                f'<button name="load" value="{n}" class="sec" style="margin:6px 0">Save and load the models of this provider</button>'
                f'<label>Own address (only for “Other”, https://…/v1)</label><input name="base{sfx}" value="{e(get(pre + "base") if cur == REVIEW_CUSTOM else "")}">'
                f'<label>API key of this provider</label><input type="password" name="key{sfx}" autocomplete="new-password" placeholder="{e(masked(dec(get(pre + "key"))) or "paste the key")}">'
                f'{stored_hint(dec(get(pre + "key")))}</fieldset>')
    chain = ('<ol><li>Rule check by the server (only allowed fields, SVG allow list, pictures re-drawn without metadata, size limits). Anything else is refused at once.</li>'
             '<li>AI 1 checks the safety.</li><li>Only if AI 1 says pass: AI 2, a <b>different</b> model, checks the safety again on its own and looks for false statements.</li>'
             f'<li>All green: you get an e-mail{"" if mail_ok else " (<b>no mail server set up</b>: you only see it here)"}.</li>'
             '<li>Nothing is published until you press “Approve”. Pictures (PNG) are not read by the AIs, so look at them below before you approve.</li></ol>')
    add = f'''<h1 style="margin-top:22px">Add a world or design yourself</h1><p>It goes through the same check as every customer upload.
The file names and the JSON format are explained in the <a href="/designs/guide">guide</a>.</p>
<form method="post" enctype="multipart/form-data">{tok}<input type="hidden" name="act" value="add">
<label>Pictures or one ZIP (the easy way, no JSON needed; a settings file world.json may be inside)</label><input type="file" name="q_files" multiple accept=".svg,.png,.webp,.jpg,.jpeg,.zip,.json">
<label>Name of the world (for pictures/ZIP)</label><input name="q_name" maxlength="50"><input type="hidden" name="q_motion" value="1">
<label>Or a JSON file</label><input type="file" name="file" accept=".json,application/json">
<label>Or paste the JSON</label><textarea name="json" rows="5" style="width:100%;background:inherit;color:inherit;border:1px solid #555;border-radius:8px;padding:8px;font-family:monospace"></textarea><button>Add and start the check</button></form>'''
    note = (f'<div class="err" role="status">{e(msg)}</div>' if msg else "") + (f'<div class="ok" role="status">{e(ok)}</div>' if ok else "")
    return page("Designs", f'''<h1>Design shop</h1>{note}<p>Fee: {fee_pct()} %. Payouts to designers are made by you by hand for now (Stripe Connect is not built).</p>
<h2>How a world gets into the shop</h2>{chain}{'<p class="err"><b>AI 1 and AI 2 are the same model.</b> Choose a different model for AI 2.</p>' if same else ""}
<form method="post">{tok}<input type="hidden" name="act" value="config">
{ai_box(1, "AI 1 (guard)", "Checks every design and world first. Also used for customer reviews.")}
{ai_box(2, "AI 2 (confirms, must be a different model)", "Confirms the result of AI 1 on its own and checks for false statements. Without AI 2 nothing can pass.")}
<label>Fee on paid sales in percent</label><input name="fee" value="{fee_pct()}"><button>Save</button></form>
{note}{add}<h1 style="margin-top:22px">Submissions</h1><table>{trs or "<tr><td>None yet.</td></tr>"}</table>
<h1 style="margin-top:22px">Owed to designers</h1><table>{owed_html or "<tr><td>No sales yet.</td></tr>"}</table><p><a href="/admin">Back</a></p>''')


_upload_limit = KO.Limiter()

@app.post("/admin/address")
def admin_address():
    """Oeffentliche Adresse nachtraeglich aendern (z. B. von der IP auf die Domain mit HTTPS)."""
    if not op_from_cookie():
        abort(401)
    if not csrf_ok():
        abort(403)
    try:
        put("base_url", check_base(request.form.get("base")))
    except ValueError as ex_:
        return page("Operator", f'<h1>Address not changed</h1><p class="err">{e(str(ex_))}</p><p><a href="/admin">Back</a></p>', 400)
    return redirect("/admin")


@app.post("/admin/retry")
def admin_retry():
    """Instanz eines Kunden sofort neu versuchen (nach Behebung der Ursache)."""
    if not op_from_cookie():
        abort(401)
    if not csrf_ok():
        abort(403)
    cu = q1("SELECT * FROM customers WHERE id=?", (request.form.get("id", "0"),))
    if not cu:
        abort(404)
    # inst zurueck auf 'pending': der Verwalter gleicht dann Container und aktuelle Einstellungen ab (Ports, Firmenzahl) und legt neu an, wenn noetig
    ex("UPDATE customers SET inst='pending', inst_try=0 WHERE id=?", (cu["id"],))
    cu = ensure_instance(q1("SELECT * FROM customers WHERE id=?", (cu["id"],)))
    return redirect("/admin")


@app.post("/admin/setpw")
def admin_setpw():
    """Betreiber setzt ein neues Passwort (z. B. wenn kein Mailkonto fuer 'Passwort vergessen' da ist)."""
    if not op_from_cookie():
        abort(401)
    if not csrf_ok():
        abort(403)
    cu = q1("SELECT * FROM customers WHERE id=?", (request.form.get("id", "0"),))
    if not cu:
        abort(404)
    try:
        pw = KO.check_password(request.form.get("password"), cu["username"], cu["email"])
    except KO.AccountError as ex_:
        return page("Operator", f'<h1>Password not changed</h1><p class="err">{e(str(ex_))}</p><p><a href="/admin">Back</a></p>', 400)
    ex("UPDATE customers SET pw=? WHERE id=?", (KO.hash_password(pw), cu["id"]))  # alte Sitzungen enden (Cookie haengt am Passwort)
    return redirect("/admin")


@app.post("/admin/activate")
def admin_activate():
    if not op_from_cookie():
        abort(401)
    if not csrf_ok():
        abort(403)
    p = PL.by_key(request.form.get("plan", ""))
    try:
        cid = int(request.form.get("id", ""))
    except ValueError:
        abort(400)
    if not p:
        abort(400)
    ex("UPDATE customers SET plan=?, wanted=CASE WHEN wanted=? THEN '' ELSE wanted END WHERE id=?", (p["key"], p["key"], cid))
    cu = q1("SELECT * FROM customers WHERE id=?", (cid,))
    if cu and cu["inst"] == "running" and IN.enabled():
        try:
            IN.set_plan(cid, p["key"], firms_of(p["key"]))
            ex("UPDATE customers SET inst_note='' WHERE id=?", (cid,))
        except Exception as err:  # Stufe im Portal gilt, die Instanz wird beim naechsten Mal angepasst
            ex("UPDATE customers SET inst_note=? WHERE id=?", ("plan change failed: " + str(err)[:150], cid))
    return redirect("/admin")


@app.after_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers["Cache-Control"] = "no-store"
    resp.headers.setdefault("Permissions-Policy", "microphone=(self), camera=(), geolocation=(), usb=()")
    resp.headers.setdefault("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                                                       "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    if https():
        resp.headers["Strict-Transport-Security"] = "max-age=31536000"
    return resp


def seed_from_env():
    """Werte aus der .env uebernehmen, aber nur wo im Portal noch nichts steht (was im Browser eingetragen wurde, gewinnt).
    Fehlerhafte Werte werden uebersprungen und im Log genannt. Gibt die Meldungen zurueck."""
    env, notes = os.environ.get, []

    def seed(k, v):
        if v and not get(k):
            put(k, v)
    try:
        u, em, pw = (env("PCL_OPERATOR_USER") or "").strip(), (env("PCL_OPERATOR_EMAIL") or "").strip(), env("PCL_OPERATOR_PASSWORD") or ""
        if u and em and pw and not operator():
            u, em = KO.check_username(u), KO.check_email(em)
            ex("INSERT INTO operator(username,email,pw,created) VALUES(?,?,?,?)", (u, em, KO.hash_password(KO.check_password(pw, u, em)), time.time()))
            notes.append("operator account created from .env")
    except (KO.AccountError, sqlite3.IntegrityError) as ex_:
        notes.append(f"PCL_OPERATOR_*: {ex_}")
    try:
        if env("PCL_BASE_URL") and not get("base_url"):
            put("base_url", check_base(env("PCL_BASE_URL")))
    except ValueError as ex_:
        notes.append(f"PCL_BASE_URL: {ex_}")
    try:
        host = (env("PCL_MAIL_HOST") or "").strip()
        if host and not get("mail_host"):
            host, port = check_host(host), check_port(env("PCL_MAIL_PORT"), 587)
            user = (env("PCL_MAIL_USER") or "").strip()[:254]
            for k, v in (("mail_host", host), ("mail_port", str(port)), ("mail_user", user), ("mail_pass", enc(env("PCL_MAIL_PASSWORD") or "")),
                         ("mail_from", (env("PCL_MAIL_FROM") or user).strip()), ("send_ok", "1")):
                put(k, v)
            ih = (env("PCL_IMAP_HOST") or "").strip() or re.sub(r"^smtp\.", "imap.", host)
            put("imap_host", check_host(ih))
            put("imap_port", str(check_port(env("PCL_IMAP_PORT"), 993)))
            put("recv_ok", "1")  # aus der .env uebernommen, nicht getestet: Test unter Mail im Betreiberbereich
            notes.append("mail account taken from .env (not tested)")
    except ValueError as ex_:
        notes.append(f"PCL_MAIL_*: {ex_}")
    for k in SO.ORDER:
        cid, sec = (env(f"PCL_SOCIAL_{k.upper()}_ID") or "").strip(), env(f"PCL_SOCIAL_{k.upper()}_SECRET") or ""
        if cid and sec and not get(f"social_{k}_id"):
            put(f"social_{k}_id", cid[:200])
            put(f"social_{k}_secret", enc(sec))
            notes.append(f"{k} sign-in taken from .env")
        elif cid and sec and get(f"social_{k}_secret") and not dec(get(f"social_{k}_secret")):
            # gespeichertes Geheimnis unlesbar (Hauptschluessel geaendert): sonst verschwindet der Knopf still (ABI 2026-12-09)
            put(f"social_{k}_id", cid[:200])
            put(f"social_{k}_secret", enc(sec))
            notes.append(f"{k} sign-in: saved secret could not be read (main key changed?), taken again from .env")
    s = state()
    if s["operator"] and s["address"] and s["send"] and s["recv"] and not s["done"]:
        put("setup_done", "1")
    return notes


def main():
    secret()  # bricht mit klarer Meldung ab
    init_db()
    for n in seed_from_env():
        print("NOTE:", n, flush=True)
    threading.Thread(target=_watch_loop, daemon=True).start()
    tok = start_setup_token()
    if tok:
        print("=" * 60, flush=True)
        print(f"SETUP CODE for the first start: {tok}", flush=True)
        print("Open the portal in your browser and enter it in step 1.", flush=True)
        print("=" * 60, flush=True)
    import server
    server.serve(app, os.environ.get("HOST", "0.0.0.0"), int(os.environ.get("PORT", "8787")))


if __name__ == "__main__":
    main()
