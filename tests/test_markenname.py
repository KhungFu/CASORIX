"""Das Produkt heisst CASORIX (ABI 2026-12-24). Der alte Name darf nur noch in technischen Kennungen stehen."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD = re.compile(r"Hyperstead|HYPERSTEAD(?!_)")
# erlaubt: Standardordner in Drive/OneDrive, gespeicherte Texte vor der Umbenennung
OK = ('.replace("Hyperstead", "CASORIX")')


def test_alter_name_nirgends_sichtbar():
    files = [*ROOT.glob("*.py"), ROOT / "static/index.html", *(ROOT / "static/lang").glob("*"), *(ROOT / "static/worlds").glob("*"), *(ROOT / "design-shop/catalog").glob("*.json")]
    bad = [f"{f.name}:{i}" for f in files for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
           if OLD.search(line) and not any(o in line for o in OK)]
    assert not bad, bad


def test_alte_technische_namen_gehen_weiter(monkeypatch):
    """Vorhandene Container, Zweige, Releases und Logo-Adressen von vor der Umbenennung duerfen nicht verloren gehen."""
    import docker_api as D
    import github_repo as GH
    import portal
    assert D.label_of({"hyperstead.plan": "pro"}, "plan") == "pro"
    assert D.label_of({"hyperstead.plan": "pro", "casorix.plan": "max"}, "plan") == "max"
    assert D.label_of(None, "plan", "") == ""

    def call(method, path, *a, **k):
        old = "hyperstead.managed" in path
        return [{"Names": ["/hs-c1" if old else "/hs-c2"], "State": "running"}]
    monkeypatch.setattr(D, "call", call)
    assert dict(D.list_managed()) == {"hs-c1": "running", "hs-c2": "running"}
    assert (GH.AGENT_PREFIX, GH.AGENT_OLD) == ("casorix/", "hyperstead/")
    r = portal.app.test_client().get("/static/logo/hyperstead-32.png")
    assert r.status_code == 200 and r.data == (ROOT / "static/logo/casorix-32.png").read_bytes()


def test_schluessel_ableitung_bleibt():
    """Mit einem neuen Namen in der Ableitung waeren alle gespeicherten Schluessel der Kunden unlesbar."""
    assert "hyperstead-portal-v1:" in (ROOT / "portal.py").read_text(encoding="utf-8")
    assert "hyperstead-keys-v1:" in (ROOT / "schluessel.py").read_text(encoding="utf-8")


def test_start_ersetzt_alte_container_ohne_daten():
    s = (ROOT / "deploy/cloud/start.sh").read_text(encoding="utf-8")
    move = s[s.index("# Umzug auf den Namen CASORIX"):s.index("up -d ||")]
    assert s.index('" build') < s.index("hyperstead-portal hyperstead-verwalter")  # erst bauen, dann alte Dienste entfernen
    assert "volume rm" not in s and "rm -v" not in move and "down" not in move
    c = (ROOT / "deploy/cloud/docker-compose.yml").read_text(encoding="utf-8")
    assert "aliases: [hyperstead-portal]" in c and "hyperstead-data:/data" in c
