---
title: "02 Method from the vault"
date: 2026-12-08
tags: [method, validation, leakage, confidence]
aliases: [Method, Methode, Lessons]
status: living
---

# 02 Method from the vault

Up: [Index](README.md) · Related: [01 GroundML](01_groundml.md) · [03 Orange](03_orange.md) · [05 Decisions](05_decisions.md)

The thesis vault (Obsidian) collects the literature, the topics, the formulas F01–F14, the hypotheses H01–H12, the
decision log and the procedure plan (phases 0–11, decisions D0–D10). GroundML implements its phases 6–8 (RQ1–RQ3 on
the borehole windows) for machine learning. This note lists what was learned there and where it lives in the code.
The vault holds no project figures; neither does this note.

## 1 The reference is the borehole window

- A Bohrung is the only **observation** of the ground; between Bohrungen the Längsschnitt is an interpolation, a
  **prediction**, not ground truth. Every value carries its level (observation / interpretation / prediction).
- The rings within ±w of a Bohrung (primary ±5 m, ±2 m and ±10 m as checks) are the certain part: the **reference
  windows**. A window is excluded when it lies in the learning phase, crosses a predicted boundary, the Bohrung is more
  than 25 m off the axis, or fewer than three rings are valid. GroundTunnel computes the windows and the face
  composition at the Bohrung; GroundML takes only windows without an exclusion.
- The **window is the unit of analysis**: neighbouring rings are not independent, so models, metrics and intervals
  count Bohrungen, not rings. A few dozen windows limit the model complexity.

Code: [`tabellen.referenz`](../groundml/tabellen.py), [`p00`](../groundml/p00.py). Vault: procedure plan §2, D4.1–D4.4;
topic *Observation, Interpretation, Prediction*; H11.

## 2 Roles and leakage

- A feature is a number with the dictionary role `antwort` (response) or `sollwert` (set-point); by default the
  normalised indices TPI, FPI, SE_rot, the penetration and the support pressure as a covariate (D5.1, D5.2, D7.2).
- **Never a key as a feature**: ring, station or time let a model learn the position instead of the ground (a
  position column as the top predictor is the sign of spatial leakage; Gunduz 2026).
- **The class must be an observation in its Thema**: `ortsbrust_einheit` is an observation in `bohrungsfenster` and a
  prediction in `ringtabelle`. A label from the Längsschnitt or from clustering the same machine data is circular
  (Zeng 2026, Zhai 2022).
- A column that is not in the dictionary, or whose Größe does not belong to the table's Thema, becomes a meta column
  with a hint, never silently a feature (dictionary 0.4.0: every column GroundTunnel writes is in its Thema).
- Scaling and imputation are fitted inside each fold on the training part (Orange preprocessors), never on all data.
- Features whose formula contains the target leak (SE, FPI, F/p when predicting F; Gunduz 2026). The current task is a
  class, so the indices are allowed; a regression task has to check this (M6).

Code: [`tabellen.rollen`](../groundml/tabellen.py) raises `LeckageFehler`. Vault: F12.4, topic *Validation and Data Leakage*.

## 3 Validation, baselines and the choice

- **Leave-one-borehole-out** is the main design (D7.3 A): each window is left out once and predicted by a model that
  never saw its Bohrung. Random splits only to show how much they flatter (H09; Gunduz 2026: R² 0.87 random vs. 0.31
  blocked; Roberts 2017). On P00 random ring splits flatter the balanced accuracy by about 0.17.
- **Mandatory baselines** (D7.2): the majority class and the Längsschnitt. The Längsschnitt is drawn through the same
  Bohrungen, so at a Bohrung it agrees almost by construction (the caveat of H12). The fair baseline is the
  **Längsschnitt without the held-out Bohrung**: the observed unit of the nearest other Bohrung along the station,
  which is what an interpolation between Bohrungen gives. The section as drawn is reported but marked as not
  independent and is not a hurdle (ML3).
- **Metrics** (D7.5, F11): balanced accuracy and macro-F1 as the main measures, Cohen's κ, the Brier score for
  calibration, recall per class; each with a 95 % bootstrap interval **over Bohrungen** (Decision Log 2026-11-06:
  definition of "level of confidence").
- **Choice**: a model is kept only if it beats every independent baseline; among those, the simplest within one
  standard error of the best (Hastie et al. 2009). Learners in order of simplicity: logistic regression (L2,
  balanced weights) before random forest (500 trees, defaults that work, Probst et al. 2019). Gradient boosting and
  deep learning are not used at this data size (D7.2; Erharter 2021 on lagged predictions).
- Not yet built: nested cross-validation for tuned learners (Varma & Simon 2006) and the distance-matched check
  (NNDM, Milà et al. 2022); with fixed defaults there is nothing to tune (M4).

Code: [`bewertung`](../groundml/bewertung.py). Vault: D7.2–D7.5, F11, F12, H09.

## 4 Confidence per ring

- **Conformal sets** (D7.6 B): non-conformity 1 − p(observed class) from the leave-one-borehole-out probabilities;
  a ring gets every class whose non-conformity is within the threshold for the error rate α (0.2). Coverage holds for
  exchangeable data; neighbouring rings are not, so it is **measured** by leave-one-borehole-out (each Bohrung with the
  threshold of the others). On P00: target 80 %, measured 82 %.
- **Area of applicability** (D7.7; Meyer & Pebesma 2021, simplified): distance of a ring to the nearest window in the
  standardised feature space, divided by the mean distance between windows; threshold = 95 % quantile of the windows
  against the other Bohrungen. Rings beyond it are not interpreted.
- **Agreement with the Längsschnitt by distance to the next Bohrung** (H12, Phase 8): share of rings whose predicted
  class equals the unit of the Längsschnitt, per band 0–5, 5–25, 25–50, 50–100, > 100 m, inside the area of
  applicability. Disagreement is a discrepancy between expectation and observation, never a correction of the report.

Code: [`vertrauen`](../groundml/vertrauen.py), [`lernen.je_ring`](../groundml/lernen.py).

## 5 Rules fixed before the results

Window ±5 m, exclusions, features, leave-one-borehole-out, hurdle, one-SE rule, α = 0.2 and the 95 % quantile are fixed
in code before a project is run (D0.4); exploration is allowed but labelled. Every run is reproducible from the
package (same seed, same report; tested).

## 6 Provenance from GroundModel

The package of GroundTunnel inherits the package of GroundModel. Its `herkunft.json` names every Bohrung that is not
reviewed in GroundModel; GroundML keeps those windows and marks them (`bohrung_geprueft`), or leaves them out on
request (`--ohne-ungepruefte`), so the effect of unreviewed logs can be shown.

## Sources (vault literature notes)

Roberts et al. 2017 (cross-validation for structured data) · Gunduz et al. 2026 (leakage, random vs. blocked) ·
Erharter & Marcher 2021 (lagged prediction) · Varma & Simon 2006 (nested CV) · Milà et al. 2022 (NNDM) · Wadoux et al.
2021 (counterpoint to spatial CV) · Meyer & Pebesma 2021 (area of applicability) · Romano et al. 2019 (conformalized
quantile regression) · Hastie et al. 2009 (one-SE rule) · Probst et al. 2019 (random forest defaults) · Hollmann et al.
2025 (TabPFN, optional) · El-Kelesh et al. 2025a, Sarna & Gutierrez 2025, Zhao et al. 2019a (labels at Bohrungen only) ·
Ko 2026 (face observations as labels) · Gangrade et al. 2023 (uncertainty of transition locations).
