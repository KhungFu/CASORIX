"""Design-Shop als Marktplatz (Wunsch ABI 2026-12-07): Hochladen fuer alle sichtbar, leerer Shop sagt „im Aufbau“,
keine toten Links, freundliche Fehlerseiten statt leerer Flask-Seiten."""
import json
import re

from test_designs import P, GOOD, kunde, operator, upload, approve, tok  # noqa: F401  (Fixture + Hilfen)


def test_leerer_shop_sagt_im_aufbau_und_fuehrt_zum_hochladen(P):
    r = P.app.test_client().get("/designs")
    h = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "being built up" in h and 'href="/designs/upload"' in h and 'id="how"' in h
    assert "No designs yet." not in h


def test_upload_einstieg_abgemeldet_und_angemeldet(P):
    r = P.app.test_client().get("/designs/upload")
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and "/login?next=/account/designs/studio" in h
    k = kunde(P, "anna")
    r = k.get("/designs/upload")
    assert r.status_code == 302 and r.headers["Location"].endswith("/account/designs/studio")


def test_neues_konto_landet_nach_upload_klick_im_studio(P):
    c = P.app.test_client()
    c.get("/login?next=/account/designs/studio")
    r = c.post("/register", data={"_csrf": tok(c, "/register"), "user": "ben", "email": "ben@example.com", "password": "correct horse battery"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/account/designs/studio")
    assert c.get("/account/designs/studio").status_code == 200


def test_filter_welten_und_looks(P):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    approve(P, op, P.q1("SELECT id FROM designs")["id"])
    c = P.app.test_client()
    assert "Forest Calm" in c.get("/designs?kind=looks").get_data(as_text=True)
    h = c.get("/designs?kind=worlds").get_data(as_text=True)
    assert "Forest Calm" not in h and "no approved worlds yet" in h
    assert c.get("/designs?kind=<x>").status_code == 200  # unbekannter Filter = alle


def test_wartende_einreichungen_werden_genannt(P):
    P.verdict["v"] = "pass"
    upload(P, kunde(P, "dora"))
    assert "1 submission is being checked right now" in P.app.test_client().get("/designs").get_data(as_text=True)


def test_fehlerseiten_freundlich_und_api_json(P):
    c = P.app.test_client()
    r = c.get("/gibt-es-nicht")
    h = r.get_data(as_text=True)
    assert r.status_code == 404 and "Page not found" in h and 'href="/designs"' in h and 'href="/"' in h
    r = c.get("/designs/999")
    assert r.status_code == 404 and "Page not found" in r.get_data(as_text=True)
    r = c.get("/api/gibt-es-nicht")
    assert r.status_code == 404 and r.is_json
    r = c.get("/admin/gibt-es-nicht")
    assert r.status_code == 404 and 'href="/admin"' in r.get_data(as_text=True)


def test_handy_navigation_zeigt_shop_und_firmen(P):
    h = P.app.test_client().get("/").get_data(as_text=True)
    m = re.search(r'<div class="mnav"[^>]*>(.*?)</div></div>', h, re.S)
    assert m and 'href="/designs"' in m.group(1) and 'href="/ranking"' in m.group(1)


SKIP = ("/logout", "/social/", "/static/")


def crawl(c, starts, limit=250):
    """Folgt allen internen Links (href="/...") der Seiten und meldet jedes Ziel mit 404/405/5xx."""
    seen, todo, dead = set(), list(starts), []
    while todo and len(seen) < limit:
        u = todo.pop(0)
        if u in seen or u.startswith(SKIP):
            continue
        seen.add(u)
        r = c.get(u)
        if r.status_code in (404, 405) or r.status_code >= 500:
            dead.append((u, r.status_code))
            continue
        if r.mimetype != "text/html":
            continue
        for h in re.findall(r'href="(/[^"#]*)', r.get_data(as_text=True)):
            h = h.replace("&amp;", "&")
            if not h.startswith("//") and h not in seen:
                todo.append(h)
    return dead, seen


def test_keine_toten_links_abgemeldet_und_angemeldet(P):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    approve(P, op, P.q1("SELECT id FROM designs")["id"])
    dead, seen = crawl(P.app.test_client(), ["/", "/designs", "/designs/upload", "/ranking", "/ranking/how"])
    assert not dead, dead
    assert "/designs/upload" in seen and "/designs/1" in seen
    dead, _ = crawl(des, ["/account", "/account/designs", "/account/designs/studio", "/designs"])
    assert not dead, dead
    dead, _ = crawl(op, ["/admin"])
    assert not dead, dead
