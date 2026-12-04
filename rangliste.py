"""Hyperstead: Firmenverzeichnis mit Rangliste (Paket F1, Wunsch ABI 2026-12-04, Entwurf docs/punkte-rangliste-entwurf.md).

Reine Hilfen, die Instanz UND Portal benutzen: Profil pruefen, Texte saeubern, Logo neu rechnen, Token fuer die Meldung.
Grundsatz: Nur kurze Texte und feste Auswahlwerte. Nichts davon wird je ausgefuehrt, als HTML gezeigt oder an eine KI gegeben.
Das Portal prueft alles noch einmal selbst (nie der Instanz vertrauen).
"""
import hashlib
import hmac
import io
import re
import unicodedata

# Feste Branchenliste (Schluessel bleiben fest, Anzeige auf Englisch). Erweitern = neuer Schluessel am Ende.
SECTORS = {
    "software": "Software & IT",
    "web": "Web design & online shops",
    "marketing": "Marketing & social media",
    "writing": "Writing & translation",
    "media": "Graphics & video",
    "consulting": "Consulting & research",
    "service": "Customer service",
    "education": "Education & courses",
    "engineering": "Engineering & planning",
    "other": "Other",
}

LANGS = {"en": "English", "de": "German", "tr": "Turkish", "fr": "French", "es": "Spanish", "it": "Italian",
         "nl": "Dutch", "pl": "Polish", "sr": "Serbian", "bs": "Bosnian", "hr": "Croatian", "ar": "Arabic"}

MAX = {"name": 80, "about": 300, "service": 60, "services": 8, "city": 60, "sectors": 2, "langs": 6}
PAGE = 50                  # Eintraege je Seite im Portal
LOGO_MAX = 2 * 1024 * 1024  # wie das Firmenlogo in der Instanz
LOGO_PX = 256               # Logo wird im Portal auf hoechstens 256 x 256 neu gerechnet
FIRMS_MAX = 1000            # Obergrenze je Meldung (Schutz), die echte Grenze ist der Tarif

_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean_text(v, limit, oneline=True):
    """Text ohne Steuer- und unsichtbare Formatzeichen (z. B. Richtungswechsel), Leerraum zusammengefasst, gekuerzt.
    HTML wird NICHT entfernt, sondern spaeter beim Anzeigen maskiert: so bleibt '<' als Zeichen sichtbar und kann nie Code werden."""
    s = unicodedata.normalize("NFC", str(v or ""))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Cf")  # Formatzeichen (RLO, ZWJ, ...) raus
    s = _CTRL.sub(" ", s.replace("\r\n", "\n"))
    if oneline:
        s = re.sub(r"\s+", " ", s)
    else:
        s = re.sub(r"[ \t]+", " ", s)
        s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()[:limit]


def clean_profile(d):
    """Profil aus Formular/Meldung. Gibt (profil, fehler) zurueck; fehler = Liste lesbarer Gruende (englisch, fuer die Oberflaeche)."""
    d = d if isinstance(d, dict) else {}
    out = {
        "on": bool(d.get("on")),
        "name": clean_text(d.get("name"), MAX["name"]),
        "about": clean_text(d.get("about"), MAX["about"], oneline=False),
        "sectors": [], "services": [], "langs": [],
        "country": "", "city": clean_text(d.get("city"), MAX["city"]),
        "show_logo": bool(d.get("show_logo")), "show_website": bool(d.get("show_website")),
    }
    for s in d.get("sectors") or []:
        if s in SECTORS and s not in out["sectors"] and len(out["sectors"]) < MAX["sectors"]:
            out["sectors"].append(s)
    for s in d.get("services") or []:
        t = clean_text(s, MAX["service"])
        if t and t.lower() not in (x.lower() for x in out["services"]) and len(out["services"]) < MAX["services"]:
            out["services"].append(t)
    for s in d.get("langs") or []:
        if s in LANGS and s not in out["langs"] and len(out["langs"]) < MAX["langs"]:
            out["langs"].append(s)
    c = str(d.get("country") or "").strip().upper()
    out["country"] = c if re.fullmatch(r"[A-Z]{2}", c) else ""
    err = []
    if out["on"]:
        if not out["name"]:
            err.append("company name")
        if not out["sectors"]:
            err.append("at least one industry")
        if not out["about"]:
            err.append("short description")
        if not out["services"]:
            err.append("at least one service")
        if not out["langs"]:
            err.append("at least one language")
        if not out["country"]:
            err.append("country")
    return out, err


def clean_website(url):
    """Nur https-Adressen ohne Zugangsdaten und ohne Port, sonst ''. (Ob der Host oeffentlich ist, prueft der Aufrufer.)"""
    u = str(url or "").strip()
    m = re.fullmatch(r"https://([a-z0-9.-]{1,253})(/[A-Za-z0-9._~/-]{0,200})?", u)
    if not m or ".." in m.group(1) or "." not in m.group(1):
        return ""
    return u


def named_host_url(url):
    """Adresse nur zeigen, wenn sie einen echten Namen hat (Wunsch ABI 2026-12-04: keine IP-Adressen sichtbar).
    Gibt die Adresse ohne Schraegstrich am Ende zurueck oder '' bei IP, localhost, internen Namen, Port oder Zugangsdaten."""
    m = re.fullmatch(r"https?://([^/?#]+)(/[^?#]*)?", str(url or "").strip())
    if not m:
        return ""
    host = m.group(1).lower()
    if "@" in host or ":" in host or "[" in host:  # Zugangsdaten, Port oder IPv6
        return ""
    if re.fullmatch(r"[0-9.]+", host) or "." not in host or host.endswith((".local", ".internal", ".lan", ".localhost")):
        return ""
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", host):
        return ""
    return str(url).strip().rstrip("/")


def listing_token(inst_key):
    """Token, mit dem eine Instanz ihre Verzeichnis-Eintraege beim Portal meldet. Eigener Zweck (nicht design/mail)."""
    return hmac.new(str(inst_key).encode(), b"listing-v1", hashlib.sha256).hexdigest()


def logo_png(data):
    """Logo aus der Instanz pruefen und als frisches PNG neu rechnen (Metadaten, Anhaenge und versteckte Inhalte fallen weg).
    Nur PNG/JPEG/WebP nach den ersten Bytes, kein SVG. Gibt PNG-Bytes oder None."""
    if not data or len(data) > LOGO_MAX:
        return None
    if not (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")):
        return None
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = 25_000_000  # Schutz gegen Pixelbomben
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("PNG", "JPEG", "WEBP"):
                return None
            im.load()
            im = im.convert("RGBA")
            im.thumbnail((LOGO_PX, LOGO_PX))
            buf = io.BytesIO()
            im.save(buf, "PNG")
            return buf.getvalue()
    except Exception:
        return None


def matches(entry, q="", sector="", lang="", country=""):
    """Filter fuer die Verzeichnisseite (Suche in Name, Beschreibung, Leistungen; ohne Gross/Klein)."""
    if sector and sector not in entry["sectors"]:
        return False
    if lang and lang not in entry["langs"]:
        return False
    if country and entry["country"] != country:
        return False
    if q:
        hay = " ".join([entry["name"], entry["about"], entry["city"]] + entry["services"]).lower()
        return all(w in hay for w in q.lower().split())
    return True
