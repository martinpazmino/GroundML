# GroundML

GroundML is the machine-learning app of the **Ground Family**. It asks whether the operating data of a TBM tell the
ground at the face, checks every answer at the boreholes, and says how far each prediction per ring can be trusted. It
is built on **[Orange Data Mining](https://orangedatamining.com)**: the core uses Orange's tables, learners and
cross-validation; three widgets bring it into Orange's canvas next to every Orange widget.

| App | Role | Repository |
|---|---|---|
| Ground Model | Baugrundmodell from Bodengutachten in PDF → IFC 4.3, JSON | [GroundModel](https://github.com/martinpazmino/GroundModel) |
| Ground Tunnel | TBM data per Ring and Station: Ringtabelle, Bohrungsfenster | [GroundTunnel](https://github.com/martinpazmino/GroundTunnel) |
| **Ground ML** | **Ground at the face from the machine data, checked at the boreholes** | this repository |
| GroundTwin | Live integration and feedback | planned |
| Data Dictionary | The common contract of all apps | owned by GroundTunnel; a pinned copy in [`groundml/daten`](groundml/daten/ground-dict.json) |

More in [docs/01 GroundML in the Ground Family](docs/01_groundml.md).

## What it does

- **Reads the package of GroundTunnel** (`ground-package/0.1`, folder or ZIP): checks schema, dictionary version and
  every sha256; follows the chain back to GroundModel to know which boreholes are reviewed
  ([docs/04](docs/04_packages_and_dictionary.md)).
- **Reference = borehole windows** without exclusion, one row per window; features and class from the Data
  Dictionary; keys, circular labels and unknown columns are refused as features ([docs/02 §1–2](docs/02_method_from_the_vault.md)).
- **Leave-one-borehole-out** with the baselines *majority* and *Längsschnitt without this borehole*, balanced accuracy,
  macro-F1, κ, Brier with 95 % bootstrap intervals over boreholes; a model is kept only if it beats the baselines, the
  simplest within one standard error ([docs/02 §3](docs/02_method_from_the_vault.md)).
- **Per ring**: prediction, conformal set with its coverage by leave-one-borehole-out, area of applicability, agreement
  with the Längsschnitt by distance to the next borehole ([docs/02 §4](docs/02_method_from_the_vault.md)).
- **Robustness** (0.4): LDA as the simplest learner, NNDM, nested cross-validation, permutation importance (which
  also weights the area of applicability) ([docs/02 §3](docs/02_method_from_the_vault.md)).
- **Expected band and deviation check** (0.4): P10–P90 per class from the rings of the windows, widened conformally;
  every ring checked under the class of the Längsschnitt; runs outside attributed to machine, operation, not checkable
  or unexplained – consistent with a possible geological deviation, with the shift logs from GroundTunnel (time, ring
  and activity only) ([docs/02 §6](docs/02_method_from_the_vault.md)).
- **Composition of the face** as shares per unit, and **which Kennzahl separates the classes** (Cliff's delta) with
  change points along the drive (PELT) (0.4, [docs/02 §7–8](docs/02_method_from_the_vault.md)).
- **Writes a package** for GroundTwin with the prediction, the check per ring, the evaluation and the full chain it
  came from.
- **In Orange**: widgets *Ground-Paket*, *Ground-Bewertung*, *Ground-Vorhersage* and an example workflow
  ([docs/03](docs/03_orange.md)).
- **Its own page in the style of Orange** (0.3): toolbox, an overview of the last run, canvas of widgets and links, a window per widget (package,
  features, Kennzahlen, learners, evaluation, confusion matrix, H09, robustness, prediction, rings over the station,
  agreement by distance, composition, expected band, deviation check, data table, package for GroundTwin); opened from
  GroundTunnel with `?pkg=` ([docs/06](docs/06_web_page.md)).

## See it locally

**Windows:** double-click `start.bat` in the repository folder. The first start creates `.venv` and installs everything
(Orange Data Mining included, a few minutes); then the page opens by itself at **http://localhost:8700** with the Beispielvortrieb, the one example of the Ground
Family. The first widget, *Datenlage*, shows what arrived and what the data carry; then **▶ Ausführen**.

**macOS / Linux:**

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -c constraints.txt    # Python 3.13; with another version, without -c
python -m groundml server                             # opens http://127.0.0.1:8700 (--kein-browser: it does not)
```

With the whole family on one machine: GroundModel `start.bat` (8500), GroundTunnel `python -m groundtunnel server --beispiel`
(8600), GroundML `start.bat` (8700). In GroundTunnel *Auswertung* → *Weiter in GroundML* opens this page with the
package; the header switch of every app links the other two. The **Beispielvortrieb** is the main example of the
family ([docs/07](docs/07_example_drive.md)): open it in one app and the switch opens the same drive in the others.

## Quick start

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -c constraints.txt    # Python 3.13; with another version, without -c
pip install -e .                                      # registers the add-on in Orange
python -m groundml server                             # the page: http://127.0.0.1:8700 (the Beispielvortrieb on first start)
python -m groundml demo --ordner /tmp/p00             # synthetic drive P00: package → learn → package
python -m groundml analyse <paket von GroundTunnel>       # first step: what the package holds, which workflows it supports
python -m groundml lernen <paket von GroundTunnel> --ziel <ordner>
python -m Orange.canvas                               # category GroundML; Help → Example Workflows
python -m pytest
```

From GroundTunnel: *Auswertung* → *Weiter in GroundML* (opens this page with `?pkg=`), *Paket für GroundML (ZIP)*, or
`python -m groundtunnel paket-ml --ziel <ordner>`.

## Data

GroundML never goes on the network and the repository holds no project data: tests and the demo build the synthetic
drive P00 at run time (ML7, ML8). Project packages stay on the machine where they are made.

## License

GroundML is free software under the **GNU Affero General Public License v3.0 or later** (AGPL-3.0-or-later, like the
whole Ground Family); see [LICENSE](LICENSE). Orange Data Mining is GPL-3.0-or-later and compatible with it; the other
dependencies are listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
