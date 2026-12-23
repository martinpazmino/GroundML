"""Widget Ground-Vorhersage: Boden je Ring mit konformer Menge, Bereich der Anwendbarkeit und Uebereinstimmung mit
dem Laengsschnitt nach Abstand zur Bohrung (docs/03 §3.3)."""
from __future__ import annotations

import numpy as np
from Orange.base import Learner
from Orange.data import ContinuousVariable, DiscreteVariable, Domain, StringVariable, Table
from Orange.widgets import gui
from Orange.widgets.settings import Setting
from Orange.widgets.widget import Input, Msg, Output, OWWidget

from groundml import bewertung as bw
from groundml import lernen
from groundml import tabellen as tb
from groundml import vertrauen as vt

ALPHAS = (0.1, 0.2, 0.3)


def mit_vorhersage(ringe: Table, r: dict) -> Table:
    """Die Ringe mit neuen Metas: vorhergesagte Klasse, Wahrscheinlichkeiten, konforme Menge, DI, anwendbar,
    Uebereinstimmung mit dem Laengsschnitt."""
    klassen = r["klassen"]
    vor = DiscreteVariable("vorhersage", values=tuple(klassen))
    neu = [vor] + [ContinuousVariable(f"p[{c}]") for c in klassen] + \
          [StringVariable("konforme_menge"), ContinuousVariable("di"), DiscreteVariable("anwendbar", values=("nein", "ja"))]
    spalten = [[np.nan if v is None else klassen.index(v) for v in r["vorhersage"]], *[r["proba"][:, j] for j in range(len(klassen))],
               [" | ".join(m) for m in r["mengen"]], r["anwendbarkeit"]["di"],
               r["anwendbarkeit"]["innen"].astype(float)]
    if tb.BASELINE in ringe.domain:
        neu.append(DiscreteVariable("wie_laengsschnitt", values=("nein", "ja")))
        b = ringe.domain[tb.BASELINE]
        werte = [b.values[int(x)] if not np.isnan(x) else None for x in ringe.get_column(tb.BASELINE)]
        spalten.append([float(v == w) if w is not None and v is not None else np.nan for v, w in zip(r["vorhersage"], werte)])
    domain = Domain(ringe.domain.attributes, ringe.domain.class_vars, ringe.domain.metas + tuple(neu))
    M = np.empty((len(ringe), len(domain.metas)), dtype=object)
    M[:, :len(ringe.domain.metas)] = ringe.metas
    for j, werte in enumerate(spalten, start=len(ringe.domain.metas)):
        M[:, j] = list(werte)
    t = Table.from_numpy(domain, ringe.X, ringe.Y, M)
    t.name = "Ringe mit Vorhersage"
    return t


def uebereinstimmung_als_tabelle(df) -> Table:
    domain = Domain([ContinuousVariable(c) for c in ("von_m", "ringe", "uebereinstimmung", "lo", "hi")], None,
                    [StringVariable("band")])
    X = df[["von_m", "ringe", "uebereinstimmung", "lo", "hi"]].to_numpy(float)
    t = Table.from_numpy(domain, X, None, df[["band"]].to_numpy(object))
    t.name = "Übereinstimmung nach Abstand zur Bohrung"
    return t


class OWGroundVorhersage(OWWidget):
    name = "Ground-Vorhersage"
    description = ("Boden je Ring aus dem Modell der Bohrungsfenster, mit konformer Menge und Bereich der Anwendbarkeit; "
                   "Übereinstimmung mit dem Längsschnitt nach Abstand zur Bohrung.")
    icon = "icons/GroundVorhersage.svg"
    priority = 30
    keywords = "ground, vorhersage, prediction, conformal, applicability"
    want_main_area = False

    class Inputs:
        referenz = Input("Referenz", Table, default=True, id="referenz")
        ringe = Input("Ringe", Table, id="ringe")
        lerner = Input("Lerner", Learner, id="lerner")

    class Outputs:
        vorhersage = Output("Ringe mit Vorhersage", Table, default=True, id="vorhersage")
        uebereinstimmung = Output("Übereinstimmung nach Abstand", Table, id="uebereinstimmung")

    class Error(OWWidget.Error):
        rechnen = Msg("{}")

    class Warning(OWWidget.Warning):
        huerde = Msg("Hürde hier nicht geprüft: ob dieses Modell die Baselines schlägt, zeigt Ground-Bewertung")

    alpha_index: int = Setting(1)

    def __init__(self):
        super().__init__()
        self.referenz = self.ringe = self.lerner = None
        gui.comboBox(self.controlArea, self, "alpha_index", box="Konforme Menge",
                     items=[f"Irrtum {a:.0%} (Abdeckung {1 - a:.0%})" for a in ALPHAS], callback=self.rechnen)
        self.infotext = gui.widgetLabel(self.controlArea, "Referenz und Ringe anschließen.")
        self.infotext.setWordWrap(True)

    @Inputs.referenz
    def set_referenz(self, data):
        self.referenz = data

    @Inputs.ringe
    def set_ringe(self, data):
        self.ringe = data

    @Inputs.lerner
    def set_lerner(self, lerner):
        self.lerner = lerner

    def handleNewSignals(self):
        self.rechnen()

    def rechnen(self):
        self.Error.clear()
        self.Warning.clear()
        if self.referenz is None or self.ringe is None:
            self.infotext.setText("Referenz und Ringe anschließen.")
            self.Outputs.vorhersage.send(None)
            self.Outputs.uebereinstimmung.send(None)
            return
        lern = self.lerner or next(iter(bw.standard_lerner().values()))
        try:
            r = lernen.je_ring(self.referenz, self.ringe, lern, alpha=ALPHAS[self.alpha_index])
        except (ValueError, KeyError) as e:
            self.Error.rechnen(str(e))
            self.Outputs.vorhersage.send(None)
            self.Outputs.uebereinstimmung.send(None)
            return
        aus = mit_vorhersage(self.ringe, r)
        a = r["abdeckung"]
        self.infotext.setText(f"{getattr(lern, 'name', type(lern).__name__)}: {len(aus)} Ringe, "
                              f"{int(r['anwendbarkeit']['innen'].sum())} im Bereich der Anwendbarkeit.\n"
                              f"Konforme Mengen: Soll {a['soll']:.0%}, LOBO-Abdeckung {a['abdeckung']:.0%}, "
                              f"mittlere Größe {a['mittlere_groesse']:.1f}.")
        self.Warning.huerde()                      # die Seite sagt ohne Modell ueber der Huerde nichts vorher, dieses Widget schon
        self.Outputs.vorhersage.send(aus)
        if tb.BASELINE in self.ringe.domain and "abstand_bohrung" in self.ringe.domain:
            b = self.ringe.domain[tb.BASELINE]
            df = vt.nach_abstand(r["vorhersage"], [b.values[int(x)] if not np.isnan(x) else None
                                                   for x in self.ringe.get_column(tb.BASELINE)],
                                 self.ringe.get_column("abstand_bohrung"), innen=r["anwendbarkeit"]["innen"])
            self.Outputs.uebereinstimmung.send(uebereinstimmung_als_tabelle(df))
        else:
            self.Outputs.uebereinstimmung.send(None)


if __name__ == "__main__":  # pragma: no cover
    from Orange.widgets.utils.widgetpreview import WidgetPreview
    WidgetPreview(OWGroundVorhersage).run()
