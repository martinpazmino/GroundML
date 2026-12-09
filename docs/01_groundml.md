---
title: "01 GroundML in the Ground Family"
date: 2026-12-08
tags: [family, scope, roadmap]
aliases: [GroundML, Ground ML]
status: living
---

# 01 GroundML in the Ground Family

Up: [Index](README.md) · Related: [02 Method](02_method_from_the_vault.md) · [04 Packages](04_packages_and_dictionary.md)

GroundML is the machine-learning app of the **Ground Family**. It answers one question of the thesis (RQ2): *do the
operating data of the TBM let us infer the ground at the face, how well does that agree with the prediction of the
geological Längsschnitt, and with what confidence?* It is built on **Orange Data Mining**: the scientific core uses
Orange's data model, learners and cross-validation; the widgets put it into Orange's canvas, next to every Orange
widget ([03](03_orange.md)).

| App | Role | Hands to the next |
|---|---|---|
| [GroundModel](https://github.com/martinpazmino/GroundModel) | Baugrundmodell from the Gutachten (Bohrungen, Schichten, Einheiten, IFC) | package → GroundTunnel |
| [GroundTunnel](https://github.com/martinpazmino/GroundTunnel) | the drive per Ring and Station: Ringtabelle, Bohrungsfenster, face composition | package → **GroundML** |
| **GroundML** | ground at the face from machine data, checked at the Bohrungen | package → GroundTwin |
| GroundTwin | live integration and feedback (outlook) | return packages |

## What GroundML owns

- the **reference set**: the Bohrungsfenster of GroundTunnel that pass every exclusion, one row per window, the
  observed ground at the Bohrung as the class ([02 §1](02_method_from_the_vault.md#1-the-reference-is-the-borehole-window));
- the **evaluation**: leave-one-borehole-out, mandatory baselines, metrics with intervals over Bohrungen, the model
  choice ([02 §3](02_method_from_the_vault.md#3-validation-baselines-and-the-choice));
- the **prediction per ring** with a conformal set, the area of applicability and the agreement with the Längsschnitt
  by distance to the next Bohrung ([02 §4](02_method_from_the_vault.md#4-confidence-per-ring));
- its **package** for GroundTwin ([04](04_packages_and_dictionary.md)).

## What GroundML does not do

- read raw TBM exports or PDFs (GroundTunnel and GroundModel do);
- change the Baugrundmodell or the Längsschnitt: it compares, it never updates (the thesis keeps the model as a
  reference, not as ground truth, and the digital twin is out of scope);
- use project data in the repository: tests and the demo run on the synthetic drive P00 (ML7).

## State 0.1

Core, Orange add-on (three widgets, one example workflow), command line, P00, tests. The handoff from GroundTunnel is a
package with the Themen `ringtabelle` and `bohrungsfenster`; GroundTunnel writes it with `python -m groundtunnel
paket-ml` or its button *Paket für GroundML* ([04 §2](04_packages_and_dictionary.md#2-from-groundtunnel)); the real
handoff is tested (`tests/test_groundtunnel.py`).

## Roadmap

| Step | Content | State |
|---|---|---|
| M1 | Core on Orange: roles from the dictionary, leakage checks, leave-one-borehole-out, baselines, one-SE rule | built |
| M2 | Confidence per ring: conformal sets, area of applicability, agreement by distance (H12) | built |
| M3 | Orange add-on: Ground-Paket, Ground-Bewertung, Ground-Vorhersage, example workflow | built |
| M3b | Web page in the style of Orange (toolbox, canvas, widget windows, runs with progress), `?pkg=` from GroundTunnel ([06](06_web_page.md)) | built |
| M4 | LDA as the simplest learner; NNDM, nested cross-validation, permutation importance (and the area of applicability weighted by it) ([02 §3](02_method_from_the_vault.md#3-validation-baselines-and-the-choice)) | built (0.4) |
| M5 | Expected bands per class (conformal) and the deviation check (machine → operation → unexplained / not checkable) with the shift logs of GroundTunnel ([02 §6](02_method_from_the_vault.md#6-expected-band-and-deviation-check-m5)) | built (0.4) |
| M6 | Shares of the face (composition) as a regression target ([02 §7](02_method_from_the_vault.md#7-composition-of-the-face-m6)) | built (0.4); continuous indices where lab values exist: open |
| RQ1 | Effect sizes per Kennzahl (Cliff's delta) and change points (PELT, H04) ([02 §8](02_method_from_the_vault.md#8-which-kennzahl-separates-the-classes-rq1)) | built (0.4) |
| next | Real drive (P01) privately, never in the repository; lab values; face mapping as labels | open |
