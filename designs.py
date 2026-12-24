"""Designs (Themes) fuer CASORIX-Instanzen (Wunsch ABI 2026-11-12). Ein Design ist NUR DATEN: Farben, Schriftart aus fester Liste und optional SVG-Grafiken
(Logo, Hintergrund). Kein Skript, kein Netz, keine Links nach aussen. Alles andere wird abgelehnt, nicht "repariert". Eigene Welten mit Code (Stufe 3) gibt es NICHT.
Reine Hilfen ohne Flask und ohne Datenbank."""
import base64
import binascii
import functools
import io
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
MAX_JSON = 500_000  # mit Welt-Paket; die Pruef-KIs lesen alles, darum gesamt begrenzt (ohne PNG/WebP-Bilder gezaehlt)
# Rasterbilder in Welten (Wunsch ABI 2026-12-07, Karte "SVGs plus PNG-Upload"): PNG/WebP/JPEG nur in world-Bildern, nach Inhalt erkannt,
# vom Server mit Pillow NEU gerechnet (nur Pixel, keine Metadaten/Textbloecke/Profile), auf RASTER_SIDE verkleinert und immer als PNG gespeichert.
MAX_TOTAL = 15_000_000       # ganze Datei inkl. Bilder (base64)
RASTER_IN_MAX = 12_000_000   # ein Bild vor dem Neurechnen (Bytes)
RASTER_OUT_MAX = 1_600_000   # ein Bild nach dem Neurechnen (Bytes PNG)
RASTER_SIDE = 768            # laengste Seite fuer Figuren/Gebaeude
RASTER_SIDE_BIG = 1600       # Kulisse und Boden
RASTER_SIDE_MIN = 480
SPOTS_MAX = 40               # Anordnung scene: feste Plaetze im gemalten Bild (x/y in Prozent), der erste ist die Leitung bzw. die erste Firma
JPEG_QUALITY = 86            # gemalte, ganz deckende Kulissen werden als JPEG gespeichert, wenn PNG zu gross waere (Wunsch ABI 2026-12-14)        # so weit wird ein zu grosses Bild hoechstens verkleinert
RASTER_PIXELS_MAX = 40_000_000  # Eingabe: gegen Pixelbomben
RASTER_MAX = 60              # Bilder je Design
RASTER_RE = re.compile(r"^data:image/(png|webp|jpeg);base64,([A-Za-z0-9+/]+={0,2})$")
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
# EINE Begriffsliste (Wunsch ABI 2026-12-13: "einheitliche und eindeutige Begriffe, die immer zugeordnet werden koennen, keine spezifischen,
# leichter fuer Laien"). Diese Namen gelten ueberall: Anleitung, Studio, world.json, Design-JSON, Meldungen und gespeicherte Designs.
# Sie sind neutral (passen zu jeder Welt). Andere Woerter (alte Namen, Woerter von ChatGPT & Co.) ordnet SYNONYMS genau EINEM Begriff zu.
LAYOUTS = {"circle": "Circle: the lead in the middle, teams circle around it, members circle their team (cosmos, solar system)",
           "grid": "Grid: every company on its own plot, teams in a row, members below (city, village)",
           "tree": "Tree: the lead at the top, teams branch out below, members hang under their team (tree, family)",
           "network": "Network: the lead in the middle, teams around it, members around their team, joined by lines (molecule, cells)",
           "row": "Row: the companies stand side by side, the lead at the front, teams behind it, messengers stop at the front (harbour, oasis, station)",
           "scene": "Scene: one painted picture (the scenery) is the whole world; companies and their teams sit at fixed spots in it, messengers travel between them (a painted city, a map)"}
MOTION_TXT = {"none": "stands still", "spin": "turns around itself", "pulse": "grows and shrinks a little", "sway": "sways to and fro",
              "circle": "circles its lead or team", "travel": "travels between partner companies", "pause": "travels and pauses at both ends"}
MOTIONS = {"lead": ("none", "spin", "pulse"), "team": ("none", "circle", "spin", "pulse", "sway"), "member": ("none", "circle", "spin", "pulse", "sway"),
           "messenger": ("travel", "pause", "none")}
FIGURES = ("lead", "team", "member", "messenger", "scenery", "ground")
FIGURES_NEEDED = ("lead", "team", "member")
WORDS = ("world", "company", "lead", "team", "member", "messenger")
WORD_RE = re.compile(r"^[^\x00-\x1f\x7f<>{}\[\]\\`|]{1,24}$")
WORD_BLOCK = re.compile(r"https?:|www\.|\.(com|net|org|io|de)\b|@", re.I)
# Wachstum nach Punkten (Wunsch ABI 2026-12-04, Hafenwelt): die App stellt Gebaeude auf, sobald die Firma genug Belohnungspunkte hat.
# Gleiche Punkte = gleiche Stadt (kein Zufall), freigeschaltete Gebaeude bleiben. Plaetze sind feste Namen, keine Koordinaten vom Kunden.
PLACES = {"back": "behind the company", "left": "left side", "right": "right side", "front": "in front of the company",
          "edge": "at the very front edge, where messengers arrive (piers, wells, platforms)", "ring": "around the whole company (walls, towers, trees)"}
SIZES = {"small": 28, "medium": 44, "large": 64}
LEVELS_MAX = 6
BUILDINGS_MAX = 32
POINTS_MAX = 10_000_000
BUILD_COUNT_MAX = 8
# Kamera der eigenen Welt (Wunsch ABI 2026-12-19): Drehen und Neigen nur, wenn der Designer es beim Einreichen anklickt (Standard aus).
# Zoomen ist immer an und keine Option; ein altes Feld view.zoom wird still ignoriert.
VIEW_OPTIONS = {"rotate": "visitors may turn the world around", "tilt": "visitors may tilt the world back"}
BUILD_MOTIONS = ("none", "spin", "pulse", "sway")  # Bewegung je Gebaeude (optional, Wunsch ABI 2026-12-13); fehlt = steht still wie bisher
ROLES = ("lead", "team", "member", "messenger", "scenery", "ground", "stage", "building", "skip")  # Rolle eines Bildes
ROLE_TXT = {"lead": "the main building or figure of a company (the boss)", "team": "a department (a quarter, a planet, a branch)",
            "member": "one AI employee (a house, a moon, a leaf)", "messenger": "travels between partner companies (a ship, a bird, a caravan)",
            "scenery": "the wide picture behind everything (16:9, may be fully painted)", "ground": "the ground under each company (an island, a meadow)",
            "stage": "a growth stage of the lead, from small to big", "building": "appears from a number of points and stays",
            "skip": "leave this picture out (preview, cover)"}
# Andere Woerter -> genau ein Begriff (Kleinbuchstaben, Leer-/Bindestriche als _). Jedes Wort steht nur EINMAL je Art (Test).
SYNONYMS = {
    "layout": {**dict.fromkeys(("orbits", "orbit", "cosmos", "kosmos", "space", "galaxy", "solar", "solar_system", "planets", "sun", "rings", "round", "radial"), "circle"),
               **dict.fromkeys(("city", "town", "village", "blocks", "plots", "squares", "stadt", "dorf", "sehir", "kasaba", "map", "board", "tiles"), "grid"),
               **dict.fromkeys(("forest", "wald", "hierarchy", "family", "branches", "roots", "pyramid", "org_chart", "orgchart", "agac"), "tree"),
               **dict.fromkeys(("molecule", "molekuel", "atom", "net", "web", "graph", "cells", "neurons", "nodes", "mesh", "molekul"), "network"),
               **dict.fromkeys(("harbour", "harbor", "port", "hafen", "liman", "coast", "shore", "waterfront", "oasis", "river", "station", "street",
                                "line", "side_by_side", "caravan_route", "row_of_towns"), "row"),
               **dict.fromkeys(("painting", "painted", "illustration", "artwork", "panorama", "picture", "gemaelde", "resim", "tablo", "spots", "hotspots"), "scene")},
    "motion": {**dict.fromkeys(("still", "static", "off", "no", "false", "stand", "calm", "idle", "nothing"), "none"),
               **dict.fromkeys(("rotate", "turn", "turning", "spinning", "twirl", "rotation", "wheel"), "spin"),
               **dict.fromkeys(("breathe", "breathing", "beat", "heartbeat", "glow", "pulsing", "throb", "blink", "shine"), "pulse"),
               **dict.fromkeys(("swing", "wave", "waving", "wobble", "rock", "bob", "swaying", "wind", "flutter", "float"), "sway"),
               **dict.fromkeys(("orbit", "orbiting", "around", "revolve", "circling", "go_around"), "circle"),
               **dict.fromkeys(("move", "moving", "go", "walk", "fly", "sail", "drive", "ride", "caravan", "route", "travelling", "traveling", "commute"), "travel"),
               **dict.fromkeys(("dock", "docking", "wait", "rest", "stop_and_go", "shuttle", "berth", "land", "landing"), "pause")},
    "place": {**dict.fromkeys(("behind", "rear", "top", "hinten", "arka"), "back"), **dict.fromkeys(("links", "sol", "west"), "left"),
              **dict.fromkeys(("rechts", "sag", "east"), "right"), **dict.fromkeys(("before", "bottom", "vorne", "on", "center", "centre", "middle"), "front"),
              **dict.fromkeys(("water", "shore", "pier", "coast", "dock", "harbour", "harbor", "foreground", "frontier"), "edge"),
              **dict.fromkeys(("around", "circle", "wall", "walls", "border", "all_around", "surrounding"), "ring")},
    "size": {**dict.fromkeys(("s", "tiny", "little", "klein", "kucuk", "sm"), "small"), **dict.fromkeys(("m", "normal", "mid", "middle", "mittel", "orta", "md", "regular"), "medium"),
             **dict.fromkeys(("l", "big", "huge", "gross", "buyuk", "lg", "xl"), "large")},
    "role": {**dict.fromkeys(("leader", "boss", "chef", "ceo", "main", "head", "hq", "headquarters", "palace", "castle", "king", "center", "centre", "core",
                              "leitung", "lider", "yonetici", "capital", "sun", "trunk"), "lead"),
             **dict.fromkeys(("department", "group", "quarter", "district", "squad", "division", "abteilung", "gruppe", "ekip", "branch", "planet", "bazaar", "market"), "team"),
             **dict.fromkeys(("employee", "worker", "agent", "staff", "person", "house", "home", "mitarbeiter", "calisan", "uye", "moon", "leaf", "unit"), "member"),
             **dict.fromkeys(("courier", "vehicle", "traffic", "carrier", "transport", "bote", "kurye", "ship", "boat", "bird", "caravan", "rocket", "train", "car"), "messenger"),
             **dict.fromkeys(("background", "backdrop", "landscape", "sky", "horizon", "hintergrund", "kulisse", "arkaplan", "panorama", "environment"), "scenery"),
             **dict.fromkeys(("base", "floor", "island", "plot", "terrain", "boden", "zemin", "tile", "platform"), "ground"),
             **dict.fromkeys(("level", "growth", "phase", "step", "stufe", "asama", "seviye", "evolution", "growth_stage"), "stage"),
             **dict.fromkeys(("decoration", "object", "item", "prop", "extra", "structure", "gebaeude", "bina", "unlock", "addon"), "building"),
             **dict.fromkeys(("ignore", "none", "preview", "cover", "thumbnail", "screenshot", "unused", "hidden"), "skip")},
    "word": {**dict.fromkeys(("theme", "universe", "name", "title", "welt"), "world"), **dict.fromkeys(("firm", "business", "organisation", "organization", "town", "firma"), "company")},
}
SYNONYMS["word"].update({k: v for k, v in SYNONYMS["role"].items() if v in WORDS})  # Woerter heissen wie die Rollen
CANON = {"layout": tuple(LAYOUTS), "motion": tuple(MOTION_TXT), "place": tuple(PLACES), "size": tuple(SIZES), "role": ROLES, "word": WORDS}


def term(kind, value):
    """Wort -> der eine gueltige Begriff dieser Art, sonst None. Gross/klein, Leerzeichen und Bindestriche sind egal."""
    if not isinstance(value, str):
        return None
    v = re.sub(r"[\s\-]+", "_", value.strip().lower())
    return v if v in CANON[kind] else SYNONYMS[kind].get(v)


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


def raster_kind(data):
    """Bildart nach Magic Bytes (nie nach Dateiname) -> 'png' | 'webp' | 'jpeg' | None."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    return None


@functools.lru_cache(maxsize=256)
def _raster_png(data, side):
    """Bytes -> neu gerechnetes PNG (Bytes). Gleiche Eingabe = gleiche Ausgabe, darum zwischengespeichert (Instanz prueft vor jeder Auslieferung)."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("PNG", "WEBP", "JPEG"):
                raise DesignError("only PNG, WebP or JPEG pictures.")
            w, h = im.size
            if w < 8 or h < 8 or w * h > RASTER_PIXELS_MAX:
                raise DesignError("the picture is too small or has far too many pixels.")
            im.seek(0)
            im = im.convert("RGBA")  # nur Pixel; Animation (weitere Bilder), EXIF, ICC, Text-Bloecke fallen weg
            if max(w, h) > side:
                im.thumbnail((side, side), Image.LANCZOS)
            if im.getextrema()[3][0] == 255:
                im = im.convert("RGB")  # ganz deckend: ohne Alphakanal = kleiner
            out = io.BytesIO()
            im.save(out, "PNG", optimize=True)
            # Fotoartige Bilder (z. B. KI-Kulissen) sind als PNG oft zu gross: schrittweise kleiner rechnen statt ablehnen
            # (Wunsch ABI 2026-12-08). Fest in Stufen, darum gleiche Eingabe = gleiche Ausgabe.
            if out.tell() > RASTER_OUT_MAX and im.mode == "RGB" and side >= RASTER_SIDE_BIG:
                out = io.BytesIO()  # gemaltes Bild ohne Durchsicht: JPEG statt PNG, volle Groesse statt Verkleinern
                im.save(out, "JPEG", quality=JPEG_QUALITY, optimize=True, progressive=True)
            while out.tell() > RASTER_OUT_MAX and max(im.size) > RASTER_SIDE_MIN:
                im = im.resize((max(8, im.width * 4 // 5), max(8, im.height * 4 // 5)), Image.LANCZOS)
                out = io.BytesIO()
                im.save(out, "JPEG" if im.mode == "RGB" and side >= RASTER_SIDE_BIG else "PNG", **({"quality": JPEG_QUALITY} if im.mode == "RGB" and side >= RASTER_SIDE_BIG else {"optimize": True}))
    except DesignError:
        raise
    except Exception:
        raise DesignError("this picture cannot be read (broken or not a real PNG/WebP/JPEG).")
    if out.tell() > RASTER_OUT_MAX:
        raise DesignError(f"the picture is still larger than {RASTER_OUT_MAX // 1000} KB after shrinking; please save it smaller.")
    return out.getvalue()


def cut_plain_background(data, tol=28):
    """Ganz deckendes Bild mit einfarbigem hellem Rand (typisch fuer KI-Bilder von Gebaeuden) -> PNG mit durchsichtigem Rand.
    Nur wenn alle vier Ecken fast gleich und hell sind; gefuellt wird nur, was vom Rand aus zusammenhaengt. Sonst unveraendert."""
    from PIL import Image, ImageDraw
    try:
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
            if w * h > RASTER_PIXELS_MAX:
                return data
            im = im.convert("RGBA")
    except Exception:
        return data  # clean_raster meldet den Fehler
    if im.getextrema()[3][0] != 255:
        return data  # hat schon Durchsicht
    if max(w, h) > 2000:
        im.thumbnail((2000, 2000), Image.LANCZOS)
        w, h = im.size
    rgb = im.convert("RGB")
    corners = [rgb.getpixel(p) for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    ref = tuple(sum(c[i] for c in corners) // 4 for i in range(3))
    if min(ref) < 200 or any(max(abs(c[i] - ref[i]) for i in range(3)) > tol for c in corners):
        return data
    mark = (255, 0, 255)
    while mark in set(corners):
        mark = (mark[0], mark[1], mark[2] - 1)
    step = max(1, min(w, h) // 64)
    for x in list(range(0, w, step)) + [w - 1]:
        for y in (0, h - 1):
            if max(abs(a - b) for a, b in zip(rgb.getpixel((x, y)), ref)) <= tol:
                ImageDraw.floodfill(rgb, (x, y), mark, thresh=tol)
    for y in list(range(0, h, step)) + [h - 1]:
        for x in (0, w - 1):
            if max(abs(a - b) for a, b in zip(rgb.getpixel((x, y)), ref)) <= tol:
                ImageDraw.floodfill(rgb, (x, y), mark, thresh=tol)
    r, g, b = rgb.split()
    hit = Image.merge("RGB", (r.point(lambda v: 255 if v == mark[0] else 0), g.point(lambda v: 255 if v == mark[1] else 0), b.point(lambda v: 255 if v == mark[2] else 0)))
    mask = hit.convert("L").point(lambda v: 255 if v == 255 else 0)  # nur Pixel, die in allen drei Kanaelen die Markierung tragen
    if mask.getbbox() is None:
        return data
    alpha = Image.eval(mask, lambda v: 255 - v)
    out = im.copy()
    out.putalpha(alpha)
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return buf.getvalue()


def clean_raster(src, what="picture", big=False):
    """data:image/...;base64 oder rohe Bytes -> data:image/png;base64 (neu gerechnet). Jede Abweichung -> DesignError."""
    if isinstance(src, (bytes, bytearray)):
        data = bytes(src)
    else:
        m = RASTER_RE.match(str(src or "").strip())
        if not m:
            raise DesignError(f"{what}: a picture must be SVG text or data:image/png;base64,... (PNG, WebP or JPEG).")
        if len(m.group(2)) > RASTER_IN_MAX * 4 // 3 + 4:
            raise DesignError(f"{what}: larger than {RASTER_IN_MAX // 1_000_000} MB.")
        try:
            data = base64.b64decode(m.group(2), validate=True)
        except (ValueError, binascii.Error):
            raise DesignError(f"{what}: the picture data is broken.")
    if len(data) > RASTER_IN_MAX:
        raise DesignError(f"{what}: larger than {RASTER_IN_MAX // 1_000_000} MB.")
    if not raster_kind(data):
        raise DesignError(f"{what}: only PNG, WebP or JPEG pictures (or SVG).")
    try:
        png = _raster_png(data, RASTER_SIDE_BIG if big else RASTER_SIDE)
    except DesignError as e:
        raise DesignError(f"{what}: {e.problems[0]}")
    kind = "jpeg" if png[:3] == b"\xff\xd8\xff" else "png"
    return f"data:image/{kind};base64," + base64.b64encode(png).decode()


def is_raster(v):
    return isinstance(v, str) and v.startswith("data:image/")


def clean_picture(src, what="picture", big=False):
    """Bild einer Welt: SVG-Text (Positivliste) oder PNG/WebP/JPEG (neu gerechnet)."""
    if isinstance(src, (bytes, bytearray)) and raster_kind(bytes(src)):
        return clean_raster(src, what, big)
    if is_raster(src):
        return clean_raster(src, what, big)
    if isinstance(src, (bytes, bytearray)):
        try:
            src = bytes(src).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise DesignError(f"{what}: not an SVG, PNG, WebP or JPEG file.")
    return clean_svg(src, what)


def strip_rasters(obj):
    """Fuer die Pruef-KIs und die Code-Ansicht: Rasterbilder durch einen kurzen Hinweis ersetzen (die KI liest Text, kein base64)."""
    if isinstance(obj, dict):
        return {k: strip_rasters(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [strip_rasters(v) for v in obj]
    if is_raster(obj):
        return f"[PNG picture, {len(obj) * 3 // 4 // 1000} KB, re-drawn by the server without metadata]"
    return obj


def clean_world(w):
    """Welt-Paket -> bereinigtes dict. Nur bekannte Felder, Anordnung/Bewegung aus festen Listen, Bilder per clean_svg, Woerter kurz und ohne Links."""
    if not isinstance(w, dict):
        raise DesignError("world: must be an object like {\"layout\": \"circle\", \"figures\": {...}}.")
    bad, out = [], {}
    for k in w:
        if k not in ("layout", "figures", "motion", "words", "levels", "buildings", "spots", "view"):
            bad.append(f"world: unknown field '{k}'. Allowed: layout, figures, motion, words, levels, buildings, spots, view.")
    lay = term("layout", w.get("layout"))  # alte Namen (orbits, harbour) und andere Woerter -> ein Begriff
    if lay not in LAYOUTS:
        bad.append(f"world.layout: one of {', '.join(LAYOUTS)}.")
    out["layout"] = lay
    figs = w.get("figures") if isinstance(w.get("figures"), dict) else None
    out["figures"] = {}
    if figs is None:
        bad.append("world.figures: an object with one SVG picture for lead, team and member (messenger and scenery are optional).")
        figs = {}
    mapped = {}
    for k0, v in figs.items():
        k = term("role", k0) if term("role", k0) in FIGURES else k0
        if k in mapped:
            bad.append(f"world.figures.{k0}: means '{k}', which is already there.")
        else:
            mapped[k] = v
    figs = mapped
    for k, v in figs.items():
        if k not in FIGURES:
            bad.append(f"world.figures.{k}: unknown. Allowed: {', '.join(FIGURES)}.")
        elif v:
            try:
                out["figures"][k] = clean_picture(v, f"world.figures.{k}", big=k in ("scenery", "ground"))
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
    for k0, v0 in mot.items():
        k, v = (term("role", k0) or k0), (term("motion", v0) or v0)
        if k not in MOTIONS:
            bad.append(f"world.motion.{k0}: unknown. Allowed: {', '.join(MOTIONS)}.")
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
        k = term("word", k) or k
        v = re.sub(r"\s+", " ", str(v or "")).strip()
        if k not in WORDS:
            bad.append(f"world.words.{k}: unknown. Allowed: {', '.join(WORDS)}.")
        elif not v:
            continue
        elif not WORD_RE.match(v) or WORD_BLOCK.search(v):
            bad.append(f"world.words.{k}: 1 to 24 characters, no links, no < > {{ }} [ ] | or backslash.")
        else:
            out["words"][k] = v
    out["spots"] = _clean_spots(w.get("spots"), bad)
    if lay == "scene":
        if not figs.get("scenery"):
            bad.append("world.figures.scenery: layout 'scene' needs the painted picture of the whole world as scenery.")
        if len(out["spots"]) < 2:
            bad.append("world.spots: layout 'scene' needs at least 2 spots like {\"x\": 50, \"y\": 34} (percent of the picture, the first is the main one).")
    if not out["spots"]:
        out.pop("spots")
    view = _clean_view(w.get("view"), bad)
    if view:
        out["view"] = view
    out["levels"] = _clean_levels(w.get("levels"), bad)
    out["buildings"] = _clean_buildings(w.get("buildings"), bad)
    if not out["levels"]:
        out.pop("levels")
    if not out["buildings"]:
        out.pop("buildings")
    if bad:
        raise DesignError(bad)
    return out


def _clean_view(v, bad):
    """world.view {"rotate": true, "tilt": true} -> nur die eingeschalteten Optionen. Fehlt = Welt steht gerade (kein Drehen, kein Neigen).
    "zoom" ist immer an: alte Werte (true/false) werden ignoriert, damit gespeicherte Welten weiter laufen."""
    if v is None:
        return {}
    if not isinstance(v, dict):
        bad.append('world.view: must be like {"rotate": true, "tilt": false}.')
        return {}
    out = {}
    for k, x in v.items():
        if k == "zoom":
            continue
        if k not in VIEW_OPTIONS:
            bad.append(f"world.view: unknown option '{str(k)[:30]}'. Options: {', '.join(VIEW_OPTIONS)} (zoom is always on).")
        elif not isinstance(x, bool):
            bad.append(f"world.view.{k}: true or false.")
        elif x:
            out[k] = True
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


def _clean_spots(sp, bad):
    """Feste Plaetze im gemalten Bild (Anordnung scene): x/y in Prozent (0 bis 100), hoechstens SPOTS_MAX. Reihenfolge = Wichtigkeit."""
    if sp in (None, []):
        return []
    if not isinstance(sp, list) or len(sp) > SPOTS_MAX:
        bad.append(f"world.spots: a list of at most {SPOTS_MAX} spots like {{\"x\": 50, \"y\": 34}}.")
        return []
    out = []
    for i, s in enumerate(sp):
        try:
            x, y = float(s["x"]), float(s["y"])
            if isinstance(s["x"], bool) or isinstance(s["y"], bool) or not (0 <= x <= 100 and 0 <= y <= 100):
                raise ValueError
        except (TypeError, KeyError, ValueError):
            bad.append(f"world.spots[{i}]: x and y are numbers from 0 to 100 (percent of the picture).")
            continue
        out.append({"x": round(x, 2), "y": round(y, 2)})
    return out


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
                fig = clean_picture(x["figure"], f"world.levels[{i}].figure")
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
        extra = set(b) - {"name", "points", "place", "size", "count", "sectors", "figure", "motion"}
        if extra:
            bad.append(f"{w}: unknown field '{sorted(extra)[0]}'. Allowed: name, points, place, size, count, sectors, figure, motion.")
            continue
        n0 = len(bad)
        name, pts = _word(b.get("name")), _points(b.get("points", 0))
        if not name:
            bad.append(f"{w}.name: 1 to 24 characters, no links, no < > {{ }} [ ] | or backslash.")
        if pts is None:
            bad.append(f"{w}.points: a whole number from 0 to {POINTS_MAX}.")
        place, size = term("place", b.get("place", "front")) or b.get("place"), term("size", b.get("size", "medium")) or b.get("size")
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
        mot = term("motion", b.get("motion", "none")) or b.get("motion")
        if mot not in BUILD_MOTIONS:
            bad.append(f"{w}.motion: one of {', '.join(BUILD_MOTIONS)}.")
        try:
            fig = clean_picture(b.get("figure"), f"{w}.figure")
        except DesignError as e:
            bad += e.problems
            fig = None
        if len(bad) == n0:
            nb = {"name": name, "points": pts, "place": place, "size": size, "count": cnt, "sectors": list(dict.fromkeys(sec)), "figure": fig}
            if mot != "none":
                nb["motion"] = mot  # nur wenn gesetzt: alte Welten bleiben Byte fuer Byte gleich
            out.append(nb)
    return out


def validate(raw):
    """Rohes Design (Text oder dict) -> bereinigtes dict. Alle Probleme auf einmal in DesignError."""
    if isinstance(raw, (str, bytes)):
        if len(raw) > MAX_TOTAL:
            raise DesignError(f"The file is larger than {MAX_TOTAL // 1_000_000} MB.")
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8-sig", errors="replace")
        n_ras = len(re.findall(r'"data:image/', raw))
        if len(re.sub(r'"data:image/[^"]*"', '""', raw)) > MAX_JSON:
            raise DesignError(f"The file is larger than {MAX_JSON // 1000} KB (PNG pictures not counted).")
        if n_ras > RASTER_MAX:
            raise DesignError(f"At most {RASTER_MAX} PNG/WebP/JPEG pictures in one design.")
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


# ---------- "Nur hochladen" (Wunsch ABI 2026-12-04: fuer Laien, Kunde laedt nur Bilder/ZIP hoch, CASORIX macht den Rest) ----------
# Rolle aus dem Dateinamen (en/de/tr), Reihenfolge/Punkte fest gerechnet, kein Zufall. Alles danach geht durch validate wie jedes Design.
AUTO_ROLES = (
    ("scenery", ("scenery", "kulisse", "background", "hintergrund", "arkaplan", "backdrop", "landscape", "landschaft")),
    ("ground", ("ground", "boden", "island", "insel", "zemin", "ada", "plot", "grund")),
    ("stage", ("growth", "wachstum", "stage", "stufe", "level", "asama", "seviye", "phase")),
    ("messenger", ("messenger", "bote", "bird", "vogel", "ship", "schiff", "boat", "boot", "rocket", "rakete", "kurye", "kus", "gemi", "courier")),
    ("member", ("member", "mitarbeiter", "agent", "worker", "employee", "staff", "calisan", "uye", "person", "mitglied")),
    ("team", ("team", "gruppe", "group", "ekip", "abteilung", "department", "squad", "quartier", "quarter", "viertel")),
    ("lead", ("lead", "leitung", "boss", "chef", "ceo", "main", "haupt", "lider", "yonetici", "king", "koenig", "head", "palace", "palast", "saray", "castle", "schloss")),
)
AUTO_TEAM_EXTRA = ("bazaar", "bazar", "market", "markt", "pazar", "carsi")  # Stadtviertel = Team (nur wenn noch kein Teambild da ist)
AUTO_SKIP = ("preview", "vorschau", "onizleme", "thumbnail", "screenshot", "cover")  # Vorschaubilder gehoeren nicht in die Welt
AUTO_LAYOUT_HINTS = (("row", ("ship", "schiff", "hafen", "harbour", "harbor", "lighthouse", "leuchtturm", "liman", "gemi", "boat", "pier")),
                     ("circle", ("sun", "sonne", "planet", "moon", "mond", "star", "stern", "gunes", "gezegen", "space", "kosmos", "cosmos")),
                     ("network", ("atom", "molek", "molec", "cell", "zelle", "neuron", "node", "knoten")),
                     ("grid", ("house", "haus", "city", "stadt", "town", "ev", "sehir", "building", "gebaeude")))
AUTO_POINTS = (0, 100, 300, 700, 1500, 3000)
AUTO_MAX_FILES = 40


def _auto_tokens(name):
    base = re.sub(r"\.(svg|png|webp|jpe?g)$", "", str(name).rsplit("/", 1)[-1], flags=re.I).lower()
    base = base.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").replace("ı", "i").replace("ş", "s").replace("ç", "c").replace("ğ", "g")
    return base, [t for t in re.split(r"[^a-z0-9]+", base) if t]


def _auto_label(name, drop=()):
    """Lesbarer Name aus dem Dateinamen ohne Rollenwort und Nummer, z. B. 'wachstum-02-jungbaum.svg' -> 'Jungbaum'."""
    stem = re.sub(r"\.(svg|png|webp|jpe?g)$", "", str(name).rsplit("/", 1)[-1], flags=re.I)
    parts = [p for p in re.split(r"[-_.\s]+", stem) if p and not p.isdigit() and _auto_tokens(p)[0] not in drop]
    label = " ".join(parts)[:24].strip() or "Picture"
    label = label[:1].upper() + label[1:]
    return label if WORD_RE.match(label) and not WORD_BLOCK.search(label) else "Picture"


PLAN_NAMES = ("world.json", "casorix.json", "casorix-world.json", "hyperstead.json", "hyperstead-world.json")  # Einstelldatei im ZIP (Wunsch ABI 2026-12-13)
PLAN_ROLES = ROLES
PLAN_TOP = ("name", "description", "layout", "words", "motion", "pictures", "spots", "view")  # spots = Plaetze im Gemaelde (Anordnung scene, Wunsch ABI 2026-12-15)
PLAN_PIC = {"lead": ("motion",), "team": ("motion",), "member": ("motion",), "messenger": ("motion",), "scenery": (), "ground": (), "skip": (),
            "stage": ("name", "points"), "building": ("name", "points", "place", "size", "count", "sectors", "motion")}
PLAN_MAX = 100_000
PIC_EXT = (".svg", ".png", ".webp", ".jpg", ".jpeg")
# Feldnamen gehoeren zur selben Begriffsliste: andere Namen -> genau ein Feld
SYNONYMS["field"] = {**dict.fromkeys(("title", "world_name", "worldname"), "name"), **dict.fromkeys(("text", "summary", "about", "desc", "shop_text"), "description"),
                     **dict.fromkeys(("arrangement", "style", "structure", "type", "map", "layout_type"), "layout"),
                     **dict.fromkeys(("labels", "terms", "vocabulary", "names", "wording", "glossary"), "words"),
                     **dict.fromkeys(("animation", "animations", "movement", "movements", "motions", "moves"), "motion"),
                     **dict.fromkeys(("camera", "kamera", "controls", "view_options"), "view"),
                     **dict.fromkeys(("hotspots", "places", "positions", "slots", "pins", "plaetze", "noktalar"), "spots"),
                     **dict.fromkeys(("assets", "images", "files", "pics", "picture", "graphics", "sprites", "artwork", "art", "bilder", "gorseller"), "pictures")}
SYNONYMS["pic_field"] = {**dict.fromkeys(("type", "kind", "category", "use", "as"), "role"), **dict.fromkeys(("animation", "movement", "move", "anim"), "motion"),
                         **dict.fromkeys(("title", "label", "caption"), "name"),
                         **dict.fromkeys(("score", "min_points", "unlock", "unlock_at", "from_points", "threshold", "from", "at", "point"), "points"),
                         **dict.fromkeys(("position", "where", "location", "spot"), "place"), **dict.fromkeys(("scale",), "size"),
                         **dict.fromkeys(("amount", "number", "copies", "quantity", "times"), "count"),
                         **dict.fromkeys(("sector", "industries", "industry", "branches"), "sectors")}
CANON["field"] = PLAN_TOP
CANON["pic_field"] = ("role", "motion", "name", "points", "place", "size", "count", "sectors")
PLAN_LEFT_OUT = {**dict.fromkeys(("palette", "colors", "colours", "color", "colour", "theme_colors", "font", "fonts"), "colours and font are chosen in the studio"),
                 **dict.fromkeys(("growth", "levels", "stages", "buildings", "city_growth", "evolution"), "growth is set per picture with role stage or building"),
                 **dict.fromkeys(("zoom", "zooming", "can_zoom"), "zoom is always on, it is not an option"),
                 **dict.fromkeys(("version", "schema", "$schema", "format", "generator", "author"), "not needed")}
PIC_FILE_KEYS = ("file", "filename", "file_name", "src", "path", "image", "picture", "asset")


def _plan_note(notes, text):
    if notes is not None and text not in notes and len(notes) < 40:
        notes.append(text)


def parse_plan(text, notes=None):
    """Einstelldatei world.json -> bereinigtes dict nur mit den Begriffen aus der einen Liste. Fuer Laien nachsichtig (Wunsch ABI 2026-12-13):
    andere Woerter werden ueber SYNONYMS zugeordnet, Unbekanntes wird weggelassen, beides als Hinweis in `notes` (kein Fehler).
    Fehler (DesignError) nur, wenn die Datei gar nicht lesbar ist. Inhalt ist Daten eines Fremden: nichts wird ausgefuehrt,
    Bilder nur per Dateiname aus demselben Upload, alle Werte gehen danach noch durch clean_world/validate."""
    if isinstance(text, (bytes, bytearray)):
        if len(text) > PLAN_MAX:
            raise DesignError(f"world.json: at most {PLAN_MAX // 1000} KB.")
        try:
            text = bytes(text).decode("utf-8-sig")
        except UnicodeDecodeError:
            raise DesignError("world.json: must be UTF-8 text.")
    try:
        j = json.loads(text)
    except ValueError as e:
        raise DesignError(f"world.json: not valid JSON ({str(e)[:80]}).")
    if not isinstance(j, dict):
        raise DesignError("world.json: must be an object like {\"layout\": \"grid\", \"pictures\": {...}}.")
    say = lambda t: _plan_note(notes, "world.json: " + t)  # noqa: E731
    out = {}
    for k0, v in j.items():
        k = term("field", str(k0))
        if k is None:
            why = PLAN_LEFT_OUT.get(re.sub(r"[\s\-]+", "_", str(k0).strip().lower()), f"not a field (fields: {', '.join(PLAN_TOP)})")
            say(f"'{str(k0)[:40]}' was left out: {why}.")
            continue
        if k != k0:
            say(f"read '{str(k0)[:40]}' as '{k}'.")
        if k in out:
            say(f"'{str(k0)[:40]}' came twice, the first one counts.")
            continue
        out[k] = v
    res = {}
    for k in ("name", "description"):
        if isinstance(out.get(k), str) and out[k].strip():
            res[k] = out[k].strip()[:400]
    if "layout" in out:
        lay = term("layout", out["layout"])
        if lay:
            res["layout"] = lay
            if lay != out["layout"]:
                say(f"layout '{str(out['layout'])[:30]}' means '{lay}'.")
        else:
            say(f"layout '{str(out['layout'])[:30]}' is unknown, CASORIX chooses one. Layouts: {', '.join(LAYOUTS)}.")
    if "words" in out:
        res["words"] = {}
        for k0, v in (out["words"].items() if isinstance(out["words"], dict) else ()):
            k = term("word", str(k0))
            if k is None:
                say(f"words.{str(k0)[:30]} was left out. Words: {', '.join(WORDS)}.")
            elif _word(v) is None:
                say(f"words.{k}: 1 to 24 characters, no links; left out.")
            else:
                res["words"].setdefault(k, _word(v))
        if not isinstance(out["words"], dict):
            say("words must be like {\"company\": \"Town\"}; left out.")
    if "motion" in out:
        res["motion"] = {}
        for k0, v in (out["motion"].items() if isinstance(out["motion"], dict) else ()):
            k = term("role", str(k0))
            if k not in MOTIONS:
                say(f"motion.{str(k0)[:30]} was left out: motion is set for {', '.join(MOTIONS)}; growth comes from pictures with role stage or building.")
                continue
            m = term("motion", v)
            if m not in MOTIONS[k]:
                say(f"motion.{k}: '{str(v)[:30]}' is not possible here and was left out. Choices: {', '.join(MOTIONS[k])}.")
                continue
            if m != v:
                say(f"motion.{k}: read '{str(v)[:30]}' as '{m}'.")
            res["motion"][k] = m
        if not isinstance(out["motion"], dict):
            say("motion must be like {\"team\": \"sway\"}; left out.")
    if "spots" in out:  # Plaetze im Gemaelde (Anordnung scene): ungueltige Plaetze fallen weg, mit Hinweis
        bad = []
        sp = _clean_spots(out["spots"], bad)
        for b in bad:
            say(b.replace("world.", "", 1) + " Left out.")
        if sp:
            res["spots"] = sp
    if "view" in out:  # Drehen/Neigen (Standard aus); zoom ist immer an
        vv, res["view"] = out["view"], {}
        for k0, x in (vv.items() if isinstance(vv, dict) else ()):
            k = {"turn": "rotate", "rotation": "rotate", "spin": "rotate", "drehen": "rotate", "neigen": "tilt", "incline": "tilt", "pitch": "tilt"}.get(str(k0).strip().lower(), str(k0).strip().lower())
            if k in ("zoom", "zooming"):
                say("view.zoom was left out: zoom is always on.")
            elif k not in VIEW_OPTIONS:
                say(f"view.{str(k0)[:30]} was left out. Options: {', '.join(VIEW_OPTIONS)}.")
            elif x in (True, "true", "yes", "on", 1):
                res["view"][k] = True
            elif x not in (False, "false", "no", "off", 0, None):
                say(f"view.{k}: true or false; left out.")
        if not isinstance(vv, dict):
            say('view must be like {"rotate": true, "tilt": false}; left out.')
        if not res["view"]:
            res.pop("view")
    pics = out.get("pictures", {})
    if isinstance(pics, list):  # Liste [{"file": "a.png", "role": ...}] (so schreiben es viele Chatbots) -> {Dateiname: {...}}
        conv = {}
        for c in pics:
            if isinstance(c, dict):
                fk = next((x for x in PIC_FILE_KEYS if isinstance(c.get(x), str)), None) or \
                     ("name" if isinstance(c.get("name"), str) and c["name"].lower().endswith(PIC_EXT) else None)
                if fk:
                    conv.setdefault(c[fk], {x: y for x, y in c.items() if x != fk})
                    continue
            say("an entry in pictures has no file name and was left out.")
        pics = conv
    elif not isinstance(pics, dict):
        say("pictures must be like {\"file.png\": {\"role\": \"lead\"}}; left out.")
        pics = {}
    res["pictures"] = {}
    for fn0, c in list(pics.items())[:AUTO_MAX_FILES * 2]:
        fn = str(fn0).replace("\\", "/").rsplit("/", 1)[-1].strip()
        if fn != str(fn0):
            say(f"'{str(fn0)[:60]}': only the file name counts, read as '{fn}'.")
        if not fn.lower().endswith(PIC_EXT) or not 0 < len(fn) <= 120:
            say(f"pictures.{fn[:60]}: not a picture file (svg, png, webp, jpg); left out.")
            continue
        if isinstance(c, str):  # "file.png": "lead"
            c = {"role": c}
        if not isinstance(c, dict):
            say(f"pictures.{fn}: must be like {{\"role\": \"lead\"}}; left out.")
            continue
        c2 = {}
        for k0, v in c.items():
            k = term("pic_field", str(k0))
            if k is None:
                say(f"pictures.{fn}: '{str(k0)[:30]}' was left out (fields: role, motion, name, points, place, size, count, sectors).")
            elif k not in c2:
                c2[k] = v
        role = term("role", c2.get("role"))
        if role is None:
            say(f"pictures.{fn}: role '{str(c2.get('role'))[:30]}' is unknown, the file name decides. Roles: {', '.join(ROLES)}.")
            continue
        if role != c2.get("role"):
            say(f"pictures.{fn}: read role '{str(c2.get('role'))[:30]}' as '{role}'.")
        e = {"role": role}
        for k, v in c2.items():
            if k == "role":
                continue
            if k not in PLAN_PIC[role]:
                say(f"pictures.{fn}: '{k}' does not fit role {role} and was left out.")
                continue
            if k == "motion":
                m = term("motion", v)
                ok = BUILD_MOTIONS if role == "building" else MOTIONS.get(role, ())
                if m not in ok:
                    say(f"pictures.{fn}.motion: '{str(v)[:30]}' is not possible for {role}; choices: {', '.join(ok)}.")
                    continue
                if m != v:
                    say(f"pictures.{fn}.motion: read '{str(v)[:30]}' as '{m}'.")
                e[k] = m
            elif k in ("place", "size"):
                t = term(k, v)
                if t is None:
                    say(f"pictures.{fn}.{k}: '{str(v)[:30]}' is unknown; choices: {', '.join(CANON[k])}.")
                    continue
                if t != v:
                    say(f"pictures.{fn}.{k}: read '{str(v)[:30]}' as '{t}'.")
                e[k] = t
            elif k == "name":
                if _word(v) is None:
                    say(f"pictures.{fn}.name: 1 to 24 characters, no links; the file name is used.")
                    continue
                e[k] = _word(v)
            elif k in ("points", "count"):
                n = _points(v)
                if n is None or (k == "count" and not 1 <= n <= BUILD_COUNT_MAX):
                    say(f"pictures.{fn}.{k}: " + ("a whole number from 0." if k == "points" else f"1 to {BUILD_COUNT_MAX}.") + " Left out.")
                    continue
                e[k] = n
            elif k == "sectors":
                vs = v if isinstance(v, list) else [v]
                good = [x for x in vs if x in SECTORS]
                if len(good) != len(vs):
                    say(f"pictures.{fn}.sectors: only {', '.join(SECTORS)} count.")
                e[k] = list(dict.fromkeys(good))
        res["pictures"][fn] = e
    if not res["pictures"]:
        res.pop("pictures")
    return res


def _apply_plan(files, plan, notes=None):
    """Einstelldatei -> {datei im Upload: einstellungen}. Dateinamen ohne Ordner, gross/klein egal. Nicht vorhandene Dateien -> Hinweis."""
    pics = plan.get("pictures") or {}
    names = {}
    for f in files:
        names.setdefault(f.replace("\\", "/").rsplit("/", 1)[-1].lower(), f)
    out = {}
    for fn, c in pics.items():
        f = names.get(fn.lower())
        if f is None:
            _plan_note(notes, f"world.json pictures.{fn}: there is no picture with this name in the upload; left out.")
        else:
            out[f] = c
    return out


def auto_world(files, motion=True, layout="", name="", plan=None, notes=None, rotate=False, tilt=False):
    """{dateiname: svg} -> fertiges Welt-Paket. Fehlende Pflichtbilder werden aus vorhandenen ergaenzt, Wachstum (Stufen + Gebaeude)
    entsteht aus den Stufenbildern und den uebrigen Bildern. Wirft DesignError mit verstaendlicher Meldung.
    plan = gepruefte Einstelldatei (parse_plan): legt Rolle, Stufen, Gebaeude und Bewegung je Bild fest; was sie nicht nennt, laeuft wie bisher ueber den Dateinamen."""
    planned = _apply_plan(files, plan, notes) if plan else {}
    if not files or all(any(t in AUTO_SKIP for t in _auto_tokens(f)[1]) for f in files):
        raise DesignError("Please upload at least one picture (SVG, PNG, WebP or JPEG) or a ZIP with pictures.")
    if len(files) > AUTO_MAX_FILES:
        raise DesignError(f"At most {AUTO_MAX_FILES} pictures at once.")
    roles, stages, extra, fixed = {}, [], [], []
    for fn in sorted(files, key=lambda x: _auto_tokens(x)[0]):
        base, toks = _auto_tokens(fn)
        pc = planned.get(fn)
        if (pc or {}).get("role") == "skip" or (not pc and any(t in AUTO_SKIP for t in toks)):
            continue
        if pc:
            role = pc["role"]
        else:
            role = next((r for r, keys in AUTO_ROLES if any(t.startswith(k) or k in base for t in toks for k in keys if len(k) > 3 or t == k)), None)
            if role is None and "team" not in roles and any(k in base for k in AUTO_TEAM_EXTRA):
                role = "team"
        data = files[fn]
        if role not in ("scenery", "ground") and isinstance(data, (bytes, bytearray)) and raster_kind(bytes(data)):
            data = cut_plain_background(bytes(data))  # Gebaeude auf weissem/grauem Grund -> freigestellt
        svg = clean_picture(data, fn.rsplit("/", 1)[-1], big=True)  # SVG oder PNG/WebP/JPEG; clean_world verkleinert Figuren danach
        if pc and role == "building":  # Gebaeude genau wie in der Einstelldatei, nicht automatisch verteilt
            b = {"name": pc.get("name") or _auto_label(fn), "points": pc.get("points", 0), "place": pc.get("place", "front"), "size": pc.get("size", "medium"),
                 "count": pc.get("count", 1), "sectors": pc.get("sectors", []), "figure": svg}
            if pc.get("motion", "none") != "none":
                b["motion"] = pc["motion"]
            fixed.append(b)
            continue
        if pc and role == "stage":
            stages.append((pc.get("points", 0), fn, svg, pc.get("name")))
            continue
        if pc and role in roles:  # in der Datei ausdruecklich genannt: gewinnt gegen ein per Namen erkanntes Bild
            if roles[role][0] not in planned:
                extra.append(roles[role])
            else:
                extra.append((fn, svg))
                continue
        if pc:
            roles[role] = (fn, svg)
            continue
        if role == "stage":
            num = next((int(t) for t in toks if t.isdigit()), len(stages) + 1)
            stages.append((num, fn, svg, None))
        elif role and role not in roles:
            roles[role] = (fn, svg)
        elif role == "messenger" and any(k in base for k in ("vogel", "bird", "ship", "schiff")):
            extra.append(roles["messenger"])  # Vogel/Schiff ist der bessere Bote, der andere wird ein Gebaeude
            roles["messenger"] = (fn, svg)
        else:
            extra.append((fn, svg))
    # Stufen: aus der Einstelldatei mit ihren Punkten, sonst nach Nummer im Dateinamen mit den festen Punkten AUTO_POINTS
    auto_st = sorted((x for x in stages if x[3] is None), key=lambda x: (x[0], x[1]))
    eff = [(AUTO_POINTS[min(i, len(AUTO_POINTS) - 1)], fn, sv, None) for i, (_, fn, sv, _n) in enumerate(auto_st)] + [x for x in stages if x[3] is not None]
    stages = sorted(eff, key=lambda x: (x[0], x[1]))[:LEVELS_MAX]
    own_growth = any(c.get("role") in ("stage", "building") for c in planned.values())  # Einstelldatei bestimmt das Wachstum selbst
    pics = [x[2] for x in stages] + [sv for _, sv in extra]
    fig = {r: v[1] for r, v in roles.items()}
    # Pflichtbilder ergaenzen: Leitung <- hoechste Stufe <- irgendein Bild; Team <- Leitung; Mitglied <- erste Stufe <- Team
    if not fig and not pics and fixed:
        pics = [fixed[0]["figure"]]
    fig.setdefault("lead", stages[-1][2] if stages else (pics[0] if pics else next(iter(fig.values()))))
    fig.setdefault("team", fig["lead"])
    fig.setdefault("member", stages[0][2] if stages else fig["team"])
    plan = plan or {}
    lay = plan.get("layout") if plan.get("layout") in LAYOUTS else (term("layout", layout) or "")
    if not lay and len(plan.get("spots") or ()) >= 2:  # Plaetze ohne Anordnung = gemalte Welt
        lay = "scene"
    if not lay:
        names = " ".join(_auto_tokens(f)[0] for f in files) + " " + str(name).lower()
        toks = set(re.split(r"[^a-z0-9]+", names))
        lay = next((l for l, keys in AUTO_LAYOUT_HINTS if any((k in names) if len(k) > 3 else (k in toks) for k in keys)), "tree")
    drop = ("growth", "wachstum", "stage", "stufe", "level", "asama", "seviye", "phase")
    levels = [{"name": pn or _auto_label(fn, drop), "points": pts, "figure": sv} for pts, fn, sv, pn in stages]
    if stages and "lead" in roles and len(levels) < LEVELS_MAX and not own_growth:  # eigenes Leitungsbild = groesste Stufe nach allen Stufenbildern
        levels.append({"name": "Full grown" if lay == "tree" else "Capital", "points": AUTO_POINTS[len(levels)]})
    # Gebaeude: aus der Einstelldatei genau so; sonst fuellt sich der Ort mit den Bildern, die es gibt (gleiche Reihenfolge = gleiches Bild)
    top = stages[-1][0] if stages else 300
    ladder = sorted({p for p in AUTO_POINTS if p > 0})
    bl = list(fixed)
    if not own_growth:
        for i, (_, fn, sv, _n) in enumerate(stages[:-1] if len(stages) > 1 else []):
            at = AUTO_POINTS[min(i + 2, len(AUTO_POINTS) - 1)]
            for side in ("left", "right"):
                bl.append({"name": _auto_label(fn, drop), "points": at, "place": side, "size": "medium", "count": 1, "sectors": [], "figure": sv})
    for i, (fn, sv) in enumerate(extra[:8]):
        bl.append({"name": _auto_label(fn, ("bote", "messenger")), "points": ladder[min(i + 1, len(ladder) - 1)], "place": ("front", "back", "front", "back")[i % 4],
                   "size": "small" if i % 2 == 0 else "medium", "count": 1, "sectors": [], "figure": sv})
    if not own_growth and "team" in roles:
        bl.append({"name": "Grove" if lay == "tree" else "Quarter", "points": max(700, top), "place": "back", "size": "large", "count": 3, "sectors": [], "figure": fig["team"]})
    if not own_growth and stages:
        ring = stages[min(1, len(stages) - 1)][2]
        bl.append({"name": "Edge", "points": max(1500, top), "place": "ring", "size": "medium", "count": 8, "sectors": [], "figure": ring})
    mot = ({"lead": "pulse" if lay == "row" else "none", "team": "circle" if lay == "circle" else "sway", "member": "circle" if lay == "circle" else "sway",
            "messenger": "pause" if lay == "row" else "travel"} if motion else {"lead": "none", "team": "none", "member": "none", "messenger": "none"})
    mot.update(plan.get("motion") or {})  # Bewegung je Rolle aus der Einstelldatei ...
    for fn, c in planned.items():  # ... und je Bild (gilt fuer die Rolle, die das Bild hat)
        if c.get("role") in MOTIONS and "motion" in c and roles.get(c["role"], ("",))[0] == fn:
            mot[c["role"]] = c["motion"]
    words = {"world": _auto_label(name) if name else "My world"}
    words.update({k: v for k, v in (plan.get("words") or {}).items()})
    w = {"layout": lay, "figures": fig, "words": words, "motion": mot}
    if levels:
        w["levels"] = levels
    if bl:
        w["buildings"] = bl[:BUILDINGS_MAX]
    if plan.get("spots"):
        w["spots"] = plan["spots"]
    view = dict(plan.get("view") or {})  # Haken im Studio schalten zusaetzlich ein, nie aus
    if rotate:
        view["rotate"] = True
    if tilt:
        view["tilt"] = True
    if view:
        w["view"] = view
    return clean_world(w)
