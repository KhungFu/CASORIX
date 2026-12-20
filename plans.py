"""Abo-Stufen der Plattform (Wunsch ABI 2026-11-12). Reine Daten. Preise sind PLATZHALTER, ABI feilt spaeter daran.
Alle Stufen bekommen alle Agenten und das Drucken; der Unterschied ist die Zahl der Firmen und ob der Server geteilt wird."""

TRIAL_KEY = "trial"
PLANS = [
    {"key": "trial", "name": "Trial", "price": 0, "firms": 1, "dedicated": False, "paid": False,
     "tagline": "30 days free to try everything", "cta": "Start free trial"},
    {"key": "starter", "name": "Starter", "price": 19, "firms": 1, "dedicated": False, "paid": True,
     "tagline": "For one company, with one design included", "cta": "Choose Starter"},
    {"key": "business", "name": "Business", "price": 49, "firms": 5, "dedicated": False, "paid": True,
     "tagline": "Run up to five companies side by side", "cta": "Choose Business", "highlight": True},
    {"key": "pro", "name": "Pro", "price": 249, "firms": 0, "dedicated": True, "paid": True, "from": True,
     "tagline": "Your own dedicated server, unlimited companies", "cta": "Choose Pro"},
]
COMMON = [
    "All AI agents and roles",
    "Printing to office printers (IPP, CUPS, e-mail)",
    "Your own API keys, stored encrypted",
    "Your data stays in your own, separate instance",
]
EXTRAS = {
    "starter": ["Your own website and domain", "1 design included, change against a fee"],
    "business": ["Your own website and domain", "Designs from the design shop"],
    "pro": ["Your own website and domain", "Designs from the design shop", "Full performance of a dedicated server"],
}
SHARED_NOTE = "Starter and Business share a server with other customers. Pro runs on its own server with full performance."
FEATURES = [
    ("A team of AI agents", "Build a company with a CEO and departments. Every agent works with the AI you choose."),
    ("Your own instance", "Each customer gets a separate instance with its own data. Nothing is mixed with other customers."),
    ("Bring your own keys", "You enter your own API keys. Platform fee and AI usage stay separate and transparent."),
    ("Work like a real office", "Print, send and read e-mail, publish your website on your own domain."),
]


def by_key(k):
    for p in PLANS:
        if p["key"] == k:
            return p
    return None


def firms_label(p):
    return "Unlimited companies" if p["firms"] == 0 else f"{p['firms']} company" if p["firms"] == 1 else f"{p['firms']} companies"


def firm_limit(k):
    """Maximale Zahl Firmen (0 = unbegrenzt). Unbekannte Stufe -> wie Test."""
    p = by_key(k) or by_key(TRIAL_KEY)
    return p["firms"]


def price_label(p):
    if not p["paid"]:
        return "Free"
    return ("from " if p.get("from") else "") + f"{p['price']} €"


# ---------- Baukasten (Wunsch ABI 2026-11-13): Betreiber stellt Stufen, Preise und Texte im Betreiberbereich ein und veroeffentlicht ----------
import copy

PRICE_NOTE = ""   # z. B. "Prices include VAT." (frei vom Betreiber)
FEE_PCT = 30      # Vermittlungsgebuehr Design-Shop in Prozent (Platzhalter, einstellbar)
_DEFAULTS = {"plans": copy.deepcopy(PLANS), "common": list(COMMON), "extras": copy.deepcopy(EXTRAS), "shared_note": SHARED_NOTE,
             "price_note": PRICE_NOTE, "fee_pct": FEE_PCT}


class ConfigError(Exception):
    pass


def _text(v, n, what, required=False):
    v = " ".join(str(v if v is not None else "").split())
    if required and not v:
        raise ConfigError(f"{what} must not be empty.")
    if len(v) > n:
        raise ConfigError(f"{what} is too long (at most {n} characters).")
    return v


def _int(v, lo, hi, what):
    try:
        i = int(str(v).strip())
    except ValueError:
        raise ConfigError(f"{what} must be a whole number.")
    if not lo <= i <= hi:
        raise ConfigError(f"{what} must be between {lo} and {hi}.")
    return i


def _lines(v, n_lines, n, what):
    raw = v if isinstance(v, list) else str(v or "").splitlines()
    out = [_text(x, n, what) for x in raw if str(x).strip()]
    if len(out) > n_lines:
        raise ConfigError(f"{what}: at most {n_lines} lines.")
    return out


def defaults():
    d = _DEFAULTS
    return {"plans": {p["key"]: {k: p[k] for k in ("name", "price", "firms", "tagline", "cta")} for p in d["plans"]}, "common": list(d["common"]),
            "extras": copy.deepcopy(d["extras"]), "shared_note": d["shared_note"], "price_note": d["price_note"], "fee_pct": d["fee_pct"]}


def current():
    """Aktuell gueltige (bearbeitbare) Werte."""
    return {"plans": {p["key"]: {k: p[k] for k in ("name", "price", "firms", "tagline", "cta")} for p in PLANS},
            "common": list(COMMON), "extras": copy.deepcopy(EXTRAS), "shared_note": SHARED_NOTE, "price_note": PRICE_NOTE, "fee_pct": FEE_PCT}


def normalize(raw):
    """Eingabe (Formular/JSON) -> gepruefte Werte. Aufbau (Schluessel, bezahlt, dediziert) bleibt fest, nur Texte und Zahlen sind einstellbar."""
    raw = raw or {}
    base = current()
    out = {"plans": {}, "extras": {}}
    for p in PLANS:
        k, r = p["key"], (raw.get("plans") or {}).get(p["key"], {})
        b = base["plans"][k]
        out["plans"][k] = {
            "name": _text(r.get("name", b["name"]), 30, f"Name of {k}", True),
            "price": _int(r.get("price", b["price"]), 0, 100000, f"Price of {k}") if p["paid"] else 0,
            "firms": _int(r.get("firms", b["firms"]), 0, 1000, f"Companies of {k} (0 = unlimited)"),
            "tagline": _text(r.get("tagline", b["tagline"]), 120, f"Tagline of {k}"),
            "cta": _text(r.get("cta", b["cta"]), 40, f"Button of {k}", True)}
        out["extras"][k] = _lines(raw.get("extras", {}).get(k, base["extras"].get(k, [])), 8, 100, f"Extras of {k}")
    out["common"] = _lines(raw.get("common", base["common"]), 12, 100, "Included in every plan")
    out["shared_note"] = _text(raw.get("shared_note", base["shared_note"]), 300, "Server note")
    out["price_note"] = _text(raw.get("price_note", base["price_note"]), 300, "Price note")
    out["fee_pct"] = _int(raw.get("fee_pct", base["fee_pct"]), 0, 100, "Fee")
    return out


def apply(cfg):
    """Gepruefte Werte uebernehmen (Plan-Dicts bleiben dieselben Objekte)."""
    global SHARED_NOTE, PRICE_NOTE, FEE_PCT
    cfg = normalize(cfg)
    for p in PLANS:
        p.update(cfg["plans"][p["key"]])
    COMMON[:] = cfg["common"]
    EXTRAS.clear()
    EXTRAS.update({k: v for k, v in cfg["extras"].items() if v})
    SHARED_NOTE, PRICE_NOTE, FEE_PCT = cfg["shared_note"], cfg["price_note"], cfg["fee_pct"]
    return cfg
