"""Google-Anmeldung (OAuth) fuer Gmail ohne App-Passwort: SMTP/IMAP per XOAUTH2. Nur Standardbibliothek.
Das Refresh-Token verwaltet der Betreiber (portal.py); Instanzen bekommen Client-Daten + Refresh-Token und holen sich selbst kurzlebige Zugriffstoken."""
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

SCOPE = "https://mail.google.com/ openid email"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"


class OAuthError(Exception):
    pass


def auth_url(client_id, redirect, state):
    q = {"client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
         "access_type": "offline", "prompt": "consent", "state": state}
    return AUTH_URL + "?" + urllib.parse.urlencode(q)


def _post(url, data):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read().decode() or "{}")
        except Exception:
            j = {}
        raise OAuthError(_msg(j) or f"Google answered with HTTP {e.code}.")
    except OSError:
        raise OAuthError("Google could not be reached.")


def _msg(j):
    err, desc = j.get("error", ""), j.get("error_description", "")
    if err == "invalid_grant":
        return ("Google no longer accepts the saved sign-in (it was revoked or has expired; apps in Google's 'Testing' mode expire after 7 days). "
                "Please sign in with Google again.")
    if err == "invalid_client":
        return "Google does not know this client ID or secret. Please check both values."
    return (desc or err)[:200]


def _email_of(id_token):
    try:
        p = id_token.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p.encode()).decode()).get("email", "")
    except Exception:
        return ""


def exchange(client_id, client_secret, code, redirect):
    """Code -> {"refresh_token", "email"}."""
    j = _post(TOKEN_URL, {"code": code, "client_id": client_id, "client_secret": client_secret, "redirect_uri": redirect, "grant_type": "authorization_code"})
    rt, email = j.get("refresh_token", ""), _email_of(j.get("id_token", ""))
    if not rt:
        raise OAuthError("Google did not return a long-term sign-in. Remove the app under myaccount.google.com > Security > Third-party access and try again.")
    if not email:
        raise OAuthError("Google did not tell us the e-mail address.")
    return {"refresh_token": rt, "email": email}


_cache = {}


def access_token(client_id, client_secret, refresh_token):
    k = (client_id, refresh_token)
    t = _cache.get(k)
    if t and t[1] > time.time() + 60:
        return t[0]
    j = _post(TOKEN_URL, {"client_id": client_id, "client_secret": client_secret, "refresh_token": refresh_token, "grant_type": "refresh_token"})
    tok = j.get("access_token", "")
    if not tok:
        raise OAuthError("Google did not return an access token.")
    _cache[k] = (tok, time.time() + int(j.get("expires_in", 3000) or 3000))
    return tok


def xoauth2(user, token):
    return f"user={user}\x01auth=Bearer {token}\x01\x01"
