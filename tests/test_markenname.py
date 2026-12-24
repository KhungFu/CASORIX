"""Das Produkt heisst CASORIX (ABI 2026-12-24). Der alte Name darf nur noch in technischen Kennungen stehen."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OLD = re.compile(r"Hyperstead|HYPERSTEAD(?!_)")
# erlaubt: Standardordner in Drive/OneDrive, gespeicherte Texte vor der Umbenennung
OK = ("Hyperstead/<Projekt>", "f\"Hyperstead/{p['name']}\"", '.replace("Hyperstead", "CASORIX")')


def test_alter_name_nirgends_sichtbar():
    files = [*ROOT.glob("*.py"), ROOT / "static/index.html", *(ROOT / "static/lang").glob("*"), *(ROOT / "static/worlds").glob("*"), *(ROOT / "design-shop/catalog").glob("*.json")]
    bad = [f"{f.name}:{i}" for f in files for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1)
           if OLD.search(line) and not any(o in line for o in OK)]
    assert not bad, bad
