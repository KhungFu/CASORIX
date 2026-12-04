"""Designs (Themes) fuer Hyperstead-Instanzen (Wunsch ABI 2026-11-12). Ein Design ist NUR DATEN: Farben, Schriftart aus fester Liste und optional SVG-Grafiken
(Logo, Hintergrund). Kein Skript, kein Netz, keine Links nach aussen. Alles andere wird abgelehnt, nicht "repariert". Eigene Welten mit Code (Stufe 3) gibt es NICHT.
Reine Hilfen ohne Flask und ohne Datenbank."""
import json
import re
import xml.etree.ElementTree as ET

COLOR_VARS = ("bg", "panel", "panel2", "line", "text", "mute", "accent", "accent2", "blue", "green", "red", "yellow", "orange", "chip", "dotgrid", "edge", "hover", "toastbg", "ground")
FONTS = {
    "system": 'system-ui,-apple-system,"Segoe UI",Roboto,sans-serif',
    "serif": 'Georgia,"Times New Roman",serif',
    "mono": 'ui-monospace,"SF Mono",Menlo,Consolas,monospace',
    "rounded": '"Trebuchet MS","Segoe UI",system-ui,sans-serif',
}
MAX_JSON = 500_000  # mit Welt-Paket; die Pruef-KIs lesen alles, darum gesamt begrenzt
MAX_SVG = 100_000
MAX_NODES = 2500
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._&'-]{1,48}[A-Za-z0-9.]$")
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
RGB_RE = re.compile(r"^rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*(?:,\s*(?:0|1|0?\.\d{1,3})\s*)?\)$")
SVG_NS = "{http://www.w3.org/2000/svg}"
SVG_TAGS = {"svg", "g", "defs", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "linearGradient", "radialGradient", "stop", "clipPath", "mask", "title", "desc", "use", "symbol", "pattern"}
SVG_ATTRS = {"id", "class", "d", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "width", "height", "viewBox", "preserveAspectRatio", "points", "fill", "stroke",
             "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-opacity", "fill-opacity", "opacity", "transform", "offset", "stop-color", "stop-opacity", "gradientUnits",
             "gradientTransform", "fx", "fy", "fill-rule", "clip-rule", "clip-path", "mask", "patternUnits", "patternTransform", "href", "xmlns", "version", "stroke-dasharray", "stroke-dashoffset", "role"}
PAINT_OK = re.compile(r"^(none|currentColor|#[0-9a-fA-F]{3,8}|rgba?\([\d\s,.%]+\)|url\(#[A-Za-z0-9_-]{1,40}\)|[a-z]{3,20})$")
NUM_OK = re.compile(r"^[-+0-9eE.,\s%a-zA-Z()#]{0,2000}$")


# Welt-Paket (Wunsch ABI 2026-12-04, Karte "Welt-Paket nur aus Daten"): eigene Welten wie der Kosmos, aber KEIN Code. Anordnung und Bewegung kommen
# aus festen Listen (gebaut von uns), der Kunde liefert nur Bilder (SVG, strenge Positivliste) und Woerter. Die App zeichnet daraus alle Firmen.
LAYOUTS = {"orbits": "Orbits: the lead in the middle, teams circle around it, members circle their team (like the cosmos)",
           "grid": "Grid: every company on its own plot, teams in a row, members below (like a city)",
           "tree": "Tree: the lead at the top, teams branch out below, members hang under their team",
           "network": "Network: the lead in the middle, teams around it, members around their team, joined by lines (like a molecule)",
           "harbour": "Harbour: every company is a town on the coast, the lead stands at the water, teams are quarters behind it, members are houses around their quarter, ships dock at the front"}
MOTIONS = {"lead": ("none", "spin", "pulse"), "team": ("none", "orbit", "spin", "pulse", "sway"), "member": ("none", "orbit", "spin", "pulse", "sway"),
           "messenger": ("travel", "dock", "none")}
FIGURES = ("lead", "team", "member", "messenger", "scenery", "ground")
FIGURES_NEEDED = ("lead", "team", "member")
WORDS = ("world", "company", "lead", "team", "member", "messenger")
WORD_RE = re.compile(r"^[^\x00-\x1f\x7f<>{}\[\]\\`|]{1,24}$")
WORD_BLOCK = re.compile(r"https?:|www\.|\.(com|net|org|io|de)\b|@", re.I)
# Wachstum nach Punkten (Wunsch ABI 2026-12-04, Hafenwelt): die App stellt Gebaeude auf, sobald die Firma genug Belohnungspunkte hat.
# Gleiche Punkte = gleiche Stadt (kein Zufall), freigeschaltete Gebaeude bleiben. Plaetze sind feste Namen, keine Koordinaten vom Kunden.
PLACES = {"back": "behind the town", "left": "left side", "right": "right side", "front": "in front of the town (the shore)",
          "water": "on the water in front (piers, ships)", "ring": "around the whole town (walls, towers)"}
SIZES = {"s": 28, "m": 44, "l": 64}
LEVELS_MAX = 6
BUILDINGS_MAX = 32
POINTS_MAX = 10_000_000
BUILD_COUNT_MAX = 8
SECTORS = ("software", "web", "marketing", "writing", "media", "consulting", "service", "education", "engineering", "other")  # = rangliste.SECTORS


class DesignError(ValueError):
    def __init__(self, problems):
        self.problems = problems if isinstance(problems, list) else [problems]
        super().__init__("; ".join(self.problems[:5]))


def _color(v):
    v = str(v or "").strip()
    return v if HEX_RE.match(v) or RGB_RE.match(v) else None


def clean_svg(src, what="svg"):
    """SVG auf eine feste Positivliste. Jede Abweichung -> DesignError (kein stilles Reparieren)."""
    src = str(src or "").strip()
    if not src or len(src) > MAX_SVG:
        raise DesignError(f"{what}: empty or larger than {MAX_SVG // 1000} KB.")
    low = src.lower()
    if any(w in low for w in ("<!doctype", "<!entity", "<?xml-stylesheet", "<script", "javascript:", "data:", "<foreignobject", "<style", "<image", "<a ", "<animate", "<set ", "onload", "onclick", "onerror")):
        raise DesignError(f"{what}: contains something that is not allowed (scripts, styles, images, links, entities or animation).")
    try:
        root = ET.fromstring(src)
    except ET.ParseError:
        raise DesignError(f"{what}: this is not valid SVG.")
    if root.tag != SVG_NS + "svg":
        raise DesignError(f"{what}: the root element must be <svg xmlns=\"http://www.w3.org/2000/svg\">.")
    n = 0
    for el in root.iter():
        n += 1
        if n > MAX_NODES:
            raise DesignError(f"{what}: too many elements (at most {MAX_NODES}).")
        tag = el.tag.replace(SVG_NS, "") if isinstance(el.tag, str) else ""
        if el.tag.count("}") > 1 or (el.tag.startswith("{") and not el.tag.startswith(SVG_NS)) or tag not in SVG_TAGS:
            raise DesignError(f"{what}: element <{tag or '?'}> is not allowed.")
        for k, v in el.attrib.items():
            name = k.replace("{http://www.w3.org/1999/xlink}", "") if k.startswith("{http://www.w3.org/1999/xlink}") else k
            if name not in SVG_ATTRS or k.startswith("{") and name != "href":
                raise DesignError(f"{what}: attribute '{k}' is not allowed.")
            if name == "role" and v not in ("img", "presentation", "none"):  # Barrierefreiheit, Grafikprogramme setzen es oft (Wunsch ABI 2026-12-04)
                raise DesignError(f"{what}: role may only be img, presentation or none.")
            if name == "href" and not re.fullmatch(r"#[A-Za-z0-9_-]{1,40}", v):
                raise DesignError(f"{what}: links are only allowed to shapes inside the same graphic (#name).")
            if name in ("fill", "stroke", "stop-color") and not PAINT_OK.match(v.strip()):
                raise DesignError(f"{what}: the value of '{name}' is not allowed.")
            if name in ("clip-path", "mask") and not re.fullmatch(r"url\(#[A-Za-z0-9_-]{1,40}\)", v.strip()):
                raise DesignError(f"{what}: the value of '{name}' is not allowed.")
            if name not in ("fill", "stroke", "stop-color", "clip-path", "mask", "href", "xmlns", "class", "id") and not NUM_OK.match(v):
                raise DesignError(f"{what}: the value of '{name}' has odd characters.")
    return src


def clean_world(w):
    """Welt-Paket -> bereinigtes dict. Nur bekannte Felder, Anordnung/Bewegung aus festen Listen, Bilder per clean_svg, Woerter kurz und ohne Links."""
    if not isinstance(w, dict):
        raise DesignError("world: must be an object like {\"layout\": \"orbits\", \"figures\": {...}}.")
    bad, out = [], {}
    for k in w:
        if k not in ("layout", "figures", "motion", "words", "levels", "buildings"):
            bad.append(f"world: unknown field '{k}'. Allowed: layout, figures, motion, words, levels, buildings.")
    lay = w.get("layout")
    if lay not in LAYOUTS:
        bad.append(f"world.layout: one of {', '.join(LAYOUTS)}.")
    out["layout"] = lay
    figs = w.get("figures") if isinstance(w.get("figures"), dict) else None
    out["figures"] = {}
    if figs is None:
        bad.append("world.figures: an object with one SVG picture for lead, team and member (messenger and scenery are optional).")
        figs = {}
    for k, v in figs.items():
        if k not in FIGURES:
            bad.append(f"world.figures.{k}: unknown. Allowed: {', '.join(FIGURES)}.")
        elif v:
            try:
                out["figures"][k] = clean_svg(v, f"world.figures.{k}")
            except DesignError as e:
                bad += e.problems
    for k in FIGURES_NEEDED:
        if k not in figs or not figs.get(k):
            bad.append(f"world.figures.{k}: this picture is missing.")
    mot = w.get("motion") or {}
    if not isinstance(mot, dict):
        bad.append("world.motion: must be an object.")
        mot = {}
    out["motion"] = {}
    for k, v in mot.items():
        if k not in MOTIONS:
            bad.append(f"world.motion.{k}: unknown. Allowed: {', '.join(MOTIONS)}.")
        elif v not in MOTIONS[k]:
            bad.append(f"world.motion.{k}: one of {', '.join(MOTIONS[k])}.")
        else:
            out["motion"][k] = v
    words = w.get("words") or {}
    if not isinstance(words, dict):
        bad.append("world.words: must be an object.")
        words = {}
    out["words"] = {}
    for k, v in words.items():
        v = re.sub(r"\s+", " ", str(v or "")).strip()
        if k not in WORDS:
            bad.append(f"world.words.{k}: unknown. Allowed: {', '.join(WORDS)}.")
        elif not v:
            continue
        elif not WORD_RE.match(v) or WORD_BLOCK.search(v):
            bad.append(f"world.words.{k}: 1 to 24 characters, no links, no < > {{ }} [ ] | or backslash.")
        else:
            out["words"][k] = v
    out["levels"] = _clean_levels(w.get("levels"), bad)
    out["buildings"] = _clean_buildings(w.get("buildings"), bad)
    if not out["levels"]:
        out.pop("levels")
    if not out["buildings"]:
        out.pop("buildings")
    if bad:
        raise DesignError(bad)
    return out


def _word(v):
    v = re.sub(r"\s+", " ", str(v or "")).strip()
    return v if v and WORD_RE.match(v) and not WORD_BLOCK.search(v) else None


def _points(v):
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return None
    try:
        n = int(str(v).strip())
    except ValueError:
        return None
    return n if 0 <= n <= POINTS_MAX else None


def _clean_levels(lv, bad):
    """Stufen der Welt (z. B. Kleiner Hafen ab 0, Handelsstadt ab 200 Punkten). Aufsteigend, Namen wie Woerter."""
    if lv in (None, []):
        return []
    if not isinstance(lv, list) or len(lv) > LEVELS_MAX:
        bad.append(f"world.levels: a list of at most {LEVELS_MAX} stages like {{\"name\": \"Small harbour\", \"points\": 0}}.")
        return []
    out, last = [], -1
    for i, x in enumerate(lv):
        if not isinstance(x, dict) or set(x) - {"name", "points", "figure"}:
            bad.append(f"world.levels[{i}]: only name, points and figure (optional picture that replaces the lead from this stage on).")
            continue
        name, pts = _word(x.get("name")), _points(x.get("points"))
        fig = None
        if x.get("figure"):
            try:
                fig = clean_svg(x["figure"], f"world.levels[{i}].figure")
            except DesignError as e:
                bad += e.problems
                continue
        if not name:
            bad.append(f"world.levels[{i}].name: 1 to 24 characters, no links, no < > {{ }} [ ] | or backslash.")
        if pts is None:
            bad.append(f"world.levels[{i}].points: a whole number from 0 to {POINTS_MAX}.")
        elif pts <= last:
            bad.append(f"world.levels[{i}].points: each stage needs more points than the one before.")
        if name and pts is not None and pts > last:
            out.append({"name": name, "points": pts, **({"figure": fig} if fig else {})})
            last = pts
    return out


def _clean_buildings(bl, bad):
    """Gebaeude, die ab einer Punktzahl dazukommen. Bild per clean_svg, Platz/Groesse aus festen Listen, optional nur fuer bestimmte Branchen."""
    if bl in (None, []):
        return []
    if not isinstance(bl, list) or len(bl) > BUILDINGS_MAX:
        bad.append(f"world.buildings: a list of at most {BUILDINGS_MAX} buildings.")
        return []
    out = []
    for i, b in enumerate(bl):
        w = f"world.buildings[{i}]"
        if not isinstance(b, dict):
            bad.append(f"{w}: must be an object like {{\"name\": \"Warehouse\", \"points\": 200, \"place\": \"front\", \"figure\": \"<svg ...>\"}}.")
            continue
        extra = set(b) - {"name", "points", "place", "size", "count", "sectors", "figure"}
        if extra:
            bad.append(f"{w}: unknown field '{sorted(extra)[0]}'. Allowed: name, points, place, size, count, sectors, figure.")
            continue
        n0 = len(bad)
        name, pts = _word(b.get("name")), _points(b.get("points", 0))
        if not name:
            bad.append(f"{w}.name: 1 to 24 characters, no links, no < > {{ }} [ ] | or backslash.")
        if pts is None:
            bad.append(f"{w}.points: a whole number from 0 to {POINTS_MAX}.")
        place, size = b.get("place", "front"), b.get("size", "m")
        if place not in PLACES:
            bad.append(f"{w}.place: one of {', '.join(PLACES)}.")
        if size not in SIZES:
            bad.append(f"{w}.size: one of {', '.join(SIZES)}.")
        cnt = _points(b.get("count", 1))
        if cnt is None or not 1 <= cnt <= BUILD_COUNT_MAX:
            bad.append(f"{w}.count: 1 to {BUILD_COUNT_MAX}.")
        sec = b.get("sectors") or []
        if not isinstance(sec, list) or len(sec) > len(SECTORS) or any(x not in SECTORS for x in sec):
            bad.append(f"{w}.sectors: any of {', '.join(SECTORS)} (empty = every company).")
            sec = []
        try:
            fig = clean_svg(b.get("figure"), f"{w}.figure")
        except DesignError as e:
            bad += e.problems
            fig = None
        if len(bad) == n0:
            out.append({"name": name, "points": pts, "place": place, "size": size, "count": cnt, "sectors": list(dict.fromkeys(sec)), "figure": fig})
    return out


def validate(raw):
    """Rohes Design (Text oder dict) -> bereinigtes dict. Alle Probleme auf einmal in DesignError."""
    if isinstance(raw, (str, bytes)):
        if len(raw) > MAX_JSON:
            raise DesignError(f"The file is larger than {MAX_JSON // 1000} KB.")
        try:
            raw = json.loads(raw)
        except ValueError:
            raise DesignError("This is not valid JSON.")
    if not isinstance(raw, dict):
        raise DesignError("The design must be a JSON object.")
    bad, out = [], {}
    known = {"name", "description", "price_cents", "colors", "colors_light", "font", "logo_svg", "background_svg", "version", "world"}
    for k in raw:
        if k not in known:
            bad.append(f"Unknown field '{k}'. Allowed: {', '.join(sorted(known))}.")
    name = str(raw.get("name") or "").strip()
    if not NAME_RE.match(name):
        bad.append("name: 3 to 50 characters, letters, digits and . _ & ' - only.")
    out["name"] = name
    out["description"] = re.sub(r"[\x00-\x08\x0b-\x1f\x7f<>]", "", str(raw.get("description") or "")).strip()[:400]
    try:
        price = int(raw.get("price_cents", 0))
        if not 0 <= price <= 99900 or (0 < price < 100):
            raise ValueError
        out["price_cents"] = price
    except (TypeError, ValueError):
        bad.append("price_cents: 0 (free) or 100 to 99900 (in cents).")
    for key in ("colors", "colors_light"):
        cm = raw.get(key)
        if cm is None:
            continue
        if not isinstance(cm, dict) or not cm:
            bad.append(f"{key}: must be an object like {{\"accent\": \"#ff6600\"}}.")
            continue
        res = {}
        for var, val in cm.items():
            if var not in COLOR_VARS:
                bad.append(f"{key}.{var}: unknown colour name. Allowed: {', '.join(COLOR_VARS)}.")
            elif _color(val) is None:
                bad.append(f"{key}.{var}: use #rgb, #rrggbb or rgb()/rgba().")
            else:
                res[var] = _color(val)
        out[key] = res
    if raw.get("world") is not None:
        try:
            out["world"] = clean_world(raw["world"])
        except DesignError as e:
            bad += e.problems
    if not out.get("colors") and not raw.get("logo_svg") and not raw.get("background_svg") and not raw.get("world"):
        bad.append("The design changes nothing: add colors, a logo_svg or a background_svg.")
    font = raw.get("font")
    if font is not None:
        if font not in FONTS:
            bad.append(f"font: one of {', '.join(FONTS)}.")
        else:
            out["font"] = font
    for key in ("logo_svg", "background_svg"):
        if raw.get(key):
            try:
                out[key] = clean_svg(raw[key], key)
            except DesignError as e:
                bad += e.problems
    try:
        out["version"] = max(1, min(int(raw.get("version", 1)), 9999))
    except (TypeError, ValueError):
        bad.append("version: a whole number.")
    if bad:
        raise DesignError(bad)
    return out


def css_for(d):
    """Was die Instanz anwendet: nur geprueftes aus validate(). -> dict {dark:{var:val}, light:{...}, font:'stack', logo:svg, background:svg}."""
    return {"dark": d.get("colors", {}), "light": d.get("colors_light", {}), "font": FONTS.get(d.get("font", ""), ""),
            "logo": d.get("logo_svg", ""), "background": d.get("background_svg", ""), "world": d.get("world") or None}


def revalidate_for_use(stored_json):
    """Vor jeder Auslieferung noch einmal pruefen (falls die Datenbank veraendert wurde)."""
    return css_for(validate(stored_json))


# ---------- "Nur hochladen" (Wunsch ABI 2026-12-04: fuer Laien, Kunde laedt nur Bilder/ZIP hoch, Hyperstead macht den Rest) ----------
# Rolle aus dem Dateinamen (en/de/tr), Reihenfolge/Punkte fest gerechnet, kein Zufall. Alles danach geht durch validate wie jedes Design.
AUTO_ROLES = (
    ("scenery", ("scenery", "kulisse", "background", "hintergrund", "arkaplan", "backdrop", "landscape", "landschaft")),
    ("ground", ("ground", "boden", "island", "insel", "zemin", "ada", "plot", "grund")),
    ("stage", ("growth", "wachstum", "stage", "stufe", "level", "asama", "seviye", "phase")),
    ("messenger", ("messenger", "bote", "bird", "vogel", "ship", "schiff", "boat", "boot", "rocket", "rakete", "kurye", "kus", "gemi", "courier")),
    ("member", ("member", "mitarbeiter", "agent", "worker", "employee", "staff", "calisan", "uye", "person", "mitglied")),
    ("team", ("team", "gruppe", "group", "ekip", "abteilung", "department", "squad", "quartier", "quarter", "viertel")),
    ("lead", ("lead", "leitung", "boss", "chef", "ceo", "main", "haupt", "lider", "yonetici", "king", "koenig", "head")),
)
AUTO_LAYOUT_HINTS = (("harbour", ("ship", "schiff", "hafen", "harbour", "harbor", "lighthouse", "leuchtturm", "liman", "gemi", "boat", "pier")),
                     ("orbits", ("sun", "sonne", "planet", "moon", "mond", "star", "stern", "gunes", "gezegen", "space", "kosmos", "cosmos")),
                     ("network", ("atom", "molek", "molec", "cell", "zelle", "neuron", "node", "knoten")),
                     ("grid", ("house", "haus", "city", "stadt", "town", "ev", "sehir", "building", "gebaeude")))
AUTO_POINTS = (0, 100, 300, 700, 1500, 3000)
AUTO_MAX_FILES = 40


def _auto_tokens(name):
    base = re.sub(r"\.svg$", "", str(name).rsplit("/", 1)[-1], flags=re.I).lower()
    base = base.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").replace("ı", "i").replace("ş", "s").replace("ç", "c").replace("ğ", "g")
    return base, [t for t in re.split(r"[^a-z0-9]+", base) if t]


def _auto_label(name, drop=()):
    """Lesbarer Name aus dem Dateinamen ohne Rollenwort und Nummer, z. B. 'wachstum-02-jungbaum.svg' -> 'Jungbaum'."""
    stem = re.sub(r"\.svg$", "", str(name).rsplit("/", 1)[-1], flags=re.I)
    parts = [p for p in re.split(r"[-_.\s]+", stem) if p and not p.isdigit() and _auto_tokens(p)[0] not in drop]
    label = " ".join(parts)[:24].strip() or "Picture"
    label = label[:1].upper() + label[1:]
    return label if WORD_RE.match(label) and not WORD_BLOCK.search(label) else "Picture"


def auto_world(files, motion=True, layout="", name=""):
    """{dateiname: svg} -> fertiges Welt-Paket. Fehlende Pflichtbilder werden aus vorhandenen ergaenzt, Wachstum (Stufen + Gebaeude)
    entsteht aus den Stufenbildern und den uebrigen Bildern. Wirft DesignError mit verstaendlicher Meldung."""
    if not files:
        raise DesignError("Please upload at least one SVG picture (or a ZIP with SVG pictures).")
    if len(files) > AUTO_MAX_FILES:
        raise DesignError(f"At most {AUTO_MAX_FILES} pictures at once.")
    roles, stages, extra = {}, [], []
    for fn in sorted(files, key=lambda x: _auto_tokens(x)[0]):
        svg = clean_svg(files[fn], fn.rsplit("/", 1)[-1])
        base, toks = _auto_tokens(fn)
        role = next((r for r, keys in AUTO_ROLES if any(t.startswith(k) or k in base for t in toks for k in keys if len(k) > 3 or t == k)), None)
        if role == "stage":
            num = next((int(t) for t in toks if t.isdigit()), len(stages) + 1)
            stages.append((num, fn, svg))
        elif role and role not in roles:
            roles[role] = (fn, svg)
        elif role == "messenger" and any(k in base for k in ("vogel", "bird", "ship", "schiff")):
            extra.append(roles["messenger"])  # Vogel/Schiff ist der bessere Bote, der andere wird ein Gebaeude
            roles["messenger"] = (fn, svg)
        else:
            extra.append((fn, svg))
    stages.sort(key=lambda x: (x[0], x[1]))
    stages = stages[:LEVELS_MAX]
    pics = [s for _, _, s in stages] + [s for _, s in extra]
    fig = {r: v[1] for r, v in roles.items()}
    # Pflichtbilder ergaenzen: Leitung <- hoechste Stufe <- irgendein Bild; Team <- Leitung; Mitglied <- erste Stufe <- Team
    fig.setdefault("lead", stages[-1][2] if stages else (pics[0] if pics else next(iter(fig.values()))))
    fig.setdefault("team", fig["lead"])
    fig.setdefault("member", stages[0][2] if stages else fig["team"])
    lay = layout if layout in LAYOUTS else ""
    if not lay:
        names = " ".join(_auto_tokens(f)[0] for f in files) + " " + str(name).lower()
        toks = set(re.split(r"[^a-z0-9]+", names))
        lay = next((l for l, keys in AUTO_LAYOUT_HINTS if any((k in names) if len(k) > 3 else (k in toks) for k in keys)), "tree")
    levels = [{"name": _auto_label(fn, ("growth", "wachstum", "stage", "stufe", "level", "asama", "seviye", "phase")), "points": AUTO_POINTS[i], "figure": s}
              for i, (_, fn, s) in enumerate(stages)]
    if stages and "lead" in roles and len(levels) < LEVELS_MAX:  # eigenes Leitungsbild = groesste Stufe nach allen Stufenbildern
        levels.append({"name": "Full grown" if lay == "tree" else "Capital", "points": AUTO_POINTS[len(levels)]})
    # Gebaeude: der Ort fuellt sich mit den Bildern, die es gibt (gleiche Reihenfolge = gleiches Bild)
    top = AUTO_POINTS[max(1, len(stages)) - 1] if stages else 300
    ladder = sorted({p for p in AUTO_POINTS if p > 0})
    bl = []
    for i, (_, fn, s) in enumerate(stages[:-1] if len(stages) > 1 else []):
        at = AUTO_POINTS[min(i + 2, len(AUTO_POINTS) - 1)]
        for side in ("left", "right"):
            bl.append({"name": _auto_label(fn, ("growth", "wachstum", "stage", "stufe", "level")), "points": at, "place": side, "size": "m", "count": 1, "sectors": [], "figure": s})
    for i, (fn, s) in enumerate(extra[:8]):
        bl.append({"name": _auto_label(fn, ("bote", "messenger")), "points": ladder[min(i + 1, len(ladder) - 1)], "place": ("front", "back", "front", "back")[i % 4],
                   "size": "s" if i % 2 == 0 else "m", "count": 1, "sectors": [], "figure": s})
    if "team" in roles:
        bl.append({"name": "Grove" if lay == "tree" else "Quarter", "points": max(700, top), "place": "back", "size": "l", "count": 3, "sectors": [], "figure": fig["team"]})
    if stages:
        ring = stages[min(1, len(stages) - 1)][2]
        bl.append({"name": "Edge", "points": max(1500, top), "place": "ring", "size": "m", "count": 8, "sectors": [], "figure": ring})
    w = {"layout": lay, "figures": fig, "words": {"world": _auto_label(name) if name else "My world"},
         "motion": ({"lead": "pulse" if lay == "harbour" else "none", "team": "orbit" if lay == "orbits" else "sway", "member": "orbit" if lay == "orbits" else "sway",
                     "messenger": "dock" if lay == "harbour" else "travel"} if motion else {"lead": "none", "team": "none", "member": "none", "messenger": "none"})}
    if levels:
        w["levels"] = levels
    if bl:
        w["buildings"] = bl[:BUILDINGS_MAX]
    return clean_world(w)
