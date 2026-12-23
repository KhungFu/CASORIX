"""Skills der Agenten als Markdown (Wunsch ABI 2026-12-23): reine Hilfen zum Lesen, Pruefen und Schreiben von .md-Dateien und ZIPs.
Kein Zugriff auf Datenbank oder Netz, nichts wird ausgefuehrt. Eine Datei = ein Skill:

    ---
    name: Offer writer
    description: Use this for every offer to a customer.
    ---
    Schritt-fuer-Schritt-Anleitung in Markdown ...

Der Kopf ist freiwillig: ohne ihn gelten die erste Ueberschrift (sonst der Dateiname) als Name und der erste Absatz als Beschreibung."""
import io
import json
import re
import unicodedata
import zipfile

NAME_MAX, DESC_MAX, BODY_MAX, EXTRA_MAX = 80, 1000, 60_000, 4000
FILE_MAX = 300_000            # Bytes je .md-Datei
ZIP_MAX = 10_000_000          # Bytes je ZIP und ausgepackt zusammen
ZIP_FILES = 1000
SKILLS_MAX = 100              # je Firma
TEXT_EXT = (".md", ".markdown", ".txt")
NOT_SKILLS = ("readme", "license", "licence", "changelog", "contributing")


class SkillError(ValueError):
    pass


def clean(text):
    """Zeilenenden vereinheitlichen, Steuer- und unsichtbare Zeichen entfernen (darin lassen sich in fremden Dateien Anweisungen verstecken)."""
    t = str(text or "").replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff")
    return "".join(c for c in t if c in "\n\t\u200c\u200d" or unicodedata.category(c) not in ("Cc", "Cf", "Cs"))


def _line(text, n):
    return re.sub(r"\s+", " ", clean(text)).strip()[:n].strip()


def _scalar(v):
    v = v.strip()
    if v.startswith('"'):
        try:
            return str(json.loads(v))
        except ValueError:
            return v.strip('"')
    if len(v) > 1 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return re.sub(r"\s+#.*$", "", v)


def _front(head):
    """Kopf lesen: name/description (einzeilig, in Anfuehrungszeichen, > oder |, umgebrochen). Alles andere bleibt als Text erhalten."""
    found, extra, blocks = {}, [], []
    for ln in head.split("\n"):
        if re.match(r"[A-Za-z_][\w-]*\s*:", ln) or not blocks:
            blocks.append([ln])
        else:
            blocks[-1].append(ln)
    for b in blocks:
        key, _, val = b[0].partition(":")
        key = key.strip().lower()
        if key in ("name", "description") and key not in found:
            rest = [x.strip() for x in b[1:] if x.strip()]
            val = " ".join(rest) if re.fullmatch(r"\s*[>|][+-]?\d?\s*", val) else _scalar(" ".join([val.strip()] + rest))
            found[key] = val
        elif "".join(b).strip():
            extra += b
    return found, "\n".join(extra).strip()


def parse(text, filename=""):
    """Markdown -> {name, description, body, extra}. Wirft SkillError mit einer Meldung fuer den Besitzer."""
    t = clean(text).strip()
    found, extra = {}, ""
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", t, re.S)
    if m:
        found, extra = _front(m.group(1))
        t = t[m.end():].strip()
    if not t:
        raise SkillError("the file has no instructions")
    parts = [p for p in str(filename or "").replace("\\", "/").split("/") if p]
    stem = parts[-1].rsplit(".", 1)[0] if parts else ""
    if stem.lower() == "skill" and len(parts) > 1:  # <ordner>/SKILL.md: der Ordner traegt den Namen
        stem = parts[-2]
    h = re.search(r"^#{1,3}[ \t]+(.+?)[ \t#]*$", t, re.M)
    para = next((p for p in re.split(r"\n\s*\n", t) if p.strip() and not p.lstrip().startswith(("#", "```", "|", "---"))), "")
    name = found.get("name") or (h.group(1) if h else "") or stem
    return check({"name": re.sub(r"[*_`]", "", name) if not found.get("name") else name,
                  "description": found.get("description") or re.sub(r"[*`]", "", para)[:200], "body": t, "extra": extra})


def check(d):
    """Felder pruefen und bereinigen (Import und Formular)."""
    out = {"name": _line(d.get("name"), NAME_MAX), "description": _line(d.get("description"), DESC_MAX),
           "body": clean(d.get("body")).strip(), "extra": clean(d.get("extra")).strip()}
    if not out["name"]:
        raise SkillError("the skill needs a name")
    if not out["body"]:
        raise SkillError("the skill has no instructions")
    if len(out["body"]) > BODY_MAX:
        raise SkillError(f"the instructions are too long ({len(out['body'])} characters, at most {BODY_MAX})")
    if len(out["extra"]) > EXTRA_MAX:
        raise SkillError("the header of the file is too long")
    return out


def to_md(s):
    head = [f"name: {json.dumps(s['name'], ensure_ascii=False)}", f"description: {json.dumps(s['description'], ensure_ascii=False)}"]
    if s.get("extra"):
        head.append(s["extra"])
    return "---\n" + "\n".join(head) + "\n---\n\n" + s["body"].strip() + "\n"


def slug(name):
    t = str(name)
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss"), ("ı", "i"), ("đ", "dj"), ("Đ", "Dj")):
        t = t.replace(a, b)
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "skill"


def to_zip(skills):
    buf, used = io.BytesIO(), set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for s in skills:
            base = n = slug(s["name"])
            i = 2
            while n in used:
                n, i = f"{base}-{i}", i + 1
            used.add(n)
            z.writestr(n + ".md", to_md(s))
    return buf.getvalue()


def _decode(raw, name):
    if len(raw) > FILE_MAX:
        raise SkillError(f"{name}: the file is too large (at most {FILE_MAX // 1000} KB)")
    if b"\0" in raw[:2000] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise SkillError(f"{name}: this is not a text file")
    for enc in (("utf-16",) if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else ("utf-8-sig", "cp1252")):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    raise SkillError(f"{name}: the text could not be read (please save it as UTF-8)")


def _zip_texts(raw, name):
    """ZIP nur im Speicher lesen: gibt es Ordner mit SKILL.md, zaehlen nur diese, sonst jede .md-Datei. -> ([(pfad, text)], [fehler], uebersprungen)"""
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        infos = [i for i in z.infolist() if not i.is_dir() and not i.filename.startswith("__MACOSX/")
                 and not any(p.startswith(".") for p in i.filename.replace("\\", "/").split("/"))]
    except (zipfile.BadZipFile, ValueError, OSError, NotImplementedError):
        raise SkillError(f"{name}: the ZIP file cannot be read") from None
    if len(infos) > ZIP_FILES:
        raise SkillError(f"{name}: too many files in the ZIP (at most {ZIP_FILES})")
    base = lambda i: i.filename.replace("\\", "/").split("/")[-1].lower()  # noqa: E731
    pick = [i for i in infos if base(i) == "skill.md"] or [
        i for i in infos if base(i).endswith((".md", ".markdown")) and base(i).rsplit(".", 1)[0] not in NOT_SKILLS]
    if sum(i.file_size for i in pick) > ZIP_MAX:
        raise SkillError(f"{name}: the ZIP is too large when unpacked (at most {ZIP_MAX // 1_000_000} MB)")
    out, errors = [], []
    for i in pick:
        try:
            with z.open(i) as f:
                out.append((i.filename, _decode(f.read(FILE_MAX + 1), i.filename)))
        except SkillError as e:
            errors.append(str(e))
        except Exception:  # verschluesselt oder beschaedigt
            errors.append(f"{i.filename}: cannot be read (encrypted or damaged)")
    return out, errors, len(infos) - len(pick)


def read_upload(files):
    """[(dateiname, bytes)] -> ([skill], [fehler], uebersprungene Dateien). Ein Fehler in einer Datei haelt die anderen nicht auf."""
    out, errors, skipped, seen = [], [], 0, set()
    for name, raw in files:
        low = str(name).lower()
        try:
            if low.endswith(".zip"):
                if len(raw) > ZIP_MAX:
                    raise SkillError(f"{name}: the ZIP is too large (at most {ZIP_MAX // 1_000_000} MB)")
                texts, errs, sk = _zip_texts(raw, name)
                errors += errs
                skipped += sk
                if not texts and not errs:
                    raise SkillError(f"{name}: no .md file found in the ZIP")
            elif low.endswith(TEXT_EXT):
                texts = [(name, _decode(raw, name))]
            else:
                raise SkillError(f"{name}: only .md, .txt or .zip files")
        except SkillError as e:
            errors.append(str(e))
            continue
        for path, text in texts:
            try:
                s = parse(text, path)
            except SkillError as e:
                errors.append(f"{path}: {e}")
                continue
            if s["name"].lower() in seen:
                errors.append(f"{path}: the name “{s['name']}” appears twice in this upload, only the first one was used")
                continue
            seen.add(s["name"].lower())
            out.append(s)
    return out, errors, skipped
