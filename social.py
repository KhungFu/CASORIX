"""Kunden-Anmeldung mit Google, Microsoft und Facebook (OAuth-Code-Ablauf). Reine Hilfen, nur Standardbibliothek.
Eine Identitaet ist (Anbieter, Kennung des Anbieters). Die E-Mail-Adresse zaehlt nur bei Google als bestaetigt."""
import json
import urllib.error
import urllib.parse
import urllib.request

import google_oauth as GO

PROVIDERS = {
    "google": {"name": "Google", "auth": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token",
               "scope": "openid email profile", "console": "https://console.cloud.google.com/apis/credentials"},
    "microsoft": {"name": "Microsoft", "auth": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
                  "token": "https://login.microsoftonline.com/common/oauth2/v2.0/token", "scope": "openid email profile",
                  "console": "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade"},
    "facebook": {"name": "Facebook", "auth": "https://www.facebook.com/v19.0/dialog/oauth", "token": "https://graph.facebook.com/v19.0/oauth/access_token",
                 "scope": "email,public_profile", "console": "https://developers.facebook.com/apps/"},
}
ORDER = ("google", "microsoft", "facebook")


class SocialError(Exception):
    pass


def auth_url(prov, client_id, redirect, state):
    p = PROVIDERS[prov]
    q = {"client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": p["scope"], "state": state}
    if prov == "microsoft":
        q["response_mode"] = "query"
    return p["auth"] + "?" + urllib.parse.urlencode(q)


def _get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=20) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError:
        raise SocialError("The provider refused the request.")
    except OSError:
        raise SocialError("The provider could not be reached.")


def _claims(id_token):
    import base64
    try:
        p = id_token.split(".")[1]
        p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p.encode()).decode())
    except Exception:
        return {}


def identity(prov, client_id, client_secret, code, redirect):
    """Code -> {"id", "email", "verified", "name"}. Wirft SocialError."""
    p = PROVIDERS[prov]
    try:
        j = GO._post(p["token"], {"code": code, "client_id": client_id, "client_secret": client_secret, "redirect_uri": redirect,
                                  "grant_type": "authorization_code"})
        if prov == "facebook":
            me = _get("https://graph.facebook.com/v19.0/me?" + urllib.parse.urlencode({"fields": "id,name,email", "access_token": j.get("access_token", "")}))
            return {"id": str(me.get("id", "")), "email": (me.get("email") or "").strip().lower(), "verified": False, "name": me.get("name", "")}
        c = _claims(j.get("id_token", ""))
    except GO.OAuthError as e:
        raise SocialError(str(e))
    email = (c.get("email") or "").strip().lower()
    if prov == "google":
        verified = c.get("email_verified") in (True, "true")
    else:
        verified = False  # Microsoft: das E-Mail-Feld ist nicht in jedem Mandanten geprueft
    return {"id": str(c.get("sub", "")), "email": email, "verified": verified, "name": c.get("name", "")}
