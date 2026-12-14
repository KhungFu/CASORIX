#!/usr/bin/env python3
"""Erzeugt design-shop/catalog/ottoman-city.json (Wunsch ABI 2026-12-07: prachtvolle osmanische Stadt statt einfacher Platzhalter).

Alles ist reines SVG aus der Positivliste von designs.clean_svg (keine Filter, keine Bilder, kein CSS). Die Plastizitaet kommt aus
Verlaeufen und einer festen Lichtrichtung (Licht von links oben: Vorderseiten hell, rechte Seiten dunkel, Daecher oben hell).
Aufruf:  python design-shop/generators/ottoman_city.py   (schreibt die JSON-Datei neu, gleiche Eingabe = gleiche Ausgabe)
"""
import json
import math
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "catalog" / "ottoman-city.json"

# Farben (Licht von links oben)
STONE = ("#f6eedf", "#e3d3b5", "#c2aa85", "#8f7756")       # hell, mittel, Schatten, dunkel
SAND = ("#efe0bf", "#d9c296", "#b89c6c")
LEAD = ("#d5dde4", "#9aa7b3", "#66737f", "#3f4952")         # Bleikuppeln
GOLD = ("#ffe08a", "#e2b33c", "#a87a18")
TERRA = ("#e58a5a", "#c9643a", "#9a4526", "#6e2e17")
WOOD = ("#d79a5c", "#b0703a", "#7f4a24")
PLASTER = ("#fbf6ec", "#efe3cd", "#d6c3a2")
RED = ("#d23a3f", "#a8232b", "#6f141a")
TURQ = ("#5cc8c0", "#2a9d96", "#1c6f6a")
IZNIK = ("#4f86d6", "#2a5fa8", "#1c3f74")
GREEN = ("#7fb35a", "#4f8a3a", "#2f5f28")
CYPRESS = ("#4f8a55", "#2c5a34", "#173823")
WATER = ("#6fb3c9", "#3b7f9e", "#21516b")
INK = "#3a2716"


class S:
    """Kleiner SVG-Baukasten: sammelt Verlaeufe und Elemente, gibt einen fertigen <svg>-Text zurueck."""

    def __init__(self, w, h, aspect=None):
        self.w, self.h, self.aspect = w, h, aspect
        self.defs, self.els, self._ids = [], [], {}

    # ---- Verlaeufe (pro Grafik eindeutige IDs, gleiche Farben = gleiche ID)
    def lin(self, stops, x1=0, y1=0, x2=1, y2=0):
        key = ("l", tuple(stops), x1, y1, x2, y2)
        if key not in self._ids:
            i = f"g{len(self._ids)}"
            self._ids[key] = i
            st = "".join(f'<stop offset="{o}" stop-color="{c}"{"" if op is None else f" stop-opacity=\"{op}\""}/>' for o, c, op in _stops(stops))
            self.defs.append(f'<linearGradient id="{i}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{st}</linearGradient>')
        return f"url(#{self._ids[key]})"

    def rad(self, stops, cx=.5, cy=.5, r=.5, fx=None, fy=None):
        key = ("r", tuple(stops), cx, cy, r, fx, fy)
        if key not in self._ids:
            i = f"g{len(self._ids)}"
            self._ids[key] = i
            st = "".join(f'<stop offset="{o}" stop-color="{c}"{"" if op is None else f" stop-opacity=\"{op}\""}/>' for o, c, op in _stops(stops))
            extra = (f' fx="{fx}"' if fx is not None else "") + (f' fy="{fy}"' if fy is not None else "")
            self.defs.append(f'<radialGradient id="{i}" cx="{cx}" cy="{cy}" r="{r}"{extra}>{st}</radialGradient>')
        return f"url(#{self._ids[key]})"

    def add(self, s):
        self.els.append(s)

    def svg(self):
        pa = f' preserveAspectRatio="{self.aspect}"' if self.aspect else ""
        d = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}"{pa}>'
                + d + "".join(self.els) + "</svg>")


def _stops(stops):
    for s in stops:
        if len(s) == 2:
            yield s[0], s[1], None
        else:
            yield s


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def pts(*p):
    return " ".join(f"{f(float(x))},{f(float(y))}" for x, y in p)


def poly(s, fill, *p, stroke=INK, sw=.8, op=None):
    o = f' opacity="{op}"' if op is not None else ""
    st = f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"' if stroke else ""
    s.add(f'<polygon points="{pts(*p)}" fill="{fill}"{st}{o}/>')


def path(s, d, fill, stroke=INK, sw=.8, op=None, extra=""):
    o = f' opacity="{op}"' if op is not None else ""
    st = f' stroke="{stroke}" stroke-width="{f(float(sw))}" stroke-linejoin="round" stroke-linecap="round"' if stroke else ""
    s.add(f'<path d="{d}" fill="{fill}"{st}{o}{extra}/>')


def shadow(s, cx, cy, rx, ry, op=.28):
    s.add(f'<ellipse cx="{f(float(cx))}" cy="{f(float(cy))}" rx="{f(float(rx))}" ry="{f(float(ry))}" fill="#1a0f05" opacity="{op}"/>')


# ---------------------------------------------------------------- Bauteile
DX, DY = .55, .38  # Tiefe nach rechts oben (Schraegansicht wie in Aufbauspielen)


def box(s, x, y, w, h, d, pal=STONE, stroke=INK, top=True):
    """Quader: x,y = vorne unten links. Vorderseite hell, rechte Seite dunkel, Oberseite am hellsten."""
    ox, oy = d * DX, d * DY
    poly(s, s.lin([(0, pal[1]), (1, pal[2])], 0, 0, 1, 0), (x + w, y), (x + w + ox, y - oy), (x + w + ox, y - h - oy), (x + w, y - h), stroke=stroke, sw=.7)
    poly(s, s.lin([(0, pal[0]), (1, pal[1])], 0, 0, 0, 1), (x, y), (x + w, y), (x + w, y - h), (x, y - h), stroke=stroke, sw=.7)
    if top:
        poly(s, pal[0], (x, y - h), (x + ox, y - h - oy), (x + w + ox, y - h - oy), (x + w, y - h), stroke=stroke, sw=.6)
    return ox, oy


def hip_roof(s, x, y, w, d, rh, pal=TERRA, over=2.0):
    """Walmdach auf einem Quader (x,y = vordere Traufkante links)."""
    ox, oy = d * DX, d * DY
    x0, x1 = x - over, x + w + over
    rx0, rx1 = x + w * .28 + ox * .5, x + w * .72 + ox * .5
    ry = y - rh - oy * .5
    poly(s, s.lin([(0, pal[1]), (1, pal[2])], 0, 0, 0, 1), (x1, y + .5), (x1 + ox, y - oy + .5), (rx1, ry), stroke=INK, sw=.7)
    poly(s, s.lin([(0, pal[0]), (.7, pal[1]), (1, pal[2])], 0, 0, 0, 1), (x0, y + .5), (x1, y + .5), (rx1, ry), (rx0, ry), stroke=INK, sw=.7)
    # Ziegelreihen
    n = max(2, int(rh / 3.2))
    for i in range(1, n):
        t = i / n
        ax, bx = x0 + (rx0 - x0) * t, x1 + (rx1 - x1) * t
        yy = y + .5 + (ry - y - .5) * t
        s.add(f'<line x1="{f(ax)}" y1="{f(yy)}" x2="{f(bx)}" y2="{f(yy)}" stroke="{pal[3]}" stroke-width=".45" opacity=".55"/>')
    s.add(f'<line x1="{f(rx0)}" y1="{f(ry)}" x2="{f(rx1)}" y2="{f(ry)}" stroke="{pal[3]}" stroke-width="1" stroke-linecap="round"/>')


def eaves(s, x, y, w, d, pal=WOOD):
    """Breiter Dachueberstand (Holzhaus)."""
    ox, oy = d * DX, d * DY
    poly(s, pal[2], (x - 3, y), (x + w + 3, y), (x + w + 3 + ox, y - oy), (x + w + 3 + ox, y - oy + 1.6), (x + w + 3, y + 1.6), (x - 3, y + 1.6), stroke=None)


def crescent(s, x, y, r):
    path(s, f"M{f(x)},{f(y - r)} A{f(r)},{f(r)} 0 1 0 {f(x)},{f(y + r)} A{f(r * .78)},{f(r * .86)} 0 1 1 {f(x)},{f(y - r)} Z",
         s.lin([(0, GOLD[0]), (1, GOLD[2])], 0, 0, 1, 1), stroke=GOLD[2], sw=.3)


def alem(s, x, y, h):
    """Bekroenung: goldene Stange mit Kugeln und Halbmond."""
    s.add(f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x)}" y2="{f(y - h)}" stroke="{GOLD[1]}" stroke-width="{f(max(.6, h * .09))}" stroke-linecap="round"/>')
    for k, rr in ((.3, .13), (.55, .1)):
        s.add(f'<circle cx="{f(x)}" cy="{f(y - h * k)}" r="{f(h * rr)}" fill="{GOLD[1]}" stroke="{GOLD[2]}" stroke-width=".3"/>')
    crescent(s, x + h * .05, y - h - h * .16, h * .2)


def dome(s, cx, by, r, h=None, pal=LEAD, drum=0, drum_pal=STONE, windows=True, finial=True):
    """Kuppel mit Tambour (drum = Hoehe), Rippen, Glanzlicht und Alem."""
    h = r * .95 if h is None else h
    if drum:
        dx0, dw = cx - r * 1.02, r * 2.04
        s.add(f'<rect x="{f(dx0)}" y="{f(by - drum)}" width="{f(dw)}" height="{f(drum)}" fill="{s.lin([(0, drum_pal[0]), (.55, drum_pal[1]), (1, drum_pal[3])])}" stroke="{INK}" stroke-width=".6"/>')
        if windows and r > 5:
            n = max(3, int(r / 3.2))
            for i in range(n):
                wx = dx0 + dw * (i + .5) / n
                ww = min(2.4, dw / n * .42)
                path(s, arch_d(wx - ww / 2, by - drum * .18, ww, drum * .58), "#3b2a1f", stroke=None, op=.85)
        by -= drum
    path(s, f"M{f(cx - r)},{f(by)} C{f(cx - r)},{f(by - h * 1.05)} {f(cx + r)},{f(by - h * 1.05)} {f(cx + r)},{f(by)} Z",
         s.lin([(0, pal[0]), (.45, pal[1]), (1, pal[3])], 0, 0, 1, .3), sw=.7)
    if r > 6:
        for k in (-.55, -.2, .2, .55):
            ex = cx + r * k
            s.add(f'<path d="M{f(ex)},{f(by)} Q{f(cx + r * k * .55)},{f(by - h * .72)} {f(cx)},{f(by - h * .79)}" fill="none" stroke="{pal[3]}" stroke-width=".4" opacity=".45"/>')
    s.add(f'<ellipse cx="{f(cx - r * .38)}" cy="{f(by - h * .52)}" rx="{f(r * .2)}" ry="{f(h * .26)}" fill="#ffffff" opacity=".35" transform="rotate(-25 {f(cx - r * .38)} {f(by - h * .52)})"/>')
    s.add(f'<rect x="{f(cx - r - .6)}" y="{f(by - .9)}" width="{f(2 * r + 1.2)}" height="1.8" rx=".8" fill="{STONE[2]}" stroke="{INK}" stroke-width=".4"/>')
    if finial:
        alem(s, cx, by - h * .79, max(3, r * .5))


def arch_d(x, y, w, h):
    """Spitzbogen-Oeffnung: x,y = unten links."""
    hs = h - w * .7
    return (f"M{f(x)},{f(y)} L{f(x)},{f(y - hs)} Q{f(x)},{f(y - hs - w * .55)} {f(x + w / 2)},{f(y - h)} "
            f"Q{f(x + w)},{f(y - hs - w * .55)} {f(x + w)},{f(y - hs)} L{f(x + w)},{f(y)} Z")


def arcade(s, x, y, w, h, n, fill="#3a2a20", frame=None):
    """Reihe von Spitzboegen (Saeulengang); frame = helle Bogenrahmen."""
    gap = w / n
    aw = gap * .72
    for i in range(n):
        ax = x + gap * i + (gap - aw) / 2
        if frame:
            path(s, arch_d(ax - .7, y, aw + 1.4, h + 1.2), frame, stroke=None)
        path(s, arch_d(ax, y, aw, h), s.lin([(0, fill), (1, "#1c130c")], 0, 0, 0, 1), stroke=None)


def windows_row(s, x, y, w, n, ww, wh, fill="#2c2018", lit=False):
    gap = w / n
    for i in range(n):
        wx = x + gap * i + (gap - ww) / 2
        c = s.lin([(0, "#ffe9a8"), (1, "#f0a83c")], 0, 0, 0, 1) if lit else fill
        path(s, arch_d(wx, y, ww, wh), c, stroke=INK if not lit else GOLD[2], sw=.35)


def minaret(s, x, by, h, w=5.0, balconies=1, pal=STONE, cap=LEAD):
    """Schlankes Minarett mit Scherefe (Balkon), Bleispitze und Alem. x = Mitte."""
    shadow(s, x + w * .3, by + .6, w * .9, w * .3, .22)
    s.add(f'<rect x="{f(x - w * .7)}" y="{f(by - h * .12)}" width="{f(w * 1.4)}" height="{f(h * .12)}" fill="{s.lin([(0, pal[0]), (.6, pal[1]), (1, pal[3])])}" stroke="{INK}" stroke-width=".5"/>')
    top = by - h
    shaft = s.lin([(0, pal[0]), (.35, pal[0]), (.7, pal[1]), (1, pal[3])])
    s.add(f'<rect x="{f(x - w / 2)}" y="{f(top + w * 2.4)}" width="{f(w)}" height="{f(h - h * .12 - w * 2.4)}" fill="{shaft}" stroke="{INK}" stroke-width=".5"/>')
    for k in (.3, .55):  # Fugen
        yy = top + w * 2.4 + (h * .88 - w * 2.4) * k
        s.add(f'<line x1="{f(x - w / 2)}" y1="{f(yy)}" x2="{f(x + w / 2)}" y2="{f(yy)}" stroke="{pal[2]}" stroke-width=".35"/>')
    for b in range(balconies):
        yy = top + w * 2.4 + (h * .88 - w * 2.4) * (.18 + b * .3)
        s.add(f'<path d="M{f(x - w * .95)},{f(yy)} L{f(x + w * .95)},{f(yy)} L{f(x + w * .55)},{f(yy + w * .9)} L{f(x - w * .55)},{f(yy + w * .9)} Z" fill="{pal[2]}" stroke="{INK}" stroke-width=".4"/>')
        s.add(f'<rect x="{f(x - w)}" y="{f(yy - w * .55)}" width="{f(2 * w)}" height="{f(w * .6)}" rx=".4" fill="{s.lin([(0, pal[0]), (1, pal[2])])}" stroke="{INK}" stroke-width=".4"/>')
    poly(s, s.lin([(0, cap[0]), (.5, cap[1]), (1, cap[3])]), (x - w * .62, top + w * 2.45), (x + w * .62, top + w * 2.45), (x, top), sw=.5)
    alem(s, x, top + .4, max(2.2, w * .75))


def cypress(s, x, by, h, w=None):
    w = h * .22 if w is None else w
    shadow(s, x + w * .4, by, w * .9, w * .28, .25)
    path(s, f"M{f(x)},{f(by - h)} C{f(x + w * .7)},{f(by - h * .62)} {f(x + w * .62)},{f(by - h * .18)} {f(x + w * .2)},{f(by)} "
            f"L{f(x - w * .2)},{f(by)} C{f(x - w * .62)},{f(by - h * .18)} {f(x - w * .7)},{f(by - h * .62)} {f(x)},{f(by - h)} Z",
         s.lin([(0, CYPRESS[0]), (.55, CYPRESS[1]), (1, CYPRESS[2])]), stroke=CYPRESS[2], sw=.5)
    for k in (.3, .55, .78):
        s.add(f'<path d="M{f(x - w * .3)},{f(by - h * k)} q{f(w * .3)},{f(-h * .06)} {f(w * .55)},{f(h * .02)}" fill="none" stroke="{CYPRESS[2]}" stroke-width=".5" opacity=".6"/>')


def tree_round(s, x, by, r, pal=GREEN):
    shadow(s, x + r * .3, by, r * .9, r * .3, .22)
    s.add(f'<rect x="{f(x - r * .1)}" y="{f(by - r * .9)}" width="{f(r * .2)}" height="{f(r * .9)}" fill="{WOOD[2]}"/>')
    for dx, dy, rr in ((-.45, -1.15, .62), (.45, -1.1, .6), (0, -1.55, .7)):
        s.add(f'<circle cx="{f(x + r * dx)}" cy="{f(by + r * dy)}" r="{f(r * rr)}" fill="{s.rad([(0, pal[0]), (.7, pal[1]), (1, pal[2])], .35, .3, .75)}" stroke="{pal[2]}" stroke-width=".4"/>')


def flag(s, x, y, h, col=RED):
    s.add(f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x)}" y2="{f(y - h)}" stroke="{INK}" stroke-width=".7"/>')
    path(s, f"M{f(x)},{f(y - h)} q{f(h * .3)},{f(-h * .08)} {f(h * .55)},{f(h * .05)} q{f(-h * .1)},{f(h * .14)} 0,{f(h * .3)} "
            f"q{f(-h * .25)},{f(-h * .1)} {f(-h * .55)},{f(-h * .05)} Z", s.lin([(0, col[0]), (1, col[2])]), stroke=col[2], sw=.4)
    crescent(s, x + h * .27, y - h * .85, h * .07)


def tulip_bed(s, x, y, w, rnd):
    path(s, f"M{f(x)},{f(y)} q{f(w / 2)},{f(-w * .16)} {f(w)},0 q{f(-w / 2)},{f(w * .2)} {f(-w)},0 Z", GREEN[2], stroke=None)
    for i in range(int(w / 2.2)):
        tx = x + 1 + i * 2.2 + rnd.uniform(-.4, .4)
        ty = y - rnd.uniform(.5, 2.2)
        col = rnd.choice([RED[0], "#f2c14e", "#e86aa0", "#ffffff", RED[1]])
        s.add(f'<line x1="{f(tx)}" y1="{f(ty)}" x2="{f(tx)}" y2="{f(ty + 2)}" stroke="{GREEN[1]}" stroke-width=".4"/>')
        s.add(f'<path d="M{f(tx - .8)},{f(ty - 1.4)} l.4,1 .4,-.8 .4,.8 .4,-1 q0,1.5 -.8,1.5 q-.8,0 -.8,-1.5 Z" fill="{col}"/>')


def awning(s, x, y, w, d, cols):
    """Gestreiftes Marktdach."""
    n = 6
    for i in range(n):
        a = x + w * i / n
        b = x + w * (i + 1) / n
        c = cols[i % 2]
        poly(s, c, (a, y), (b, y), (b + d * .4, y - d * .55), (a + d * .4, y - d * .55), stroke=None)
    path(s, f"M{f(x)},{f(y)} L{f(x + w)},{f(y)} L{f(x + w + d * .4)},{f(y - d * .55)} L{f(x + d * .4)},{f(y - d * .55)} Z", "none", sw=.5)
    sc = " ".join(f"q{f(w / n / 2)},{f(1.6)} {f(w / n)},0" for _ in range(n))
    path(s, f"M{f(x)},{f(y)} {sc}", cols[0], sw=.4)


def goods(s, x, y, rnd, n=5):
    for i in range(n):
        gx = x + i * 3.2
        kind = rnd.choice(["pot", "sack", "rug", "fruit"])
        if kind == "pot":
            path(s, f"M{f(gx)},{f(y)} q-1.2,-2.4 0,-3.4 h1.6 q1.2,1 0,3.4 Z", s.lin([(0, TERRA[0]), (1, TERRA[2])]), sw=.3)
        elif kind == "sack":
            path(s, f"M{f(gx - .3)},{f(y)} q-.6,-2.8 1.2,-3 q1.8,.2 1.2,3 Z", "#d9c08a", sw=.3)
        elif kind == "rug":
            s.add(f'<rect x="{f(gx - .5)}" y="{f(y - 1.6)}" width="3" height="1.6" fill="{rnd.choice([RED[1], IZNIK[1], TURQ[1]])}" stroke="{INK}" stroke-width=".3"/>')
        else:
            for k in range(3):
                s.add(f'<circle cx="{f(gx + k * .9)}" cy="{f(y - .8 - (k % 2) * .6)}" r=".7" fill="{rnd.choice(["#f39c2b", "#e4502c", "#9ccf4a"])}"/>')


def person(s, x, by, h, robe, hat="fez", rnd=None):
    """Kleine Figur (Haendler/Buerger) fuer Lebendigkeit."""
    path(s, f"M{f(x - h * .22)},{f(by)} L{f(x - h * .14)},{f(by - h * .62)} L{f(x + h * .14)},{f(by - h * .62)} L{f(x + h * .22)},{f(by)} Z", robe, sw=.3)
    s.add(f'<circle cx="{f(x)}" cy="{f(by - h * .74)}" r="{f(h * .13)}" fill="#d9a77a" stroke="{INK}" stroke-width=".25"/>')
    if hat == "fez":
        s.add(f'<rect x="{f(x - h * .1)}" y="{f(by - h * .98)}" width="{f(h * .2)}" height="{f(h * .14)}" fill="{RED[1]}"/>')
    else:
        s.add(f'<ellipse cx="{f(x)}" cy="{f(by - h * .88)}" rx="{f(h * .17)}" ry="{f(h * .1)}" fill="#fbf6ec" stroke="{INK}" stroke-width=".25"/>')


# ---------------------------------------------------------------- Figuren
def palace(size=200, stage=3):
    """Hauptsitz. stage 0 = Konak, 1 = Han, 2 = Koeschk, 3 = Sultanspalast."""
    s = S(size, size)
    rnd = random.Random(10 + stage)
    if stage == 0:
        return konak(s, rnd)
    if stage == 1:
        return han(s, rnd)
    if stage == 2:
        return kosk(s, rnd)
    # Sultanspalast: Terrasse, Fluegel mit Arkaden, Mittelbau mit grosser Kuppel, Tor mit zwei Kegeltuermen, Turm der Gerechtigkeit
    shadow(s, 104, 176, 94, 14, .3)
    # Gartenterrasse
    path(s, "M8,176 L190,176 L196,166 L16,160 Z", s.lin([(0, SAND[0]), (1, SAND[1])], 0, 0, 0, 1), sw=.7)
    path(s, "M8,176 L190,176 L190,181 L8,181 Z", s.lin([(0, STONE[2]), (1, STONE[3])], 0, 0, 0, 1), sw=.6)
    # Turm der Gerechtigkeit (hinten links)
    box(s, 30, 118, 16, 70, 10)
    windows_row(s, 31, 72, 14, 2, 3, 7)
    windows_row(s, 31, 98, 14, 2, 3, 7)
    poly(s, s.lin([(0, LEAD[0]), (.5, LEAD[1]), (1, LEAD[3])]), (27, 48), (52, 48), (44.5, 20), sw=.6)
    poly(s, LEAD[2], (52, 48), (57.5, 44.2), (44.5, 20), sw=.5)
    alem(s, 44.5, 21, 9)
    # Hinterer Fluegel
    box(s, 46, 130, 110, 34, 20, PLASTER)
    hip_roof(s, 46, 96, 110, 20, 14, LEAD)
    arcade(s, 50, 128, 102, 18, 9, frame=PLASTER[0])
    windows_row(s, 50, 106, 102, 9, 3.4, 6)
    # Grosse Mittelkuppel ueber dem Diwan
    dome(s, 100, 92, 24, 22, drum=7)
    for cx in (70, 130):
        dome(s, cx, 98, 9, 9, drum=3)
    # Vorderer linker und rechter Fluegel mit Saeulengang
    for x0 in (14, 124):
        box(s, x0, 166, 58, 30, 16, PLASTER)
        hip_roof(s, x0, 136, 58, 16, 11, TERRA)
        s.add(f'<rect x="{x0 + 3}" y="146" width="52" height="19" fill="#2a1d14" opacity=".9"/>')
        arcade(s, x0 + 3, 165, 52, 18, 5, fill="#4a3526", frame=PLASTER[0])
        for k in range(6):
            s.add(f'<rect x="{f(x0 + 2.4 + k * 10.4)}" y="146" width="1.6" height="20" fill="{STONE[0]}" stroke="{INK}" stroke-width=".3"/>')
        windows_row(s, x0 + 4, 143, 50, 5, 3, 5.5, lit=True)
    # Tor (Bab-ues Selam): zwei achteckige Tuerme mit Kegeldach
    for tx in (80, 112):
        box(s, tx - 7, 170, 14, 46, 8)
        windows_row(s, tx - 6, 140, 12, 1, 3.2, 7)
        poly(s, s.lin([(0, LEAD[0]), (.5, LEAD[1]), (1, LEAD[3])]), (tx - 8.5, 124), (tx + 12, 124), (tx + 2, 96), sw=.6)
        alem(s, tx + 2, 97, 6)
    box(s, 86, 172, 26, 30, 8, STONE)
    path(s, arch_d(92, 172, 14, 22), s.lin([(0, "#3a2a20"), (1, "#120b06")], 0, 0, 0, 1), stroke=GOLD[2], sw=.8)
    s.add(f'<rect x="88" y="145" width="22" height="5" fill="{s.lin([(0, IZNIK[0]), (1, IZNIK[2])])}" stroke="{GOLD[2]}" stroke-width=".5"/>')
    for k in range(5):
        s.add(f'<circle cx="{90 + k * 4.5}" cy="147.5" r=".9" fill="{GOLD[0]}"/>')
    hip_roof(s, 86, 142, 26, 8, 6, LEAD, over=3)
    flag(s, 99, 134, 16)
    # Zypressen, Blumen, Brunnen im Vorhof
    for x, h in ((10, 30), (190, 34), (60, 22), (146, 24)):
        cypress(s, x, 176, h)
    for x in (24, 150):
        tulip_bed(s, x, 176, 22, rnd)
    fountain(s, 140, 178, 7)
    person(s, 72, 177, 7, IZNIK[1])
    person(s, 120, 178, 7, RED[1], hat="turban")
    return s.svg()


def konak(s, rnd):
    """Stufe 0: Holz-Konak mit Erker, Garten und Zypresse."""
    shadow(s, 100, 172, 72, 12)
    path(s, "M30,172 L176,172 L184,160 L40,156 Z", s.lin([(0, GREEN[0]), (1, GREEN[1])], 0, 0, 0, 1), sw=.6)
    box(s, 56, 170, 86, 34, 28, STONE)
    # ueberhaengendes Obergeschoss (Cumba)
    box(s, 50, 136, 98, 40, 30, PLASTER)
    for k in range(7):
        s.add(f'<rect x="{f(52 + k * 13.6)}" y="96" width="2" height="40" fill="{WOOD[1]}"/>')
    windows_row(s, 56, 128, 86, 6, 6, 16)
    box(s, 82, 140, 34, 46, 10, WOOD)  # Erker
    windows_row(s, 85, 130, 28, 3, 5, 18, lit=True)
    eaves(s, 50, 96, 98, 30)
    hip_roof(s, 50, 96, 98, 30, 22, TERRA, over=5)
    path(s, arch_d(92, 170, 14, 22), "#2a1b10", stroke=INK, sw=.6)
    s.add(f'<rect x="128" y="154" width="8" height="10" fill="#2c2018"/>')
    cypress(s, 36, 170, 40)
    cypress(s, 168, 170, 34)
    tree_round(s, 156, 176, 12)
    tulip_bed(s, 62, 178, 26, rnd)
    fountain(s, 124, 182, 5)
    person(s, 108, 180, 9, GREEN[2], hat="turban")
    return s.svg()


def han(s, rnd):
    """Stufe 1: Karawanserei mit Kuppelreihe, Torbau und Kamelen."""
    shadow(s, 100, 174, 86, 12)
    box(s, 26, 172, 140, 40, 34, STONE)
    for k in range(9):  # Schichtmauerwerk (Ziegelbaender)
        y = 136 + k * 4
        s.add(f'<line x1="26" y1="{y}" x2="166" y2="{y}" stroke="{TERRA[2]}" stroke-width=".7" opacity=".55"/>')
    arcade(s, 30, 168, 132, 18, 8, frame=STONE[0])
    for i in range(6):
        dome(s, 40 + i * 22 + 12, 132 - 6, 8, 8, finial=False)
    box(s, 82, 176, 36, 58, 12, STONE)  # Torbau
    path(s, arch_d(90, 176, 20, 32), s.lin([(0, "#3a2a20"), (1, "#100a05")], 0, 0, 0, 1), stroke=GOLD[2], sw=.8)
    s.add(f'<rect x="84" y="124" width="32" height="6" fill="{s.lin([(0, TURQ[0]), (1, TURQ[2])])}" stroke="{INK}" stroke-width=".5"/>')
    dome(s, 100, 118, 13, 12, drum=4)
    minaret(s, 156, 132, 56, 5, 1)
    awning(s, 34, 178, 30, 8, (RED[1], PLASTER[0]))
    goods(s, 36, 184, rnd, 7)
    camel(s, 138, 186, 18)
    person(s, 128, 186, 9, IZNIK[1])
    cypress(s, 18, 176, 36)
    return s.svg()


def kosk(s, rnd):
    """Stufe 2: Koeschk (Pavillon) mit Mittelkuppel, Turm und Garten."""
    shadow(s, 100, 176, 88, 13)
    path(s, "M14,176 L186,176 L192,164 L22,160 Z", s.lin([(0, SAND[0]), (1, SAND[1])], 0, 0, 0, 1), sw=.6)
    box(s, 28, 168, 52, 36, 18, PLASTER)
    hip_roof(s, 28, 132, 52, 18, 12, TERRA)
    windows_row(s, 32, 162, 44, 4, 5, 14, lit=True)
    box(s, 120, 168, 52, 36, 18, PLASTER)
    hip_roof(s, 120, 132, 52, 18, 12, TERRA)
    windows_row(s, 124, 162, 44, 4, 5, 14)
    box(s, 70, 172, 62, 50, 26, STONE)
    s.add(f'<rect x="72" y="128" width="58" height="5" fill="{s.lin([(0, IZNIK[0]), (1, IZNIK[2])])}"/>')
    arcade(s, 74, 170, 54, 22, 4, frame=STONE[0])
    dome(s, 108, 116, 22, 20, drum=6)
    minaret(s, 52, 120, 70, 5.5, 1)
    flag(s, 160, 130, 18)
    for x, h in ((12, 30), (190, 30), (96, 16)):
        cypress(s, x, 178, h)
    tulip_bed(s, 30, 180, 30, rnd)
    tulip_bed(s, 136, 180, 30, rnd)
    fountain(s, 102, 182, 7)
    return s.svg()


def camel(s, x, by, h):
    c = s.lin([(0, "#e0b57a"), (1, "#a8773e")])
    path(s, f"M{f(x - h * .6)},{f(by - h * .55)} q{f(h * .2)},{f(-h * .5)} {f(h * .45)},{f(-h * .1)} q{f(h * .2)},{f(-h * .45)} {f(h * .45)},{f(-h * .05)} "
            f"q{f(h * .2)},{f(-.1)} {f(h * .3)},{f(-h * .35)} l{f(h * .18)},{f(-h * .05)} l{f(-h * .05)},{f(h * .18)} q{f(-h * .1)},{f(h * .3)} {f(-h * .2)},{f(h * .45)} "
            f"q{f(-h * .2)},{f(h * .25)} {f(-h * .8)},{f(h * .15)} Z", c, sw=.5)
    for lx in (-.45, -.25, .1, .25):
        s.add(f'<line x1="{f(x + h * lx)}" y1="{f(by - h * .45)}" x2="{f(x + h * lx)}" y2="{f(by)}" stroke="#8a5f2f" stroke-width="{f(h * .06)}" stroke-linecap="round"/>')
    s.add(f'<rect x="{f(x - h * .35)}" y="{f(by - h * 1.02)}" width="{f(h * .35)}" height="{f(h * .2)}" fill="{RED[1]}" stroke="{INK}" stroke-width=".3"/>')


def fountain(s, x, y, r):
    """Brunnen mit Becken und Wasser."""
    s.add(f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(r)}" ry="{f(r * .4)}" fill="{STONE[1]}" stroke="{INK}" stroke-width=".5"/>')
    s.add(f'<ellipse cx="{f(x)}" cy="{f(y - .4)}" rx="{f(r * .8)}" ry="{f(r * .3)}" fill="{s.lin([(0, WATER[0]), (1, WATER[1])])}"/>')
    s.add(f'<rect x="{f(x - r * .12)}" y="{f(y - r * .9)}" width="{f(r * .24)}" height="{f(r * .7)}" fill="{STONE[0]}" stroke="{INK}" stroke-width=".3"/>')
    s.add(f'<path d="M{f(x)},{f(y - r * .9)} q{f(-r * .4)},{f(-r * .3)} {f(-r * .6)},{f(r * .5)} M{f(x)},{f(y - r * .9)} q{f(r * .4)},{f(-r * .3)} {f(r * .6)},{f(r * .5)}" fill="none" stroke="#bfe6f2" stroke-width=".5"/>')


def team_mosque():
    """Abteilung = Mahalle-Moschee mit Hof, einem Minarett und Medrese-Zellen."""
    s = S(120, 120)
    rnd = random.Random(21)
    shadow(s, 62, 104, 52, 9)
    path(s, "M8,104 L112,104 L116,96 L14,92 Z", s.lin([(0, SAND[0]), (1, SAND[1])], 0, 0, 0, 1), sw=.6)
    box(s, 10, 104, 30, 18, 12, STONE)  # Medrese-Zellen
    for i in range(3):
        dome(s, 15 + i * 10, 86, 4, 4, finial=False)
    arcade(s, 12, 103, 26, 10, 3)
    box(s, 40, 104, 46, 32, 22, STONE)
    for k in range(6):
        s.add(f'<line x1="40" y1="{78 + k * 4.5}" x2="86" y2="{78 + k * 4.5}" stroke="{TERRA[2]}" stroke-width=".5" opacity=".45"/>')
    arcade(s, 43, 103, 40, 14, 4, frame=STONE[0])
    windows_row(s, 44, 84, 38, 4, 3, 6)
    dome(s, 69, 72, 17, 16, drum=5)
    for cx in (48, 90):
        dome(s, cx, 76, 6, 6, finial=False)
    minaret(s, 98, 100, 78, 4.6, 1)
    cypress(s, 112, 106, 26)
    tree_round(s, 22, 110, 7)
    person(s, 56, 110, 6, IZNIK[1], hat="turban")
    return s.svg()


def member_house():
    """Mitglied = Holzhaus mit Erker (Cumba) und Ziegeldach."""
    s = S(80, 80)
    shadow(s, 40, 70, 30, 6)
    box(s, 18, 70, 36, 14, 18, STONE)
    box(s, 15, 57, 42, 18, 20, PLASTER)
    for k in range(5):
        s.add(f'<rect x="{f(16.5 + k * 9.6)}" y="39" width="1.3" height="18" fill="{WOOD[1]}"/>')
    box(s, 28, 59, 16, 22, 6, WOOD)
    windows_row(s, 29, 54, 14, 2, 4, 9, lit=True)
    windows_row(s, 17, 54, 10, 1, 4, 9)
    eaves(s, 15, 39, 42, 20)
    hip_roof(s, 15, 39, 42, 20, 13, TERRA, over=3.5)
    path(s, arch_d(22, 70, 7, 11), "#2a1b10", sw=.5)
    cypress(s, 66, 72, 26)
    return s.svg()


def messenger():
    """Bote = Brieftaube mit versiegeltem Brief (Wunsch ABI 2026-12-14: Verbindungen zwischen Firmen als bewegliche Brieftauben).
    Blickt nach rechts, die App spiegelt sie in Flugrichtung. Grosse, klare Formen, damit sie auch klein ueber den Daechern lesbar ist."""
    s = S(120, 120)
    body = s.lin([(0, "#f4f6f9"), (.55, "#c9d1da"), (1, "#8d99a6")], 0, 0, 0, 1)
    wing = s.lin([(0, "#ffffff"), (.6, "#b8c2cd"), (1, "#6f7c8a")], 0, 0, 1, 1)
    s.add('<ellipse cx="60" cy="104" rx="26" ry="4" fill="#1a0f05" opacity=".18"/>')
    path(s, "M14,62 L30,56 L34,68 L16,74 Z", "#7d8896", sw=.9)                       # Schwanzfedern
    path(s, "M26,62 Q44,44 74,50 Q92,54 96,66 Q88,80 64,80 Q38,80 26,62 Z", body, sw=1.1)  # Koerper
    path(s, "M48,58 Q50,18 86,8 Q80,34 70,54 Z", wing, sw=1)                            # Fluegel oben
    for k in range(4):  # Schwungfedern
        s.add(f'<path d="M{f(56.0 + k * 6)},{f(50.0 - k * 9)} l{f(6.0 + k)},{f(-3.0 - k)}" stroke="#6f7c8a" stroke-width="1" stroke-linecap="round"/>')
    path(s, "M86,54 Q96,44 104,52 Q104,62 94,64 Z", "#d5dde4", sw=1)                    # Kopf
    s.add('<path d="M89,60 Q92,66 97,64" fill="none" stroke="#3f8a6e" stroke-width="2.2" opacity=".8"/>')  # schillernder Hals
    s.add(f'<circle cx="98" cy="54" r="2" fill="{INK}"/><circle cx="98.6" cy="53.4" r=".6" fill="#fff"/>')
    path(s, "M103,55 L111,57 L103,59 Z", GOLD[1], sw=.6)                                 # Schnabel
    path(s, "M54,80 l-4,10 M64,80 l2,10", "none", stroke="#b0703a", sw=1.6)             # Beine
    # Brief mit rotem Siegel an den Beinen
    path(s, "M40,88 L72,88 L72,104 L40,104 Z", s.lin([(0, PLASTER[0]), (1, PLASTER[2])], 0, 0, 0, 1), sw=.9)
    path(s, "M40,88 L56,98 L72,88", "none", stroke=STONE[3], sw=.8)
    s.add(f'<circle cx="56" cy="98" r="3.4" fill="{RED[1]}" stroke="{RED[2]}" stroke-width=".6"/>')
    return s.svg()


def pigeon(s, x, y, sc):
    path(s, f"M{f(x)},{f(y)} q{f(6 * sc)},{f(-1 * sc)} {f(10 * sc)},{f(2 * sc)} q{f(-3 * sc)},{f(4 * sc)} {f(-10 * sc)},{f(2 * sc)} Z", "#e9edf2", sw=.4)
    path(s, f"M{f(x + 2 * sc)},{f(y)} q{f(2 * sc)},{f(-9 * sc)} {f(9 * sc)},{f(-10 * sc)} q{f(-2 * sc)},{f(6 * sc)} {f(-4 * sc)},{f(10 * sc)} Z", s.lin([(0, "#ffffff"), (1, "#aab4c0")]), sw=.4)
    s.add(f'<circle cx="{f(x + 10 * sc)}" cy="{f(y + .5 * sc)}" r="{f(1.6 * sc)}" fill="#c9d1da" stroke="{INK}" stroke-width=".3"/>')
    s.add(f'<path d="M{f(x + 11.4 * sc)},{f(y + .6 * sc)} l{f(1.5 * sc)},{f(.4 * sc)}" stroke="{GOLD[1]}" stroke-width=".6"/>')


def ground():
    """Boden unter jeder Stadt: Hang mit Pflasterwegen, Gaerten, Brunnenbecken und Kaimauer zum Wasser."""
    s = S(400, 260, "none")
    rnd = random.Random(7)
    path(s, "M18,90 Q30,22 130,18 Q210,6 300,16 Q384,26 390,100 Q396,180 360,230 Q280,256 200,250 Q110,256 40,232 Q6,180 18,90 Z",
         s.rad([(0, SAND[0]), (.75, SAND[1]), (1, SAND[2])], .5, .45, .65), stroke="#7a6040", sw=2)
    for i in range(40):  # Gartenflecken
        x, y = rnd.uniform(40, 360), rnd.uniform(36, 190)
        s.add(f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(rnd.uniform(8, 22))}" ry="{f(rnd.uniform(4, 9))}" fill="{rnd.choice(GREEN)}" opacity="{f(rnd.uniform(.25, .5))}"/>')
    for d in ("M30,150 Q120,120 200,140 T372,128", "M200,20 Q190,90 200,140 Q210,180 200,214", "M70,60 Q140,90 200,90 Q280,88 340,60"):
        s.add(f'<path d="{d}" fill="none" stroke="{STONE[2]}" stroke-width="9" opacity=".75" stroke-linecap="round"/>')
        s.add(f'<path d="{d}" fill="none" stroke="{STONE[0]}" stroke-width="6" stroke-dasharray="2 2.4" opacity=".7" stroke-linecap="round"/>')
    s.add(f'<ellipse cx="200" cy="140" rx="22" ry="9" fill="{STONE[1]}" stroke="{INK}" stroke-width="1"/>')
    s.add(f'<ellipse cx="200" cy="139" rx="17" ry="6.5" fill="{WATER[1]}"/>')
    # Kaimauer vorne (dahinter liegt das Wasser, an dem die Kayiks anlegen)
    s.add(f'<rect x="20" y="222" width="360" height="12" fill="{s.lin([(0, STONE[1]), (1, STONE[3])], 0, 0, 0, 1)}" stroke="{INK}" stroke-width="1"/>')
    for k in range(18):
        s.add(f'<line x1="{20 + k * 20}" y1="222" x2="{20 + k * 20}" y2="234" stroke="{STONE[3]}" stroke-width=".8"/>')
    return s.svg()


def scenery():
    """Hintergrund: ruhige Landschaft am Bosporus (Wunsch ABI 2026-12-14: Hintergrund weniger dominant, weniger Details).
    Nur wenige grosse, weiche Flaechen in gedeckten Toenen und ein Wasserlauf ohne Wellen, damit die Stadtbereiche vorne klar stehen."""
    s = S(1600, 1000, "xMidYMid slice")
    rnd = random.Random(3)
    s.add(f'<rect width="1600" height="1000" fill="{s.rad([(0, "#3a3226"), (.7, "#2c261d"), (1, "#211c16")], .45, .4, .8)}"/>')
    for i in range(10):  # wenige grosse, weiche Felder
        x, y = rnd.uniform(0, 1600), rnd.uniform(0, 1000)
        s.add(f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(rnd.uniform(180, 320))}" ry="{f(rnd.uniform(90, 160))}" fill="{rnd.choice(("#3d4a2e", "#4a3f2e"))}" opacity=".35"/>')
    water = s.lin([(0, "#24465a"), (1, "#1a3446")], 0, 0, 1, 1)
    s.add(f'<path d="M1180,-20 C1080,200 1220,360 1100,520 C1000,660 1080,820 960,1020 L1300,1020 C1380,820 1330,640 1420,500 C1520,340 1400,180 1500,-20 Z" fill="{water}" opacity=".9"/>')
    s.add(f'<rect width="1600" height="1000" fill="{s.rad([(0, "#000000", 0), (.75, "#000000", .15), (1, "#000000", .5)])}"/>')
    return s.svg()


# ---------------------------------------------------------------- Gebaeude (Wachstum)
def b_fountain():
    s = S(100, 100)
    shadow(s, 50, 86, 34, 7)
    box(s, 26, 86, 44, 34, 14, STONE)
    path(s, arch_d(36, 86, 22, 28), s.lin([(0, IZNIK[0]), (1, IZNIK[2])], 0, 0, 0, 1), stroke=GOLD[2], sw=.7)
    for k in range(3):
        s.add(f'<circle cx="{40 + k * 7}" cy="72" r="1.6" fill="{GOLD[0]}"/>')
    s.add(f'<rect x="46" y="76" width="4" height="3" fill="{GOLD[1]}"/>')
    s.add(f'<path d="M48,79 L48,86" stroke="#bfe6f2" stroke-width="1.2"/>')
    s.add(f'<rect x="30" y="84" width="36" height="4" fill="{STONE[1]}" stroke="{INK}" stroke-width=".5"/>')
    hip_roof(s, 26, 52, 44, 14, 12, LEAD, over=5)
    alem(s, 56, 37, 7)
    return s.svg()


def b_cypresses():
    s = S(100, 100)
    cypress(s, 36, 92, 70)
    cypress(s, 62, 94, 56)
    return s.svg()


def b_bazaar():
    s = S(100, 100)
    rnd = random.Random(11)
    shadow(s, 50, 88, 42, 8)
    box(s, 12, 88, 70, 22, 18, STONE)
    s.add('<rect x="14" y="70" width="66" height="17" fill="#3a2a20"/>')
    goods(s, 16, 87, rnd, 20)
    awning(s, 10, 70, 74, 14, (RED[1], PLASTER[0]))
    hip_roof(s, 12, 66, 70, 18, 8, TERRA)
    person(s, 88, 92, 12, IZNIK[1], hat="turban")
    person(s, 30, 96, 10, GREEN[2])
    return s.svg()


def b_mosque(great=False):
    s = S(120, 120)
    shadow(s, 60, 106, 54, 9)
    w = 64 if great else 52
    x0 = 60 - w / 2
    box(s, x0, 106, w, 28, 24, STONE)
    arcade(s, x0 + 3, 105, w - 6, 13, 5 if great else 4, frame=STONE[0])
    windows_row(s, x0 + 3, 86, w - 6, 5, 3, 6)
    for cx in (x0 + 6, x0 + w - 2):
        dome(s, cx + 6, 78, 7, 7, drum=2, finial=False)
    dome(s, 66, 72, 22 if great else 18, 21 if great else 17, drum=6)
    mins = (8, 112, 22, 98) if great else (14, 104)
    for i, mx in enumerate(mins):
        minaret(s, mx, 106 - (2 if i > 1 else 0), (88 if i < 2 else 74) if great else 82, 4.4, 2 if great and i < 2 else 1)
    return s.svg()


def b_hamam():
    s = S(100, 100)
    shadow(s, 50, 86, 42, 8)
    box(s, 14, 86, 66, 24, 22, STONE)
    for k in range(5):
        s.add(f'<line x1="14" y1="{66 + k * 4}" x2="80" y2="{66 + k * 4}" stroke="{TERRA[2]}" stroke-width=".6" opacity=".5"/>')
    path(s, arch_d(40, 86, 12, 18), "#2a1b10", sw=.6)
    for cx, r in ((30, 10), (52, 14), (74, 9)):
        dome(s, cx, 62 - (2 if r > 12 else 0), r, r * .9, finial=r > 12)
        for k in range(4):  # Lichtsterne
            s.add(f'<circle cx="{f(cx - r * .5 + k * r * .33)}" cy="{f(62 - r * .45 - (k % 2) * r * .2)}" r=".9" fill="#fff3c8"/>')
    s.add('<path d="M84,40 q-4,-8 2,-14 q6,-6 0,-14" fill="none" stroke="#ffffff" stroke-width="2" opacity=".35" stroke-linecap="round"/>')
    return s.svg()


def b_caravanserai():
    s = S(100, 100)
    rnd = random.Random(13)
    shadow(s, 50, 88, 44, 8)
    box(s, 10, 88, 72, 30, 26, STONE)
    for k in range(7):
        s.add(f'<line x1="10" y1="{62 + k * 4}" x2="82" y2="{62 + k * 4}" stroke="{TERRA[2]}" stroke-width=".6" opacity=".5"/>')
    for i in range(4):
        dome(s, 20 + i * 18, 58, 6, 6, finial=False)
    path(s, arch_d(38, 88, 16, 24), s.lin([(0, "#3a2a20"), (1, "#100a05")], 0, 0, 0, 1), stroke=GOLD[2], sw=.7)
    camel(s, 86, 94, 14)
    goods(s, 14, 94, rnd, 6)
    return s.svg()


def b_wall():
    s = S(100, 100)
    shadow(s, 50, 84, 44, 7)
    box(s, 6, 84, 88, 30, 10, STONE)
    for k in range(11):  # Zinnen
        box(s, 7 + k * 8, 54, 4, 5, 4, STONE)
    box(s, 36, 88, 26, 50, 14, STONE)
    for k in range(4):
        box(s, 37 + k * 6.6, 38, 3.4, 5, 4, STONE)
    path(s, arch_d(44, 88, 10, 16), "#24170e", sw=.5)
    windows_row(s, 40, 62, 18, 2, 2.4, 6)
    flag(s, 54, 32, 14)
    return s.svg()


def b_library():
    s = S(100, 100)
    shadow(s, 50, 88, 40, 8)
    box(s, 16, 88, 64, 32, 20, STONE)
    s.add(f'<rect x="16" y="58" width="64" height="4" fill="{s.lin([(0, TURQ[0]), (1, TURQ[2])])}"/>')
    arcade(s, 20, 86, 56, 16, 4, frame=STONE[0])
    windows_row(s, 20, 66, 56, 4, 3.4, 5, lit=True)
    dome(s, 54, 56, 14, 13, drum=4)
    for i, c in enumerate((RED[1], IZNIK[1], GREEN[1], GOLD[1], TERRA[1])):  # Buecherstapel
        s.add(f'<rect x="{6 + (i % 2)}" y="{86 - i * 2.6}" width="10" height="2.4" fill="{c}" stroke="{INK}" stroke-width=".3"/>')
    return s.svg()


def b_workshops():
    s = S(100, 100)
    shadow(s, 50, 88, 44, 8)
    for i, x0 in enumerate((8, 46)):
        box(s, x0, 88 - i * 2, 36, 24, 16, STONE if i else PLASTER)
        hip_roof(s, x0, 64 - i * 2, 36, 16, 10, TERRA)
        s.add(f'<rect x="{x0 + 4}" y="{72 - i * 2}" width="14" height="15" fill="#2a1b10"/>')
        s.add(f'<rect x="{x0 + 6}" y="{76 - i * 2}" width="10" height="11" fill="#f08a3c" opacity=".75"/>')
    box(s, 74, 58, 5, 18, 4, STONE)
    s.add('<path d="M78,38 q-6,-8 2,-14 q6,-6 -2,-14" fill="none" stroke="#e8e2d8" stroke-width="3" opacity=".45" stroke-linecap="round"/>')
    s.add(f'<rect x="26" y="88" width="16" height="3" fill="{WOOD[2]}"/><path d="M30,88 l2,-6 l8,0 l2,6" fill="#6f747c" stroke="{INK}" stroke-width=".4"/>')
    return s.svg()


def b_grand_bazaar():
    s = S(100, 100)
    rnd = random.Random(17)
    shadow(s, 50, 88, 46, 8)
    box(s, 6, 88, 80, 26, 22, STONE)
    for k in range(5):
        s.add(f'<line x1="6" y1="{66 + k * 4}" x2="86" y2="{66 + k * 4}" stroke="{TERRA[2]}" stroke-width=".6" opacity=".5"/>')
    for r in range(2):
        for i in range(5):
            dome(s, 13 + i * 16 + r * 6, 62 - r * 7, 6, 5.5, finial=False)
    path(s, arch_d(38, 88, 14, 20), "#2a1b10", stroke=GOLD[2], sw=.7)
    awning(s, 8, 76, 26, 8, (IZNIK[1], PLASTER[0]))
    awning(s, 58, 76, 26, 8, (RED[1], PLASTER[0]))
    goods(s, 10, 88, rnd, 7)
    goods(s, 60, 88, rnd, 7)
    return s.svg()


def b_galata():
    s = S(100, 100)
    shadow(s, 50, 94, 22, 5)
    s.add(f'<rect x="38" y="30" width="24" height="64" fill="{s.lin([(0, STONE[0]), (.4, STONE[1]), (1, STONE[3])])}" stroke="{INK}" stroke-width=".7"/>')
    for k in range(5):
        s.add(f'<line x1="38" y1="{40 + k * 11}" x2="62" y2="{40 + k * 11}" stroke="{STONE[2]}" stroke-width=".5"/>')
        windows_row(s, 40, 38 + k * 11, 20, 3, 2.4, 5)
    s.add(f'<rect x="35" y="26" width="30" height="5" rx="1" fill="{STONE[1]}" stroke="{INK}" stroke-width=".5"/>')
    arcade(s, 37, 26, 26, 6, 5)
    poly(s, s.lin([(0, LEAD[0]), (.5, LEAD[1]), (1, LEAD[3])]), (34, 22), (66, 22), (50, 2), sw=.6)
    s.add(f'<rect x="34" y="20" width="32" height="3" fill="{STONE[1]}" stroke="{INK}" stroke-width=".4"/>')
    alem(s, 50, 3, 5)
    return s.svg()


def b_tulip_garden():
    s = S(100, 100)
    rnd = random.Random(19)
    shadow(s, 50, 84, 44, 9, .18)
    path(s, "M6,84 L94,84 L88,64 L14,64 Z", s.lin([(0, GREEN[0]), (1, GREEN[1])], 0, 0, 0, 1), sw=.6)
    s.add(f'<rect x="44" y="64" width="12" height="20" fill="{STONE[1]}"/>')
    for y in (70, 76, 82):
        tulip_bed(s, 12, y, 30, rnd)
        tulip_bed(s, 58, y, 30, rnd)
    fountain(s, 50, 76, 7)
    cypress(s, 10, 66, 30)
    cypress(s, 90, 66, 30)
    box(s, 38, 62, 24, 14, 10, PLASTER)  # Gartenkoeschk
    dome(s, 52, 44, 9, 8)
    return s.svg()


def b_pier():
    s = S(100, 100)
    s.add(f'<ellipse cx="50" cy="82" rx="46" ry="7" fill="{WATER[0]}" opacity=".35"/>')
    poly(s, s.lin([(0, WOOD[0]), (1, WOOD[2])], 0, 0, 0, 1), (4, 70), (96, 70), (90, 62), (10, 62), sw=.6)
    for k in range(8):
        s.add(f'<rect x="{8 + k * 12}" y="70" width="2.4" height="12" fill="{WOOD[2]}"/>')
    for bx, c in ((22, RED[1]), (64, IZNIK[1])):
        path(s, f"M{bx - 16},76 L{bx + 16},76 Q{bx + 12},84 {bx + 4},85 L{bx - 6},85 Q{bx - 14},84 {bx - 16},76 Z", s.lin([(0, WOOD[0]), (1, WOOD[2])], 0, 0, 0, 1), sw=.5)
        s.add(f'<rect x="{bx - 16}" y="76" width="32" height="2" fill="{c}"/>')
    person(s, 46, 62, 12, RED[1])
    return s.svg()


def b_clock_tower():
    s = S(100, 100)
    shadow(s, 50, 94, 20, 5)
    box(s, 40, 94, 18, 62, 8, STONE)
    s.add(f'<circle cx="49" cy="46" r="6" fill="{PLASTER[0]}" stroke="{GOLD[2]}" stroke-width="1"/>')
    s.add(f'<path d="M49,46 L49,42 M49,46 L52,47" stroke="{INK}" stroke-width=".8"/>')
    windows_row(s, 42, 70, 14, 2, 3, 7)
    windows_row(s, 42, 88, 14, 1, 5, 10)
    s.add(f'<rect x="38" y="30" width="24" height="4" fill="{STONE[1]}" stroke="{INK}" stroke-width=".4"/>')
    dome(s, 51, 30, 8, 9, drum=2)
    return s.svg()


def b_kiosk():
    s = S(100, 100)
    shadow(s, 50, 88, 40, 7)
    s.add(f'<ellipse cx="50" cy="88" rx="38" ry="7" fill="{WATER[1]}" stroke="{STONE[2]}" stroke-width="1.5"/>')
    box(s, 26, 80, 44, 24, 16, PLASTER)
    arcade(s, 28, 79, 40, 14, 4, fill="#30485a", frame=PLASTER[0])
    s.add(f'<rect x="26" y="54" width="44" height="3" fill="{s.lin([(0, IZNIK[0]), (1, IZNIK[2])])}"/>')
    eaves(s, 26, 56, 44, 16, WOOD)
    hip_roof(s, 26, 56, 44, 16, 9, LEAD, over=6)
    dome(s, 54, 46, 7, 7)
    return s.svg()


def b_galleon():
    s = S(100, 100)
    s.add(f'<ellipse cx="50" cy="86" rx="44" ry="6" fill="{WATER[0]}" opacity=".4"/>')
    path(s, "M8,66 L92,66 L84,84 L18,84 Z", s.lin([(0, WOOD[0]), (1, WOOD[2])], 0, 0, 0, 1), sw=.8)
    path(s, "M78,66 L96,58 L94,66 Z", WOOD[1], sw=.6)
    for k in range(6):
        s.add(f'<rect x="{22 + k * 10}" y="72" width="4" height="3" fill="#1c130c"/>')
    s.add(f'<rect x="8" y="66" width="84" height="2" fill="{RED[1]}"/>')
    for mx, h in ((34, 50), (58, 56)):
        s.add(f'<line x1="{mx}" y1="66" x2="{mx}" y2="{66 - h}" stroke="{WOOD[2]}" stroke-width="1.6"/>')
        for k, w in ((.25, 14), (.6, 11)):
            y = 66 - h * (1 - k)
            path(s, f"M{mx - w},{f(y)} Q{mx},{f(y - 3)} {mx + w},{f(y)} L{mx + w - 2},{f(y + h * .3)} Q{mx},{f(y + h * .34)} {mx - w + 2},{f(y + h * .3)} Z",
                 s.lin([(0, PLASTER[0]), (1, PLASTER[2])]), sw=.5)
        flag(s, mx, 66 - h, 8)
    return s.svg()


def b_sea_gate():
    s = S(100, 100)
    shadow(s, 50, 90, 44, 7)
    for tx in (12, 70):
        box(s, tx, 90, 18, 50, 10, STONE)
        for k in range(3):
            box(s, tx + 1 + k * 6, 40, 4, 4, 3, STONE)
    box(s, 30, 90, 40, 36, 10, STONE)
    path(s, arch_d(38, 90, 24, 30), s.lin([(0, "#2a3e4c"), (1, "#0d1820")], 0, 0, 0, 1), stroke=GOLD[2], sw=.8)
    s.add(f'<rect x="32" y="56" width="36" height="5" fill="{s.lin([(0, IZNIK[0]), (1, IZNIK[2])])}"/>')
    crescent(s, 50, 50, 4)
    flag(s, 21, 36, 14)
    flag(s, 79, 36, 14)
    return s.svg()


# ---------------------------------------------------------------- Theme
def logo():
    s = S(128, 128)
    s.add(f'<circle cx="64" cy="64" r="62" fill="{s.rad([(0, "#2c3f63"), (1, "#141b33")])}" stroke="{GOLD[1]}" stroke-width="3"/>')
    s.add(f'<circle cx="64" cy="64" r="54" fill="none" stroke="{GOLD[2]}" stroke-width="1" stroke-dasharray="3 3"/>')
    dome(s, 64, 92, 26, 26, drum=8)
    minaret(s, 28, 98, 64, 5.5, 1)
    minaret(s, 100, 98, 64, 5.5, 1)
    s.add(f'<rect x="20" y="92" width="88" height="8" fill="{STONE[1]}" stroke="{INK}" stroke-width=".7"/>')
    return s.svg()


def background():
    """Hintergrund der klassischen Arbeitsflaeche: dezentes Iznik-Kachelmuster auf Nachtblau."""
    s = S(1600, 1000, "xMidYMid slice")
    s.add('<rect width="1600" height="1000" fill="#121a2e"/>')
    s.defs.append('<pattern id="tile" width="80" height="80" patternUnits="userSpaceOnUse">'
                  '<path d="M40,6 L48,32 L74,40 L48,48 L40,74 L32,48 L6,40 L32,32 Z" fill="none" stroke="#2a5fa8" stroke-width="1.2" opacity=".35"/>'
                  '<circle cx="40" cy="40" r="6" fill="none" stroke="#e2b33c" stroke-width="1" opacity=".3"/>'
                  '<circle cx="0" cy="0" r="10" fill="none" stroke="#2a9d96" stroke-width="1" opacity=".25"/>'
                  '<circle cx="80" cy="80" r="10" fill="none" stroke="#2a9d96" stroke-width="1" opacity=".25"/>'
                  '<circle cx="80" cy="0" r="10" fill="none" stroke="#2a9d96" stroke-width="1" opacity=".25"/>'
                  '<circle cx="0" cy="80" r="10" fill="none" stroke="#2a9d96" stroke-width="1" opacity=".25"/></pattern>')
    s.add('<rect width="1600" height="1000" fill="url(#tile)"/>')
    s.add(f'<rect width="1600" height="1000" fill="{s.rad([(0, "#121a2e", 0), (1, "#05080f", .7)])}"/>')
    return s.svg()


def build():
    B = []

    def bld(name, points, place, size, fig, count=1, sectors=None):
        b = {"name": name, "points": points, "place": place, "size": {"s": "small", "m": "medium", "l": "large"}[size], "count": count, "figure": fig}
        if sectors:
            b["sectors"] = sectors
        B.append(b)

    bld("Fountain", 0, "front", "s", b_fountain())
    bld("Cypress grove", 0, "left", "s", b_cypresses(), 2)
    bld("Bazaar stalls", 100, "front", "m", b_bazaar(), 2)
    bld("Mosque", 300, "back", "l", b_mosque())
    bld("Hamam", 300, "left", "m", b_hamam())
    bld("Caravanserai", 300, "right", "m", b_caravanserai())
    bld("City wall", 300, "ring", "m", b_wall(), 6)
    bld("Grand bazaar", 500, "back", "m", b_grand_bazaar(), sectors=["marketing", "consulting", "service", "web", "other"])
    bld("Workshops", 500, "left", "m", b_workshops(), sectors=["software", "engineering"])
    bld("Library", 500, "right", "m", b_library(), sectors=["writing", "media", "education"])
    bld("Pier with boats", 700, "edge", "m", b_pier())
    bld("Clock tower", 700, "front", "m", b_clock_tower())
    bld("Tulip garden", 700, "left", "m", b_tulip_garden())
    bld("Galata tower", 700, "right", "l", b_galata())
    bld("Great mosque", 1500, "back", "l", b_mosque(great=True))
    bld("Water kiosk", 1500, "front", "m", b_kiosk())
    bld("Sea gate", 1500, "edge", "l", b_sea_gate())
    bld("Galleons", 1500, "edge", "m", b_galleon(), 2)

    world = {
        "layout": "row",
        "figures": {"lead": palace(stage=3), "team": team_mosque(), "member": member_house(), "messenger": messenger(),
                    "scenery": scenery(), "ground": ground()},
        "motion": {"lead": "none", "team": "none", "member": "none", "messenger": "pause"},
        "words": {"world": "Ottoman City", "company": "City", "lead": "Palace", "team": "Quarter", "member": "House",
                  "messenger": "Carrier pigeon"},
        "levels": [{"name": "Konak", "points": 0, "figure": palace(stage=0)},
                   {"name": "Caravan town", "points": 300, "figure": palace(stage=1)},
                   {"name": "City of kiosks", "points": 700, "figure": palace(stage=2)},
                   {"name": "Imperial capital", "points": 1500, "figure": palace(stage=3)}],
        "buildings": B,
    }
    return {
        "name": "Ottoman City",
        "description": ("Every company is a splendid Ottoman city on the Bosporus: the palace is the headquarters, quarters with domes and minarets "
                        "are the teams, wooden houses the members. Bazaars, hamams, gardens and walls grow with the reward points, "
                        "and carrier pigeons fly the work between partner companies. Each company is its own isometric district with streets; click a building to go inside and watch it grow."),
        "price_cents": 0,
        "version": 1,
        "font": "serif",
        "colors": {"bg": "#121a2e", "panel": "#1a2440", "panel2": "#22305a", "line": "#34467a", "text": "#f6eedf", "mute": "#b9b0a0",
                   "accent": "#e2b33c", "accent2": "#2a9d96", "blue": "#6f9ee6", "green": "#7fb35a", "red": "#e0605a", "yellow": "#ffe08a",
                   "orange": "#e58a5a", "chip": "#24335e", "dotgrid": "#1f2a48", "edge": "#c9a24a", "hover": "#2a3a6a", "toastbg": "#3a1c22",
                   "ground": "#1a2440"},
        "colors_light": {"bg": "#f6eedf", "panel": "#fffaf0", "panel2": "#efe3cd", "line": "#d6c3a2", "text": "#2a1d12", "mute": "#6b5a40",
                         "accent": "#9a6a12", "accent2": "#1c6f6a", "blue": "#2a5fa8", "green": "#3f7a2e", "red": "#a8232b", "yellow": "#8f6d10",
                         "orange": "#9a4526", "chip": "#efe3cd", "dotgrid": "#e6d8bb", "edge": "#9a7a4c", "hover": "#eadcbc", "toastbg": "#fbe9e5",
                         "ground": "#efe3cd"},
        "logo_svg": logo(),
        "background_svg": background(),
        "world": world,
    }


# Gemalte Stadt (Wunsch ABI 2026-12-14: "meine Welt soll genauso aussehen wie hier", Referenzbild aus hyperstead_ottoman_city_endprodukt.zip):
# Anordnung scene = das Bild IST die Welt, Firmen und Abteilungen sitzen an festen Plaetzen (Prozent des Bildes). Erster Platz = grosse Moschee.
PANORAMA = Path(__file__).resolve().parent / "assets" / "ottoman-panorama.jpg"
SPOTS = [(54.5, 33), (18, 30), (83.5, 35), (25, 50), (78, 53), (35.5, 60), (64, 50), (58, 72), (7, 60), (93, 51), (52, 90),
         (28, 18), (15, 8), (88, 10), (8, 22)]
OUT_ISO = OUT.with_name("ottoman-city-iso.json")


def build_scene():
    import base64
    data = build()
    w = data["world"]
    w["layout"] = "scene"
    w["figures"]["scenery"] = "data:image/jpeg;base64," + base64.b64encode(PANORAMA.read_bytes()).decode()
    w["spots"] = [{"x": x, "y": y} for x, y in SPOTS]
    data["description"] = ("A painted Ottoman harbour city on the Bosporus: domes, minarets, the bazaar, the city wall, gardens, the harbour and the bridge. "
                           "Every company sits at a landmark of the city, the great mosque is the first; inside a company the palace is the headquarters "
                           "and the other landmarks are its teams. Carrier pigeons fly the work between partner companies.")
    return data


def build_iso():
    data = build()
    data["name"] = "Ottoman City - isometric"
    return data


if __name__ == "__main__":
    for out, data in ((OUT, build_scene()), (OUT_ISO, build_iso())):
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {out} ({out.stat().st_size // 1000} KB)")
