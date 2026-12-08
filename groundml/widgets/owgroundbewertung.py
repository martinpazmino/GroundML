"""Widget Ground-Bewertung: leave-one-borehole-out mit Baselines und Ein-Standardfehler-Regel (docs/03 §3.2).

Ohne angeschlossenen Lerner rechnet es mit den Standardlernern von GroundML (logistische Regression, Random Forest).
Die Evaluation Results gehen an jedes Widget von Orange (Confusion Matrix, ROC Analysis …).
"""
from __future__ import annotations

import numpy as np
from Orange.base import Learner
from Orange.data import ContinuousVariable, DiscreteVariable, Domain, StringVariable, Table
from Orange.evaluation import Results
from Orange.widgets import gui
from Orange.widgets.settings import Setting
from Orange.widgets.widget import Input, MultiInput, Msg, Output, OWWidget

from groundml import bewertung as bw
from groundml import tabellen as tb

SPALTEN = (("balanced_accuracy", "Balanced acc."), ("macro_f1", "Macro-F1"), ("kappa", "κ"), ("brier", "Brier"))


def bewertung_als_tabelle(b: bw.Bewertung) -> Table:
    metriken = [ContinuousVariable(m) for m, _ in SPALTEN] + \
               [ContinuousVariable(f"{m}_{s}") for m, _ in SPALTEN for s in ("lo", "hi")]
    rolle = DiscreteVariable("rolle", values=("Modell", "Hürde", "Baseline, nicht unabhängig"))
    gewaehlt = DiscreteVariable("gewaehlt", values=("nein", "ja"))
    domain = Domain(metriken, None, [StringVariable("modell"), rolle, gewaehlt])
    zeilen = b.tabelle()
    X = np.array([[z[m] for m, _ in SPALTEN] + [z[f"{m}_{s}"] for m, _ in SPALTEN for s in ("lo", "hi")]
                  for z in zeilen], dtype=float)
    M = np.array([[z["modell"], 0 if not z["baseline"] else 1 if z["huerde"] else 2, int(z["gewaehlt"])]
                  for z in zeilen], dtype=object)
    t = Table.from_numpy(domain, X, None, M)
    t.name = "Bewertung (leave-one-borehole-out)"
    return t


class OWGroundBewertung(OWWidget):
    name = "Ground-Bewertung"
    description = ("Lerner mit leave-one-borehole-out an den Bohrungsfenstern bewerten, gegen die häufigste Klasse und "
                   "den Längsschnitt ohne die Bohrung; Wahl nach der Ein-Standardfehler-Regel.")
    icon = "icons/GroundBewertung.svg"
    priority = 20
    keywords = "ground, bewertung, validation, borehole, cross validation, baseline"

    class Inputs:
        referenz = Input("Referenz", Table, default=True, id="referenz")
        lerner = MultiInput("Lerner", Learner, filter_none=True, id="lerner")

    class Outputs:
        bewertung = Output("Bewertung", Table, id="bewertung")
        ergebnisse = Output("Evaluation Results", Results, id="ergebnisse")

    class Error(OWWidget.Error):
        rechnen = Msg("{}")

    class Warning(OWWidget.Warning):
        hinweise = Msg("{}")

    bootstrap: int = Setting(500)

    def __init__(self):
        super().__init__()
        self.referenz: Table | None = None
        self.lerner: list = []
        self.ergebnis: bw.Bewertung | None = None
        gui.spin(self.controlArea, self, "bootstrap", 100, 5000, step=100, box="Bootstrap über Bohrungen",
                 label="Wiederholungen", callback=self.rechnen)
        gui.widgetLabel(self.controlArea, "Hürde: häufigste Klasse und Längsschnitt\nohne die Bohrung. Der gezeichnete "
                        "Längsschnitt\nist aus derselben Bohrung und zählt nicht.")
        self.anzeige = gui.widgetLabel(self.mainArea, "Keine Referenz.")
        self.anzeige.setWordWrap(True)

    @Inputs.referenz
    def set_referenz(self, data: Table | None):
        self.referenz = data

    @Inputs.lerner
    def set_lerner(self, index: int, lerner: Learner):
        self.lerner[index] = lerner

    @Inputs.lerner.insert
    def insert_lerner(self, index: int, lerner: Learner):
        self.lerner.insert(index, lerner)

    @Inputs.lerner.remove
    def remove_lerner(self, index: int):
        self.lerner.pop(index)

    def handleNewSignals(self):
        self.rechnen()

    def rechnen(self):
        self.Error.clear()
        self.Warning.clear()
        self.ergebnis = None
        if self.referenz is None or self.referenz.domain.class_var is None:
            self.anzeige.setText("Keine Referenz (Ground-Paket → Referenz anschließen).")
            self.Outputs.bewertung.send(None)
            self.Outputs.ergebnisse.send(None)
            return
        lerner = ({getattr(l, "name", type(l).__name__) or f"Lerner {i + 1}": l for i, l in enumerate(self.lerner)}
                  if self.lerner else bw.standard_lerner())
        try:
            self.ergebnis = bw.bewerten(self.referenz, lerner, bohrungen=_bohrungen(self.referenz),
                                        bootstrap=self.bootstrap)
        except (ValueError, KeyError) as e:
            self.Error.rechnen(str(e))
            self.Outputs.bewertung.send(None)
            self.Outputs.ergebnisse.send(None)
            return
        if self.ergebnis.hinweise:
            self.Warning.hinweise(" · ".join(self.ergebnis.hinweise))
        self.anzeige.setText(_html(self.ergebnis))
        self.Outputs.bewertung.send(bewertung_als_tabelle(self.ergebnis))
        self.Outputs.ergebnisse.send(self.ergebnis.results)


def _bohrungen(ref: Table):
    """Bohrungen fuer die Baseline 'Laengsschnitt ohne diese Bohrung': alle aus dem Paket (Table.attributes, vom
    Ground-Paket mitgegeben), sonst die der Referenz selbst."""
    import pandas as pd
    if "station" not in ref.domain or tb.GRUPPE not in ref.domain:
        return None
    if ref.attributes.get("groundml_bohrungen"):
        return pd.DataFrame(ref.attributes["groundml_bohrungen"])
    g = ref.domain[tb.GRUPPE]
    k = ref.domain.class_var
    return pd.DataFrame({tb.GRUPPE: [g.values[int(x)] for x in ref.get_column(tb.GRUPPE)],
                         "station": ref.get_column("station"),
                         tb.KLASSE: [k.values[int(y)] for y in ref.Y]})


def _html(b: bw.Bewertung) -> str:
    kopf = "".join(f"<th>{t}</th>" for _, t in SPALTEN)
    zeilen = []
    for z in b.tabelle():
        stil = "font-weight:bold;" if z["gewaehlt"] else "color:#666;" if z["baseline"] else ""
        zellen = "".join(f"<td>{z[m]:.2f} <small>[{z[f'{m}_lo']:.2f}–{z[f'{m}_hi']:.2f}]</small></td>"
                         for m, _ in SPALTEN)
        zeichen = "★ " if z["gewaehlt"] else "· "
        zeilen.append(f"<tr style='{stil}'><td>{zeichen}{z['modell']}</td>{zellen}</tr>")
    wahl = (f"<p>Gewählt: <b>{b.gewaehlt}</b> (einfachstes Modell innerhalb eines Standardfehlers des besten, das die "
            "Hürde schlägt).</p>" if b.gewaehlt else "<p><b>Kein Modell schlägt die Hürde.</b></p>")
    return (f"<p>{len(np.unique(b.gruppen))} Bohrungen, Klassen: {', '.join(b.klassen)}</p>"
            f"<table cellpadding='3'><tr><th>Modell</th>{kopf}</tr>{''.join(zeilen)}</table>{wahl}")


if __name__ == "__main__":  # pragma: no cover
    from Orange.widgets.utils.widgetpreview import WidgetPreview
    WidgetPreview(OWGroundBewertung).run()
