---
title: "05 Decisions"
date: 2026-12-08
tags: [decisions, adr]
aliases: [Decisions, Entscheidungen, ML]
status: living
---

# 05 Decisions

Up: [Index](README.md) · Related: [02 Method](02_method_from_the_vault.md) · [03 Orange](03_orange.md) · [04 Packages](04_packages_and_dictionary.md)

Numbered ML1 …; the family's other apps number theirs D… (GroundModel) and GT… (GroundTunnel). The method decisions
come from the thesis vault (Procedure Plan D0–D10, Decision Log); this list records how GroundML applies them.

| # | Date | Decision | Why |
|---|---|---|---|
| ML1 | 2026-12-08 | GroundML is an **Orange Data Mining add-on and a Python library**, AGPL-3.0-or-later like the family; house rules are checks (`tests/test_hausregeln.py`). | Orange shows every step to engineers who do not program and saves the analysis as a workflow; it is GPL-3.0-or-later, compatible with AGPL-3.0-or-later. |
| ML2 | 2026-12-08 | The **core uses Orange as a library** (tables, learners, `CrossValidationFeature`, `Results`); the widgets only call the core. | One place for each rule (portable core + adapters, vault L02); the core runs without a window in CI. |
| ML3 | 2026-12-08 | Fair section baseline = **Längsschnitt without the held-out Bohrung** (unit of the nearest other Bohrung by station). The section as drawn is reported but marked *not independent* and is no hurdle. | The section is drawn through the Bohrungen, so at a Bohrung it agrees by construction (vault H12 caveat); beating it there says nothing. |
| ML4 | 2026-12-08 | **Roles from the Data Dictionary**; a key as a feature, a label that is not an observation in its Thema, or a feature outside the dictionary raise `LeckageFehler`. | Spatial and circular leakage are the most common reasons for flattering results (vault F12, Gunduz 2026, Zeng 2026). |
| ML5 | 2026-12-08 | **Leave-one-borehole-out** with bootstrap intervals over Bohrungen; a model must beat every independent baseline; among those the simplest within one SE (LR before RF); no boosting or deep learning at this data size. | Vault D7.2–D7.5, Decision Log 2026-11-06; windows, not rings, are the independent units. |
| ML6 | 2026-12-08 | Confidence per ring: **conformal sets** (α = 0.2) with coverage measured by leave-one-borehole-out, **area of applicability** (95 % quantile), **agreement by distance** to the next Bohrung. | Vault D7.6, D7.7, Phase 8, H12: neighbouring rings are not exchangeable, so the coverage is checked, not assumed. |
| ML7 | 2026-12-08 | **No project data in the repository**; tests and demo use the synthetic drive P00 built at run time. | Confidentiality of the drive data (GroundTunnel GT7); P00 makes every result reproducible. |
| ML8 | 2026-12-08 | **No network**: GroundML reads packages from disk only; its server never fetches (a `?pkg=` package is fetched by the page in the browser, ML12). | Drive data stay on the machine; no external service sees them. |
| ML9 | 2026-12-08 | Bohrungen that GroundModel marks as **not reviewed** stay in the reference but are marked; `--ohne-ungepruefte` leaves them out. | A doubtful value is marked, never hidden; the effect of unreviewed logs can be shown by running both. |
| ML10 | 2026-12-08 | GroundML takes a **byte-identical copy of `ground-dict`** and the package schema from GroundTunnel, pinned by sha256. | GroundTunnel owns the dictionary; a pinned copy keeps GroundML installable alone and makes a silent change visible. |
| ML11 | 2026-12-08 | **Data Dictionary 0.4.0** (GroundTunnel): a feature must be a Größe **of the table's Thema**; a column outside the dictionary or its Thema is a meta with a hint and refused as a feature. GroundML's own column `bohrung_geprueft` raises no hint. | 0.4.0 makes the Ringtabelle and the Bohrungsfenster a full contract (every column of GroundTunnel is a Größe of its Thema, checked there by a test); checking the Thema here turns that contract into a guard against a column that only looks like a feature. |
| ML12 | 2026-12-08 | **A page of its own in the style of Orange** (toolbox, canvas of nodes and links, one window per widget; FastAPI, no build step, no library from the network): it runs the core with only the settings the core offers, one run after the other in the background with its steps shown on the nodes; `?pkg=` from GroundTunnel like GroundModel → GroundTunnel ([06](06_web_page.md)). The Orange add-on stays. | User request: a UI inspired by Orange Data Mining. GroundModel and GroundTunnel are pages; a third page with the same header lets a project move through the family by links, while the fixed method of docs/02 stays fixed. |
