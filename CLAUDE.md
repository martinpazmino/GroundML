# GroundML — project memory

## Goal
GroundML is the machine-learning app of the **Ground Family** (docs/01): from the package of GroundTunnel (Ringtabelle,
Bohrungsfenster, the GroundModel package inherited) it learns the ground at the face from the TBM data, checks it at
the boreholes (leave-one-borehole-out, baselines, intervals over boreholes) and gives a prediction per ring with its
confidence; it writes a package for GroundTwin. Built on **Orange Data Mining** (core as a library, widgets as the UI).
Repository `github.com/martinpazmino/GroundML`, license **AGPL-3.0-or-later** (ML1). The Bachelorarbeit covers
GroundTunnel + GroundML; the method comes from the thesis vault (docs/02).

## Read before changing
- `docs/01_groundml.md`: what GroundML owns and does not, roadmap M1–M6.
- `docs/02_method_from_the_vault.md`: reference windows, roles and leakage, LOBO, baselines, one-SE rule, robustness, conformal
  sets, area of applicability, agreement by distance (H12), rules fixed before results, expected band and deviation
  check (M5), composition (M6), effect sizes and change points (RQ1).
- `docs/03_orange.md`: roles in Orange tables, the widgets, the example workflow, the command line.
- `docs/04_packages_and_dictionary.md`: packages in and out, the pinned copy of `ground-dict` (ML10), GroundModel
  provenance (ML9).
- `docs/05_decisions.md`: decisions ML1–ML36.
- `docs/07_example_drive.md`: the Beispielvortrieb, the main example of the Ground Family (`beispiel/paket/`, written by GroundTunnel's `werkzeuge/beispiel_kette.py`; never edit by hand).
- `docs/06_web_page.md`: the page in the style of Orange (layout, widgets, runs, `?pkg=`, every route).

## Working rules
- **Rules are checks** (`tests/test_hausregeln.py`): no project data in the repository (ML7), nothing swallowed
  silently, env vars `GROUNDML_*`, no network at all (ML8), no secrets or model ids, docs with frontmatter + `Up:` and
  no dead links. Each check also proves it fires.
- **The method is fixed in code before a project runs** (docs/02 §5): window ±5 m, exclusions from GroundTunnel,
  default features, LOBO, the hurdle (majority and the section without the held-out borehole), one-SE, α = 0.2, the
  95 % quantile. The drawn section is reported, marked *not independent*, never a hurdle (ML3).
- **Roles only from the Data Dictionary** (ML4): a key or a non-observation label as a feature raises `LeckageFehler`;
  a column outside the dictionary is a meta with a hint. Preprocessing is fitted inside each fold.
- **A rule lives once, in the core** (ML2): widgets call `groundml/*.py`; they never compute on their own.
- The dictionary and the package schema are **byte-identical copies** of GroundTunnel's, pinned by sha256 in
  `groundml/woerterbuch.py` (`QUELLE`); change them in GroundTunnel, then copy (docs/04 §3).
- A doubtful value is **marked**, never hidden (unreviewed boreholes, windows outside the area of applicability).
  A prediction is a prediction (Klasse `prognose`), never a correction of the Gutachten or the Längsschnitt.
- Project data (W&F, P01) **never** in the repository, docs or published artifacts; P00 is synthetic.
- **Documentation in English** keeping the German technical terms (`docs/glossary.md`); linked notes (frontmatter,
  Up/Related); **code, comments and UI texts in German**.

## Commands
- `python -m groundml demo --ordner <dir>`, `python -m groundml lernen <paket> [--ziel <dir> --halbbreite 5
  --ohne-ungepruefte --bootstrap 1000]`, `python -m groundml paket-pruefen <paket>`, `python -m groundml woerterbuch`.
- Core: `woerterbuch.py` (ground-dict, column names `<id>_median`, `<id>[instanz]`), `paket.py` (read/check/write,
  safe ZIP, chain, `herkunft`, `kopieren`), `tabellen.py` (roles → Orange, reference, rings, H09 rings), `bewertung.py`
  (LOBO via `CrossValidationFeature`, baselines, metrics, bootstrap, one-SE, random vs. borehole), `vertrauen.py`
  (conformal, AOA, agreement by distance), `robust.py` (M4: NNDM, nested CV, permutation importance; LDA lives in
  `bewertung.py`), `band.py` (M5: expected band, deviation check with shift logs, H10), `zusammensetzung.py` (M6),
  `gegenprobe.py` (ML32: outside against the design share, explained against chance), `zuordnung.py` (ML33: section
  units → classes of the Bohrungen, from a project file),
  `kennwerte.py` (RQ1: Cliff's delta, PELT), `stuetzkraft.py` (ML36: thrust and FPI without the support force; read
  the two tables of a package only through `stuetzkraft.tabellen`), `stillstaende.py` (Z5: downtime near
  transitions), `lernen.py` (whole run + package), `p00.py` (synthetic package; knows the cause of each deviation).
  Shift logs only time, ring and activity, never shift, names or free text (ML16).
- Orange: `groundml/widgets` (Ground-Paket, Ground-Bewertung, Ground-Vorhersage), `groundml/workflows/*.ows`; entry
  points in `pyproject.toml`; `pip install -e .` registers the add-on.
- Page (ML12): `python -m groundml server [--port 8700 --arbeit <dir> --kein-browser]` (Windows: `start.bat`; in cloud
  sessions always `--kein-browser`, `pkill -f` in a separate command); `groundml/arbeitsplatz.py` (packages, runs in a
  thread with steps, ZIP/CSV out), `groundml/server.py` (FastAPI; every `/api` route in docs/06 §5, test), `groundml/web/`
  (`app.js` canvas/toolbox/runs/`?pkg=`, `widgets.js` windows, `diagramme.js` charts, `stil.css`, `karten.js`/`karten.css` = copies from GroundTunnel, ML34; data only via
  textContent, no library from the network). Tests `tests/test_seite.py`; look at it with Playwright after a change.
- Tests: `QT_QPA_PLATFORM=offscreen python -m pytest` (CI `.github/workflows/pruefungen.yml`, Python 3.13,
  `constraints.txt`). `tests/test_groundtunnel.py` runs the real handoff when GroundTunnel lies next to this repository
  (or `GROUNDML_GROUNDTUNNEL`) with its dependencies; otherwise it is skipped.

## Environment (cloud sessions)
- Dependencies in a venv in the scratchpad (`mlvenv`, with GroundTunnel's dependencies for the handoff test); pypi
  reachable. The GitHub tools of the session only accept repositories in the session scope; use `gh api` REST.
