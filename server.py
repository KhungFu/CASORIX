"""Startet Portal und Instanzen mit einem richtigen Webserver (Stufe-1-Paket, Wunsch ABI 2026-12-14).
Waitress (reines Python, laeuft auf Linux, ARM wie Pi/Oracle und Windows) statt des eingebauten Entwicklungs-Servers von Flask.
Fehlt waitress (alte Installation ohne neues pip install), laeuft alles wie bisher mit Flask. PCL_WSGI=flask erzwingt den alten Weg."""
import os


def threads():
    try:
        return max(2, min(64, int(os.environ.get("PCL_HTTP_THREADS", "16") or 16)))
    except ValueError:
        return 16


def serve(app, host, port):
    """-> Name des benutzten Servers (fuer Tests). Blockiert, solange der Server laeuft."""
    if os.environ.get("PCL_WSGI", "waitress").strip().lower() != "flask":
        try:
            from waitress import serve as wserve
        except ImportError:
            print("NOTE: waitress is not installed, using the Flask test server (pip install -r requirements.txt).", flush=True)
        else:
            # clear_untrusted_proxy_headers=False: X-Forwarded-* prueft die App selbst (TRUST_PROXY / PCL_PROXY_HOST), wie bisher.
            # channel_timeout 300: grosse Uploads und Downloads ueber langsame Leitungen brechen nicht ab.
            wserve(app, host=host, port=port, threads=threads(), ident="Hyperstead", clear_untrusted_proxy_headers=False,
                   channel_timeout=300, max_request_body_size=1024 ** 3)
            return "waitress"
    app.run(host=host, port=port, threaded=True)
    return "flask"
