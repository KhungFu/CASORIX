"""Konten der Cloud-Version (Wunsch ABI 2026-11-12): Benutzername + Passwort statt APP_TOKEN, 30 Tage Test, E-Mail-Bestaetigung.
Reine Hilfen ohne Datenbank und ohne Flask (Tabelle `accounts` und Routen stehen in app.py). Passwoerter nur als scrypt-Hash."""
import base64
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import time
from email.message import EmailMessage

TRIAL_DAYS = int(os.environ.get("PCL_TRIAL_DAYS", "30"))
PW_MIN, PW_MAX = 10, 200
USER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,31}$")
MAIL_RE = re.compile(r"^[^@\s<>\"',;]{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,}$")
COMMON = {"password", "passwort", "1234567890", "qwertzuiop", "qwertyuiop", "0123456789", "password123", "passwort123",
          "hyperstead", "hyperstead1", "casorix", "casorix1", "casorix123", "abcdefghij", "iloveyou12"}
VERIFY_HOURS = 24


DUMMY_HASH = "scrypt$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="  # gleiche Rechenzeit bei unbekanntem Benutzer


class AccountError(ValueError):
    pass


def check_username(u):
    u = (u or "").strip()
    if not USER_RE.match(u):
        raise AccountError("User name: 3 to 32 characters, letters, digits, . _ - (start with a letter or digit).")
    return u


def check_email(e):
    e = (e or "").strip().lower()
    if len(e) > 254 or not MAIL_RE.match(e):
        raise AccountError("Please enter a valid e-mail address.")
    return e


def check_password(p, username="", email=""):
    p = p or ""
    if len(p) < PW_MIN:
        raise AccountError(f"Password: at least {PW_MIN} characters.")
    if len(p) > PW_MAX:
        raise AccountError(f"Password: at most {PW_MAX} characters.")
    low = p.lower()
    if low in COMMON or (username and low == username.lower()) or (email and low == email.lower()):
        raise AccountError("Password is too easy to guess. Please choose another one.")
    if len(set(p)) < 4:
        raise AccountError("Password is too easy to guess. Please choose another one.")
    return p


def hash_password(p):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(p.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(h).decode()


def verify_password(p, stored):
    try:
        kind, s, h = (stored or "").split("$")
        if kind != "scrypt":
            return False
        want = base64.b64decode(h)
        got = hashlib.scrypt((p or "").encode(), salt=base64.b64decode(s), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got, want)
    except Exception:
        return False


def new_token():
    """(Klartext fuer den Link, Hash fuer die Datenbank)."""
    t = secrets.token_urlsafe(32)
    return t, hashlib.sha256(t.encode()).hexdigest()


def token_hash(t):
    return hashlib.sha256((t or "").encode()).hexdigest()


def trial_end(created):
    return created + TRIAL_DAYS * 86400


def trial_days_left(created, now=None):
    rest = trial_end(created) - (time.time() if now is None else now)
    return max(0, int(rest // 86400) + (1 if rest % 86400 else 0))


def mail_cfg():
    """Mailkonto der PLATTFORM (nicht das des Kunden) aus der .env des Betreibers: PCL_MAIL_HOST/PORT/USER/PASSWORD/FROM."""
    host = os.environ.get("PCL_MAIL_HOST", "").strip()
    if not host:
        return None
    return {"host": host, "port": int(os.environ.get("PCL_MAIL_PORT", "587") or 587), "user": os.environ.get("PCL_MAIL_USER", "").strip(),
            "password": os.environ.get("PCL_MAIL_PASSWORD", ""), "from": os.environ.get("PCL_MAIL_FROM", "").strip() or os.environ.get("PCL_MAIL_USER", "").strip(),
            "oauth": ({"client_id": os.environ["PCL_MAIL_OAUTH_CLIENT_ID"], "client_secret": os.environ.get("PCL_MAIL_OAUTH_CLIENT_SECRET", ""),
                       "refresh_token": os.environ.get("PCL_MAIL_OAUTH_REFRESH", "")} if os.environ.get("PCL_MAIL_OAUTH_CLIENT_ID") and os.environ.get("PCL_MAIL_OAUTH_REFRESH") else None)}


def relay_cfg():
    """Cloud-Instanz (I-2): kein Mailzugang in der Instanz. Mail geht ueber den schmalen Portal-Endpunkt /api/instance-mail/<label>
    (Token aus dem eigenen Instanzschluessel). -> (url, label, schluessel) oder None."""
    url, label, key = os.environ.get("PCL_PORTAL_URL", "").rstrip("/"), os.environ.get("PCL_LABEL", ""), os.environ.get("PCL_SECRET_KEY", "")
    if os.environ.get("PCL_CLOUD", "0") == "1" and url and label and key and not os.environ.get("PCL_MAIL_HOST"):
        return url, label, key
    return None


def mail_available():
    return bool(mail_cfg() or relay_cfg())


def _relay_send(rc, to, subject, text):
    import requests
    import instances as _IN
    url, label, key = rc
    try:
        r = requests.post(f"{url}/api/instance-mail/{label}", json={"to": to, "subject": subject, "text": text}, timeout=20,
                          headers={"Authorization": "Bearer " + _IN.mail_token(key)})
    except requests.RequestException:
        raise AccountError("The mail service is not reachable right now.")
    if r.status_code != 200:
        raise AccountError("The e-mail could not be sent.")


def send_mail(to, subject, text):
    cfg = mail_cfg()
    if not cfg:
        rc = relay_cfg()
        if rc:
            return _relay_send(rc, to, subject, text)
        raise AccountError("No mail server is set up for this service.")
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = cfg["from"], to, subject
    m.set_content(text)
    if cfg["port"] == 465:
        s = smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=20)
    else:
        s = smtplib.SMTP(cfg["host"], cfg["port"], timeout=20)
        s.starttls()
    try:
        if cfg.get("oauth"):
            import google_oauth as G
            o = cfg["oauth"]
            tok = G.access_token(o["client_id"], o["client_secret"], o["refresh_token"])
            s.auth("XOAUTH2", lambda challenge=None: G.xoauth2(cfg["user"], tok), initial_response_ok=True)
        elif cfg["user"]:
            s.login(cfg["user"], cfg["password"])
        s.send_message(m)
    finally:
        try:
            s.quit()
        except Exception:
            pass


class Limiter:
    """Zaehlt Ereignisse je Schluessel im Zeitfenster, nur im Speicher."""
    def __init__(self):
        self.h = {}

    def hit(self, key, limit, window):
        now = time.time()
        L = [t for t in self.h.get(key, []) if now - t < window]
        if len(L) >= limit:
            self.h[key] = L
            return False
        L.append(now)
        self.h[key] = L
        return True
