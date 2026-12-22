"""Widget Ground-Paket: ein Paket von GroundTunnel lesen und als Orange-Tabellen ausgeben (docs/03 §3.1)."""
from __future__ import annotations

from AnyQt.QtWidgets import QFileDialog
from Orange.data import Table
from Orange.widgets import gui
from Orange.widgets.settings import Setting
from Orange.widgets.widget import Msg, Output, OWWidget

from groundml import paket as pk
from groundml import tabellen as tb

HALBBREITEN = (2.0, 5.0, 10.0)


class OWGroundPaket(OWWidget):
    name = "Ground-Paket"
    description = ("Paket der Ground Family (von GroundTunnel) lesen: Referenz aus den Bohrungsfenstern und die Ringe, "
                   "Rollen aus dem Data Dictionary.")
    icon = "icons/GroundPaket.svg"
    priority = 10
    keywords = "ground, tunnel, paket, package, bohrung, ring"
    want_main_area = False
    resizing_enabled = False

    class Outputs:
        referenz = Output("Referenz", Table, default=True, id="referenz")
        ringe = Output("Ringe", Table, id="ringe")

    class Error(OWWidget.Error):
        lesen = Msg("{}")

    class Warning(OWWidget.Warning):
        hinweise = Msg("{}")

    pfad: str = Setting("")
    halbbreite_index: int = Setting(1)
    ohne_ungepruefte: bool = Setting(False)

    def __init__(self):
        super().__init__()
        box = gui.vBox(self.controlArea, "Paket")
        knoepfe = gui.hBox(box)
        gui.button(knoepfe, self, "Ordner …", callback=self._ordner_waehlen)
        gui.button(knoepfe, self, "ZIP …", callback=self._zip_waehlen)
        self.infotext = gui.widgetLabel(box, "Kein Paket gewählt.")
        self.infotext.setWordWrap(True)
        gui.comboBox(self.controlArea, self, "halbbreite_index", box="Bohrungsfenster",
                     items=[f"±{h:g} m" for h in HALBBREITEN], callback=self.laden)
        gui.checkBox(self.controlArea, self, "ohne_ungepruefte", "Ungeprüfte Bohrungen weglassen", callback=self.laden,
                     tooltip="Bohrungen, die GroundModel als ungeprüft führt, nicht als Referenz verwenden")
        if self.pfad:
            self.laden()

    def _ordner_waehlen(self):
        ordner = QFileDialog.getExistingDirectory(self, "Paket (Ordner mit ground-package.json)", self.pfad)
        if ordner:
            self.oeffnen(ordner)

    def _zip_waehlen(self):
        datei, _ = QFileDialog.getOpenFileName(self, "Paket (ZIP)", self.pfad, "Paket (*.zip)")
        if datei:
            self.oeffnen(datei)

    def oeffnen(self, pfad: str):
        self.pfad = str(pfad)
        self.laden()

    def laden(self):
        self.Error.clear()
        self.Warning.clear()
        if not self.pfad:
            self.Outputs.referenz.send(None)
            self.Outputs.ringe.send(None)
            return
        try:
            paket = pk.lesen(self.pfad)
            if not paket.gueltig:
                raise pk.PaketFehler("; ".join(paket.befunde))
            fenster, ringtab = paket.tabelle("bohrungsfenster"), paket.tabelle("ringtabelle")
            if fenster is None or ringtab is None:
                raise pk.PaketFehler("kein Paket von GroundTunnel (bohrungsfenster und ringtabelle fehlen)")
            ref = tb.referenz(fenster, halbbreite=HALBBREITEN[self.halbbreite_index],
                              herkunft=paket.herkunft("ground-model"), ohne_ungepruefte=self.ohne_ungepruefte)
            ringe = tb.ringe(ringtab, ref.tabelle)
        except (pk.PaketFehler, tb.LeckageFehler, OSError, ValueError) as e:
            self.Error.lesen(str(e))
            self.infotext.setText("Paket nicht lesbar.")
            self.Outputs.referenz.send(None)
            self.Outputs.ringe.send(None)
            return
        einzeln = 0 if ref.einzelfaelle is None else len(ref.einzelfaelle)
        self.infotext.setText(
            f"{paket.manifest['project']} · {' ← '.join(paket.kette())}\n"
            f"{len(ref.tabelle)} Fenster als Referenz, {len(ref.ausgeschlossen)} ausgeschlossen"
            + (f", {einzeln} Einzelfall/-fälle (Klasse an nur einer Bohrung)" if einzeln else "") + "\n"
            f"Klassen: {', '.join(ref.tabelle.domain.class_var.values)}\n"
            f"Merkmale: {', '.join(a.name for a in ref.tabelle.domain.attributes)}\n{len(ringe)} Ringe")
        if ref.hinweise:
            self.Warning.hinweise(" · ".join(ref.hinweise))
        self.Outputs.referenz.send(ref.tabelle)
        self.Outputs.ringe.send(ringe)


if __name__ == "__main__":  # pragma: no cover
    from Orange.widgets.utils.widgetpreview import WidgetPreview
    WidgetPreview(OWGroundPaket).run()
