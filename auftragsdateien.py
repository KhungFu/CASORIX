"""Dateien zu einem Auftrag zwischen zwei Kunden (Paket F5, Entwurf 3.2 und 6: "Dateien erst nach eigener Pruefung").
Reine Hilfen ohne Flask: nur wenige, harmlose Dateiarten; jede Datei wird neu geschrieben, damit nichts Aktives mitreist:
PDF ohne Skripte/Aktionen/Formulare (auftrag.sanitize_pdf), Bilder neu gerechnet ohne Metadaten, Text als sauberes UTF-8.
Keine ZIP, keine Office-Dateien, kein HTML, kein SVG, keine Programme. Portal UND Instanz pruefen jede Datei."""
import io
import json
import re

import auftrag as AU

FILE_MAX = 10 * 1024 * 1024     # je Datei
ORDER_MAX = 50 * 1024 * 1024    # je Auftrag und Seite
FILES_MAX = 10                  # Dateien je Auftrag und Seite
PIXELS_MAX = 40_000_000         # gegen "Bild-Bomben"
NAME_MAX = 80
KINDS = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp",
         "txt": "text/plain", "csv": "text/csv", "md": "text/markdown", "json": "application/json"}
STAGES = ("ordered", "delivered")   # nur waehrend der Arbeit; nach der Abnahme ist der Stand fest
ALLOWED_TEXT = "PDF, PNG, JPEG, WebP, TXT, CSV, Markdown, JSON (up to 10 MB each)"
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏‪-‮⁦-⁩﻿]")


class FileError(ValueError):
    pass


def clean_name(name):
    """Nur der Dateiname, sichere Zeichen, erlaubte Endung. -> (name, ext) oder FileError."""
    base = re.split(r"[\\/]", str(name or ""))[-1].strip()
    stem, _, ext = base.rpartition(".")
    ext = ext.lower()
    if not stem or ext not in KINDS:
        raise FileError(f"This file type is not allowed. Allowed: {ALLOWED_TEXT}.")
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-")[:NAME_MAX - 6] or "file"
    return f"{stem}.{'jpg' if ext == 'jpeg' else ext}", ext


def _image(data, ext):
    from PIL import Image
    magic = {"png": data.startswith(b"\x89PNG\r\n\x1a\n"), "jpg": data.startswith(b"\xff\xd8\xff"), "jpeg": data.startswith(b"\xff\xd8\xff"),
             "webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP"}
    if not magic[ext]:
        raise FileError("The file content does not match its name.")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.width * im.height > PIXELS_MAX:
                raise FileError("The image is too large (pixels).")
            im.load()
            fmt = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG", "webp": "WEBP"}[ext]
            if im.format != fmt:
                raise FileError("The file content does not match its name.")
            if fmt == "JPEG" and im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            elif fmt != "JPEG" and im.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                im = im.convert("RGBA")
            out = io.BytesIO()
            im.save(out, fmt, **({"quality": 92} if fmt in ("JPEG", "WEBP") else {}))  # neu gerechnet: keine Metadaten, nichts angehaengt
            return out.getvalue()
    except FileError:
        raise
    except Exception:
        raise FileError("The image could not be read.")


def _text(data, ext):
    if b"\x00" in data:
        raise FileError("This is not a text file.")
    try:
        t = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise FileError("Text files must be UTF-8.")
    t = _CTRL.sub("", t.replace("\r\n", "\n"))
    if ext == "json":
        try:
            json.loads(t)
        except ValueError:
            raise FileError("The JSON file is not valid.")
    return t.encode("utf-8")


def check_file(name, data):
    """-> (sauberer Name, Endung, MIME, neu geschriebene Bytes) oder FileError. Prueft Inhalt statt Endung allein."""
    fname, ext = clean_name(name)
    if not data:
        raise FileError("The file is empty.")
    if len(data) > FILE_MAX:
        raise FileError("The file is larger than 10 MB.")
    if ext == "pdf":
        out = AU.sanitize_pdf(data)
        if not out:
            raise FileError("The file is not a valid PDF (not encrypted, up to 50 pages).")
    elif ext in ("png", "jpg", "jpeg", "webp"):
        out = _image(data, ext)
    else:
        out = _text(data, ext)
    if len(out) > FILE_MAX:
        raise FileError("The file is larger than 10 MB.")
    return fname, ext, KINDS[ext], out


def room_left(existing_sizes, new_size):
    """Passt eine weitere Datei noch in die Grenzen je Auftrag und Seite? -> '' oder Fehlertext."""
    if len(existing_sizes) >= FILES_MAX:
        return f"Up to {FILES_MAX} files per order and side."
    if sum(existing_sizes) + new_size > ORDER_MAX:
        return "Up to 50 MB of files per order and side."
    return ""
