# Changelog

## 0.6.0 – 2026-12-09

- **Data Dictionary 0.5.0** (copy from GroundTunnel): every number of the TBM data belongs to the result Themen
  `ringtabelle` and `bohrungsfenster` (Pressendruck, Pressenweg, Suspension, Schnecke, Schaum, Abbaumasse,
  Ringspaltverpressung, Lageabweichung, and the derived penetration and speed in the windows). Their role decides
  whether they may be a feature (`antwort`, `sollwert`) or stay a meta (`kontext`); before, they stayed metas with
  the hint *nicht im Thema*. Packages must name `ground-dict@0.5`.
- A sensor with several instances is read as GroundTunnel writes it: `stuetzdruck[oben]_median` (before only
  `stuetzdruck_median[oben]`, so every instance of Stützdruck or Pressendruck was *nicht im Wörterbuch*).
- Beispielvortrieb again with the slurry circuit of the Mixschild (package rebuilt by GroundTunnel's chain); a test
  checks that every column of its tables is in its Thema and that the slurry values are features.

## 0.5.0 – 2026-12-09

- **Beispielvortrieb, the main example of the Ground Family** ([docs/07](docs/07_example_drive.md), ML20): the package
  GroundTunnel writes for the invented drive is kept in `beispiel/paket/` (900 rings, 16 Bohrungen from GroundModel,
  Schichtberichte); a first start loads and runs it, *Beispielvortrieb laden* in Ground-Paket, `POST /api/paket/beispiel`,
  `?beispiel=beispielvortrieb`; while it is in use the family switch opens the same example in GroundModel and
  GroundTunnel.
- **Composition in the dictionary's unit** (ML21): `ortsbrust_anteil` is in %; M6 read fractions. Empty shares next to
  others count as 0. P00 writes percent.
- Data Dictionary 0.4.1 (copy from GroundTunnel): the soil classes of GroundModel are aliases of `bodenklasse`.

## 0.4.0 – 2026-12-09

- **M5 Expected band and deviation check** ([docs/02 §6](docs/02_method_from_the_vault.md), ML15, ML16): P10–P90 of
  the response per class from the rings of the valid windows, widened conformally to 80 % measured per Bohrung; every
  ring checked under the class of the Längsschnitt; runs outside attributed to machine → operation → not checkable /
  unexplained, consistent with a possible geological deviation (k = 3, ±2 rings, sensitivity 2/3/5); a set-point step
  explains a run only in its direction; normalised band (F09) beside the raw one; H10 share, completeness of the shift
  logs, F14 persistence. `groundml/band.py`. Shift logs come from GroundTunnel (GT26) with time, ring and activity only.
- **M4 Robustness** ([docs/02 §3](docs/02_method_from_the_vault.md), ML13, ML14): **LDA with shrinkage** as the first
  learner (chosen on P00 by the one-SE rule); NNDM along the station, nested cross-validation of C for the LR,
  permutation importance on held-out windows; the area of applicability weighted by that importance.
  `groundml/robust.py`.
- **M6 Composition of the face** ([docs/02 §7](docs/02_method_from_the_vault.md), ML18): shares per unit as a
  multi-output regression (ridge, random forest) against the mean share and the Längsschnitt without the Bohrung (MAE
  over Bohrungen); shares per ring only above the hurdle. `groundml/zusammensetzung.py`.
- **RQ1 Kennzahlen je Klasse** ([docs/02 §8](docs/02_method_from_the_vault.md), ML17): Cliff's delta per Kennzahl and
  pair of classes with bootstrap over windows; PELT change points along the rings with the offset to the boundaries of
  the Längsschnitt (H04), penalty chosen on P00. `groundml/kennwerte.py`.
- The run reports the new steps (`kennwerte`, `robustheit`, `band`, `zusammensetzung`); the report is strict JSON (no
  NaN); `vorhersage.parquet` carries the band and the deviation per ring and the shares.
- **Page**: widgets LDA, Kennzahlen je Klasse, Robustheit, Zusammensetzung, Erwartungsband, Abweichungsprüfung (new
  category *Prüfung*); a larger canvas; the data table filters rings outside the band; tooltips no longer print empty
  parts.
- **P00** knows the cause of each deviation (ML19): a lens the section does not draw, tool wear before a tool change,
  a support pressure step, a gap in the shift logs, the learning phase; shift logs as a Thema of the package.
- The bootstrap metrics are computed in numpy (equal to scikit-learn, tested): a run on P00 takes about 30 s instead of
  more than 90 s.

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
