---
title: "04 Packages and Data Dictionary"
date: 2026-12-08
tags: [package, dictionary, interoperability, groundmodel, groundtunnel]
aliases: [Packages, Pakete, Data Dictionary]
status: living
---

# 04 Packages and Data Dictionary

Up: [Index](README.md) · Related: [01 GroundML](01_groundml.md) · [03 Orange](03_orange.md) · [05 Decisions](05_decisions.md)

The apps of the Ground Family hand over **packages** (`ground-package/0.1`): a folder or ZIP with a manifest
`ground-package.json`, data files with their sha256, the version of the Data Dictionary, the app it comes `from`, the
app it is meant for (`next`) and the packages it `inherits`. The schema is a copy in
`groundml/daten/ground-package-0.1.schema.json` (same bytes as `schemas/ground-package-0.1.schema.json` in
GroundTunnel).

```
GroundModel ──package──▶ GroundTunnel ──package──▶ GroundML ──package──▶ GroundTwin
 (Bohrungen,             (Ringtabelle,              (Vorhersage,
  Herkunft)               Bohrungsfenster)           Bewertung)
```

## 1 Reading a package

`groundml.paket.lesen` accepts a folder, a manifest or a ZIP and checks, before any table is read:

- the manifest against the schema, `next` ≠ `from`;
- the dictionary version (`ground-dict@<major>.<minor>`): below 1.0 major and minor must be equal, from 1.0 the major
  part; a package newer than GroundML is refused;
- every file: present, inside the package, sha256 as listed;
- every inherited package that is part of the folder: present with its sha256;
- a ZIP: no absolute paths, no `..`, no links, no drive letters, at most 2 GB unpacked.

A finding makes the package invalid; the widget shows it, the command line stops with exit code 1.

## 2 From GroundTunnel

GroundTunnel writes the package for GroundML from its last run (`python -m groundtunnel paket-ml --ziel <ordner>`, or the
button *Paket für GroundML (ZIP)* in its *Auswertung*, route `GET /api/paket/ground-ml`; GroundTunnel docs/04 §5, GT24).
The page of GroundML takes it over with *Weiter in GroundML* (`?pkg=`, [06](06_web_page.md)); as a folder or ZIP it is opened
in the widget *Ground-Paket* or given to `python -m groundml lernen`.

| File | Thema | Content |
|---|---|---|
| `tabellen/ringtabelle.parquet` | `ringtabelle` | one row per ring: medians and IQR of the machine data, the unit of the Längsschnitt (`ortsbrust_einheit`, a prediction here), next Bohrung and distance, learning phase |
| `tabellen/bohrungsfenster.parquet` | `bohrungsfenster` | one row per Bohrung and half-width: station, offset, rings, valid rings, exclusion, the observed unit at the Bohrung (`ortsbrust_einheit`, an observation here), the unit of the Längsschnitt (`laengsschnitt_einheit`), medians and IQR |
| `tabellen/schichtberichte.parquet` | `schichtberichte` | shift logs reduced to time, ring, station, activity and tools changed (GroundTunnel GT26); used to attribute a deviation from the expected band to machine or operation ([02 §6](02_method_from_the_vault.md#6-expected-band-and-deviation-check-m5)); optional: without it no deviation is interpreted |
| `bericht.json` | — (type `Bericht`) | the report of GroundTunnel's run (sources, rules, windows) |
| `geerbt/ground-model/…` | — | the package of GroundModel the run took its Bohrungen from (`inherits`, with its files and `herkunft.json`), if there was one |

GroundML reads the tables by their Thema, not by the file name. The P00 package of `groundml.p00` has the same layout,
so the tests run without GroundTunnel; `tests/test_ablauf.py` runs the real handoff when GroundTunnel is installed.

## 3 Data Dictionary

The dictionary `ground-dict` belongs to GroundTunnel (`dictionary/ground-dict.json` there; it defines the Größen, their
unit, Klasse — beobachtung, interpretation, prognose, vorgabe — and Rolle — schluessel, antwort, sollwert, label,
kontext, qualitaet). GroundML reads a byte-identical copy:

| File | Version | sha256 |
|---|---|---|
| `groundml/daten/ground-dict.json` | 0.11.0 | `da238f61eed5d1ce931da2d8a80ec232c78b336d3834e8749151301d4952fe85` |
| `groundml/daten/ground-cards.json` | 0.1 | `09a7101c9c6504110d37a84294a601585368972487a9219fd50b5d1574812ce1` |
| `groundml/web/karten.js`, `karten.css` | – | in `QUELLE["seite"]` ([`woerterbuch.py`](../groundml/woerterbuch.py)) |
| `groundml/daten/ground-package-0.1.schema.json` | 0.1 | `8737dc31385b8c25cdf1394fb2e9cdedcb81a16f580f2ebc8ad124ff67f43c2b` |

`tests/test_kern.py` checks the hashes, and against GroundTunnel's files when that repository lies next to this one.
To take a new dictionary version: copy both files from GroundTunnel, update the table above and `QUELLE` in
`groundml/woerterbuch.py`, run the tests. A new Größe that should be a feature only needs the right Rolle in the
dictionary; a new label needs `klasse_thema` so it is an observation only where it is one.

How GroundML maps the roles to Orange is in [03 §2](03_orange.md#2-tables-and-roles).

## 4 Provenance from GroundModel

The package of GroundModel inherited by GroundTunnel carries a file of type `Herkunft` (`herkunft.json`): per Bohrung
its code, whether it is reviewed and where it comes from (PDF page, Land service). `Paket.herkunft("ground-model")`
finds it along the chain. GroundML marks each window `bohrung_geprueft` (ja / nein / unbekannt), names the unreviewed
ones in the hints, and leaves them out with `--ohne-ungepruefte` (ML9).

## 5 To GroundTwin

`python -m groundml lernen <paket> --ziel <ordner>` writes a package `from` ground-ml, `next` ground-twin:

| File | Type | Content |
|---|---|---|
| `vorhersage.parquet` | `Vorhersage` | per ring: ring, station, predicted class, probability per class, conformal set, DI, inside the area of applicability, unit of the Längsschnitt, agreement, distance to the next Bohrung; the response checked against the expected band (`band_wert`, `band_lo`, `band_hi`, `band_flag`, `band_richtung`), the cause of a deviation with its evidence (`abweichung`, `abweichung_grund`, `lauf`), the normalised check (`band_residuum`, `band_normiert`); predicted shares `anteil[<unit>]` when a composition model beats its hurdle |
| `bewertung.json` | `Bewertung` | the report: windows, Bohrungen, exclusions, features, every model and baseline with metrics and intervals, the choice, the fixed rules, coverage, area of applicability (weighted), agreement by distance, H09; effect sizes and change points (`kennwerte`), robustness (`robustheit`: NNDM, nested CV, permutation importance), bands, runs and H10 (`band`), composition (`zusammensetzung`) |
| `geerbt/ground-tunnel/…` | — | the input package with its files and its own inherited packages (`inherits`, with sha256): the whole chain ground-ml ← ground-tunnel ← ground-model stays checkable |

The prediction is a **prediction** (Klasse `prognose`): it never replaces an observation or the Längsschnitt.
