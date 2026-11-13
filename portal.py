"""Hyperstead-Portal (Cloud, Wunsch ABI 2026-11-12): die oeffentliche Seite der Plattform mit Einrichtungsassistent fuer den Betreiber.
Schritt 1: Betreiber-Konto, oeffentliche Adresse, Mailkonto mit Sende- und Empfangstest. Danach folgen Preisseite/Registrierung (Schritt 2),
Verwalter der Kunden-Instanzen (Schritt 4). Eigene Datenbank (PORTAL_DB), getrennt von den Kunden-Instanzen. Start: python portal.py"""
import base64
import hashlib
import hmac
import html
import os
import re
import secrets
import sqlite3
import threading
import time
from urllib.parse import urlparse

from flask import Flask, Response, abort, redirect, request

import konten as KO
import portal_mail as PM

DB = os.environ.get("PORTAL_DB", "/data/portal.db")
SESSION_DAYS = 7
app = Flask(__name__)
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


def q1(sql, a=()):
    with _lock, db() as c:
        return c.execute(sql, a).fetchone()


def ex(sql, a=()):
    with _lock, db() as c:
        return c.execute(sql, a).lastrowid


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


def https():
    return request.is_secure or request.headers.get("X-Forwarded-Proto", "") == "https"


def client_ip():
    if os.environ.get("TRUST_PROXY", "0") == "1":
        return (request.headers.get("X-Forwarded-For", "").split(",")[0].strip() or request.remote_addr or "?")
    return request.remote_addr or "?"


def csrf():
    """Formular-Schluessel, gebunden an die Sitzung (oder an den Einrichtungscode, solange es noch keine Sitzung gibt)."""
    base = request.cookies.get("pcl_op") or SETUP_TOKEN["v"] or "-"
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
def cfg_send():
    h = get("mail_host")
    return {"host": h, "port": int(get("mail_port", "587") or 587), "user": get("mail_user"), "password": dec(get("mail_pass")),
            "from": get("mail_from") or get("mail_user")} if h else None


def cfg_recv():
    h = get("imap_host")
    return {"host": h, "port": int(get("imap_port", "993") or 993), "user": get("mail_user"), "password": dec(get("mail_pass"))} if h else None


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
<title>Hyperstead – __TITLE__</title><link rel="icon" type="image/png" href="/static/logo/hyperstead-32.png">
<style>body{margin:0;min-height:100vh;background:#0b0b0c;color:#e8e8ea;font:15px/1.5 system-ui,sans-serif;display:grid;place-items:center;padding:16px;box-sizing:border-box}
.box{background:#111113;border:1px solid #27272b;border-radius:14px;padding:28px;width:min(520px,100%)}
.logo{width:48px;height:48px;border-radius:12px;display:block;margin-bottom:10px}h1{font-size:20px;margin:6px 0 12px}
input,select{width:100%;box-sizing:border-box;margin:6px 0;padding:10px;border-radius:8px;border:1px solid #27272b;background:#0b0b0c;color:inherit;font:inherit}
label{font-size:13px;color:#9a9aa2;display:block;margin-top:8px}
button{padding:10px 16px;border:0;border-radius:8px;background:#f97316;color:#fff;font:inherit;cursor:pointer;margin-top:10px}
button.sec{background:#27272b}.err{color:#ff8a8a;font-size:14px}.ok{color:#8ad9a0;font-size:14px}a{color:#f97316}
.steps{display:flex;gap:6px;margin:0 0 14px;padding:0;list-style:none;font-size:12px;color:#9a9aa2;flex-wrap:wrap}
.steps li{padding:3px 9px;border-radius:99px;border:1px solid #27272b}.steps li.on{border-color:#f97316;color:#f97316}.steps li.dn{color:#8ad9a0}
small{color:#9a9aa2;display:block;margin-top:10px}.row{display:grid;grid-template-columns:2fr 1fr;gap:8px}code{background:#0b0b0c;padding:1px 5px;border-radius:4px}</style></head>
<body><div class="box"><img class="logo" src="/static/logo/hyperstead-192.png" alt="">__BODY__</div></body></html>"""


def page(title, body, status=200):
    return Response(PAGE.replace("__TITLE__", title).replace("__BODY__", body), status=status, mimetype="text/html")


def e(s):
    return html.escape(str(s or ""), quote=True)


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


def render_setup(msg="", ok="", status=200):
    op = op_from_cookie()
    if not operator():
        body = ('<h1>Set up your Hyperstead platform</h1><p>Step 1: create the operator account. You need the setup code from the server log: '
                '<code>docker compose logs hyperstead-portal</code> (or the value of <code>PCL_SETUP_CODE</code> in your <code>.env</code>).</p>'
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
        body = ("<h1>Public address</h1><p>The address under which customers reach your platform, for example <code>https://hyperstead.example.com</code>. "
                "It is used in e-mail links. HTTPS comes from Caddy or a tunnel in front of this server.</p>"
                + form("address", f'<label>Address</label><input name="base" placeholder="https://" value="{e(get("base_url"))}" autocomplete="url">', "Save address", msg, ok))
    elif cur == "send":
        body = ("<h1>Mail account: sending</h1><p>This account sends the confirmation e-mails to your customers. You can use your own address for the test. "
                "The password is stored encrypted.</p>"
                + form("send", f'<div class="row"><div><label>Mail server (SMTP)</label><input name="host" value="{e(get("mail_host"))}" placeholder="smtp.example.com"></div>'
                       f'<div><label>Port</label><input name="port" value="{e(get("mail_port", "587"))}"></div></div>'
                       f'<label>User name</label><input name="user" value="{e(get("mail_user"))}" autocomplete="off">'
                       '<label>Password</label><input type="password" name="password" autocomplete="new-password">'
                       f'<label>Sender address</label><input name="from" value="{e(get("mail_from"))}" placeholder="same as user name">'
                       f'<label>Send the test message to</label><input name="to" type="email" value="{e(operator()["email"])}">',
                       "Send test message", msg, ok))
    else:  # recv
        code = get("test_code")
        body = ("<h1>Mail account: receiving</h1><p>Next the platform checks that it can read the mailbox, so that later your company can read and "
                f"answer e-mails. The test message with code <code>{e(code)}</code> should be in the inbox by now.</p>"
                + form("recv", f'<div class="row"><div><label>Mail server (IMAP)</label><input name="host" value="{e(get("imap_host"))}" placeholder="imap.example.com"></div>'
                       f'<div><label>Port</label><input name="port" value="{e(get("imap_port", "993"))}"></div></div>',
                       "Check inbox", msg, ok,
                       '<small>Your user name and password from step 3 are used. If the message is not there yet, wait a minute and try again.</small>'))
    return page("Setup", body, status)


@app.get("/")
def home():
    if not state()["done"]:
        return redirect("/setup")
    return page("Welcome", f"<h1>Hyperstead</h1><p>The platform is online. The public page with plans and registration follows in the next step.</p>"
                           '<small><a href="/admin">Operator login</a></small>')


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
        elif step == "send":
            host, port = check_host(f.get("host")), check_port(f.get("port"), 587)
            user = (f.get("user") or "").strip()[:254]
            pw = f.get("password") or ""
            if not pw and get("mail_pass") and user == get("mail_user") and host == get("mail_host"):
                pw = dec(get("mail_pass"))  # Feld leer lassen = bisheriges Passwort behalten
            sender = (f.get("from") or user).strip()
            to = KO.check_email(f.get("to"))
            if not _mail_limit.hit("send", 10, 3600):
                return render_setup("Too many test messages. Please wait a little.", status=429)
            cfg = {"host": host, "port": port, "user": user, "password": pw, "from": sender}
            code = PM.send_test(cfg, to)  # MailError -> unten
            for k, v in (("mail_host", host), ("mail_port", str(port)), ("mail_user", user), ("mail_pass", enc(pw)), ("mail_from", sender),
                         ("test_code", code), ("send_ok", "1"), ("recv_ok", "0")):
                put(k, v)
            if not get("imap_host"):  # sinnvoller Vorschlag: smtp.x -> imap.x
                put("imap_host", re.sub(r"^smtp\.", "imap.", host))
        elif step == "recv":
            host, port = check_host(f.get("host")), check_port(f.get("port"), 993)
            if not _mail_limit.hit("recv", 20, 3600):
                return render_setup("Too many checks. Please wait a little.", status=429)
            cfg = dict(cfg_send() or {}, host=host, port=port)
            logged_in, found, count = PM.imap_check(cfg, get("test_code"))
            put("imap_host", host)
            put("imap_port", str(port))
            if not found:
                return render_setup(f"Login works ({count} messages in the inbox), but the test message is not there yet. Wait a minute and check again.")
            put("recv_ok", "1")
            put("setup_done", "1")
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
        return page("Login", '<h1>Operator login</h1>' + _login_form())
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


@app.get("/admin")
def admin():
    if not operator():
        return redirect("/setup")
    if not op_from_cookie():
        return redirect("/admin/login")
    s = state()
    if not s["done"]:
        return redirect("/setup")
    rows = [("Operator", operator()["username"]), ("Public address", get("base_url")), ("Mail sending", f'{get("mail_user")} via {get("mail_host")}:{get("mail_port")}'),
            ("Mail receiving", f'{get("imap_host")}:{get("imap_port")}')]
    lines = "".join(f"<p><b>{e(a)}</b><br>{e(b)}</p>" for a, b in rows)
    return page("Operator", f'<h1>Operator area</h1>{lines}<form method="post" action="/admin/logout"><input type="hidden" name="_csrf" value="{csrf()}">'
                            '<button class="sec">Sign out</button></form>')


@app.after_request
def headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers["Cache-Control"] = "no-store"
    return resp


def main():
    secret()  # bricht mit klarer Meldung ab
    init_db()
    tok = start_setup_token()
    if tok:
        print("=" * 60, flush=True)
        print(f"SETUP CODE for the first start: {tok}", flush=True)
        print("Open the portal in your browser and enter it in step 1.", flush=True)
        print("=" * 60, flush=True)
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8787")), threaded=True)


if __name__ == "__main__":
    main()
