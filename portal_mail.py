"""Mailkonto der PLATTFORM (Wunsch ABI 2026-11-12): Senden per SMTP und Empfangen per IMAP testen.
Reine Hilfen ohne Flask. Fehler kommen als MailError mit verstaendlichem Text (nie mit dem Passwort)."""
import imaplib
import secrets
import smtplib
import socket
import ssl

import google_oauth as G
from email.message import EmailMessage


class MailError(Exception):
    pass


def _why(e):
    """Technische Ausnahme -> Satz fuer den Betreiber."""
    if isinstance(e, smtplib.SMTPAuthenticationError) or (isinstance(e, imaplib.IMAP4.error) and "AUTH" in str(e).upper()):
        return "Login failed: user name or password is wrong (some providers need an app password)."
    if isinstance(e, (socket.gaierror,)):
        return "The server name was not found. Please check the spelling."
    if isinstance(e, (socket.timeout, TimeoutError)):
        return "The server did not answer in time. Check host, port and firewall."
    if isinstance(e, ConnectionRefusedError):
        return "The server refused the connection. Check the port."
    if isinstance(e, ssl.SSLError):
        return "The secure connection failed. Try the other port (587 with STARTTLS or 465 with SSL; IMAP 993)."
    if isinstance(e, (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, ConnectionResetError, EOFError)):
        return ("The server closed the connection right away. Usual causes: wrong port or encryption (587 with STARTTLS or 465 with SSL), "
                "your internet provider or router blocks outgoing mail ports, or the server name is wrong.")
    if isinstance(e, (smtplib.SMTPException, imaplib.IMAP4.error)):
        return "The server said: " + str(e)[:160]
    if isinstance(e, OSError):
        return ("The mail server could not be reached (" + (e.strerror or type(e).__name__)[:80] + "). Check host and port, and whether this machine has "
                "internet access and its router or provider blocks outgoing mail ports. On the server, `bash deploy/cloud/doctor.sh --mail <host>` shows which ports work.")
    return "Connection problem: " + type(e).__name__


def _oauth_token(cfg):
    o = cfg["oauth"]
    try:
        return G.access_token(o["client_id"], o["client_secret"], o["refresh_token"])
    except G.OAuthError as e:
        raise MailError(str(e))


def _smtp_connect(host, port):
    if port == 465:
        s = smtplib.SMTP_SSL(host, port, timeout=20)
    else:
        s = smtplib.SMTP(host, port, timeout=20)
        s.starttls()
    return s


def smtp_open(cfg):
    """Verbindet. Haengt der Server sofort auf oder spricht die andere Verschluesselung, wird der Schwesterport (587 <-> 465) probiert.
    Danach steht in cfg["port"] der Port, der wirklich ging."""
    host, port = cfg["host"], int(cfg.get("port") or 587)
    alt = {587: 465, 465: 587}.get(port)
    try:
        try:
            s = _smtp_connect(host, port)
        except (smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError, ssl.SSLError, ConnectionResetError, EOFError) as first:
            if not alt:
                raise
            try:
                s = _smtp_connect(host, alt)
            except Exception:
                raise first
            port = alt
        cfg["port"] = port
        if cfg.get("oauth"):
            try:
                tok = _oauth_token(cfg)
                s.auth("XOAUTH2", lambda challenge=None: G.xoauth2(cfg["user"], tok), initial_response_ok=True)
            except smtplib.SMTPAuthenticationError:
                raise MailError("Google refused the sign-in. Please sign in with Google again in the setup.")
            except smtplib.SMTPServerDisconnected:
                raise MailError("The server hung up during login. Please sign in with Google again.")
        elif cfg.get("user"):
            try:
                s.login(cfg["user"], cfg.get("password", ""))
            except smtplib.SMTPServerDisconnected:
                raise MailError("The server hung up during login. Providers like Gmail do this when the login is refused: check user name and password "
                                "(Gmail needs an app password, not your normal password).")
        return s
    except MailError:
        raise
    except Exception as e:
        raise MailError(_why(e))


def send(cfg, to, subject, text):
    s = smtp_open(cfg)
    try:
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = cfg.get("from") or cfg.get("user"), to, subject
        m.set_content(text)
        s.send_message(m)
    except Exception as e:
        raise MailError(_why(e))
    finally:
        try:
            s.quit()
        except Exception:
            pass


def new_code():
    return "HS-" + secrets.token_hex(4).upper()


def send_test(cfg, to):
    """Schickt eine Testmail mit Code im Betreff. -> Code (zum Wiederfinden per IMAP)."""
    code = new_code()
    send(cfg, to, f"Hyperstead test {code}", f"This is the test message from your Hyperstead setup.\nCode: {code}\nIf you can read this, sending works.")
    return code


def imap_open(cfg):
    host, port = cfg["host"], int(cfg.get("port") or 993)
    try:
        c = imaplib.IMAP4_SSL(host, port, timeout=20) if port != 143 else imaplib.IMAP4(host, port, timeout=20)
        if port == 143:
            c.starttls()
        if cfg.get("oauth"):
            tok = _oauth_token(cfg)
            c.authenticate("XOAUTH2", lambda _x: G.xoauth2(cfg["user"], tok).encode())
        else:
            c.login(cfg["user"], cfg.get("password", ""))
        return c
    except Exception as e:
        raise MailError(_why(e))


def imap_check(cfg, code=""):
    """Meldet sich an, oeffnet INBOX und sucht (falls ein Code da ist) die Testmail. -> (angemeldet, gefunden, Anzahl Mails)."""
    c = imap_open(cfg)
    try:
        typ, d = c.select("INBOX", readonly=True)
        if typ != "OK":
            raise MailError("The inbox could not be opened.")
        count = int((d[0] or b"0").decode() or 0)
        found = False
        if code:
            typ, ids = c.search(None, "SUBJECT", f'"{code}"')
            found = typ == "OK" and bool((ids[0] or b"").strip())
        return True, found, count
    except MailError:
        raise
    except Exception as e:
        raise MailError(_why(e))
    finally:
        try:
            c.logout()
        except Exception:
            pass
