# Changelog

## 0.3.1 – 2026-12-08

- **See it locally:** `start.bat` (Windows, double click: `.venv` on the first start, exact versions where they fit,
  the Orange add-on registered) and `python -m groundml server` opens the browser by itself (`--kein-browser` does
  not), like GroundModel. README *See it locally*, with the ports of the whole family.

## 0.3.0 – 2026-12-08

- **Page in the style of Orange Data Mining** ([docs/06](docs/06_web_page.md), ML12): `python -m groundml server` (port
  8700). Toolbox with categories and a filter, a canvas of draggable widgets and named links with their state, one
  window per widget with controls and main area: Ground-Paket, Merkmale, Logistische Regression, Random Forest,
  Ground-Bewertung (forest plot with the hurdle), Konfusionsmatrix, Zufall gegen Bohrung (H09), Ground-Vorhersage,
  Ringe über Station, Übereinstimmung nach Abstand (H12), Datentabelle, GroundTwin-Paket. Runs in the background with
  their steps shown on the nodes; only settings the core offers (an empty list of learners is refused, not replaced).
  Header and family switch like GroundModel and GroundTunnel; `?pkg=` from GroundTunnel fetched by the page.
- The report of a run lists every reference window with the leave-one-borehole-out prediction of each model and
  baseline (`lobo`); `lernen.ausfuehren` reports its steps.
- `paket.unsicherer_pfad`, `tabellen.spalten_rollen` (each column with the reason it may or may not be a feature).

## 0.2.0 – 2026-12-08

- **Data Dictionary 0.4.0** (copy from GroundTunnel, new sha256 in `QUELLE`, [docs/04 §3](docs/04_packages_and_dictionary.md)):
  every column of GroundTunnel's Ringtabelle and Bohrungsfenster is a Größe of its Thema; the hint *nicht im
  Wörterbuch* is gone on a real GroundTunnel package (tested). Packages name `ground-dict@0.4`; 0.3 is refused.
- A feature must be a Größe of the table's Thema (ML11); a Größe of another Thema is a meta with a hint and refused as
  a feature; GroundML's own `bohrung_geprueft` raises no hint.

## 0.1.0 – 2026-12-08

First version, on Orange Data Mining (ML1, ML2).

- **Packages** ([docs/04](docs/04_packages_and_dictionary.md)): reads `ground-package/0.1` from GroundTunnel (folder,
  manifest or ZIP; schema, dictionary version, sha256 of every file and inherited manifest; safe ZIP), follows the
  chain back to GroundModel and its `herkunft.json`; writes its own package for GroundTwin (prediction per ring,
  evaluation, the input package with its chain).
- **Data Dictionary**: byte-identical copy of `ground-dict` 0.3.0 and the package schema from GroundTunnel, pinned by
  sha256 (ML10); roles → Orange roles, leakage refused (ML4).
- **Method from the thesis vault** ([docs/02](docs/02_method_from_the_vault.md)): borehole windows as the reference,
  leave-one-borehole-out, baselines majority and *Längsschnitt without this borehole* (the drawn section reported but
  not a hurdle, ML3), metrics with bootstrap intervals over boreholes, one-SE choice (ML5), conformal sets with
  coverage measured per borehole, area of applicability, agreement with the Längsschnitt by distance (ML6), random vs.
  borehole splits (H09); unreviewed boreholes marked or left out (ML9).
- **Orange add-on** ([docs/03](docs/03_orange.md)): widgets Ground-Paket, Ground-Bewertung, Ground-Vorhersage; example
  workflow; command line `lernen`, `demo`, `paket-pruefen`, `woerterbuch`.
- **P00**: a synthetic drive with its GroundTunnel and GroundModel packages for tests and the demo (ML7); the real
  handoff from GroundTunnel is tested when GroundTunnel lies next to this repository.
- House rules as checks, CI on Python 3.13.
