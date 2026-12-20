# -*- coding: utf-8 -*-
"""USt-Nummern wie bei Shopify, angepasst an Hyperstead (Wunsch ABI 2026-11-12, Doku docs/steuern.md).

Zwei Stellen, wie bei Shopify:
1. Rechnungsprofil der Instanz (Abo des Kunden): in Europa Pflichtwahl "USt-IdNr. eintragen" oder "habe keine";
   EU-Nummern prueft VIES (pending -> verified/invalid), Tuerkei: 10-stellige Vergi Kimlik Numarasi (Pruefziffer).
2. Steuer-Registrierungen je Firma (Land + Art + Nummer). Regel wie Shopify ("only collect VAT in countries covered by
   the applicable registrations"): Agenten weisen Umsatzsteuer nur fuer Laender mit Registrierung aus.
Steuern anmelden und abfuehren bleibt Sache des Kunden.
"""
import re
import time

import requests

# Mitgliedstaaten im VIES (Stand 2026-11-12 laut /rest-api/check-status), Griechenland = EL, Nordirland = XI
VIES = ("AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "EL", "ES", "FI", "FR", "HR", "HU", "IE", "IT", "LT", "LU", "LV", "MT",
        "NL", "PL", "PT", "RO", "SE", "SI", "SK", "XI")
VIES_URL = "https://ec.europa.eu/taxation_customs/vies/rest-api/ms/{cc}/vat/{num}"
VIES_TIMEOUT = 10
# Laender, die in der Auswahl stehen (ISO-Code -> Name). GR wird fuer VIES zu EL.
COUNTRIES = {"AT": "Austria", "BE": "Belgium", "BG": "Bulgaria", "HR": "Croatia", "CY": "Cyprus", "CZ": "Czechia", "DK": "Denmark",
             "EE": "Estonia", "FI": "Finland", "FR": "France", "DE": "Germany", "GR": "Greece", "HU": "Hungary", "IE": "Ireland",
             "IT": "Italy", "LV": "Latvia", "LT": "Lithuania", "LU": "Luxembourg", "MT": "Malta", "NL": "Netherlands", "PL": "Poland",
             "PT": "Portugal", "RO": "Romania", "SK": "Slovakia", "SI": "Slovenia", "ES": "Spain", "SE": "Sweden", "XI": "Northern Ireland",
             "TR": "Türkiye", "CH": "Switzerland", "GB": "United Kingdom", "BA": "Bosnia and Herzegovina", "RS": "Serbia",
             "ME": "Montenegro", "MK": "North Macedonia", "AL": "Albania", "NO": "Norway", "US": "United States", "OTHER": "Other country"}
EUROPE = set(COUNTRIES) - {"US", "OTHER"}
KINDS = {"local": "VAT registration in this country", "oss": "EU One-Stop-Shop (OSS)", "micro": "Small business (home country only)",
         "vkn": "Türkiye: Vergi Kimlik Numarası", "other": "Other tax number"}


def vies_code(cc):
    cc = str(cc or "").upper()
    return "EL" if cc == "GR" else cc


def clean_number(cc, num):
    """Leerzeichen/Punkte/Striche weg, Laenderpraefix weg ('DE 123 456 789' -> '123456789')."""
    n = re.sub(r"[\s.\-/]", "", str(num or "")).upper()
    for p in {str(cc or "").upper(), vies_code(cc)}:
        if p and n.startswith(p) and len(n) > len(p) + 1:
            n = n[len(p):]
    return n[:20]


def vkn_ok(num):
    """Tuerkische Vergi Kimlik Numarasi (10 Ziffern) mit Pruefziffer."""
    if not re.fullmatch(r"\d{10}", str(num or "")):
        return False
    d = [int(c) for c in num]
    total = 0
    for i in range(9):
        m = (d[i] + 9 - i) % 10
        total += 9 if m == 9 else (m * 2 ** (9 - i)) % 9
    return (10 - total % 10) % 10 == d[9]


def format_ok(cc, num):
    cc = str(cc or "").upper()
    if not num:
        return False
    if cc == "TR":
        return vkn_ok(num)
    if cc == "CH":
        return bool(re.fullmatch(r"(CHE)?\d{9}(MWST|TVA|IVA)?", num))
    if cc == "GB":
        return bool(re.fullmatch(r"(\d{9}|\d{12}|GD\d{3}|HA\d{3})", num))
    if vies_code(cc) in VIES:
        return bool(re.fullmatch(r"[0-9A-Z+*]{2,13}", num))
    return 2 <= len(num) <= 20


def vies_check(cc, num, timeout=VIES_TIMEOUT):
    """Fragt VIES. Ergebnis {'status': verified|invalid|pending, 'name', 'note'}. Faellt der Dienst aus: pending (spaeter erneut)."""
    code = vies_code(cc)
    if code not in VIES:
        return {"status": "format_ok" if format_ok(cc, num) else "invalid", "name": "", "note": "not an EU number, format checked only"}
    try:
        r = requests.get(VIES_URL.format(cc=code, num=num), timeout=timeout, allow_redirects=False,
                         headers={"Accept": "application/json", "User-Agent": "Hyperstead"})
        d = r.json() if r.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        return {"status": "pending", "name": "", "note": "VIES not reachable, checked again later"}
    err = str(d.get("userError") or "")
    if d.get("isValid") is True:
        name = str(d.get("name") or "")
        return {"status": "verified", "name": "" if name.strip("- ") == "" else name[:200], "note": ""}
    if d.get("isValid") is False and err in ("INVALID", "INVALID_INPUT", ""):
        return {"status": "invalid", "name": "", "note": "VIES says this number is not valid"}
    return {"status": "pending", "name": "", "note": f"VIES busy ({err or r.status_code}), checked again later"}


def check(cc, num, use_vies=True):
    """Pruefung je Land: EU per VIES, TR per Pruefziffer, sonst Format."""
    num = clean_number(cc, num)
    if not num:
        return {"number": "", "status": "", "name": "", "note": "", "checked": 0}
    if not format_ok(cc, num):
        res = {"status": "invalid", "name": "", "note": "wrong format for this country"}
    elif vies_code(cc) in VIES and use_vies:
        res = vies_check(cc, num)
    else:
        res = {"status": "verified" if str(cc).upper() == "TR" else "format_ok", "name": "",
               "note": "check digit correct" if str(cc).upper() == "TR" else "format checked"}
    return {"number": num, "checked": int(time.time()), **res}


def display(cc, num):
    """So steht die Nummer im Impressum/auf Angeboten: EU mit Laenderpraefix (EL fuer Griechenland)."""
    cc = str(cc or "").upper()
    if not num:
        return ""
    if vies_code(cc) in VIES or cc == "GB":
        return vies_code(cc) + num
    if cc == "CH":
        return num if num.startswith("CHE") else "CHE" + num
    return num


# ------------------------------------------------------------------ Rechnungsprofil (Abo des Kunden)
PROFILE_DEFAULT = {"country": "", "company": "", "address": "", "vat_choice": "", "vat_number": "", "vat_status": "", "vat_name": "",
                   "vat_note": "", "vat_checked": 0}


def clean_profile(d, old=None, use_vies=True):
    old = {**PROFILE_DEFAULT, **(old or {})}
    d = d or {}
    out = dict(old)
    cc = str(d.get("country", old["country"]) or "").upper()
    out["country"] = cc if cc in COUNTRIES else ""
    out["company"] = str(d.get("company", old["company"]) or "").strip()[:200]
    out["address"] = str(d.get("address", old["address"]) or "").replace("\r", "").strip()[:500]
    choice = d.get("vat_choice", old["vat_choice"])
    out["vat_choice"] = choice if choice in ("has", "none") else ""
    if out["vat_choice"] == "has":
        num = clean_number(out["country"], d.get("vat_number", old["vat_number"]))
        if num != old["vat_number"] or out["country"] != old["country"] or d.get("recheck") or old["vat_status"] in ("", "pending"):
            res = check(out["country"], num, use_vies)
            out.update(vat_number=res["number"], vat_status=res["status"], vat_name=res["name"], vat_note=res["note"], vat_checked=res["checked"])
    else:
        out.update(vat_number="", vat_status="", vat_name="", vat_note="", vat_checked=0)
    return out


def profile_missing(p):
    """Was fuer ein vollstaendiges Profil fehlt (wie Shopify: in Europa Nummer ODER 'habe keine')."""
    p = {**PROFILE_DEFAULT, **(p or {})}
    miss = [k for k in ("country", "company", "address") if not p[k]]
    if p["country"] in EUROPE and not p["vat_choice"]:
        miss.append("vat_choice")
    if p["vat_choice"] == "has" and p["vat_status"] in ("", "invalid"):
        miss.append("vat_number")
    return miss


# ------------------------------------------------------------------ Steuer-Registrierungen je Firma
MAX_REGS = 40


def clean_regs(items, old=None, use_vies=True):
    """Liste [{country, kind, number}] pruefen. Unveraenderte, schon gepruefte Eintraege werden nicht neu abgefragt."""
    prev = {(r.get("country"), r.get("kind"), r.get("number")): r for r in (old or [])}
    out, seen = [], set()
    for it in (items or [])[:MAX_REGS]:
        cc = str((it or {}).get("country") or "").upper()
        kind = str((it or {}).get("kind") or "local")
        if cc not in COUNTRIES or kind not in KINDS:
            continue
        if kind == "vkn":
            cc = "TR"
        num = clean_number(cc, it.get("number"))
        key = (cc, kind, num)
        if not num or key in seen:
            continue
        seen.add(key)
        p = prev.get(key)
        if p and p.get("status") in ("verified", "format_ok", "invalid") and not it.get("recheck"):
            out.append(p)
            continue
        res = check(cc, num, use_vies)
        out.append({"country": cc, "kind": kind, "number": num, "status": res["status"], "name": res["name"], "note": res["note"],
                    "checked": res["checked"]})
    return out


def label(r):
    return f"{COUNTRIES.get(r['country'], r['country'])}: {display(r['country'], r['number'])} ({KINDS.get(r['kind'], r['kind'])}, {r.get('status') or 'unchecked'})"


def prompt_block(cfg):
    """Regeln fuer Agenten (Angebote, Rechnungsentwuerfe, Shop-Texte). Keine Nummern erfinden."""
    regs = [r for r in (cfg or {}).get("regs", []) if r.get("status") != "invalid"]
    if not regs and not (cfg or {}).get("none"):
        return ("TAXES: the owner has not entered any tax registration yet. In offers and invoice drafts do not add VAT and do not invent a "
                "tax number; add the note 'VAT to be confirmed by the owner'.")
    if not regs:
        return ("TAXES: this company has NO VAT registration (owner's choice). Offers and invoice drafts show prices without VAT and "
                "never a tax number. If a small-business rule applies, the owner adds the legal note personally.")
    lines = "\n".join("- " + label(r) for r in regs)
    oss = any(r["kind"] == "oss" for r in regs)
    return ("TAXES (registrations of this company, entered by the owner):\n" + lines + "\n"
            "Rule: show VAT only for customers in countries covered by these registrations"
            + (" (the OSS registration covers sales to private customers in all EU countries)" if oss else "") +
            "; for all other countries show prices without VAT and the note 'no VAT charged'. Business customers in other EU countries "
            "with a valid VAT ID: reverse charge note instead of VAT. Use only the numbers listed here, never invent one. "
            "Filing and paying the tax is the owner's job; if a case is unclear, say so in your report.")
