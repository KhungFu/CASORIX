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
    "Your own website and domain",
    "Your data stays in your own, separate instance",
]
EXTRAS = {
    "starter": ["1 design included, change against a fee"],
    "business": ["Designs from the design shop"],
    "pro": ["Full performance of a dedicated server", "Designs from the design shop"],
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
