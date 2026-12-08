# Third-party licenses

GroundML is AGPL-3.0-or-later. It uses the libraries below as installed dependencies; none is copied into the
repository except the two files of GroundTunnel named at the end. Versions as in `constraints.txt`.

| Library | Version | License | Use |
|---|---|---|---|
| [Orange3](https://github.com/biolab/orange3) | 3.41.0 | GPL-3.0-or-later | data tables, learners, cross-validation, results, widgets |
| [orange-widget-base](https://github.com/biolab/orange-widget-base) | 4.29.0 | GPL-3.0-or-later | widget base classes, settings, test helpers |
| [orange-canvas-core](https://github.com/biolab/orange-canvas-core) | 0.2.10 | GPL-3.0 | the canvas, example workflows |
| [AnyQt](https://github.com/ales-erjavec/anyqt) | 0.2.2 | GPL-3.0 | Qt abstraction used by Orange |
| [PyQt5](https://www.riverbankcomputing.com/software/pyqt/) | 5.15.11 | GPL-3.0 | user interface of the widgets |
| [pyqtgraph](https://github.com/pyqtgraph/pyqtgraph) | 0.14.0 | MIT | plots in Orange |
| [scikit-learn](https://scikit-learn.org) | 1.9.1 | BSD-3-Clause | learners behind Orange, metrics |
| [SciPy](https://scipy.org) | 1.18.1 | BSD-3-Clause | numerics behind Orange |
| [NumPy](https://numpy.org) | 2.5.5 | BSD-3-Clause (and others, see the package) | arrays |
| [pandas](https://pandas.pydata.org) | 3.1.2 | BSD-3-Clause | tables of the packages |
| [PyArrow](https://arrow.apache.org) | 26.0.1 | Apache-2.0 | Parquet |
| [jsonschema](https://github.com/python-jsonschema/jsonschema) | 4.26.0 | MIT | checking manifests |
| [pytest](https://pytest.org) | 9.2.0 | MIT | tests |

Orange's further dependencies (e.g. openTSNE, Bottleneck, xlrd, openpyxl, networkx, joblib, xgboost, requests) come
with Orange3 under their own permissive licenses (BSD, MIT, Apache-2.0); GroundML does not call them. GPL-3.0 and
GPL-3.0-or-later libraries may be combined with AGPL-3.0-or-later code (GPL-3.0 §13, AGPL-3.0 §13); the combined work is
distributed under AGPL-3.0-or-later.

## Files copied from GroundTunnel

| File | Source | License |
|---|---|---|
| `groundml/daten/ground-dict.json` | [GroundTunnel](https://github.com/martinpazmino/GroundTunnel) `dictionary/ground-dict.json` | AGPL-3.0-or-later (same author) |
| `groundml/daten/ground-package-0.1.schema.json` | GroundTunnel `schemas/ground-package-0.1.schema.json` | AGPL-3.0-or-later (same author) |
