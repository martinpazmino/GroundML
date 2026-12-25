---
title: "03 Orange Data Mining"
date: 2026-12-08
tags: [orange, widgets, workflow, cli]
aliases: [Orange, Widgets, Add-on]
status: living
---

# 03 Orange Data Mining

Up: [Index](README.md) · Related: [02 Method](02_method_from_the_vault.md) · [04 Packages](04_packages_and_dictionary.md) · [05 Decisions](05_decisions.md)

## 1 Why Orange

[Orange Data Mining](https://orangedatamining.com) (University of Ljubljana, GPL-3.0-or-later) is a visual workflow
tool on top of scikit-learn. Engineers who do not program can see every step (data → learner → evaluation → plot),
change a setting and rerun; a workflow file (`.ows`) documents the analysis. GroundML uses it in two layers (ML1, ML2):

- the **core** (`groundml/*.py`) uses Orange as a library: `Orange.data.Table` with roles, Orange learners,
  `Orange.evaluation.CrossValidationFeature` for leave-one-borehole-out, `Orange.evaluation.Results`. It runs without a
  window (command line, tests, CI);
- the **widgets** (`groundml/widgets`) are a thin adapter: they call the core and pass Orange tables, learners and
  results. Every Orange widget (Data Table, Confusion Matrix, Scatter Plot, Box Plot, Rank, Nomogram …) works on them.

A rule therefore lives once, in the core; a widget cannot bypass a leakage check or the borehole grouping. The same
core also runs behind GroundML's own page, which works like Orange in the browser next to GroundModel and
GroundTunnel ([06](06_web_page.md)).

## 2 Tables and roles

An Orange table has attributes (features), a class and meta columns. GroundML takes the roles from the Data Dictionary
(`ground-dict`, [04 §3](04_packages_and_dictionary.md#3-data-dictionary)), never from the column order:

| Dictionary | Orange role | Example |
|---|---|---|
| `rolle` `antwort` or `sollwert`, numeric | attribute (only the chosen ones, default list below) | `tpi_median`, `stuetzdruck_median` |
| `rolle` `label` and `klasse` `beobachtung` **in this Thema** | class | `ortsbrust_einheit` in `bohrungsfenster` |
| `rolle` `schluessel` | meta, refused as a feature | `ring`, `station`, `bohrung_id` |
| everything else (kontext, qualitaet, prognose, interpretation) | meta | `laengsschnitt_einheit`, `abstand_bohrung` |
| not in the dictionary, or a Größe of another Thema | meta, with a hint; refused when asked for as a feature | `pressendruck_median` in `bohrungsfenster` |

Default features: `tpi_median`, `fpi_median[ohne_stuetzkraft]` (the raw `fpi_median` where the support force cannot be
subtracted, [02 §15](02_method_from_the_vault.md)), `se_rot_median`, `penetration_median`, `stuetzdruck_median`. Each
variable carries its dictionary entry in `var.attributes` (`groesse`, `klasse`, `rolle`, `einheit`, `kennzahl`,
`instanz`), so a later widget still knows what a column is. The reference table carries the list of all Bohrungen
(also the excluded ones) in `Table.attributes["groundml_bohrungen"]` for the fair section baseline.

The ring table ("Ringe") has the same features and class values; its class column is empty (a ring is not an
observation), and the prediction of the Längsschnitt is a meta column `laengsschnitt_einheit`.

## 3 Widgets

Category **GroundML** in the canvas. Install with `pip install -e .[widgets]`; Orange finds the add-on through the
entry points in `pyproject.toml` (`orange.widgets`, `orange3.addon`, `orange.widgets.tutorials`).

### 3.1 Ground-Paket

Reads a package (folder or ZIP; [04](04_packages_and_dictionary.md)). Settings: window half-width ±2/±5/±10 m, leave
out Bohrungen that GroundModel marks as not reviewed. Outputs **Referenz** (one row per valid window) and **Ringe**.
Shows project, chain of apps, windows used and excluded, classes, features; an invalid package is an error, a hint
(e.g. an unreviewed Bohrung) a warning.

### 3.2 Ground-Bewertung

Inputs **Referenz** and any number of **Lerner** (Orange learner widgets; without one: logistic regression and random
forest as in [02 §3](02_method_from_the_vault.md#3-validation-baselines-and-the-choice)). Runs leave-one-borehole-out
with the baselines, bootstrap over Bohrungen (setting, default 500) and the one-SE choice. Outputs **Bewertung** (one
row per model and baseline with metrics, intervals, hurdle and choice) and **Evaluation Results**, so Confusion Matrix,
ROC Analysis and Calibration Plot work as for Orange's own Test and Score.

### 3.3 Ground-Vorhersage

Inputs **Referenz**, **Ringe** and one **Lerner** (default: logistic regression). Setting: error rate of the conformal
set (10/20/30 %). Outputs **Ringe mit Vorhersage** (metas `vorhersage`, `p[<class>]`, `konforme_menge`, `di`,
`anwendbar`, `wie_laengsschnitt`) and **Übereinstimmung nach Abstand** (bands of distance to the next Bohrung).

## 4 Command line

```bash
python -m groundml demo --ordner /tmp/p00          # synthetic package P00 → learn → package of GroundML
python -m groundml lernen <paket> --ziel <ordner>  # package of GroundTunnel (folder, manifest or ZIP)
python -m groundml paket-pruefen <paket>           # manifest, dictionary version, files and hashes
python -m groundml woerterbuch                     # dictionary version and the roles for Orange
```

`lernen` takes `--halbbreite`, `--ohne-ungepruefte`, `--bootstrap` and `--zuordnung <csv>` (units of the Längsschnitt → classes of the Bohrungen, docs/02 §6); it prints every model and baseline (★ = chosen),
the coverage of the conformal sets, the H09 comparison and every hint, and writes the package of GroundML when
`--ziel` is given.

## 5 Example workflow

`groundml/workflows/100-ground-ml-referenz.ows` (Help → Example Workflows in Orange): Ground-Paket → Logistic
Regression and Random Forest → Ground-Bewertung → Confusion Matrix; Ground-Vorhersage → Data Table and Scatter Plot.
The test `tests/test_ablauf.py` checks that every channel in the file exists on its widget.
