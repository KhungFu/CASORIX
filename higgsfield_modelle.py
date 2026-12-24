"""Higgsfield-Modelle fuer Bild und Video, Auswahl je Firma (Wunsch ABI 2026-12-24).
Reine Daten und Rechnung, ohne Netz und Datenbank. Quelle: Eingabeschemata auf docs.higgsfield.ai/docs/models (Stand 2026-12-24).
Viele Modelle lehnen unbekannte Felder ab, darum schickt body() nur, was das Schema des Endpunkts nennt.
app.py speichert die Auswahl in settings `higgsfield:<pid>`: {"image": {"models": [...], "default": id}, "video": {...}}."""


class ChoiceError(ValueError):
    """Eingabe oder Modellwahl passt nicht."""


DOCS = "https://docs.higgsfield.ai/docs/models"
PROMPT_MAX = 7000  # kleinere Grenzen stehen am Modell (prompt=)

# (Kennung = Endpunkt nur aus Text, Name, Felder, Endpunkt mit Bild oder None, dessen Felder oder None = dieselben)
# aspect = erlaubte Seitenverhaeltnisse, res = Aufloesungen, secs = (von, bis) bzw. mit only oder drei Werten eine Auswahl,
# secs_default = Laenge ist Pflicht, image = (Feld, hoechstens so viele Bilder)
IMAGE = [
    ("alibaba/qwen-image-3/text-to-image", "Qwen Image 3",
     dict(aspect="1:1 2:3 3:2 3:4 4:3 7:9 9:7 9:16 16:9 21:9", res="1k 2k"),
     "alibaba/qwen-image-3/edit",
     dict(aspect="1:1 2:3 3:2 3:4 4:3 7:9 9:7 9:16 16:9 21:9", res="1k 2k", image=("image_urls", 3))),
    ("meta/muse-image-2.0/text-to-image", "Muse Image 2.0",
     dict(aspect="1:1 16:9 9:16 4:3 3:4 3:2 2:3 4:5 5:4 21:9", res="1k 2k"),
     "meta/muse-image-2.0/edit",
     dict(aspect="1:1 16:9 9:16 4:3 3:4 3:2 2:3 4:5 5:4 21:9", res="1k 2k", image=("image_urls", 10))),
    ("higgsfield-ai/soul/v2/standard", "Soul 2",
     dict(aspect="9:16 16:9 4:3 3:4 1:1 2:3 3:2", res="720p 1080p"),
     None, None),
    ("higgsfield-ai/soul/cinema", "Soul Cinema",
     dict(aspect="9:16 16:9 4:3 3:4 1:1 2:3 3:2", res="720p 1080p"),
     None, None),
    ("higgsfield-ai/soul/standard", "Soul",
     dict(aspect="9:16 16:9 4:3 3:4 1:1 2:3 3:2", res="720p 1080p", image=("image_reference_url", 1)),
     "higgsfield-ai/soul/standard", None),
    ("marketing-studio/image", "Marketing Studio Image",
     dict(prompt=5000, aspect="1:1 3:2 2:3 4:3 3:4 16:9 9:16 21:9", res="1k 2k 4k", image=("image_urls", 16)),
     "marketing-studio/image", None),
    ("marketing-studio/image/flare", "Marketing Studio Image Flare",
     dict(prompt=5000, aspect="1:1 3:2 2:3 4:3 3:4 16:9 9:16 21:9", res="1k 2k 4k", image=("image_urls", 16)),
     "marketing-studio/image/flare", None),
    ("marketing-studio/image/sunburst", "Marketing Studio Image Sunburst",
     dict(prompt=5000, aspect="1:1 3:2 2:3 4:3 3:4 16:9 9:16 21:9", res="1k 2k 4k", image=("image_urls", 16)),
     "marketing-studio/image/sunburst", None),
    ("xai/grok-imagine-image-2.0", "Grok Imagine Image 2.0",
     dict(aspect="1:1 1:2 2:1 3:2 2:3 4:3 3:4 16:9 9:16", res="1k 2k", image=("image_urls", 10)),
     "xai/grok-imagine-image-2.0", None),
    ("ideogram/v4.0", "Ideogram 4.0",
     dict(prompt=2048, aspect="1:1 1:2 2:1 2:3 3:2 4:5 5:4 9:16 16:9 5:8 8:5 3:4 4:3 9:22 22:9 9:23 23:9 3:8 8:3 5:12 12:5 1:3 3:1", image=("image_url", 1)),
     "ideogram/v4.0", None),
    ("z-image/turbo", "Z-Image Turbo",
     dict(prompt=800, aspect="1:1 2:3 3:2 3:4 4:3 7:9 9:7 9:16 16:9 21:9", res="1k 2k"),
     None, None),
    ("recraft/v4.1/text-to-image", "Recraft 4.1",
     dict(aspect="1:1 2:1 1:2 3:2 2:3 4:3 3:4 5:4 4:5 6:10 14:10 10:14 16:9 9:16", res="1k"),
     None, None),
    ("recraft/v4.1/pro/text-to-image", "Recraft 4.1 Pro",
     dict(aspect="1:1 2:1 1:2 3:2 2:3 4:3 3:4 5:4 4:5 6:10 14:10 10:14 16:9 9:16", res="2k"),
     None, None),
    ("recraft/v4.1/utility/text-to-image", "Recraft 4.1 Utility",
     dict(aspect="1:1 2:1 1:2 3:2 2:3 4:3 3:4 5:4 4:5 6:10 14:10 10:14 16:9 9:16", res="1k"),
     None, None),
    ("recraft/v4.1/utility/pro/text-to-image", "Recraft 4.1 Utility Pro",
     dict(aspect="1:1 2:1 1:2 3:2 2:3 4:3 3:4 5:4 4:5 6:10 14:10 10:14 16:9 9:16", res="2k"),
     None, None),
]
VIDEO = [
    ("minimax/h3/text-to-video", "MiniMax H3",
     dict(aspect="21:9 16:9 4:3 1:1 3:4 9:16", res="2K", secs=(5, 15)),
     "minimax/h3/image-to-video",
     dict(aspect="21:9 16:9 4:3 1:1 3:4 9:16", res="2K", secs=(5, 15), image=("image_url", 1))),
    ("minimax/hailuo-2.3/standard/text-to-video", "MiniMax Hailuo 2.3",
     dict(secs=(6, 10), only=True),
     "minimax/hailuo-2.3/standard/image-to-video",
     dict(secs=(6, 10), only=True, image=("image_url", 1))),
    ("kling-video/v2.5-turbo/pro/text-to-video", "Kling 2.5 Turbo Pro",
     dict(secs=(5, 10), only=True),
     "kling-video/v2.5-turbo/pro/image-to-video",
     dict(secs=(5, 10), only=True, image=("image_url", 1))),
    ("kling-video/v2.6/pro/text-to-video", "Kling 2.6 Pro",
     dict(aspect="16:9 9:16 1:1", secs=(5, 10), only=True),
     "kling-video/v2.6/pro/image-to-video",
     dict(aspect="16:9 9:16 1:1", secs=(5, 10), only=True, image=("image_url", 1))),
    ("kling-video/v3.0/std/text-to-video", "Kling 3.0 Standard",
     dict(aspect="16:9 9:16 1:1", secs=(3, 15)),
     "kling-video/v3.0/std/image-to-video",
     dict(secs=(3, 15), image=("image_url", 1))),
    ("kling-video/v3.0/pro/text-to-video", "Kling 3.0 Pro",
     dict(aspect="16:9 9:16 1:1", secs=(3, 15)),
     "kling-video/v3.0/pro/image-to-video",
     dict(secs=(3, 15), image=("image_url", 1))),
    ("kling-video/v3.0/4k/text-to-video", "Kling 3.0 4K",
     dict(aspect="16:9 9:16 1:1", secs=(3, 15)),
     "kling-video/v3.0/4k/image-to-video",
     dict(secs=(3, 15), image=("image_url", 1))),
    ("kling-video/v3.0-turbo/text-to-video", "Kling 3.0 Turbo",
     dict(aspect="16:9 9:16 1:1", res="720p 1080p", secs=(3, 15)),
     "kling-video/v3.0-turbo/image-to-video",
     dict(res="720p 1080p", secs=(3, 15), image=("image_url", 1))),
    ("kling-video/v4.5-preview/text-to-video", "Kling 4.5 Preview",
     dict(aspect="21:9 16:9 4:3 1:1 3:4 9:16", res="480p 1080p", secs=(3, 45)),
     "kling-video/v4.5-preview/image-to-video",
     dict(res="480p 1080p", secs=(3, 45), image=("image_url", 1))),
    ("bytedance/seedance-2.0/text-to-video", "Seedance 2.0",
     dict(aspect="16:9 4:3 1:1 3:4 9:16 21:9", res="480p 720p 1080p 4k", secs=(4, 15)),
     "bytedance/seedance-2.0/image-to-video",
     dict(res="480p 720p 1080p 4k", secs=(4, 15), image=("image_url", 1))),
    ("bytedance/seedance-2.5/text-to-video", "Seedance 2.5",
     dict(aspect="16:9 4:3 1:1 3:4 9:16 21:9", res="480p 720p 1080p", secs=(4, 30)),
     "bytedance/seedance-2.5/image-to-video",
     dict(res="480p 720p 1080p", secs=(4, 30), image=("image_url", 1))),
    ("wan/v2.6/text-to-video", "Wan 2.6",
     dict(res="720p 1080p", secs=(5, 10, 15)),
     "wan/v2.6/image-to-video",
     dict(res="480p 720p 1080p", secs=(5, 10, 15), image=("image_url", 1))),
    ("wan/v2.7/text-to-video", "Wan 2.7",
     dict(aspect="16:9 9:16 1:1 4:3 3:4", res="720p 1080p", secs=(2, 15)),
     "wan/v2.7/image-to-video",
     dict(res="720p 1080p", secs=(2, 15), image=("image_url", 1))),
    ("alibaba/wan-3.0/text-to-video", "Wan 3.0",
     dict(aspect="16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p", secs=(2, 30)),
     "alibaba/wan-3.0/image-to-video",
     dict(aspect="16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p", secs=(2, 30), image=("image_url", 1))),
    ("alibaba/wan-3.0-prime/text-to-video", "Wan 3.0 Prime",
     dict(aspect="16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p", secs=(2, 30)),
     "alibaba/wan-3.0-prime/image-to-video",
     dict(aspect="16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p", secs=(2, 30), image=("image_url", 1))),
    ("alibaba/happy-wan/text-to-video", "Happy Wan",
     dict(aspect="21:9 16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p", secs=(2, 45)),
     "alibaba/happy-wan/image-to-video",
     dict(aspect="21:9 16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p", secs=(2, 45), image=("image_url", 1))),
    ("alibaba/happy-wan-prime/text-to-video", "Happy Wan Prime",
     dict(aspect="21:9 16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p 4k", secs=(2, 45)),
     "alibaba/happy-wan-prime/image-to-video",
     dict(aspect="21:9 16:9 4:3 1:1 3:4 9:16", res="480p 720p 1080p 4k", secs=(2, 45), image=("image_url", 1))),
    ("alibaba/happy-horse/text-to-video", "Happy Horse",
     dict(aspect="16:9 9:16 1:1 4:3 3:4", res="720p 1080p", secs=(3, 15)),
     "alibaba/happy-horse/image-to-video",
     dict(res="720p 1080p", secs=(2, 15), image=("image_url", 1))),
    ("alibaba/happy-horse/v1.1/text-to-video", "Happy Horse 1.1",
     dict(aspect="16:9 9:16 1:1 4:3 3:4", res="720p 1080p", secs=(3, 15)),
     "alibaba/happy-horse/v1.1/image-to-video",
     dict(res="720p 1080p", secs=(2, 15), image=("image_url", 1))),
    ("pixverse/v6/text-to-video", "PixVerse 6",
     dict(prompt=5000, aspect="16:9 4:3 1:1 3:4 9:16", res="360p 540p 720p 1080p", secs=(1, 15)),
     "pixverse/v6/image-to-video",
     dict(prompt=5000, res="360p 540p 720p 1080p", secs=(1, 15), image=("image_url", 1))),
    ("lightricks/ltx-2.5/text-to-video/fast", "LTX 2.5 Fast",
     dict(prompt=5000, aspect="16:9 9:16", res="720p 1080p 2k 4k", secs=(6, 8, 10), secs_default=6),
     "lightricks/ltx-2.5/image-to-video/fast",
     dict(prompt=5000, aspect="16:9 9:16", res="720p 1080p 2k 4k", secs=(6, 8, 10), secs_default=6, image=("image_url", 1))),
    ("lightricks/ltx-2.5/text-to-video/pro", "LTX 2.5 Pro",
     dict(prompt=5000, aspect="16:9 9:16", res="720p 1080p", secs=(6, 8, 10), secs_default=6),
     "lightricks/ltx-2.5/image-to-video/pro",
     dict(prompt=5000, aspect="16:9 9:16", res="720p 1080p", secs=(6, 8, 10), secs_default=6, image=("image_url", 1))),
    ("meta/muse-video-2.0/text-to-video", "Muse Video 2.0",
     dict(aspect="16:9 9:16 4:3 3:4 1:1 21:9", res="720p", secs=(4, 30)),
     None, None),
    ("higgsfield/cinema-studio/4.0", "Cinema Studio 4.0",
     dict(aspect="16:9 4:3 1:1 3:4 9:16 21:9", res="480p 720p", secs=(4, 30), image=("image_urls", 30)),
     "higgsfield/cinema-studio/4.0", None),
]
KINDS = {"image": IMAGE, "video": VIDEO}


def _entry(kind, mid):
    return next((m for m in KINDS[kind] if m[0] == mid), None)


def spec(endpoint):
    """Felder eines Endpunkts oder None (vom Besitzer frei eingetragenes Modell)."""
    for kind in KINDS:
        for mid, _, fields, edit, efields in KINDS[kind]:
            if endpoint == mid:
                return fields
            if edit and endpoint == edit:
                return efields or fields
    return None


def max_images(kind, mid):
    """Wie viele Referenz-/Startbilder das Modell nimmt (0 = keine)."""
    m = _entry(kind, mid)
    return ((m[4] or m[2]).get("image") or ("", 0))[1] if m and m[3] else 0


def endpoint(kind, mid, with_image):
    """Endpunkt fuer den Aufruf: viele Modelle haben fuer Bilder als Vorlage eine eigene Adresse."""
    m = _entry(kind, mid)
    return m[3] if m and with_image and m[3] else mid


def label(kind, mid):
    m = _entry(kind, mid)
    return m[1] if m else mid


def catalog():
    """Fuer das Fenster: [{id, name, images, secs, res}] je Art."""
    out = {}
    for kind, rows in KINDS.items():
        out[kind] = [{"id": m[0], "name": m[1], "images": max_images(kind, m[0]), "res": m[2].get("res", ""),
                      "secs": _secs_text(m[2])} for m in rows]
    return out


def _choice(fields):
    s = fields.get("secs") or ()
    return s if len(s) != 2 or fields.get("only") else ()


def _secs_text(fields):
    s = fields.get("secs")
    if not s:
        return ""
    return " / ".join(map(str, s)) if _choice(fields) else f"{s[0]}–{s[1]}"


def ids(kind):
    """Alle Endpunkte (fuer die Modell-Auswahl im Schluesselfenster), Reihenfolge wie im Verzeichnis."""
    return list(dict.fromkeys(x for m in KINDS[kind] for x in (m[0], m[3]) if x))


# ------------------------------------------------------------------ Auswahl je Firma
def empty():
    return {k: {"models": [], "default": ""} for k in KINDS}


def clean(d):
    """Eingabe des Besitzers pruefen: nur bekannte Modelle, Standard muss angehakt sein (sonst das erste)."""
    if not isinstance(d, dict):
        raise ChoiceError("Invalid selection.")
    out = empty()
    for kind in KINDS:
        part = d.get(kind) or {}
        chosen = part.get("models") if isinstance(part, dict) else None
        if not isinstance(part, dict) or not isinstance(chosen or [], list):
            raise ChoiceError("Invalid selection.")
        chosen = {str(x) for x in chosen or []}
        bad = sorted(x for x in chosen if not _entry(kind, x))
        if bad:
            raise ChoiceError(f"Unknown {kind} model: {bad[0][:120]}")
        models = [m[0] for m in KINDS[kind] if m[0] in chosen]
        default = str(part.get("default") or "")
        out[kind] = {"models": models, "default": default if default in models else (models[0] if models else "")}
    return out


def load(data):
    """Gespeicherte Auswahl lesen: Modelle, die es im Verzeichnis nicht mehr gibt, fallen still weg."""
    out = empty()
    for kind in KINDS:
        part = data.get(kind) if isinstance(data, dict) else None
        if isinstance(part, dict) and isinstance(part.get("models"), list):
            out[kind] = clean({kind: dict(part, models=[x for x in part["models"] if isinstance(x, str) and _entry(kind, x)])})[kind]
    return out


def on(cfg, kind):
    return bool(cfg and cfg[kind]["models"])


def _find(kind, allowed, want):
    """Agenten schreiben Kennung oder Namen, auch gross/klein verschieden."""
    w = want.strip().lower()
    return next((m for m in allowed if w in (m.lower(), label(kind, m).lower(), (endpoint(kind, m, True) or "").lower())), None)


def pick(cfg, kind, want, images=0):
    """Modell fuer einen Aufruf: (Kennung, Hinweis). want = Wunsch des Agenten, nur aus den angehakten Modellen.
    Nimmt das Standardmodell keine Bilder als Vorlage, springt das erste angehakte ein, das es kann."""
    allowed, default = cfg[kind]["models"], cfg[kind]["default"]
    what = "a start image" if kind == "video" else f"{images} reference image(s)"
    able = [m for m in allowed if max_images(kind, m) >= images]
    if want and str(want).strip():
        m = _find(kind, allowed, str(want))
        if not m:
            raise ChoiceError(f"Model '{str(want)[:120]}' is not switched on for this company. Allowed: {', '.join(allowed)}")
        if m not in able:
            raise ChoiceError(f"{label(kind, m)} cannot use {what}. " + (f"These can: {', '.join(able)}" if able else "No allowed model can."))
        return m, ""
    if default in able:
        return default, ""
    if not able:
        raise ChoiceError(f"None of the {kind} models switched on for this company can use {what}. Leave it out, or the owner "
                          "switches on another model (AI team -> Image & video models)")
    return able[0], f"NOTE: used {label(kind, able[0])}, because the default model {label(kind, default)} cannot use {what}. "


def prompt_block(cfg, kind):
    """Zeile fuer den Werkzeugblock im Prompt des Agenten."""
    if not on(cfg, kind):
        return ""
    rows = []
    for m in cfg[kind]["models"]:
        f, n = _entry(kind, m)[2], max_images(kind, m)
        bits = ["default"] if m == cfg[kind]["default"] else []
        if kind == "video":
            bits += [_secs_text(f) + " s", "start image: " + ("yes" if n else "no")]
        else:
            bits.append(f"reference images: up to {min(n, 4)}" if n else "no reference images")
        rows.append(f"{m} ({', '.join(bits)})")
    return (f'     This company creates {kind}s with Higgsfield. optional "model", only one of: ' + "; ".join(rows)
            + ". Leave model out to use the default; choose another one only if the task or the owner asks for it or the default cannot do it.")


# ------------------------------------------------------------------ Anfrage bauen
def _seconds(fields, secs):
    choice = _choice(fields)
    if not secs:
        return fields.get("secs_default")
    if choice:
        return min(choice, key=lambda x: (abs(x - secs), x))
    lo, hi = fields["secs"]
    return max(lo, min(secs, hi))


def body(fields, prompt, urls=(), aspect="", secs=None, res=""):
    """(Felder der Anfrage, Hinweise). Nur Felder und Werte, die der Endpunkt laut Schema annimmt."""
    out, notes = {"prompt": prompt[:fields.get("prompt", PROMPT_MAX)]}, []
    if len(prompt) > len(out["prompt"]):
        notes.append(f"prompt cut to {len(out['prompt'])} characters")
    if fields.get("secs"):
        s = _seconds(fields, secs)
        if s:
            out["duration"] = s
        if secs and s != secs:
            notes.append(f"length {s} s instead of {secs} s")
    if aspect:
        if aspect in fields.get("aspect", "").split():
            out["aspect_ratio"] = aspect
        else:
            notes.append(f"aspect {aspect} cannot be set for this model" + (", it follows the image" if urls else ""))
    if res:
        hit = next((x for x in fields.get("res", "").split() if x.lower() == res.lower()), None)
        if hit:
            out["resolution"] = hit
        else:
            notes.append(f"resolution {res} cannot be set for this model")
    if urls and fields.get("image"):
        name, most = fields["image"]
        out[name] = list(urls[:most]) if name.endswith("s") else urls[0]
    return out, notes
