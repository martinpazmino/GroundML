---
title: "06 Web page in the style of Orange"
date: 2026-12-08
tags: [ui, web, orange, canvas, api]
aliases: [Seite, Web page, UI]
status: living
---

# 06 Web page in the style of Orange

Up: [Index](README.md) · Related: [03 Orange](03_orange.md) · [04 Packages](04_packages_and_dictionary.md) · [05 Decisions](05_decisions.md)

GroundModel and GroundTunnel are pages in the browser; GroundML has one too (ML12), so the three apps of a project open
side by side with the same header and family switch. It works the way Orange Data Mining does — a toolbox of widgets,
a canvas of nodes and links, one window per widget with its controls on the left and its result on the right — but it
runs the fixed method of [02](02_method_from_the_vault.md) through the core, so a click can never skip the borehole
grouping or a leakage check. The Orange add-on ([03](03_orange.md)) stays for free exploration on the desktop.

```bash
python -m groundml server                       # http://127.0.0.1:8700, opens the browser; workspace GROUNDML_ARBEIT or ./arbeit
python -m groundml server --port 8700 --arbeit <ordner> --kein-browser
```

On Windows `start.bat` does the same with a double click (creates `.venv` on the first start, installs
`requirements.txt` with the exact versions of `constraints.txt` where they fit, registers the Orange add-on).

## 1 Layout

| Part | Like Orange | Content |
|---|---|---|
| Header | — | brand, the package in use with its chain (`ground-tunnel ← ground-model`), **▶ Ausführen**, *automatisch* (Orange's *Apply automatically*), family switch GroundModel / GroundTunnel / GroundML, menu (version, the workflow for Orange as `.ows`, *Knoten neu anordnen*, source code) |
| Toolbox (left) | widget toolbox with categories and a filter | first the two views **Überblick** and **Workflow**, then Daten, Auswahl, Modell, Bewertung, Vorhersage, Prüfung, Ausgabe; a click opens the widget; a learner not in the workflow is added by a click; every widget shows its state (✓ done, ! a hint, × error, … running, · stale) |
| Workflow (view) | canvas with round nodes, dashed ports, curved links named by their channel | the workflow of the example `.ows` over the whole area; nodes can be dragged (positions stay in the browser); a node shows its state with the same signs; a link is dashed while no data flows; a click opens the widget |
| Widget (view) | widget window: control area and main area, status line with input and output | the widget chosen in the toolbox or on the canvas, from the top of the page; under its controls stand the widgets its data come from and go to |
| Überblick (view) | — | the result of the last run in four questions, see below |
| Status line | status bar | the step of the current run, then *Fertig* |

**One view at a time** (ML31). Beside the toolbox stands one view in full size: the overview, the workflow or a widget. The
address names it (`#bewertung`), so *back* works and a view can be linked. *▶ Ausführen* pressed in a widget that comes
before the run (Ground-Paket, Datenlage, Merkmale, a learner) opens the overview, which shows the steps of the run and
then its result; pressed in a widget with a result it stays there.

**Überblick** answers four questions with numbers of the report and of the data situation, and computes nothing (ML2):

| Question | Numbers | Leads to |
|---|---|---|
| Reichen die Daten? | workflows possible, windows used as reference, classes, rings | Datenlage, Ground-Paket |
| Erkennt die Maschine den Boden? | balanced accuracy of the chosen model with interval, the best hurdle; or that no model passes it | Ground-Bewertung, Konfusionsmatrix, Robustheit |
| Wo gilt die Vorhersage? | rings inside the area of applicability, coverage of the conformal sets against the target with interval and n | Ground-Vorhersage, Ringe über Station, Übereinstimmung nach Abstand |
| Wo weicht der Vortrieb ab? | classes shown to have more rings outside the band than the 20 % it leaves by design, share and interval of every class, runs with evidence against chance, whether the attribution is supported (ML32); `!` only when an interval lies above 20 %, `·` while it is open | Abweichungsprüfung, Erwartungsband |

Directly below stand the **Vorbehalte** (`einordnung` and `hinweise` of the report, complete), then the prediction per ring
and the band over the same stations. A question is marked `!` as soon as the report has a reservation about it.

**No internal identifiers** (ML34): decisions, hypotheses, formula pages and research questions stand in code and docs, not in
the texts of the page nor in the hints, reasons and evidence of the report. The one exception is *Bezug zum Vorgehensplan
der Arbeit* in the Datenlage, folded away, which maps each workflow to the thesis plan. `tests/test_karten.py` and
`tests/test_beispiel.py` check it.

**Names and numbers**: Kennzahlen carry the name of the Data Dictionary, the column of the CSV stands beside it or in the
tooltip; numbers have a decimal comma as in GroundModel and GroundTunnel. Sentences of the core (written with a point for
console and report) are shown with a comma; report, package and CSV do not change.

## 2 Widgets

| Widget | Controls | Main area |
|---|---|---|
| Ground-Paket | packages in the workspace, *ZIP öffnen …*, *Beispielvortrieb laden*, *Entfernen*; window ±2/±5/±10 m; leave out unreviewed Bohrungen | project, chain, dictionary, CRS, Themen; every Bohrungsfenster with station, offset, valid rings, observed unit, unit of the Längsschnitt, review state from GroundModel and **Referenz** or the reason of its exclusion |
| Datenlage (first step, ML23/ML25) | window ±2/±5/±10 m and the proposal of the data situation; what ✓/~/✗ mean | **1 · Was ankommt**: rings with machine data, valid Bohrungsfenster and classes per window width, allowed features, Themen with rows, soil per ring, position columns, exclusions, set values, face shares, evidence (shift logs, events by class), downtime and its coverage by shift logs and Advance Reports, support-pressure band. **2 · Was möglich ist**: every workflow of `analyse` as possible, limited or not possible with reasons and what is missing; *Weiter: Merkmale* only when learning is possible. **3 · Was für bessere Daten fehlt**: the data level 0–3 and what is missing or open for the next one, with *nötig* and *hier*; what is met is folded, with the note that the thresholds are a proposal (ML35). Opened first whenever a package arrives |
| Merkmale | *Standard (5 Kennzahlen)*, *Alle zulässigen* | like *Select Columns*: the allowed features (role antwort/sollwert, numeric, in the Thema) with their Größe and unit, and every other column with the reason it is never a feature (Schlüssel, Klasse, Rolle, not in the dictionary or the Thema) |
| LDA, Logistische Regression, Random Forest | in the workflow or not | the fixed settings and why they are fixed (docs/02 §5) |
| Ground-Bewertung | bootstrap 200/500/1000 | forest plot of balanced accuracy with 95 % intervals over Bohrungen and the hurdle; table with macro-F1, κ, Brier, hurdle, choice; hints |
| Konfusionsmatrix | model or baseline; count or share per row | windows per observed and predicted class; the windows missed, by Bohrung |
| Zufall gegen Bohrung | — | H09: the same learner on the rings of the windows, random 5-fold against leave-one-borehole-out, and by how much random splits flatter |
| Robustheit | — | M4: windows removed by NNDM and the distances behind it, NNDM minus leave-one-borehole-out for the chosen model, nested minus fixed C of the LR with the C chosen per fold, permutation importance (bars with ± SD) and the weights it gives the area of applicability |
| Kennzahlen je Klasse | Kennzahl of the chart | RQ1: mean \|δ\| per Kennzahl (bars and table), Cliff's delta per pair of classes with interval (forest plot); share of the support force in the thrust, thrust and FPI raw against corrected ([02 §15](02_method_from_the_vault.md)); change points of PELT on the response along the rings, offset to each boundary of the Längsschnitt, sensitivity of the penalty |
| Zusammensetzung | — | M6: MAE of the shares with interval over Bohrungen against the hurdle, MAE per unit, the class from the shares; the predicted shares along the station when a model beats the hurdle |
| Erwartungsband | Kennzahl of the table | M5: the response per ring against the conformal band of the class of the Längsschnitt (band as a band, response as a line, rings outside by cause); bands per class with P10, median, P90, conformal limits and coverage nominal → conformal; the normalised check beside the raw one |
| Abweichungsprüfung | runs without the short ones or all | M5, H10, ML32, three questions in this order: **1** per class rings, rings outside, share with interval against the 20 % of the band, Bohrungen of the band; **2** runs with evidence against chance per rule with p; **3** the verdict and the planned rule: share with evidence, consistent with geology, not checkable with the completeness of the shift logs, the band chart, counts per kind of evidence, every run with its evidence, sensitivity of k, F14 persistence, set-point steps |
| Ground-Vorhersage | error rate of the conformal set 10/20/30 % | chosen model, rings inside the area of applicability, coverage by leave-one-borehole-out with its interval against the target, mean set size, the rings over the station |
| Ringe über Station | — | one lane per class: wash = Längsschnitt, tick = prediction (faint outside the area of applicability), diamond = observed class at a reference Bohrung; crosshair with every value of the ring |
| Übereinstimmung nach Abstand | — | H12: share of rings as the Längsschnitt per band of distance to the next Bohrung, with interval and n |
| Datentabelle | only rings that differ from the Längsschnitt; only rings outside the band; *Als CSV* | the prediction and the check per ring, sortable, 100 per page |
| GroundTwin-Paket | *Paket (ZIP)* | the package of GroundML and what is in it |

Charts follow the family's dark surface: classes in a fixed order of a palette checked for colour-vision deficiency
against the surface (`--c1` … `--c6`, *gemischt* neutral grey), thin marks, hairline grids, a tooltip on every mark,
and every number of a chart also in a table of the same widget. The causes of a deviation have their own colours,
checked as a set against the surface (machine violet ■, operation magenta ◆), the status colour *warning* for
"consistent with geology" always with ⚑ and its text, neutral grey for the short and the not checkable (○); a colour
never stands alone.

### 2a Explanations

A widget lists its cards under *Erklärungen*, a Kennzahl in a table has a **?**, and the menu opens *Erklärungen und
Begriffe* with all cards, the glossary and a search (ML34). A card says what a value or step means, how it is computed,
where to be careful, and what it rests on: work, page and the **state of the source** (page confirmed by a person, page
not confirmed, only the abstract read, own choice). File, fields and states: GroundTunnel `docs/03_data_dictionary.md` §6. The
file belongs to GroundTunnel; change it there and copy it with `web/karten.js` and `web/karten.css`
([04 §3](04_packages_and_dictionary.md)).

`KARTEN_ZU` in `widgets.js` names the cards of a widget. A widget without one stands in `OHNE_KARTE`, so a missing explanation is
visible: today Datentabelle, Kennzahlen je Klasse, the three learners, Zusammensetzung, Robustheit and GroundTwin-Paket.

## 3 Runs

A run takes some seconds (leave-one-borehole-out with 500 trees, bootstrap, H09). **▶ Ausführen** sends the settings;
the server checks them (`Arbeitsplatz.einstellungen_pruefen`: only the half-widths, error rates, bootstrap sizes and
learners the core offers, features as a list of columns) and runs `lernen.ausfuehren` in a thread, one run after the
other. The run reports its steps (`paket`, `referenz`, `bewertung`, `vorhersage`, `h09`, `ausgabe`); the page polls and
lights the nodes of each step. A changed setting marks the result *stale* until the next run. A leak (a key chosen as a
feature) ends the run with its message, never with a crash. Each run keeps its settings, its report and its package in
`<arbeit>/laeufe/<id>/`; opening a package shows its last finished run.

## 4 Handoff from GroundTunnel (`?pkg=`)

GroundTunnel's *Weiter in GroundML* opens `<GroundML>/?pkg=<URL of the manifest>`. The **page** fetches the manifest,
every file it lists and every inherited package it names (relative paths), and posts them to
`POST /api/paket/dateien`; the server never fetches (ML8). The package is stored under the hash of its files (the Beispielvortrieb under its own id, see below), checked,
and selected; a band reports it with *▶ Ausführen*, and the page opens **Datenlage** first (ML25). Without GroundTunnel running, the same package opens as a ZIP.

The **Beispielvortrieb** ([07](07_example_drive.md)) is the one example of the family (ML25): it is loaded and run once when the workspace has no package, and by `?beispiel=beispielvortrieb`; while it is in use the family switch opens it in GroundModel and GroundTunnel. A package of the Beispielvortrieb that GroundTunnel hands over (`?pkg=` or ZIP) is the same example: it replaces the copy under the id `beispielvortrieb`, and *Beispielvortrieb laden* keeps it. P00 stays the synthetic data of the tests (`Arbeitsplatz.paket_demo`, `groundml demo`), not an example of the page.

## 5 Routes

| Route | Use |
|---|---|
| `GET /` | the page; every `/static/` file with `?v=<hash of its content>` (ML26), page and scripts with `Cache-Control: no-cache` |
| `GET /gesund` | health, without password |
| `GET /api/info` | version, dictionary, addresses of GroundModel and GroundTunnel (`GROUNDML_GROUNDMODEL`, `GROUNDML_GROUNDTUNNEL`), source code, the example drive |
| `GET /api/karten` | explanation cards and glossary with their sources, the unchanged copy from GroundTunnel (§2a) |
| `GET /api/workflow.ows` | the example workflow for Orange |
| `GET /api/pakete` | packages in the workspace, newest first |
| `POST /api/paket` | a package as ZIP (field `datei`) |
| `POST /api/paket/dateien` | a package as single files (`dateien`, their paths in `pfade` as JSON, `quelle`): what the page fetched with `?pkg=` |
| `POST /api/paket/beispiel` | the Beispielvortrieb ([07](07_example_drive.md)) from `beispiel/paket`; kept with its runs when it is already in the workspace |
| `GET /api/paket/{id}` | what Ground-Paket and Merkmale show (`halbbreite`, `ohne_ungepruefte`) |
| `DELETE /api/paket/{id}` | remove a package |
| `POST /api/paket/{id}/lauf` | start a run (`halbbreite`, `merkmale`, `lerner`, `alpha`, `bootstrap`, `ohne_ungepruefte`); 422 for anything the core does not offer |
| `GET /api/paket/{id}/laeufe` | the runs of a package |
| `GET /api/lauf/{id}` | state of a run; when finished also settings, report and the prediction per ring |
| `GET /api/lauf/{id}/paket.zip` | the package of GroundML (for GroundTwin) |
| `GET /api/lauf/{id}/vorhersage.csv` | the prediction per ring as CSV |

Environment: `GROUNDML_ARBEIT` (workspace), `GROUNDML_MAX_MB` (upload limit, 200), `GROUNDML_PASSWORT` and
`GROUNDML_BENUTZER` (HTTP Basic for everything but `/gesund`), `GROUNDML_GROUNDMODEL`, `GROUNDML_GROUNDTUNNEL`.

Tests: `tests/test_seite.py` (workspace, API, `?pkg=` files, runs, password, only local files on the page, every route in
this table).
