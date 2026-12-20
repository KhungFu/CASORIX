# Übergabe, wenn einem Agenten die Tokens ausgehen

Wunsch ABI 2026-12-15: Geht einem KI-Agenten das Kontingent oder Guthaben aus, soll die Arbeit nicht verloren gehen. Ein anderes
Modell oder ein anderer Anbieter soll verstehen, was der Vorgänger vorhatte, und genau dort weitermachen.

## So funktioniert es

1. **Arbeitsstand in jeder Runde.** Der Systemprompt verlangt das Feld `progress` mit jeder Werkzeugrunde
   (`{"tools": [...], "progress": {...}}`) und im Endergebnis, solange Arbeit offen ist:
   `goal`, `approach` (Plan/Absicht), `done`, `open`, `decisions`, `files`, `next_step`.
   Der Server prüft und kürzt es (`handover.clean_progress`) und speichert es SOFORT nach der Runde, nicht erst am Ende.
2. **Wo es liegt.** `handover/assignment-<Nr>.state.json` (je Aufgabe ein Eintrag) und lesbar im Abschnitt
   `## Current state` von `handover/assignment-<Nr>.md` (vor dem `## Log`). Dateien, die der Agent mit write_file/write_code/
   copy_files oder Medienwerkzeugen erzeugt, trägt der Server selbst unter `files` ein.
3. **Tokens alle.** `_call_llm` erkennt HTTP 402 und Kontingent-/Guthabentexte (`TOKEN_OUT_RE`, z. B. `insufficient_quota`,
   „credit balance“, „usage limit“, `RESOURCE_EXHAUSTED`) und wirft nach allen Schlüsseln `OUT_OF_TOKENS: …`, ohne die
   Pausenrunden für Überlastung abzuwarten. Ein volles Kontextfenster erkennt `CONTEXT_FULL_RE`.
   `execute_task` trägt dann `stopped` (Grund + Modell) und bei leerem Kontingent `exhausted` in den Stand ein
   (Audit `tokens_out`). Die Aufgabe bleibt wie bisher offen (`retry_later`).
4. **Nachfolger.** Wechselt der Besitzer das Modell (oder die Ausweich-KI greift), bekommt das neue Modell ganz oben im Auftrag
   „HANDOVER FROM YOUR PREDECESSOR“: Stand des Vorgängers, Hinweis auf das andere Modell und die Anleitung zum Andocken
   (Absicht verstehen, Erledigtes nicht wiederholen, Dateien prüfen, mit NEXT STEP anfangen, Entscheidungen beibehalten,
   `progress` weiterführen). Darunter folgt wie bisher das Protokoll.
5. **Ausweich-KI (optional).** Je Agent in den Einstellungen („Backup AI when the tokens run out“, gespeichert als
   `perms.fallback`, `clean_fallback`) und für alle per `PCL_TOKEN_FALLBACK`. Erster Eintrag mit Schlüssel, der angeboten wird
   und für diese Aufgabe noch nicht leer war, wird eingestellt (Audit `model_fallback`), dann geht es sofort weiter
   (`model_changed`). Ohne Eintrag wartet die Aufgabe auf 5, 10, 20 … Minuten oder den Modellwechsel des Besitzers.
6. **Fertig.** Liefert ein Lauf sein Ergebnis ohne nächsten Schritt, wird der Stand als `finished` markiert und `stopped` gelöscht.

Abschalten: `PCL_HANDOVER=0` (kein Stand, keine Datei). Tests: `tests/test_tokens_uebergabe.py`.
Nur gegen simulierte Anbieterantworten getestet; die genauen Fehlertexte echter Anbieter können abweichen.
