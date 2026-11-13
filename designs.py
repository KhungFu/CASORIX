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
MAX_JSON = 200_000
MAX_SVG = 100_000
MAX_NODES = 2500
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._&'-]{1,48}[A-Za-z0-9.]$")
HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
RGB_RE = re.compile(r"^rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*(?:,\s*(?:0|1|0?\.\d{1,3})\s*)?\)$")
SVG_NS = "{http://www.w3.org/2000/svg}"
SVG_TAGS = {"svg", "g", "defs", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "linearGradient", "radialGradient", "stop", "clipPath", "mask", "title", "desc", "use", "symbol", "pattern"}
SVG_ATTRS = {"id", "class", "d", "x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "width", "height", "viewBox", "preserveAspectRatio", "points", "fill", "stroke",
             "stroke-width", "stroke-linecap", "stroke-linejoin", "stroke-opacity", "fill-opacity", "opacity", "transform", "offset", "stop-color", "stop-opacity", "gradientUnits",
             "gradientTransform", "fx", "fy", "fill-rule", "clip-rule", "clip-path", "mask", "patternUnits", "patternTransform", "href", "xmlns", "version", "stroke-dasharray", "stroke-dashoffset"}
PAINT_OK = re.compile(r"^(none|currentColor|#[0-9a-fA-F]{3,8}|rgba?\([\d\s,.%]+\)|url\(#[A-Za-z0-9_-]{1,40}\)|[a-z]{3,20})$")
NUM_OK = re.compile(r"^[-+0-9eE.,\s%a-zA-Z()#]{0,2000}$")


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
            if name == "href" and not re.fullmatch(r"#[A-Za-z0-9_-]{1,40}", v):
                raise DesignError(f"{what}: links are only allowed to shapes inside the same graphic (#name).")
            if name in ("fill", "stroke", "stop-color") and not PAINT_OK.match(v.strip()):
                raise DesignError(f"{what}: the value of '{name}' is not allowed.")
            if name in ("clip-path", "mask") and not re.fullmatch(r"url\(#[A-Za-z0-9_-]{1,40}\)", v.strip()):
                raise DesignError(f"{what}: the value of '{name}' is not allowed.")
            if name not in ("fill", "stroke", "stop-color", "clip-path", "mask", "href", "xmlns", "class", "id") and not NUM_OK.match(v):
                raise DesignError(f"{what}: the value of '{name}' has odd characters.")
    return src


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
    known = {"name", "description", "price_cents", "colors", "colors_light", "font", "logo_svg", "background_svg", "version"}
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
    if not out.get("colors") and not raw.get("logo_svg") and not raw.get("background_svg"):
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
            "logo": d.get("logo_svg", ""), "background": d.get("background_svg", "")}


def revalidate_for_use(stored_json):
    """Vor jeder Auslieferung noch einmal pruefen (falls die Datenbank veraendert wurde)."""
    return css_for(validate(stored_json))
