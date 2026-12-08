"""Der ganze Ablauf, die Kommandozeile, die Widgets in Orange und der Beispiel-Workflow (docs/02 §5, docs/03)."""
from __future__ import annotations

import importlib
import json
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from groundml import PAKETORDNER
from groundml import paket as pk
from groundml.__main__ import main
from groundml.lernen import ausfuehren


@pytest.fixture(scope="module")
def ergebnis(p00, tmp_path_factory):
    ziel = tmp_path_factory.mktemp("ml")
    return ausfuehren(p00[0], ziel, bootstrap=200), ziel


def test_ablauf_schreibt_ein_gueltiges_paket(ergebnis, p00):
    bericht, ziel = ergebnis
    paket = pk.lesen(ziel)
    assert paket.gueltig, paket.befunde
    assert paket.von == "ground-ml" and paket.manifest["next"] == "ground-twin"
    assert paket.kette()[:2] == ["ground-ml", "ground-tunnel"]
    import pandas as pd
    v = pd.read_parquet(ziel / "vorhersage.parquet")
    assert len(v) == len(p00[1]) and {"vorhersage", "konforme_menge", "anwendbar", "di"} <= set(v.columns)
    assert set(v["anwendbar"]) <= {"ja", "nein"}
    assert json.loads((ziel / "bewertung.json").read_text("utf-8"))["gewaehlt"] == bericht["gewaehlt"]


def test_bericht_traegt_die_lehren_des_vaults(ergebnis, p00):
    bericht, _ = ergebnis
    assert bericht["regeln"]["validierung"] == "leave-one-borehole-out"
    assert bericht["kette"] == ["ground-tunnel", "ground-model"] and bericht["ungeprueft"] == ["B3"]
    assert bericht["zufall_gegen_bohrung"]["schoenung"]["balanced_accuracy"] > 0          # H09
    k = bericht["konform"]
    assert k["soll"] == pytest.approx(0.8) and 0.6 <= k["abdeckung"] <= 1.0
    baender = {z["band"]: z for z in bericht["uebereinstimmung_nach_abstand"]}
    assert baender["0–5 m"]["ringe"] > 0 and baender["25–50 m"]["ringe"] > 0
    # Vorhersage gegen den wahren Boden (nur in P00 bekannt): besser als die haeufigste Klasse
    import pandas as pd
    v = pd.read_parquet(ergebnis[1] / "vorhersage.parquet")
    wahr = np.array(p00[1])
    ok = wahr != "gemischt"
    treffer = np.mean(v["vorhersage"].to_numpy()[ok] == wahr[ok])
    haeufigste = max(np.mean(wahr[ok] == k) for k in set(wahr[ok]))
    assert treffer > haeufigste


def test_ablauf_ist_wiederholbar(p00):
    a = ausfuehren(p00[0], bootstrap=100)
    b = ausfuehren(p00[0], bootstrap=100)
    assert a["bewertung"] == b["bewertung"] and a["konform"] == b["konform"]


def test_kommandozeile(p00, tmp_path, capsys):
    assert main(["paket-pruefen", str(p00[0].parent)]) == 0
    assert "ground-tunnel ← ground-model" in capsys.readouterr().out
    assert main(["woerterbuch"]) == 0 and "ground-dict@0.3" in capsys.readouterr().out
    assert main(["demo", "--ordner", str(tmp_path)]) == 0
    aus = capsys.readouterr().out
    assert "★" in aus and "H09" in aus and (tmp_path / "groundml" / "ground-package.json").is_file()


# --- Widgets in Orange -------------------------------------------------------------------------------------------------
from Orange.widgets.tests import base as orange_tests  # noqa: E402  (Modul: sonst sammelt pytest die Basisklasse)

from groundml.widgets.owgroundbewertung import OWGroundBewertung  # noqa: E402
from groundml.widgets.owgroundpaket import OWGroundPaket  # noqa: E402
from groundml.widgets.owgroundvorhersage import OWGroundVorhersage  # noqa: E402


class TestWidgets(orange_tests.WidgetTest):
    @pytest.fixture(autouse=True)
    def _paket(self, p00):
        self.manifest = p00[0]

    def setUp(self):
        self.widget = self.create_widget(OWGroundPaket)        # die allgemeinen Pruefungen von WidgetTest laufen mit

    def test_kette_paket_bewertung_vorhersage(self):
        w = self.widget
        w.oeffnen(str(self.manifest.parent))
        ref, ringe = self.get_output(w.Outputs.referenz, widget=w), self.get_output(w.Outputs.ringe, widget=w)
        assert ref is not None and ringe is not None and len(ringe) == 700
        assert "Fenster als Referenz" in w.infotext.text() and not w.Error.lesen.is_shown()

        b = self.create_widget(OWGroundBewertung)
        b.bootstrap = 100
        self.send_signal(b.Inputs.referenz, ref, widget=b)
        tabelle = self.get_output(b.Outputs.bewertung, widget=b)
        results = self.get_output(b.Outputs.ergebnisse, widget=b)
        assert tabelle is not None and len(tabelle) == 5 and results is not None
        gewaehlt = tabelle.get_column("gewaehlt")
        assert gewaehlt.sum() == 1

        from Orange.classification import LogisticRegressionLearner
        from Orange.widgets.evaluate.owconfusionmatrix import OWConfusionMatrix
        self.send_signal(b.Inputs.lerner, LogisticRegressionLearner(), 0, widget=b)
        assert len(self.get_output(b.Outputs.bewertung, widget=b)) == 4   # Mehrheit, ein Lerner, zwei Baselines
        cm = self.create_widget(OWConfusionMatrix)
        self.send_signal(cm.Inputs.evaluation_results, self.get_output(b.Outputs.ergebnisse, widget=b), widget=cm)
        assert not cm.Error.active

        v = self.create_widget(OWGroundVorhersage)
        self.send_signal(v.Inputs.referenz, ref, widget=v)
        self.send_signal(v.Inputs.ringe, ringe, widget=v)
        aus = self.get_output(v.Outputs.vorhersage, widget=v)
        assert aus is not None and len(aus) == 700
        assert {"vorhersage", "konforme_menge", "anwendbar", "wie_laengsschnitt"} <= {m.name for m in aus.domain.metas}
        ueb = self.get_output(v.Outputs.uebereinstimmung, widget=v)
        assert ueb is not None and len(ueb) == 5

    def test_falsches_paket_zeigt_fehler(self):
        w = self.widget
        w.oeffnen("/gibt/es/nicht")
        assert w.Error.lesen.is_shown() and self.get_output(w.Outputs.referenz, widget=w) is None


# --- Beispiel-Workflow -----------------------------------------------------------------------------------------------
def _kanaele(klasse, art: str) -> dict:
    gruppe = getattr(klasse, art)
    return {s.id: s.name for n in dir(gruppe) if not n.startswith("_") and hasattr(s := getattr(gruppe, n), "id")}


@pytest.mark.parametrize("ows", sorted((PAKETORDNER / "workflows").glob("*.ows")), ids=lambda p: p.name)
def test_beispiel_workflow_passt_zu_den_widgets(ows):
    """Jeder Knoten laesst sich importieren, jede Verbindung nennt Kanaele, die die Widgets wirklich haben."""
    wurzel = ET.parse(ows).getroot()
    klassen = {}
    for n in wurzel.iter("node"):
        modul, _, name = n.get("qualified_name").rpartition(".")
        klassen[n.get("id")] = getattr(importlib.import_module(modul), name)
    links = list(wurzel.iter("link"))
    assert links
    for l in links:
        quelle, ziel = klassen[l.get("source_node_id")], klassen[l.get("sink_node_id")]
        assert _kanaele(quelle, "Outputs").get(l.get("source_channel_id")) == l.get("source_channel"), l.attrib
        assert _kanaele(ziel, "Inputs").get(l.get("sink_channel_id")) == l.get("sink_channel"), l.attrib
