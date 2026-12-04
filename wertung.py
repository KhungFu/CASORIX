"""Hyperstead: Monatswertung des Firmenverzeichnisses (Paket F3, Entwurf docs/punkte-rangliste-entwurf.md Abschnitt 4).

Reine Rechnung, ohne Datenbank: Instanz und Portal benutzen sie. Die Instanz zaehlt nur Rohzahlen, das Portal prueft sie
(Grenzen) und rechnet den Wert selbst. Nach aussen wird NUR der Platz gezeigt, nie die Zahl.
"""
import calendar
import math
import time

# Gewichte aus dem Entwurf (4.1). Fehlt ein Teil (noch keine Bewertungen/Anfragen), wird er auf die anderen verteilt.
WEIGHTS = {"customer": 0.40, "clean": 0.25, "reliable": 0.15, "reaction": 0.10, "activity": 0.10}
LABELS = {"customer": "Customer rating (after orders through the platform)", "clean": "Work accepted without rework",
          "reliable": "Reliability (assignments that did not fail)", "reaction": "Response to requests within 48 hours",
          "activity": "Activity (accepted assignments, full at 20 per month)"}
MIN_ACCEPTED = 3        # weniger abgenommene Auftraege im Monat = "noch nicht gewertet"
ACTIVITY_FULL = 20      # Aktivitaet voll ab 20 abgenommenen Auftraegen
PER_DAY = 10            # hoechstens 10 gezaehlte Auftraege je Tag (Schutz gegen Massenauftraege)
DEDUP_DAYS = 7          # gleicher Auftragstitel innerhalb von 7 Tagen zaehlt einmal
FREEZE_GRACE = 86400    # Plaetze eines Monats werden 24 h nach Monatsende festgeschrieben (letzte Meldungen der Instanzen)
REACTION_HOURS = 48


def month_key(ts=None):
    return time.strftime("%Y-%m", time.gmtime(time.time() if ts is None else ts))


def month_start(key):
    y, m = (int(x) for x in key.split("-"))
    return calendar.timegm((y, m, 1, 0, 0, 0))


def month_end(key):
    y, m = (int(x) for x in key.split("-"))
    return calendar.timegm((y + (m == 12), m % 12 + 1, 1, 0, 0, 0))


def prev_month(key):
    y, m = (int(x) for x in key.split("-"))
    return f"{y - (m == 1):04d}-{(m - 2) % 12 + 1:02d}"


def valid_month(key):
    try:
        y, m = (int(x) for x in str(key).split("-"))
        return 2020 <= y <= 2100 and 1 <= m <= 12 and str(key) == f"{y:04d}-{m:02d}"
    except ValueError:
        return False


def count_month(closed, reworked, failed, key):
    """Instanz: Rohzahlen eines Monats. closed = [(ts, task_id, title)] abgenommener oberster Auftraege mit echter KI,
    reworked = Menge der task_ids mit Nacharbeit, failed = [(ts, task_id)] gescheiterter oberster Auftraege."""
    a, b = month_start(key), month_end(key)
    counted, last_title, per_day = [], {}, {}
    for ts, tid, title in sorted(c for c in closed if a <= c[0] < b):
        t = (title or "").strip().lower()
        if t and t in last_title and ts - last_title[t] < DEDUP_DAYS * 86400:
            continue
        day = int(ts // 86400)
        if per_day.get(day, 0) >= PER_DAY:
            continue
        per_day[day] = per_day.get(day, 0) + 1
        last_title[t] = ts
        counted.append(tid)
    fails = {tid for ts, tid in failed if a <= ts < b}
    return {"accepted": len(counted), "clean": sum(1 for t in counted if t not in reworked), "failed": len(fails)}


def clean_stats(d, key):
    """Portal: Rohzahlen pruefen und begrenzen (nie der Instanz vertrauen)."""
    d = d if isinstance(d, dict) else {}
    days = (month_end(key) - month_start(key)) // 86400

    def num(k, top):
        try:
            return max(0, min(top, int(d.get(k) or 0)))
        except (TypeError, ValueError):
            return 0
    acc = num("accepted", PER_DAY * days)
    return {"accepted": acc, "clean": min(acc, num("clean", acc)), "failed": num("failed", 100000)}


def parts(stats, reaction=None, rating=None):
    """Teilwerte 0..1 je Kriterium; None = (noch) nicht vorhanden."""
    acc, clean, failed = stats["accepted"], stats["clean"], stats["failed"]
    return {"customer": None if rating is None else max(0.0, min(1.0, (rating - 1) / 4)),
            "clean": clean / acc if acc else 0.0,
            "reliable": 1 - failed / (acc + failed) if (acc + failed) else 0.0,
            "reaction": reaction,
            "activity": min(1.0, math.log1p(acc) / math.log1p(ACTIVITY_FULL))}


def score(stats, reaction=None, rating=None):
    """Wert 0..1 (nur intern). Fehlende Teile werden anteilig auf die vorhandenen verteilt."""
    p = parts(stats, reaction, rating)
    have = {k: w for k, w in WEIGHTS.items() if p[k] is not None}
    tot = sum(have.values())
    return sum(p[k] * w for k, w in have.items()) / tot if tot else 0.0


def reaction_share(reqs, now=None):
    """Anteil der Anfragen, die innerhalb von 48 h beantwortet, weitergeleitet oder abgelehnt wurden.
    reqs = [(created, answered)], answered 0 = noch offen. Offene, juengere als 48 h zaehlen noch nicht. None = keine Anfragen."""
    now = time.time() if now is None else now
    lim = REACTION_HOURS * 3600
    due = [(c, a) for c, a in reqs if (a and a > 0) or now - c >= lim]
    if not due:
        return None
    return sum(1 for c, a in due if a and a - c <= lim) / len(due)


def rank(entries):
    """entries = [{key, stats, reaction, rating, n_ratings, created, sectors}] -> gleiche Liste mit place (gesamt, nur gewertete) und
    sector_places {branche: platz}. Nicht gewertet (unter MIN_ACCEPTED) = place None, stehen am Ende. Gleichstand: mehr Bewertungen, dann frueher eingetragen."""
    for x in entries:
        x["rated"] = x["stats"]["accepted"] >= MIN_ACCEPTED
        x["score"] = score(x["stats"], x.get("reaction"), x.get("rating")) if x["rated"] else 0.0
    idx = {id(x): i for i, x in enumerate(entries)}  # nicht gewertete behalten die uebergebene Reihenfolge
    order = sorted(entries, key=lambda x: (0, -round(x["score"], 9), -(x.get("n_ratings") or 0), x.get("created") or 0, 0) if x["rated"]
                   else (1, 0, 0, 0, idx[id(x)]))
    n = 0
    for x in order:
        x["place"] = (n := n + 1) if x["rated"] else None
        x["sector_places"] = {}
    for s in {s for x in order for s in x.get("sectors", [])}:
        k = 0
        for x in order:
            if x["rated"] and s in x.get("sectors", []):
                k += 1
                x["sector_places"][s] = k
    return order


MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}


def tally(places):
    """Bilanz aus festgeschriebenen Monatsplaetzen (gesamt): wie oft 1./2./3., wie oft Top 10, bester Platz."""
    p = [x for x in places if x]
    return {"gold": p.count(1), "silver": p.count(2), "bronze": p.count(3), "top10": sum(1 for x in p if x <= 10),
            "best": min(p) if p else None, "months": len(p)}
