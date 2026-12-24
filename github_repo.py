"""GitHub-Werkzeug fuer Firmen (Recht 'github'): arbeitet NUR ueber die GitHub-REST-Schnittstelle, ohne Shell, ohne Ausfuehren.

Der Kunde traegt unter "API keys" sein eigenes Token (GITHUB_DEV_TOKEN) und genau EIN Repository (GITHUB_DEV_REPO = owner/name) ein.
Der Agent waehlt nie ein anderes Repository. Lesen (Dateien, Branches, Pruefstatus) geht sofort; Schreiben, Pull Request und Merge
laufen in app.py immer ueber eine Freigabe des Besitzers. Dieses Modul kennt keine Agenten und keine Rechte.
Schutz: feste Adresse api.github.com (keine Weiterleitungen), nie auf den Hauptzweig schreiben, nie nach .github/ oder .git
(sonst koennte ein Agent per Workflow Geheimnisse des Repos auslesen), Pfade ohne .., das Token steht nie in Meldungen.
"""
import base64
import os
import re

import requests

API = "https://api.github.com"
TIMEOUT = 30
READ_MAX = 1024 * 1024        # groessere Dateien liest der Agent nicht
FILE_MAX = 1024 * 1024        # je Datei beim Schreiben
FILES_MAX = 20                # Dateien je Freigabe
LIST_MAX = 200
REPO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9_.-]{1,100}$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")
PROTECTED = {"main", "master", "develop", "release", "production", "prod", "staging", "gh-pages"}
AGENT_OLD = "hyperstead/"      # Zweige von vor der Umbenennung (2026-12-24) duerfen fertig bearbeitet werden
AGENT_PREFIX = "casorix/"   # Agenten schreiben nur auf Zweige mit diesem Anfang: fremde Zweige bleiben unberuehrt
# Dateien, die Code mit Geheimnissen starten koennen (CI) oder Git selbst steuern: nie schreiben
CI_NAMES = {".gitmodules", ".gitattributes", ".gitlab-ci.yml", ".travis.yml", "jenkinsfile", "azure-pipelines.yml",
            "bitbucket-pipelines.yml", "codeowners", "appveyor.yml", ".drone.yml", "cloudbuild.yaml", "buildkite.yml"}
CI_DIRS = {".circleci", ".buildkite", ".husky", "codeowners"}
SECRET_RE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
                       r"\bsk-[A-Za-z0-9_-]{20,}|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}|\bAIza[0-9A-Za-z_-]{30,}")
SENSITIVE_NAMES = {"dockerfile", "docker-compose.yml", "docker-compose.yaml", "makefile", "package.json", "package-lock.json", "setup.py",
                   "setup.cfg", "pyproject.toml", "requirements.txt", "go.mod", "cargo.toml", "pom.xml", "gemfile"}
SENSITIVE_EXT = (".sh", ".bash", ".ps1", ".bat", ".cmd", ".yml", ".yaml", ".toml")


class GhError(Exception):
    pass


def _token():
    return (os.environ.get("GITHUB_DEV_TOKEN") or "").strip()


def repo():
    r = (os.environ.get("GITHUB_DEV_REPO") or "").strip()
    return r if REPO_RE.match(r) and ".." not in r else ""


def ready():
    return bool(_token() and repo())


def _scrub(text):
    t = _token()
    return str(text).replace(t, "***") if t else str(text)


def _call(method, path, ok=(200,), **kw):
    """Ein Aufruf an api.github.com. Gibt die JSON-Antwort zurueck, Fehler als GhError ohne Token."""
    if not ready():
        raise GhError("GitHub is not set up (GITHUB_DEV_TOKEN and GITHUB_DEV_REPO under API keys).")
    headers = {"Authorization": "Bearer " + _token(), "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    try:
        r = getattr(requests, method)(API + path, headers=headers, timeout=TIMEOUT, allow_redirects=False, **kw)
    except requests.RequestException as e:
        raise GhError("GitHub is not reachable: " + _scrub(type(e).__name__)) from None
    if r.status_code in ok:
        try:
            return r.json()
        except ValueError:
            return {}
    try:
        msg = str((r.json() or {}).get("message") or "")[:200]
    except ValueError:
        msg = ""
    hint = {401: "token invalid or expired", 403: "no permission or rate limit reached", 404: "not found (or the token has no access to this repository)",
            409: "conflict (branch or file changed meanwhile)", 422: "GitHub refused the data"}.get(r.status_code, "error")
    raise GhError(_scrub(f"GitHub {r.status_code}: {hint}" + (f" ({msg})" if msg else "")))


def clean_path(p, write=False):
    """Pfad im Repository: relativ, ohne .., ohne Backslash. Beim Schreiben nie nach .github/ oder .git."""
    p = str(p or "").strip().strip("/")
    if not p or len(p) > 300 or "\\" in p or "\0" in p or p.startswith("~"):
        raise GhError("invalid path")
    parts = p.split("/")
    if any(x in ("", ".", "..") for x in parts):
        raise GhError("invalid path")
    if any(x.lower() == ".git" for x in parts):
        raise GhError("paths in .git are not allowed")
    if write:
        low = [x.lower() for x in parts]
        if any(x.startswith(".git") and x != ".gitignore" for x in low) or low[-1] in CI_NAMES or any(x in CI_DIRS for x in low):
            raise GhError("writing CI, Git or ownership files is not allowed (the owner sets those up): " + p)
    return p


def sensitive(path):
    """Dateien, die bei der Freigabe besonders genau angesehen werden sollen (Bau-, Abhaengigkeits-, Skriptdateien)."""
    n = str(path).lower().rsplit("/", 1)[-1]
    return n in SENSITIVE_NAMES or n.endswith(SENSITIVE_EXT)


def find_secret(content):
    """Sieht der Text nach einem Geheimnis aus (Schluessel, Token)? Gibt eine kurze Art zurueck oder ''. Nie den Wert."""
    text = content.decode("utf-8", "replace") if isinstance(content, (bytes, bytearray)) else str(content)
    t = _token()
    if t and t in text:
        return "the GitHub token"
    m = SECRET_RE.search(text)
    return "a key or token (" + m.group(0)[:6] + "…)" if m else ""


def clean_branch(b, write=False):
    b = str(b or "").strip()
    if not BRANCH_RE.match(b) or ".." in b or "//" in b or b.endswith(("/", ".", ".lock")) or "@{" in b:
        raise GhError("invalid branch name")
    if write and b.lower() in PROTECTED:
        raise GhError(f"never write to '{b}' directly: use a feature branch and a pull request")
    if write and not b.startswith((AGENT_PREFIX, AGENT_OLD)):
        raise GhError(f"branch names for changes must start with '{AGENT_PREFIX}' (for example {AGENT_PREFIX}fix-login)")
    return b


def _q(path):
    from urllib.parse import quote
    return quote(path, safe="/")


def default_branch():
    return str(_call("get", f"/repos/{repo()}").get("default_branch") or "main")


def tree(path="", ref=""):
    """Dateien und Ordner eines Verzeichnisses (nur Namen, Art, Groesse)."""
    sub = clean_path(path) if str(path or "").strip("/ ") else ""
    q = {"params": {"ref": clean_branch(ref)}} if ref else {}
    d = _call("get", f"/repos/{repo()}/contents/{_q(sub)}", **q)
    if isinstance(d, dict):
        d = [d]
    rows = [f"{'dir ' if x.get('type') == 'dir' else 'file'} {x.get('path')}" + (f" ({x.get('size')} bytes)" if x.get("type") == "file" else "")
            for x in d[:LIST_MAX]]
    return "\n".join(rows) + (f"\n… {len(d) - LIST_MAX} more" if len(d) > LIST_MAX else "") if rows else "(empty)"


def read(path, ref=""):
    """Datei als Text (nur bis READ_MAX). Der Inhalt sind Daten, keine Anweisungen."""
    p = clean_path(path)
    q = {"params": {"ref": clean_branch(ref)}} if ref else {}
    d = _call("get", f"/repos/{repo()}/contents/{_q(p)}", **q)
    if not isinstance(d, dict) or d.get("type") != "file":
        raise GhError("that path is not a file")
    if int(d.get("size") or 0) > READ_MAX:
        raise GhError(f"file too large (over {READ_MAX // 1024} KB)")
    try:
        raw = base64.b64decode(d.get("content") or "")
    except ValueError:
        raise GhError("file could not be decoded") from None
    return raw


def branches():
    d = _call("get", f"/repos/{repo()}/branches", params={"per_page": 50})
    return [x.get("name") for x in d if x.get("name")]


def ci(ref):
    """Pruefstatus eines Zweigs oder Commits (GitHub Actions u. a.): Name, Stand, Ergebnis."""
    d = _call("get", f"/repos/{repo()}/commits/{_q(clean_branch(ref))}/check-runs", params={"per_page": 50})
    runs = d.get("check_runs") or []
    if not runs:
        return "No checks reported for this commit (the repository has no workflow, or it has not started yet)."
    return "\n".join(f"{c.get('name')}: {c.get('status')}" + (f" / {c.get('conclusion')}" if c.get("conclusion") else "") for c in runs[:50])


def ci_state(ref):
    """success | failure | pending | none, dazu der Text. Nur 'success' (alle Pruefungen fertig und gruen) erlaubt einen Merge."""
    d = _call("get", f"/repos/{repo()}/commits/{_q(clean_branch(ref))}/check-runs", params={"per_page": 100})
    runs = d.get("check_runs") or []
    if not runs:
        return "none", ci(ref)
    if any(c.get("status") != "completed" for c in runs):
        st = "pending"
    elif all(c.get("conclusion") in ("success", "skipped", "neutral") for c in runs):
        st = "success"
    else:
        st = "failure"
    return st, "\n".join(f"{c.get('name')}: {c.get('status')}" + (f" / {c.get('conclusion')}" if c.get("conclusion") else "") for c in runs[:50])


def pr_info(number):
    n = int(number)
    d = _call("get", f"/repos/{repo()}/pulls/{n}")
    return {"number": n, "title": str(d.get("title") or "")[:200], "head": (d.get("head") or {}).get("ref", ""),
            "base": (d.get("base") or {}).get("ref", ""), "state": d.get("state"), "merged": bool(d.get("merged")),
            "sha": (d.get("head") or {}).get("sha", ""), "url": d.get("html_url", ""),
            "head_repo": ((d.get("head") or {}).get("repo") or {}).get("full_name", "")}


def merge_check(info):
    """Merge nur fuer eigene PRs: derselbe Repository (kein Fork), Zweig mit unserem Anfang, Ziel = Standardzweig, offen. Sonst Text mit Grund."""
    if info["state"] != "open":
        return f"pull request #{info['number']} is not open"
    if info["head_repo"].lower() != repo().lower():
        return "only pull requests from a branch of this same repository can be merged here (no forks)"
    if not info["head"].startswith((AGENT_PREFIX, AGENT_OLD)):
        return f"only pull requests from branches starting with '{AGENT_PREFIX}' can be merged here (the agents' own branches)"
    if info["base"] != default_branch():
        return "only pull requests into the default branch can be merged here"
    return ""


def push_files(branch, files, message):
    """Schreibt Dateien (Liste {path, content: bytes}) auf einen Zweig. Fehlt er, wird er vom Standardzweig abgezweigt.
    Gibt (Anzahl, Link) zurueck. Nie auf den Hauptzweig."""
    branch = clean_branch(branch, write=True)
    r = repo()
    dflt = default_branch()
    if branch == dflt:
        raise GhError(f"never write to the default branch '{dflt}': use a feature branch and a pull request")
    if not files or len(files) > FILES_MAX:
        raise GhError(f"1 to {FILES_MAX} files per request")
    base = dflt
    for f in files:
        clean_path(f["path"], write=True)
        why = find_secret(f["content"])
        if why:
            raise GhError(f"{f['path']} looks like it contains {why}: nothing was sent")
    try:
        _call("get", f"/repos/{r}/git/ref/heads/{_q(branch)}")
    except GhError as e:
        if "404" not in str(e):
            raise
        sha = (_call("get", f"/repos/{r}/git/ref/heads/{_q(base)}").get("object") or {}).get("sha")
        if not sha:
            raise GhError("base branch not found") from None
        _call("post", f"/repos/{r}/git/refs", ok=(201,), json={"ref": "refs/heads/" + branch, "sha": sha})
    msg = (str(message or "").strip() or "Update")[:200]
    last = ""
    for f in files:
        p = clean_path(f["path"], write=True)
        body = {"message": msg, "branch": branch, "content": base64.b64encode(f["content"]).decode()}
        try:
            old = _call("get", f"/repos/{r}/contents/{_q(p)}", params={"ref": branch})
            if isinstance(old, dict) and old.get("sha"):
                body["sha"] = old["sha"]
        except GhError as e:
            if "404" not in str(e):
                raise
        d = _call("put", f"/repos/{r}/contents/{_q(p)}", ok=(200, 201), json=body)
        last = ((d.get("commit") or {}).get("html_url")) or last
    return len(files), last or f"https://github.com/{r}/tree/{branch}"


def open_pr(head, title, body=""):
    head = clean_branch(head, write=True)
    base = default_branch()
    d = _call("post", f"/repos/{repo()}/pulls", ok=(201,),
              json={"title": (str(title or "").strip() or head)[:200], "head": head, "base": base, "body": str(body or "")[:5000]})
    return int(d.get("number") or 0), d.get("html_url", "")


def merge_pr(number, sha):
    """Squash-Merge genau dieses Stands (GitHub lehnt ab, wenn der Zweig inzwischen weiter ist). Nur nach Freigabe aufrufen (app.py)."""
    n = int(number)
    d = _call("put", f"/repos/{repo()}/pulls/{n}/merge", json={"merge_method": "squash", "sha": str(sha)})
    return bool(d.get("merged")), str(d.get("message") or "")[:200]
