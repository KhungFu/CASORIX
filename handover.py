"""Uebergabe-Stand je Auftrag (Wunsch ABI 2026-11-06).

Jeder oberste Auftrag bekommt im Projektordner eine Datei handover/assignment-<id>.md. Der Server schreibt dort hinein:
Auftrag, Arbeitsort (Projektordner, Repos, vorhandene STAND.md/HANDOVER.md), und je Lauf die Zwischenschritte
(wer, welches Modell, welche Werkzeuge, Ergebnis, naechster Schritt, Fehler). Faellt ein Modell aus (Kontingent,
Absturz, Neustart) oder wechselt der Besitzer das Modell, bekommt das naechste Modell diese Datei in den Auftrag und
macht dort weiter. Reine Dateifunktionen, keine Datenbank.

Arbeitsstand je Aufgabe (Wunsch ABI 2026-12-15, „wenn die Tokens ausgehen“): Der Agent schickt mit jeder Werkzeugrunde und
mit dem Ergebnis ein Feld progress (Ziel, erledigt, offen, Entscheidungen, Dateien, naechster Schritt). Der Server merkt es in
handover/assignment-<id>.state.json (je Aufgabe) und als Abschnitt „## Current state“ in der .md. Gehen die Tokens aus (Kontingent,
Guthaben, Kontext voll), ist der Stand der letzten Runde schon gesichert; der Server traegt nur noch Grund und Modell ein.
Der Nachfolger (anderes Modell/anderer Anbieter) bekommt den Stand als eigenen Block oben im Auftrag (`state_block`).
"""
import json
import os
import re
import threading
import time
from pathlib import Path

DIR = "handover"
MAX_BYTES = int(os.environ.get("PCL_HANDOVER_KB", "64")) * 1024     # danach werden die aeltesten Eintraege gekuerzt
PROMPT_CHARS = int(os.environ.get("PCL_HANDOVER_PROMPT", "6000"))   # so viel vom Ende der Datei geht in den Auftrag
ENTRY_CHARS = 1500
LOG_HEAD = "## Log"
STATE_HEAD = "## Current state"
STATE_LIST = 20        # Eintraege je Liste (done/open/decisions)
STATE_ITEM = 300       # Zeichen je Eintrag
STATE_FILES = 40       # Dateien im Stand
EXHAUSTED_MAX = 10     # gemerkte Modelle ohne Tokens je Aufgabe
DOC_NAMES = {"stand.md", "handover.md"}
_lock = threading.Lock()


def enabled():
    return os.environ.get("PCL_HANDOVER", "1") != "0"


def path(root, top_id):
    return Path(root) / DIR / f"assignment-{int(top_id)}.md"


def _clip(text, n):
    text = str(text or "").strip()
    return text if len(text) <= n else text[:n] + f" [... {len(text) - n} characters shortened]"


def _remote(git_dir):
    """URL von origin aus .git/config, ohne Zugangsdaten."""
    try:
        cfg = (git_dir / "config").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    m = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', cfg)
    return re.sub(r"//[^/@\s]+@", "//", m.group(1)) if m else ""


def workplace(root, max_dirs=3000):
    """Wo die Firma arbeitet: Git-Repos (bis Tiefe 2) und Uebergabe-Dateien (STAND.md/HANDOVER.md, bis Tiefe 4) im Projektordner."""
    root = Path(root)
    repos, docs, seen = [], [], 0
    if not root.is_dir():
        return repos, docs
    for cur, dirs, files in os.walk(root):
        seen += 1
        rel = Path(cur).relative_to(root)
        depth = len(rel.parts)
        if ".git" in dirs and 0 < depth <= 2:
            repos.append((rel.as_posix(), _remote(Path(cur) / ".git")))
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in ("target", "node_modules", "input", DIR)
                         and depth < 4)
        for f in sorted(files):
            if f.lower() in DOC_NAMES and len(docs) < 10:
                docs.append((rel / f).as_posix())
        if seen >= max_dirs:
            break
    return repos[:10], docs


def workplace_text(root, folder=""):
    repos, docs = workplace(root)
    lines = [f"- Project folder: {folder or Path(root).name} (all paths are relative to it)"]
    if repos:
        lines.append("- Repositories in the project folder: " + "; ".join(f"{r} ({u})" if u else r for r, u in repos))
    if docs:
        lines.append("- Handover files from earlier work, READ THEM FIRST with read_file: " + ", ".join(docs))
    if (Path(root) / "wissen").is_dir():
        lines.append("- Company knowledge: wissen/")
    return "\n".join(lines)


def _ensure(root, top, folder=""):
    f = path(root, top["id"])
    if f.is_file():
        return f
    f.parent.mkdir(parents=True, exist_ok=True)
    head = (f"# HANDOVER: assignment #{top['id']} - {_clip(top.get('title'), 200)}\n\n"
            "Saved by Hyperstead after every step. Every AI model that works on this assignment (any provider) reads this file "
            "first and continues from the last entry. Do not start over and do not redo finished steps.\n\n"
            f"Assignment:\n{_clip(top.get('description'), 3000) or '(no description)'}\n\n"
            f"Where to work (at the start):\n{workplace_text(root, folder)}\n\n{STATE_HEAD}\n(none yet)\n\n{LOG_HEAD}\n")
    f.write_text(head, encoding="utf-8")
    return f


def _trim(f):
    data = f.read_text(encoding="utf-8", errors="replace")
    if len(data.encode("utf-8")) <= MAX_BYTES:
        return
    i = data.find(LOG_HEAD)
    head = data[:i + len(LOG_HEAD)] if i >= 0 else ""
    body = data[len(head):]
    keep = MAX_BYTES - len(head.encode("utf-8")) - 200
    tail = body.encode("utf-8")[-max(keep, 1000):].decode("utf-8", "ignore")
    j = tail.find("\n### ")
    tail = tail[j:] if j >= 0 else tail
    f.write_text(head + "\n\n(older entries removed, file limit PCL_HANDOVER_KB)\n" + tail, encoding="utf-8")


def note(root, top, tid, who, kind, text="", folder=""):
    """Haengt einen Eintrag an. who = 'Name (Rolle) - anbieter/modell'. Fehler beim Schreiben brechen die Arbeit nie ab."""
    if not enabled() or not top:
        return
    try:
        with _lock:
            f = _ensure(root, top, folder)
            entry = f"\n### {time.strftime('%Y-%m-%d %H:%M')} | task #{int(tid)} | {who} | {kind}\n"
            if str(text or "").strip():
                entry += _clip(text, ENTRY_CHARS) + "\n"
            with open(f, "a", encoding="utf-8") as fh:
                fh.write(entry)
            _trim(f)
    except OSError as e:
        print("Handover not written:", e)


def has_entries(root, top_id, tid=None):
    f = path(root, top_id)
    if not f.is_file():
        return False
    data = f.read_text(encoding="utf-8", errors="replace")
    return (f"| task #{int(tid)} |" in data) if tid else ("\n### " in data)


def prompt_block(root, top_id, folder="", tid=None, me=""):
    """Block fuer den Auftrag: Arbeitsstand des Vorgaengers (state_block), Arbeitsort (aktuell) + Ende der Uebergabe-Datei."""
    f = path(root, top_id)
    if not f.is_file():
        return ""
    data = f.read_text(encoding="utf-8", errors="replace")
    sb = state_block(root, top_id, tid, me) if tid else ""
    i = data.find(LOG_HEAD)
    log = data[i + len(LOG_HEAD):].strip() if i >= 0 else data
    if len(log) > PROMPT_CHARS:
        log = "[... earlier entries: read_file " + f"{DIR}/{f.name}]\n" + log[-PROMPT_CHARS:]
    return ((sb + "\n\n" if sb else "") + "HANDOVER STATE of this assignment (saved by the server in "
            f"{DIR}/{f.name}). Earlier runs, possibly with another AI model, already worked on it. Continue exactly from the "
            "last entry: do not start over, do not redo finished steps, use the files that already exist.\n"
            f"Where to work:\n{workplace_text(root, folder)}\n\nLog (newest at the end):\n{log}")


# ------------------------------------------------------------ Arbeitsstand je Aufgabe (progress)
def state_path(root, top_id):
    return Path(root) / DIR / f"assignment-{int(top_id)}.state.json"


def _items(v, n=STATE_LIST, size=STATE_ITEM):
    """Liste aus Liste oder Text (eine Zeile je Eintrag), ohne leere, gekuerzt."""
    if isinstance(v, str):
        v = v.splitlines()
    if not isinstance(v, (list, tuple)):
        return []
    out = []
    for x in v:
        if isinstance(x, dict):  # {"step": ..} oder {"path": ..} von manchen Modellen
            x = x.get("step") or x.get("path") or x.get("text") or x.get("title") or json.dumps(x, ensure_ascii=False)
        x = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", " ".join(str(x).split()))
        if x:
            out.append(_clip(x, size))
    return out[:n]


def clean_progress(p):
    """progress vom Modell pruefen: nur bekannte Felder, Laengen begrenzt. None, wenn nichts Brauchbares drin ist."""
    if isinstance(p, str):
        p = {"next_step": p}
    if not isinstance(p, dict):
        return None
    out = {}
    for k in ("goal", "next_step", "approach"):
        v = " ".join(str(p.get(k) or "").split())
        if v:
            out[k] = _clip(v, 600)
    for k in ("done", "open", "decisions"):
        v = _items(p.get(k))
        if v:
            out[k] = v
    f = _items(p.get("files"), STATE_FILES, 200)
    if f:
        out["files"] = f
    return out or None


def _load(root, top_id):
    try:
        d = json.loads(state_path(root, top_id).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def state(root, top_id, tid):
    """Gemerkter Arbeitsstand einer Aufgabe ({} wenn keiner)."""
    return _load(root, top_id).get(str(int(tid))) or {}


def _render(states):
    if not states:
        return "(none yet)\n"
    out = []
    for tid in sorted(states, key=lambda x: int(x)):
        out.append(state_text(states[tid], int(tid)))
    return "\n\n".join(out) + "\n"


def state_text(st, tid):
    """Arbeitsstand als lesbarer Text (fuer die .md und den Auftrag des Nachfolgers)."""
    L = [f"#### Task #{tid} - updated {st.get('updated', '?')} by {st.get('who', '?')}"]
    if st.get("stopped"):
        L.append(f"STOPPED: {st['stopped']}")
    if st.get("finished"):
        L.append("FINISHED: the last run delivered its result (a new run means a revision or follow-up)")
    if st.get("goal"):
        L.append(f"Goal: {st['goal']}")
    if st.get("approach"):
        L.append(f"Approach / intention: {st['approach']}")
    for k, head in (("done", "Done (do not redo)"), ("open", "Still open"), ("decisions", "Decisions already made")):
        if st.get(k):
            L.append(head + ":\n" + "\n".join(f"- {x}" for x in st[k]))
    if st.get("files"):
        L.append("Files so far: " + ", ".join(st["files"]))
    if st.get("next_step"):
        L.append(f"NEXT STEP: {st['next_step']}")
    if st.get("exhausted"):
        L.append("Models that ran out of tokens on this task: " + ", ".join(st["exhausted"]))
    return "\n".join(L)


def _write_md_state(root, top, states, folder=""):
    f = _ensure(root, top, folder)
    data = f.read_text(encoding="utf-8", errors="replace")
    block = f"{STATE_HEAD}\n{_render(states)}\n"
    i, j = data.find(STATE_HEAD), data.find(LOG_HEAD)
    if i >= 0 and j > i:
        data = data[:i] + block + data[j:]
    elif j >= 0:  # alte Datei ohne Abschnitt
        data = data[:j] + block + data[j:]
    else:
        data = data.rstrip("\n") + "\n\n" + block + LOG_HEAD + "\n"
    tmp = f.with_suffix(".md.tmp")
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, f)


def save_state(root, top, tid, who, progress=None, files=None, stopped=None, exhausted=None, finished=None, folder=""):
    """Arbeitsstand einer Aufgabe aktualisieren. progress ersetzt die genannten Felder, files wird ergaenzt,
    stopped = Grund des Abbruchs ('' loescht ihn), exhausted = Modell ohne Tokens (wird gemerkt). Nie mit Fehler abbrechen."""
    if not enabled() or not top:
        return None
    try:
        with _lock:
            states = _load(root, top["id"])
            key = str(int(tid))
            st = dict(states.get(key) or {})
            p = clean_progress(progress) if progress is not None else None
            if p:
                st.update(p)
            if files:
                st["files"] = list(dict.fromkeys((st.get("files") or []) + _items(files, STATE_FILES, 200)))[-STATE_FILES:]
            if stopped is not None:
                if stopped:
                    st["stopped"] = _clip(" ".join(str(stopped).split()), 500)
                else:
                    st.pop("stopped", None)
            if exhausted:
                st["exhausted"] = list(dict.fromkeys((st.get("exhausted") or []) + [str(exhausted)]))[-EXHAUSTED_MAX:]
            if finished is not None:
                if finished:
                    st["finished"] = True
                    if not (p and p.get("next_step")):
                        st.pop("next_step", None)
                else:
                    st.pop("finished", None)
            if not (p or files or stopped is not None or exhausted or finished is not None):
                return st
            st["updated"] = time.strftime("%Y-%m-%d %H:%M")
            st["who"] = who
            states[key] = st
            sp = state_path(root, top["id"])
            sp.parent.mkdir(parents=True, exist_ok=True)
            tmp = sp.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(states, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, sp)
            _write_md_state(root, top, states, folder)
            return st
    except OSError as e:
        print("Handover state not written:", e)
        return None


def state_block(root, top_id, tid, me=""):
    """Block fuer den Nachfolger: Stand des Vorgaengers ganz oben, mit klarer Anleitung zum Andocken."""
    st = state(root, top_id, tid)
    if not st or not any(st.get(k) for k in ("goal", "done", "open", "decisions", "next_step", "files", "stopped")):
        return ""
    prev = st.get("who", "")
    other = bool(me and prev and prev.split(" - ")[-1] != me.split(" - ")[-1])
    return ("HANDOVER FROM YOUR PREDECESSOR (the working state of this task, written by the AI that worked on it before"
            + (f"; you are now {me.split(' - ')[-1]}, a DIFFERENT AI model than {prev.split(' - ')[-1]}" if other else "")
            + "):\n" + state_text(st, tid) + "\n\n"
            "HOW TO CONTINUE: 1) Understand the goal and what your predecessor intended (approach, decisions). "
            "2) Trust the 'Done' list and do not redo it; if you rely on a file, check it exists (list_files/read_file). "
            "3) Start with NEXT STEP, then work through 'Still open'. 4) Keep the decisions unless one is clearly wrong; "
            "then say why in progress.decisions. 5) Keep 'progress' up to date in every round, so that the next AI can "
            "continue from you in the same way.")
