"""Stripe fuer das Portal (Wunsch ABI 2026-11-12, Schritt 6): Abo per Checkout, Kundenportal, Webhook-Pruefung.
Nur die offizielle Stripe-API per HTTPS (Quelle: docs.stripe.com, abgerufen 2026-11-13): POST /v1/checkout/sessions (mode=subscription, Antwort-Feld `url`),
POST /v1/billing_portal/sessions (Antwort-Feld `url`), Webhook-Kopf `Stripe-Signature: t=<Zeit>,v1=<Signatur>`, Signatur = HMAC-SHA256 ueber "<t>.<roher Text>"
mit dem whsec_-Schluessel, Toleranz 5 Minuten. Reine Hilfen ohne Flask, ohne Datenbank."""
import hashlib
import hmac
import json
import re
import time

import requests

API = "https://api.stripe.com"
TOLERANCE = 300


class StripeError(Exception):
    pass


def valid_key(k):
    return bool(re.fullmatch(r"(sk|rk)_(test|live)_[A-Za-z0-9]{10,200}", (k or "").strip()))


def valid_secret(s):
    return bool(re.fullmatch(r"whsec_[A-Za-z0-9+/=_-]{10,200}", (s or "").strip()))


def valid_price(p):
    return bool(re.fullmatch(r"price_[A-Za-z0-9]{6,100}", (p or "").strip()))


def mode_of(key):
    return "live" if (key or "").startswith(("sk_live", "rk_live")) else "test"


def verify(payload, header, secret, now=None, tolerance=TOLERANCE):
    """Webhook pruefen: payload = ROHE Bytes, header = Stripe-Signature. -> geparstes Ereignis (dict) oder StripeError."""
    if not secret or not header:
        raise StripeError("missing signature")
    parts = {}
    for item in header.split(","):
        k, _, v = item.strip().partition("=")
        parts.setdefault(k, []).append(v)
    try:
        t = int(parts.get("t", [""])[0])
    except ValueError:
        raise StripeError("bad timestamp")
    if abs((time.time() if now is None else now) - t) > tolerance:
        raise StripeError("timestamp outside the tolerance")
    want = hmac.new(secret.encode(), str(t).encode() + b"." + payload, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(want, s) for s in parts.get("v1", [])):  # v0 und andere Eintraege zaehlen nicht
        raise StripeError("signature does not match")
    try:
        ev = json.loads(payload)
    except ValueError:
        raise StripeError("bad payload")
    if not isinstance(ev, dict) or "type" not in ev or "id" not in ev:
        raise StripeError("bad payload")
    return ev


def _post(key, path, data, idem=None):
    h = {"Authorization": "Bearer " + key}
    if idem:
        h["Idempotency-Key"] = idem
    try:
        r = requests.post(API + path, data=data, headers=h, timeout=30)
    except requests.RequestException as e:
        raise StripeError(f"Stripe is not reachable ({e.__class__.__name__}).")
    try:
        j = r.json()
    except ValueError:
        raise StripeError(f"Stripe answered {r.status_code}.")
    if r.status_code >= 400:
        raise StripeError((j.get("error") or {}).get("message", f"Stripe answered {r.status_code}.")[:200])
    return j


def checkout(key, price, customer_id, email, plan, success_url, cancel_url, stripe_customer=""):
    """Abo-Kasse. client_reference_id = Kundennummer im Portal, metadata.plan = gewaehlte Stufe."""
    d = {"mode": "subscription", "line_items[0][price]": price, "line_items[0][quantity]": "1", "success_url": success_url, "cancel_url": cancel_url,
         "client_reference_id": str(customer_id), "metadata[plan]": plan, "metadata[customer_id]": str(customer_id),
         "subscription_data[metadata][customer_id]": str(customer_id), "subscription_data[metadata][plan]": plan}
    if stripe_customer:
        d["customer"] = stripe_customer
    else:
        d["customer_email"] = email
    s = _post(key, "/v1/checkout/sessions", d)
    if not s.get("url"):
        raise StripeError("Stripe returned no checkout address.")
    return s["url"]


def portal(key, stripe_customer, return_url):
    s = _post(key, "/v1/billing_portal/sessions", {"customer": stripe_customer, "return_url": return_url})
    if not s.get("url"):
        raise StripeError("Stripe returned no portal address.")
    return s["url"]


def checkout_once(key, name, amount_cents, customer_id, design_id, success_url, cancel_url, email=""):
    """Einmalzahlung fuer ein Design (mode=payment, Preis direkt per price_data, EUR). metadata traegt Kunde und Design fuer den Webhook."""
    d = {"mode": "payment", "line_items[0][quantity]": "1", "line_items[0][price_data][currency]": "eur",
         "line_items[0][price_data][unit_amount]": str(int(amount_cents)), "line_items[0][price_data][product_data][name]": name[:100],
         "success_url": success_url, "cancel_url": cancel_url, "client_reference_id": str(customer_id),
         "metadata[design_id]": str(design_id), "metadata[customer_id]": str(customer_id), "metadata[kind]": "design"}
    if email:
        d["customer_email"] = email
    s = _post(key, "/v1/checkout/sessions", d)
    if not s.get("url"):
        raise StripeError("Stripe returned no checkout address.")
    return s["url"]
