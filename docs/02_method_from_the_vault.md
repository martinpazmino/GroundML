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

## 0 First step: what the data allow (ML23)

Before anything is learned, `groundml/datenlage.py` reads the package of GroundTunnel and counts what is there: rings
with machine data, the unit of the Längsschnitt per ring, the borehole windows per half-width and class (windows and
boreholes), the admissible features, the set-points, shift logs and events as evidence, downtime per ring. From that it
rates each workflow of the procedure plan as *moeglich*, *eingeschraenkt* (with the limitation said) or
*nicht_moeglich* (with what is missing), and names its research question, hypotheses, decision and the step of
GroundML that runs it. `python -m groundml analyse <paket>` prints it; `lernen` runs it first (`bericht.datenlage`) and
stops with the reasons when no classification is possible; the page shows it in the widget Ground-Paket.

| Workflow | Question | Procedure plan | Needs (fixed before the results) |
|---|---|---|---|
| Effect sizes on the windows | RQ1 · H01, H02, H11 | Phase 6 · D6.1 A, D6.2 A | ≥ 2 classes with ≥ 2 valid windows; ≥ 3 per class for usable intervals |
| Zones and change points along the drive | RQ1 · H04, H08 | Phase 6 · D6.1 B, D6.3 A | ≥ 20 rings with machine data, ≥ 2 units per ring; `abstand_grenze` for H04 |
| Classification, leave-one-borehole-out | RQ2 · H09, H11 | Phase 7 · D7.1 A, D7.3 A | ≥ 3 boreholes, ≥ 2 classes each at ≥ 2 boreholes; below 10 windows only simple models; a class at one borehole is never predicted right |
| Prediction per ring and agreement by distance | RQ2 · H12 | Phase 8 · steps 1–2 | RQ2; `abstand_bohrung` and the unit per ring for the curve |
| Expected band and deviation check | RQ3 · H10 | Phase 8 · D8.1–D8.3 | RQ2; a class at ≥ 2 boreholes (band ≥ 5 rings); shift logs or events, else every deviation is "not checkable" |
| Band after removing set-points | RQ1, RQ3 · H06 | Phase 8 · D8.1 B | set-points in the ring table |
| Composition of the face | RQ2 | Phase 7 · D7.1 B | ≥ 2 `ortsbrust_anteil[...]` in the windows; RQ2 |
| Downtime near transitions | Z5 · H05, H07 | Phase 9 · D9.1–D9.3 | downtime columns (GroundTunnel GT40, Advance Reports GT42) and report coverage; ≥ 10 rings with downtime of a kind for a test, else cases (D9.2 C); step `stillstaende` of `lernen` (§10) |

When the chosen half-width allows no classification but another does, the analysis names it; a half-width other than
±5 m (D4.1) is a deviation to report.

### Data level (ML35)

The workflows say what can be computed. The level (`datenlage.datenstufe`) says how the delivery compares with the data
requirements of the thesis, and what the next level needs:

| Level | Needs, beyond the level below | From the package |
|---|---|---|
| 1 | station per ring; Längsschnitt or Bohrungen | yes |
| 2 | torque, thrust, advance speed, speed or penetration and support pressure each in ≥ 90 % of the rings; sampling ≤ 10 s; ≥ 10 Bohrungen with a known offset of at most 25 m; the unit at every ring; shift logs or Advance Reports for ≥ 90 % | yes; sampling is an estimate |
| 3 | raw data at 1 s; density and flow of the slurry circuit; reports on interventions, tools and the face | no: *open*, so the level never exceeds 2 |

- **The thresholds are proposals** of the requirements, not confirmed by the supervisors; the page says so.
- **Sampling** is estimated from begin, end and number of records per ring. A pause makes the estimate larger, never smaller, so the
  lower tenth of the rings counts.
- The requirements describe level 1 as one value per ring. A drive between that and 10 s (the example: about 150 s) misses
  level 2 and stands at level 1.
- The level changes no workflow, no recommendation and no result.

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
  normalised indices TPI, FPI (without the support force where possible, §15), SE_rot, the penetration and the support
  pressure as a covariate (D5.1, D5.2, D7.2).
- **Never a set-point in the narrow sense as a feature** (dictionary 0.6, `soll_ist = soll`: `vortriebsgeschwindigkeit_soll`,
  `schneidraddrehzahl_soll`, `stuetzdruck_soll`): it is the operator's choice, not the ground. Set-points and the actual
  values of the control variables (role `sollwert`) are the covariates of the normalised band (§6, H06; ML22).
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
- **Mandatory baselines** (D7.2): the majority class and the Längsschnitt. Where they come from: they are a choice of
  this method (Vault D7.2), not taken from one paper. The majority class is the usual sanity check of any classifier
  (a model that cannot beat it learned nothing); the Längsschnitt follows from RQ2, which asks whether the machine
  adds anything to the ground model the planners already have. The Längsschnitt is drawn through the same
  Bohrungen, so at a Bohrung it agrees almost by construction (the caveat of H12). The fair baseline is the
  **Längsschnitt without the held-out Bohrung**: the observed unit of the nearest other Bohrung along the station
  (it may also be a Bohrung whose own window was excluded, e.g. for its offset: the section is drawn from all). The
  section as drawn is reported but marked as not independent and is not a hurdle (ML3).
- **Third hurdle, the planner's interpolation** (ML29, GroundTunnel GT47): the layers **interpolated linearly between
  the two neighbouring Bohrungen without the held-out one** (neighbours from all Bohrungen, like a drawn section, so
  the hurdle does not change with the offset limit; at the edge the one neighbour continues horizontally), then the face-area weighting and the 75 % rule. This is how a static
  calculation or a drawn section interpolates between two Bohrungen (midterm 2026-12-16: compare own interpolation,
  static calculation and sensor data). Used only when the package has `interpolation_einheit`; otherwise a hint.
- **Only learnable classes are scored** (ML29b): a class with windows at a single Bohrung is missing from the learning
  part exactly when it is tested, so no model can ever hit it, while its one window moves the balanced accuracy by 1/k.
  Such windows leave the reference table and are reported one by one (`einzelfaelle`: observed unit, what the
  interpolation, the section and each model say there, and whether the window lies inside the applicability domain).
  The composition of the face (shares, §7) and the expectation bands keep them. With fewer than two learnable classes
  nothing is taken out and a hint says that the evaluation says nothing about the ground.
- **Metrics** (D7.5, F11): balanced accuracy and macro-F1 as the main measures, Cohen's κ, the Brier score for
  calibration, recall per class; each with a 95 % bootstrap interval **over Bohrungen** (Decision Log 2026-11-06:
  definition of "level of confidence").
- **Choice**: a model is kept only if it beats every independent baseline; among those, the simplest within one
  standard error of the best (Hastie et al. 2009). Learners in order of simplicity: **LDA with shrinkage** (lsqr,
  Ledoit-Wolf; one covariance for all classes, stable with few windows, D7.2 M1), logistic regression (L2, balanced
  weights), random forest (500 trees, defaults that work, Probst et al. 2019). Gradient boosting and deep learning are
  not used at this data size (D7.2; Erharter 2021 on lagged predictions). On P00 the one-SE rule picks LDA.
- **Robustness (M4)**, reported, never used to choose:
  - **NNDM** (D7.3 C; Milà et al. 2022, Algorithm 1, one-dimensional along the station): from the learning part of
    each fold the nearest windows are removed until the distribution of distances test → nearest learning window is
    not smaller than that of the distances over which the model predicts (ring → nearest window). Rings usually lie
    closer to a window than windows to each other; then nothing is removed and leave-one-borehole-out is not too
    optimistic, which is a result. When windows are removed, the chosen model is evaluated again with those folds.
  - **Nested cross-validation** (D7.4 A; Varma & Simon 2006) for the logistic regression: outside
    leave-one-borehole-out, inside leave-one-borehole-out on the learning windows to choose C from {0.01, 0.1, 1, 10};
    reported with the budget of the grid next to the fixed C = 1. The random forest keeps its defaults (D7.4 B).
  - **Permutation importance** on held-out windows (D7.8 A): per fold the trained model, one feature of the test
    window replaced by the value of a random other window (30 repeats); loss of balanced accuracy. The same weights
    (negative losses as 0) weight the distance of the area of applicability (D7.7).
- The metrics of the bootstrap are computed from a confusion matrix in numpy with the formulas of scikit-learn (equal
  to it, tested): the bootstrap calls them thousands of times.

Code: [`bewertung`](../groundml/bewertung.py), [`robust`](../groundml/robust.py). Vault: D7.2–D7.5, D7.7, D7.8, F11,
F12, H09.

## 4 Confidence per ring

- **Conformal sets** (D7.6 B): non-conformity 1 − p(observed class) from the leave-one-borehole-out probabilities;
  a ring gets every class whose non-conformity is within the threshold for the error rate α (0.2). Coverage holds for
  exchangeable data; neighbouring rings are not. The report gives the coverage by leave-one-borehole-out (each Bohrung with the
  threshold of the others) with its exact 95 % interval. With one window per Bohrung this number follows almost only
  from the number of windows (P00: 14 of 17 = 82 % for every seed): it checks the calculation, **not the model** (ML30).
- **Area of applicability** (D7.7; Meyer & Pebesma 2021, simplified): distance of a ring to the nearest window in the
  standardised feature space, **each feature weighted by its permutation importance**, divided by the mean distance
  between windows; threshold = 95 % quantile of the windows against the other Bohrungen. Rings beyond it are not
  interpreted. The unweighted count is reported next to it.
- **Agreement with the Längsschnitt by distance to the next Bohrung** (H12, Phase 8): share of rings whose predicted
  class equals the unit of the Längsschnitt, per band 0–5, 5–25, 25–50, 50–100, > 100 m, inside the area of
  applicability. Disagreement is a discrepancy between expectation and observation, never a correction of the report.

Code: [`vertrauen`](../groundml/vertrauen.py), [`lernen.je_ring`](../groundml/lernen.py).

## 5 Rules fixed before the results

Window ±5 m, exclusions, features, leave-one-borehole-out, hurdle, one-SE rule, α = 0.2, the 95 % quantile, the band
P10–P90 with 80 % coverage, k = 3 and ±2 rings, the PELT penalty f = 25 and the composition hurdle are fixed in code
before a project is run (D0.4); exploration is allowed but labelled. The **offset limit** of the reference (25 m) is
fixed before the final run as well: the offset study (§11) shows what another limit changes, but the limit is never
chosen by test performance, and once the borehole approach is frozen the evaluation is run once and not changed
again (midterm 2026-12-16, Decision Log). Every run is reproducible from the
package (same seed, same report; tested).

## 6 Expected band and deviation check (M5)

Phase 8 steps 3–4 of the procedure plan (D8.1–D8.3, H10; F09 §9.4, F13 §13.4, F14; Decision Log 2026-11-06).

- **Band** (D8.1 A): P10–P90 of a response per class from the **rings** of the valid reference windows (without the
  learning phase); rings, not window medians, because rings are checked. Default response: specific energy
  `se_rot_median` (D5, H02); bands for every feature are reported.
- **Conformal widening** (D8.1 C; Romano et al. 2019): the coverage is measured per Bohrung (band from the other
  Bohrungen of the class) and the band is widened (or narrowed) by the conformal quantile of the exceedances so that
  80 % hold. On P00 the nominal band covers 50–70 % at a new Bohrung, the conformal one 72–80 % (vault L01 part C: a
  nominal 80 % band covered far less later).
- **Under the predicted ground** (RQ3): a ring is checked against the band of the class that the **Längsschnitt**
  predicts there. A class without a band (fewer than 5 rings at 2 Bohrungen) leaves its rings unchecked.
- **Units of the Längsschnitt in the classes of the Bohrungen** (ML33, Decision Log 2026-12-22): section and Bohrungen
  often name the same ground differently; then no band exists for these rings and only the mixed faces are checked.
  `--zuordnung <csv>` (columns `laengsschnitt;bohrungen`, project data, never in the repository) translates the units:
  the shares of all units of a class are added, then the 75 % rule is applied again. Used wherever the two are compared
  (band, section as drawn, agreement by distance, composition); change points, downtime near transitions and the
  holding of the support pressure keep the drawn units. Units without a class of the same name are named in a hint with
  their number of rings.
- **Counter-check before anything is called explained** (ML32, Decision Log 2026-12-22; `gegenprobe.py`), three
  things in this order:
  1. the share of rings outside per class **against the 20 % the band leaves outside when nothing is wrong**, with a
     95 % interval over blocks of 50 neighbouring rings (without the learning phase, which is not in the band). Per
     class, because the total can hide one; with the interval, because the bare share says little: without any deviation
     about every second class lies above 20 %, while the interval reports an excess in 2–7 % of the cases (simulated
     two-state chain, 250–800 rings, persistence 0.2–0.75). In the Beispielvortrieb 30 % of the rings in Geschiebemergel
     lie outside, interval 17–42 %: not shown to be more than the band leaves;
  2. the share of explained runs **against chance**: the same evidence shifted in a circle along the checkable rings,
     all shifts (event coincidence analysis against surrogates, Donges et al. 2016). Two rules: the planned one (±2
     rings) and *at the edge* (evidence of at least 120 min or a set-point step in the ring before, the first, the last
     or the ring after the run). One-sided p < 0.025 per rule and an interval over runs that excludes 0;
  3. the planned attribution (below) stays as it is, with the verdict beside it: *supported* only with an excess in 1 **and** a
     rule above chance in 2; with fewer than 10 runs it is descriptive. *Not supported* does not prove that there
     is no cause: a few true causes among many random runs stay below the test (the example is such a case).
  Why: a dense log has an entry near almost every ring, so the planned rule explains nearly every run, also a random
  one (tested on synthetic logs, `tests/test_gegenprobe.py`).
- **Runs and evidence** (D8.2 B, D8.3 A): consecutive rings outside the band form a run. Evidence is searched in a
  window of ±2 rings around the run, in this order: **machine** (maintenance, tool change) → **operation** (learning
  phase, a step in a set-point, downtime with restart) → without evidence: **not checkable** if the shift logs do not
  cover every ring of the window, else **unexplained – consistent with a possible geological deviation** from k = 3
  consecutive rings (sensitivity 2, 3, 5), shorter runs **unexplained, shorter than k** (not interpreted). The four
  classes are those of the decision log; an unexplained deviation never proves a geological cause.
- **What counts as a set-point step** (ML32): more than 4 robust σ of the ring-to-ring differences. A control that
  stays constant at most rings has σ = 0, which is no scale; it used to drop out of the check silently. For such a
  control a change of more than 5 % of the value before counts.
- **A set-point step explains a run only in its direction** (L01 part B, procedure plan §2.4 item 5): the operator
  sets the support pressure after the Längsschnitt, so a step at a boundary of the section must not explain away a
  geological deviation. The contribution of the set-points (slope of F09 §9.4 times the distance from the usual
  set-point of the class in the windows) must point in the direction of the exceedance and cover at least half of it.
- **Normalised band** (F09 §9.4, D5.1 C): response ~ class + set-points on the window rings; residual band per class.
  Reported **next to** the raw band, never instead: operators react to the ground (F09 caveat); when far more rings
  fall outside the normalised band, the set-point follows the ground and normalising removes geology with it.
- **H10**: share of out-of-band rings explained by machine or operation; completeness of the shift logs; F14
  persistence (P of staying outside, mean run length).
- **Shift logs** come from GroundTunnel reduced to time, ring, station and activity (GroundTunnel GT26); shift, names
  and free text never (GDPR, § 87 BetrVG). Without shift logs no run is interpreted geologically.
- **Machine events** (GroundTunnel GT34, table `ereignisse`: time, ring, class, code, never the text) are evidence too
  (ML22): an event of class *maschine* in the window explains a run as machine (after the shift logs), events of
  class *logistik*, *betrieb* or *sicherheit* as operation (after the shift logs' downtime). *unklassifiziert* and
  *sonstiges* explain nothing. Events do not count for the coverage: a missing event is not a missing report.
- **Covariates of the normalised band**: the support pressure and the cutterhead speed, and every other ring column of a
  Größe with role `sollwert`, the set-points `*_soll` included (`band.sollwert_spalten`).

On P00 (synthetic, the causes are known): tool wear before the tool change at ring 177 → machine; the 1.5 bar step of
the support pressure at ring 347 → operation; the learning phase → operation; the rings in the gap of the shift logs →
not checkable; the lens of Geschiebemergel that the section does not draw and the true boundary behind the drawn one
→ unexplained, consistent with geology.

Code: [`band`](../groundml/band.py), [`gegenprobe`](../groundml/gegenprobe.py), [`zuordnung`](../groundml/zuordnung.py).

## 7 Composition of the face (M6)

D3.3 B, D7.1 B; Zhao et al. 2019a (shares of soil types rather than one class). Target per window: the observed share
of each unit at the face (`ortsbrust_anteil[<unit>]`, area-weighted at the Bohrung). One model for all shares
(multi-output): ridge (L2, standardised) and random forest regression (300 trees); predictions clipped to [0, 1] and
normalised to sum 1. Baselines: the mean share of the learning windows and the **Längsschnitt without this Bohrung**
(shares of the nearest other Bohrung, as ML3). Leave-one-borehole-out, mean absolute error (MAE) of the shares with a
95 % bootstrap interval over Bohrungen; the class from the shares (≥ 75 % one unit, else *gemischt*) as a second view.
Hurdle = the better baseline; choice by the one-SE rule; shares per ring only when a model beats the hurdle. On P00
with 17 windows no model does, which is a result.

Code: [`zusammensetzung`](../groundml/zusammensetzung.py).

## 8 Which Kennzahl separates the classes (RQ1)

Phase 6 (D6.1–D6.4, H04).

- **Effect size** per Kennzahl and pair of classes: **Cliff's delta** (D6.2 A, rank-based) on the window values
  (D6.1 A: the window is the unit), with a 95 % bootstrap over the windows of each class (D6.4 B: effect sizes with
  intervals instead of p-values). Ranked by the mean |δ| over the pairs (the largest |δ| reaches 1 quickly with small
  classes), with the number of pairs whose interval excludes 0.
- **Change points** along the rings (D6.3 A): PELT (Killick et al. 2012) on the response without the learning phase,
  cost = sum of squares around the mean of a segment, penalty f·σ²·ln n with σ from the ring-to-ring differences
  (robust), smallest segment 5 rings. **f = 25 chosen on P00** (ten seeds, F1 against the known changes in the mean:
  true boundaries, wear, pressure step, ±5 rings; plateau 20–40), sensitivity 12 and 40 (ML17). Per boundary of the
  Längsschnitt the nearest change point and its offset in rings (negative: the response changes before the boundary,
  H04). A change point is a change in the mean, not a cause.

Code: [`kennwerte`](../groundml/kennwerte.py).

## 9 Provenance from GroundModel

The package of GroundTunnel inherits the package of GroundModel. Its `herkunft.json` names every Bohrung that is not
reviewed in GroundModel; GroundML keeps those windows and marks them (`bohrung_geprueft`), or leaves them out on
request (`--ohne-ungepruefte`), so the effect of unreviewed logs can be shown.

## 10 Downtime near transitions (Z5, ML24)

Phase 9 (D9.1–D9.3, H05, H07). The ring table of GroundTunnel carries per ring the minutes per activity from the shift
logs (`taetigkeit_dauer[...]`, GT40), per event class (`ereignis_dauer[...]`) and the standstill time from the
machine's Advance Report (`maschinenbericht_stillstand`, GT42, dictionary 0.9), and whether the ring is covered by a
shift log (`schichtbericht_deckung`) or an Advance Report (`maschinenbericht_deckung`). For the thesis drive there are
no shift logs (decision of 2026-12-13): downtime comes from the Advance Reports. Older packages without the new
columns work as before. The step `stillstaende` of `lernen` compares, for each kind of
downtime on its own, the rings **near a transition** of the Längsschnitt with the rings **inside homogeneous zones**.

- **Not reported is never 0.** A ring is covered when it has a shift log **or** an Advance Report. A ring without
  coverage counts for no activity and not for the machine standstill, even if a value is there; a ring without a
  value of a kind counts for that kind. Event classes count only where a report period of the events covers the
  ring (`ereignis_deckung`, GroundTunnel GT46, dictionary 0.10; ML28): alarm reports often cover only part of a
  drive, and a ring outside them has unknown events, not 0 min. `datenlage` counts coverage the same way. Such rings
  are neither near nor homogeneous.
- **Not testable without coverage near transitions** (ML28): when no reported ring of a kind lies near a transition,
  that kind is *nicht prüfbar* (reason: *keine Ereignisdeckung nahe Grenzen* for events, *keine Berichtsdeckung nahe
  Grenzen* for the others): no test, no p, and the values near stay empty instead of 0. `lernen` adds a hint;
  `analyse` names the coverage shares of all rings and of the rings near transitions, and rates Z5 *not possible* when
  no kind is testable.
- **Transition**: the unit of the Längsschnitt (`ortsbrust_einheit`) changes between two consecutive rings along the
  chainage, also to and from *gemischt*. Distance in rings, 0 for the two rings at the boundary
  (`uebergang_abstand_ringe` in `vorhersage.parquet`). `abstand_grenze`, when present, is reported per case and as a
  median (rings with downtime against all reported rings).
- **Near** = fewer than **5 rings** from a transition (D9.3 A); **10 rings** as sensitivity (D9.3 B).
- **Descriptive by default** (D9.2 C): rings with downtime, rate per 100 reported rings and minutes near and
  homogeneous, their ratio, and every case (ring, station, kind, minutes, unit, distance, nearest transition).
- **Test only with enough events**: from `datenlage.MIN_EREIGNISSE_TEST` = 10 rings with downtime of a kind, a
  circular-shift permutation test along the chainage (D9.2 A): the downtime series with its reporting is shifted
  through all n − 1 positions while the transitions stay; statistic = rate near minus rate homogeneous; one-sided p.
  Deterministic, no seed.
- **Caveats**: planned and unplanned are not separated in the ring table (D9.1), so each kind is read on its own
  (maintenance is mostly planned); a shift-log entry over several rings counts in each of them; the transitions are
  those of the Längsschnitt (a prediction), not observed ones.

Code: [`stillstaende`](../groundml/stillstaende.py).

## 11 Offset study (ML29)

The limit of 25 m for the lateral offset of a Bohrung comes from one source, stated there as a criterion without a
derivation (El-Kelesh et al. 2025a: Cairo Metro Line 3, two slurry TBMs, 16 data points). The supervisors asked at
the midterm to test it with the data instead: a Bohrung further away may still be better than no information.
`python -m groundml versatz <paket>` (needs `ausschluss_ohne_versatz` from GroundTunnel GT47) runs four parts, with
rules fixed in [`versatz`](../groundml/versatz.py) before any result:

| Part | What | Why |
|---|---|---|
| a) reference widened | per limit L ∈ {10, 15, 20, 25, 30, 40, 50, 75, 100 m, none} the reference anew, the same evaluation as `lernen`; a limit with fewer than two learnable classes is not evaluated | how many windows, Bohrungen and learnable classes (≥ 2 Bohrungen) each limit gives; the test set changes with L, so the balanced accuracy is not comparable between limits |
| b) learn wider, test fixed | test set = windows with \|offset\| ≤ 25 m; learning part of each fold = windows with \|offset\| ≤ L without the held-out Bohrung | the only comparison across limits on the same test set: does a far Bohrung help the model learn? |
| c) correct per offset band | share correct per band 0–10, 10–25, 25–50, 50–100, > 100 m (run without limit) | are windows of far Bohrungen predicted worse? |
| d) geology alone | share of Bohrung pairs with the same unit at the face by separation √(Δs² + Δv²), overall and per class, bootstrap over Bohrungen; only Bohrungen that describe the face (not *kein Boden an der Ortsbrust*, not *Bohrung erfasst nur … % der Ortsbrust*; *unter Endteufe* is no unit) | a limit justified by how homogeneous the layers are, without machine data (some layers may be more homogeneous than others) |

The study chooses nothing. If it changes the limit, the change is decided and logged before the final run, from d)
and the counts of a), never from the balanced accuracy of a) or b).

## 12 Holding the support pressure (ML29, H14)

If the operator cannot hold the set face pressure, the ground probably differs from the prediction (midterm,
2026-12-16). GroundTunnel GT47 writes per ring the share of boring records more than a tolerance (default 0.1 bar)
off the set value (`stuetzdruck_haltung[soll]`) and off the ring's own median (`stuetzdruck_haltung[median]`, the
fluctuation, measurable without a set value), and the deviation from the set value at the crown. `lernen` compares
rings near transitions of the Längsschnitt (< 5 rings, sensitivity 10) with homogeneous rings by the difference of
medians, with the same cyclic-shift permutation test as Z5 (one-sided: worse held near), and gives the median per
unit (`bericht["stuetzdruck_haltung"]`). The quantities are labels, never features. Caveat, seen on P00: with few
transitions neighbouring shifts still overlap the zones, so p rarely falls below 0.05 even for a clear difference;
the medians are reported next to p.

Code: [`haltung`](../groundml/haltung.py).

## 13 The core parameter set

The supervisors asked for at most six or seven clearly visible parameters instead of twelve or more. The core set:

| Parameter | Role | Why |
|---|---|---|
| advance rate (`vortriebsgeschwindigkeit`) | operator control | what the operator chose; context, never a feature |
| cutterhead speed (`schneidraddrehzahl`) | operator control | as above; it is divided out in the penetration |
| penetration (mm/rev) | ground response | advance rate per revolution, the operator's speed choice divided out |
| torque → TPI, SE_rot | ground response | torque per penetration and rotational specific energy, normalised by the operator's control |
| thrust → FPI | ground response | thrust per penetration, without the force of the support pressure (§15) |
| crown support pressure, normalised by smin | set point and response | the pressure the planners set (min/max) and how it was kept; the holding (§12) |
| clogging indicator | ground response | only where the machine records it (data to come) |

The features of the reference stay `STANDARD_MERKMALE` (TPI, FPI without the support force where possible (§15), SE_rot, penetration, support pressure); the other
quantities are reported, not learned. Advance rate and cutterhead speed are operator controls, not set points.

## 14 Beside the result: how far it can be trusted (ML30)

`pruefungen.py`. Nothing here changes which model is chosen or what the hurdle is; it is what a reader needs to judge
the result.

| Report key | Question | Rule |
|---|---|---|
| `gegen_huerde` | Is the model really better than the best independent baseline? | difference of the balanced accuracy on the same windows, 95 % bootstrap over Bohrungen; p by exchanging the predictions of model and hurdle per Bohrung, maximum over all models (the choice among them is included) |
| `ohne_stuetzdruck` | Does the result come from the Längsschnitt? | the same evaluation without the support pressure: its set-point follows the Längsschnitt, which is drawn with every Bohrung, also the one left out |
| `huerde_naechste_bohrung` | How does the hurdle depend on ML29b? | the unit of the really nearest Bohrung counts, also when it is no class of the reference (then wrong); `bewertung` skips such neighbours |
| `band/zusammenfassung/zufall` | How many runs outside the band come by chance? | share and persistence of the rings outside in the reference windows, where the class is observed, on the length of the drive (first-order Markov); empty below 20 pairs of rings (so on P00) |
| `konform/nicht_gelernt`, `ringe_nicht_gelernt` | Where can the sets never be right? | units at one Bohrung only (ML29b) and rings the Längsschnitt puts there |
| `kennwerte`: `getrennt_belastbar` | Is a separated pair more than a small number? | counts only pairs for which an exact rank test with these numbers can fall below 5 % |
| `einordnung` | in one sentence each | shown on the page and in the command line |
| `lauf` | With what was it calculated? | seed, bootstrap, options, parameters of the learners, versions of the libraries, hash of the code |

With few windows even a model without an error can stay indistinguishable from a strong hurdle: on the Beispielvortrieb
(13 windows) the LDA hits every window, the hurdle Längsschnitt reaches 0.86, and p is 0.25.

**Rings without measurements** (ML30): the learners replace a missing feature by its mean, so a ring without data
looked like a typical one and got a class inside the area of applicability. Now a ring with a missing feature is not
applicable, and a ring without any gets no class, no set and no shares (`merkmale_fehlen` in the table per ring).

## 15 Thrust without the support force (ML36)

`stuetzkraft.py`. Decided on 2026-12-25 (vault, Decision Log): **statements about the ground use thrust and FPI without
the force of the support pressure; the raw values stand beside them.**

In a slurry or EPB shield the thrust balances the support pressure on the face before it does anything to the ground:
F = p·A + rest. The support pressure follows the depth and the Längsschnitt, so a class that lies deeper shows a higher
raw thrust and a higher raw FPI even when its resistance is the same or lower.

| Quantity | Rule |
|---|---|
| `vorschubkraft_median[ohne_stuetzkraft]` | F − p·A |
| `fpi_median[ohne_stuetzkraft]` | (F − p·A) / penetration; replaces the raw FPI in the default features |
| p | `stuetzdruck_firste_median`, otherwise `stuetzdruck_median`, otherwise the mean of its single sensors |
| A | not in the package; follows from SE_rot = 2π·T/(A·penetration), so A = 2π·TPI/SE_rot; used only if it is the same within 1 % at ≥ 95 % of the rings and the diameter lies in 1–20 m |
| window | median of its valid rings, as GroundTunnel does for every other Kennzahl (a test compares the two) |

**Nothing is subtracted, and the reason is named**, when the support pressure, TPI or SE_rot is missing, when no single
area follows, or when the support force exceeds the thrust at more than 5 % of the rings (unit or sensor does not fit).
Then the raw FPI stays a feature with a hint. P00 is such a case: its TPI and SE_rot are invented independently.

`kennwerte.stuetzkraft.vergleich` holds Cliff's δ per pair of classes raw and corrected: *gleich* (separates in the same
direction), *nur roh* (the separation was the support pressure), *nur ohne Stützkraft*, *dreht* (the sign turns round),
*keine Trennung*. The rest is the small difference of two large numbers, so a few percent in the pressure (crown or axis)
or in the area (shield or excavation) leave a part of the depth in it or take out too much. Each finding is therefore
repeated with 10 % less and 10 % more support force (`SPIEL`); it is `fest` only if the direction stays the same, otherwise
the page writes *unsicher*. **A sign that turns round is no evidence for the ground unless it is `fest`.** This was added on
2026-12-25 after a first run on a real drive, where a sign depended on it; it changes no feature, choice or prediction.

Limits: the rest still contains shield friction and the pull of the back-up, and it can still follow the depth in either
direction: compare it with the support pressure before reading it as ground. The calculation uses ring medians; a value per
record would belong into GroundTunnel and the Data Dictionary (until then the dictionary entries `fpi` and
`vorschubkraft` with the instance `ohne_stuetzkraft` carry the columns). The evaluation `ohne_stuetzdruck` (§14) leaves
out the pressure column; only with the corrected FPI is the support pressure really gone from the features.

## Sources (vault literature notes)

Roberts et al. 2017 (cross-validation for structured data) · Gunduz et al. 2026 (leakage, random vs. blocked) ·
Erharter & Marcher 2021 (lagged prediction) · Varma & Simon 2006 (nested CV) · Milà et al. 2022 (NNDM) · Wadoux et al.
2021 (counterpoint to spatial CV) · Meyer & Pebesma 2021 (area of applicability) · Romano et al. 2019 (conformalized
quantile regression) · Hastie et al. 2009 (one-SE rule) · Probst et al. 2019 (random forest defaults) · Hollmann et al.
2025 (TabPFN, optional) · El-Kelesh et al. 2025a, Sarna & Gutierrez 2025, Zhao et al. 2019a (labels at Bohrungen only) ·
Ko 2026 (face observations as labels) · Gangrade et al. 2023 (uncertainty of transition locations).
