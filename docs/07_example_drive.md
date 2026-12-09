---
title: "07 Example drive (Beispielvortrieb)"
date: 2026-12-09
tags: [example, ground-family, synthetic]
aliases: [Beispielvortrieb, Example drive]
status: living
---

# 07 Example drive (Beispielvortrieb)

Up: [Index](README.md) · Related: [01 GroundML](01_groundml.md) · [04 Packages](04_packages_and_dictionary.md) ·
[06 Web page](06_web_page.md) · [05 Decisions](05_decisions.md)

The **Beispielvortrieb** is the main example of the Ground Family: the same invented drive in GroundModel (its 16
Bohrungen and the Baugrundmodell), GroundTunnel (900 rings, Datenlogger, Ringvermessung, Schichtberichte) and GroundML.
GroundTunnel owns its truth and builds the chain (GroundTunnel docs/08, GT27); GroundML keeps the package GroundTunnel
writes for it in `beispiel/paket/` (from ground-tunnel, inherits ground-model; with the Ringtabelle, the
Bohrungsfenster, the Schichtberichte and GroundModel's package). Nothing in it comes from a project (ML7); only the
kind of data is modelled on a real drive.

Its tables are the only data files the repository may hold: the house rule (ML7) accepts them only under `beispiel/` with the sha256 listed in the example's manifests.

## Opening it

- The page loads it when the workspace has no package and runs it once, so a first start shows a computed example.
- *Beispielvortrieb laden* in Ground-Paket (and in the empty window); `POST /api/paket/beispiel` keeps a copy that
  is already in the workspace with its runs.
- `?beispiel=beispielvortrieb` opens it, as the family switch of GroundModel and GroundTunnel does while their example
  is open; while it is the package in use, GroundML's switch opens the example in the other two apps.
- Command line: `python -m groundml lernen beispiel/paket --ziel <dir>`.

## What it shows

| Widget | On the Beispielvortrieb |
|---|---|
| Ground-Paket | 48 Bohrungsfenster (16 Bohrungen × ±2/±5/±10 m); at ±5 m 12 valid: BK 1 in the learning phase, BK 5 and BK 12 too far off the axis, BK 7 with a layer boundary in the window; BK 7 is not reviewed in GroundModel |
| Ground-Bewertung | LDA, LR and RF beat the majority and the Längsschnitt without the held-out Bohrung; the drawn Längsschnitt agrees at every Bohrung (not independent) |
| Abweichungsprüfung | the tool wear before the tool change at ring 337 → machine; the pressure step at ring 580 → operation (the contribution of the set-point covers it, F09); the learning phase → operation; the Sandlinse (rings ~788–815) and the true boundaries behind the drawn ones → unexplained, consistent with geology |
| Zusammensetzung | the shares (percent in the package, fractions here) do not beat the Längsschnitt without the Bohrung: no shares per ring, which is a result |

The figures are those of invented data: they show what the methods do with known causes, never how well they work
on a real drive.

## Keeping it current

When GroundTunnel's analysis or the example changes, GroundTunnel's `werkzeuge/beispiel_kette.py` writes the package
here again; `tests/test_beispiel.py` checks it is valid and that the run puts each cause in its place.
