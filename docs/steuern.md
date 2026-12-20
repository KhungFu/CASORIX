# USt-Nummern wie bei Shopify, angepasst an Hyperstead

Wunsch ABI 2026-11-12: Shopify hat ein bewährtes System für Steuernummern. Hyperstead übernimmt es, angepasst an eine Plattform,
auf der Kunden Firmen mit KI-Agenten betreiben. Code: `steuer.py` (Prüfungen), app.py-Abschnitt „USt-Nummern“, Oberfläche 🧾 Taxes
und 🧾 Billing profile, Tests `tests/test_steuern.py`.

## Was Shopify macht (nachgeschlagen am 2026-11-12)

| Shopify | Quelle | In Hyperstead |
|---|---|---|
| Händler in der EU geben im Rechnungsprofil ihre USt-IdNr. an **oder** bestätigen, dass sie keine haben. Shopify prüft die Nummer über VIES, bis dahin steht sie auf „pending“. | [Billing taxes EU/Ireland/Switzerland/Türkiye](https://help.shopify.com/en/manual/your-account/manage-billing/billing-charges/types-of-charges/taxes/billing-taxes-eu-ireland-switzerland-turkey) | 🧾 Billing profile: in Europa Pflichtwahl „Enter VAT number“ oder „I don't have one“, Status pending → verified/invalid, „pending“ wird alle `PCL_TAX_RECHECK_HOURS` (6) Stunden erneut geprüft. Im Cloud-Modus ist es ein Schritt im Setup guide. |
| Türkei: 10-stellige Vergi Numarası im Rechnungsprofil. | gleiche Seite | Art „Türkiye: Vergi Kimlik Numarası“, Prüfung über die Prüfziffer (VIES deckt die Türkei nicht ab). |
| Steuer-Registrierungen je Land; „Shopify will only collect VAT in countries that are covered by the applicable registrations“. OSS deckt Verkäufe an Privatkunden in der ganzen EU ab. | [EU tax setup](https://help.shopify.com/en/manual/taxes/eu/eu-tax-setup), [Tax registration](https://help.shopify.com/en/manual/taxes/registration), [EU tax reference](https://help.shopify.com/en/manual/taxes/eu/eu-tax-reference) | 🧾 Taxes je Firma (Land, Art, Nummer). Die Agenten weisen Umsatzsteuer in Angeboten und Rechnungsentwürfen nur für Länder mit Registrierung aus, OSS = alle EU-Privatkunden, sonst „no VAT charged“. |
| Steuern anmelden und zahlen ist Sache des Händlers. | [Taxes](https://help.shopify.com/en/manual/taxes) | Hinweis in beiden Fenstern und in der Agenten-Regel. |
| Shopify Payments verlangt bei der Identitätsprüfung die Registernummer der Firma, Auszahlungen ruhen bis zur Prüfung. | [EU verification](https://help.shopify.com/en/manual/payments/shopify-payments/onboarding/eu-verification), [Account holds](https://help.shopify.com/en/manual/payments/shopify-payments/payouts/account-holds) | **Noch nicht gebaut**: kommt erst mit Shop/Stripe Connect (dort prüft Stripe selbst). |

Nicht belegt in Shopifys eigener Hilfe: wie genau die türkische Befreiung auf Shopify-Rechnungen geprüft wird, und dass Shopify selbst Reverse Charge anwendet
(nur Drittquellen). Darum zeigt Hyperstead für die VKN „check digit correct“ und nicht mehr.

## Prüfung der Nummern

- EU + Nordirland: VIES REST `GET https://ec.europa.eu/taxation_customs/vies/rest-api/ms/{cc}/vat/{num}` (live geprüft 2026-11-12, Griechenland = `EL`,
  Nordirland = `XI`). Antwort `isValid` true → verified (mit Firmenname, falls VIES ihn liefert), false + `INVALID` → invalid, sonst (Dienst
  überlastet, Land offline, Netzfehler) → pending. Zeitlimit 10 s, keine Weiterleitungen.
- Türkei: Vergi Kimlik Numarası, 10 Ziffern, Prüfziffer nach dem bekannten Verfahren
  ([Gist 1](https://gist.github.com/sadikay/7847f15100efbdaf036fbec937639857), [Gist 2](https://gist.github.com/defiant/18387fb096a8581e1b2e9968ea016e50)).
- Schweiz (CHE…MWST), Großbritannien (9/12 Ziffern, GD/HA) und andere Länder: nur Format („format checked“).
- Eingaben werden bereinigt (Leerzeichen, Punkte, Striche, Länderpräfix). Angezeigt wird mit Präfix (`DE123456789`, `EL…`, `CHE…`).

## Wo es wirkt

- Agenten mit `delegate`, `write_files` oder `publish` bekommen den Absatz `TAXES` in den System-Prompt (`TAX.prompt_block`). Ohne Eintrag:
  keine Umsatzsteuer, keine Nummer, Hinweis „VAT to be confirmed by the owner“.
- Impressum der öffentlichen Webseite: ist dort kein „VAT ID“ eingetragen, steht die erste geprüfte Registrierung (eigene vor OSS vor VKN).
- Setup guide: Schritt „Enter your tax numbers“ (erledigt mit Registrierung oder „no VAT registration“), im Cloud-Modus zusätzlich „Complete your billing profile“.
- Audit: `taxes_changed`, `tax_checked`, `billing_profile`, `billing_vat_checked` nur mit Land/Art/Status, nie mit der Nummer.

## Daten

- `settings billing_profile` = {country, company, address, vat_choice has|none, vat_number, vat_status, vat_name, vat_note, vat_checked}
- `settings tax:<pid>` = {regs: [{country, kind local|oss|micro|vkn|other, number, status, name, note, checked}], none}
- API: `GET/PUT /api/billing`, `GET/PUT /api/projects/<id>/taxes` (`recheck: true` je Eintrag fragt erneut).

Keine Steuerberatung: Hyperstead rechnet keine Steuersätze aus und meldet nichts an Behörden.
