# Changelog

## 0.6.0 – unreleased

- **Thrust and FPI without the support force** (ML36, [docs/02 §15](docs/02_method_from_the_vault.md)): in a closed-face
  shield most of the thrust can be support pressure × face area, so raw thrust and raw FPI also show the depth.
  - the default feature is now `fpi_median[ohne_stuetzkraft]` = (F − p·A) / penetration wherever the package allows it;
    the raw FPI stays selectable, with a hint. Results of packages with support pressure change;
  - `lernen` (`kennwerte.stuetzkraft`), the command line and the widget *Kennzahlen je Klasse* report the share of the
    support force and Cliff's δ per pair of classes raw against corrected, with the pairs whose sign turns round; a finding
    that changes with 10 % more or less support force is marked as uncertain;
  - A comes from TPI and SE_rot of the package; without support pressure, without one consistent area, or when the
    support force exceeds the thrust, nothing is subtracted and the reason is named (also in the data situation).
- **Example refreshed and pinned** ([docs/07](docs/07_example_drive.md)): the package comes from the present GroundTunnel
  (GT47b–GT50; the interpolation baseline 0.50 → 0.56, choice and predictions unchanged); a test compares every run with
  the pinned result. An inherited path with an unknown address scheme is a finding, as in GroundTunnel.
- **Explanations** (ML34, [docs/06 §2a](docs/06_web_page.md)): cards with meaning, computation, caution and sources (page and
  state) beside widgets and Kennzahlen, a glossary in the menu; internal identifiers are gone from the page and from the
  sentences of the report. No result changes.
- **Data level** (ML35, [docs/02 §0](docs/02_method_from_the_vault.md)): the Datenlage and `analyse` say which of the levels
  0–3 the package reaches and what the next one needs. No result changes.
- **Deviation check with a counter-check** (ML32, ML33, [docs/02 §6](docs/02_method_from_the_vault.md)):
  - before the attribution, `lernen`, the overview and the widget report the share of rings outside per class against
    the 20 % the band leaves outside by design, and the explained runs against the same evidence shifted along the
    drive; the verdict says whether the attribution is supported, not supported or not assessable;
  - `lernen --zuordnung <csv>` translates the units of the Längsschnitt to the classes of the Bohrungen (shares added,
    75 % rule again); without it a hint names the units no Bohrung knows and how many rings stay unchecked;
  - fixed: steps of an operator control that is constant at most rings (e.g. the cutterhead speed) were never found,
    because the robust spread of its differences is 0; for such a control a change of more than 5 % now counts.
    Others keep the limit of 4 robust σ.
- **Page: one view at a time, and an overview** (ML31, [docs/06 §1](docs/06_web_page.md)): the chosen widget stands at the top in
  full size, the workflow is a view of its own, and *Überblick* answers four questions from the last run with its
  reservations. Kennzahlen carry their names, numbers a decimal comma; names of near Bohrungen no longer overlap; *back*
  in the browser works.
- **How certain is the result** (ML30, [docs/02 §14](docs/02_method_from_the_vault.md)): beside the unchanged choice of
  the model stand the difference to the best hurdle with interval and p, the evaluation without support pressure, the
  hurdle with the really nearest Bohrung, the runs outside the band expected by chance, the pairs of classes with enough
  windows, and what the run was calculated with (`lauf`).
- **One verdict per package** (ML30): unknown Themen and a `created` without date or time zone are findings, as in
  GroundTunnel; `tests/test_paketvertrag.py` holds the same cases in both repositories.
- **Corrected** (ML30): rings without measurements no longer get a class inside the area of applicability; a baseline
  that names a unit outside the reference keeps that name in report and confusion matrix (its macro-F1 and κ no longer
  depend on the order of the classes); the offset study compares every limit on the same windows and does not stop when a
  limit has no learning data; damaged or self-inheriting packages give a finding; findings of inherited packages are
  named; the normalised band needs two Bohrungen like the raw one and gives no residual for a class outside the
  reference; several tests side by side are named as such; deleting a package names the runs that still hold its data
  (`?laeufe=true` deletes them); writing requests from other sites are refused; the widget Ground-Vorhersage says that it does not check the hurdle.
- **After the thesis midterm** (ML29, Data Dictionary 0.11.0, GroundTunnel GT47, [docs/02 §3, §11–§13](docs/02_method_from_the_vault.md)):
  - `python -m groundml versatz <paket>`: offset study in four parts (reference widened per limit; learn wider, test
    fixed at 25 m; share correct per offset band; agreement of Bohrung pairs by separation, without machine data);
    it chooses nothing, the limit is fixed before the final run;
  - third hurdle *Baseline: lineare Interpolation ohne diese Bohrung* from `interpolation_einheit`;
  - `lernen` reports the holding of the support pressure near transitions (`stuetzdruck_haltung`);
  - P00 and the Beispielvortrieb carry the new columns; docs name where the baselines come from and the core set of
    at most seven parameters;
  - a learner that fails in a leave-one-borehole-out fold (only one class in the learning part, when a class lies at a
    single Bohrung) is no longer scored: Orange leaves its predictions unfilled, and `bewerten` read them as classes.
    It is left out with a hint (`bewerten`) or listed under `nicht_bewertet` (offset study, part b).
  - offset study: part a evaluates a limit only with two learnable classes (each at ≥ 2 Bohrungen); part d uses only
    Bohrungen that describe the face (two Bohrungen ending above the face counted as "the same unit" before).
  - **classes at a single Bohrung are not scored** but reported one by one (`einzelfaelle` in `lernen`, table in the
    widget Konfusionsmatrix, chip *Einzelfall* in Ground-Paket): no model can hit them in leave-one-borehole-out, and
    one window moved the balanced accuracy by 1/k; the composition and the bands still use them;
  - Data Dictionary and schema are always checked out with LF, the widget Ground-Paket fits 800 px again.
- **Event coverage in Z5** (ML28, Data Dictionary 0.10.0, GroundTunnel GT46, [docs/02 §10](docs/02_method_from_the_vault.md)):
  event minutes count only on rings covered by a report period (`ereignis_deckung`); without a covered ring near a
  transition a kind is *nicht prüfbar (keine Ereignisdeckung nahe Grenzen)* in `lernen` and `analyse`, without p and
  without 0 values; `analyse` and the widget Datenlage show the coverage shares, also near transitions.
- **Complete example** (ML27, GroundTunnel GT45, [docs/07](docs/07_example_drive.md)): the Beispielvortrieb is written
  again; every workflow of the data situation is possible and `lernen` ends without a hint (13 windows, shares per
  ring, Z5 with the permutation test). Tests check it stays so.
- **Scripts with a version** (ML26): the page names every file of `/static/` with `?v=<hash of its content>`, so after
  an update the browser never mixes old and new scripts (it did: *w is not a function* in the new widget Datenlage).
- **Data situation as the first widget, one example** (ML25, [docs/06 §2](docs/06_web_page.md)): new widget
  *Datenlage* between Ground-Paket and Merkmale, opened first when a package arrives: what arrives and what the data
  carry. The page has only the Beispielvortrieb (no *P00 laden*, `POST /api/paket/demo` removed); a Beispielvortrieb
  handed over by GroundTunnel replaces the copy. Page and scripts with `Cache-Control: no-cache`.
- **Downtime near transitions, secondary analysis Z5** (ML24, [docs/02 §10](docs/02_method_from_the_vault.md)): new
  step `stillstaende` of `lernen` (after `band`, report key `stillstaende`, column `uebergang_abstand_ringe`): per kind
  of downtime, rate and minutes within 5 rings of a change of the Längsschnitt unit against homogeneous zones (10 as
  sensitivity); cases described, a circular-shift permutation test only from 10 rings with downtime of a kind. The
  standstill of the machine's Advance Report (`maschinenbericht_stillstand`, GroundTunnel GT42) is one more kind; a
  ring is covered by a shift log or an Advance Report (`maschinenbericht_deckung`), with neither it is "not reported",
  never 0. The workflow `z5_stillstaende` of `analyse` points to it and counts that coverage.
- **First step: data situation and recommended workflows** (ML23, [docs/02 §0](docs/02_method_from_the_vault.md)):
  `python -m groundml analyse <paket>`; `lernen` starts with it and stops with reasons when no classification is
  possible; the widget Ground-Paket lists the workflows of the procedure plan with their status.
- **Set-points never as features, machine events as evidence** (ML22, [docs/02 §2, §6](docs/02_method_from_the_vault.md)):
  Größen with `soll_ist = soll` are refused as features and used as covariates of the normalised band; events from
  the package (`tabellen/ereignisse.parquet`, GroundTunnel GT34) explain runs as machine or operation.
- Data Dictionary 0.9.0 (copy from GroundTunnel): downtime per ring from the machine Advance Reports
  (`maschinenbericht_stillstand`, `maschinenbericht_deckung`, GT42), for projects without shift logs.
- Data Dictionary 0.8.0 (copy from GroundTunnel): support pressure at the crown in the ring table
  (`stuetzdruck_firste[...]`, set-point reached, covariate in the normed band like `stuetzdruck`; `stuetzdruck_band[...]`,
  set-point `soll`, never a feature; `stuetzdruck_band_ausserhalb`, label).
- Data Dictionary 0.7.0 (copy from GroundTunnel): downtime per ring in the ring table (`taetigkeit_dauer[...]`,
  `ereignis_dauer[...]`, role label; `schichtbericht_deckung`, role qualitaet), never features.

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
