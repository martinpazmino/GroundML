"""Die echte Uebergabe GroundTunnel → GroundML (docs/04 §2): GroundTunnel rechnet P00 mit dem Paket aus GroundModel
und schreibt sein Paket fuer GroundML; GroundML liest es, bewertet und schreibt sein Paket. Laeuft nur, wenn GroundTunnel
mit seinen Abhaengigkeiten da ist (sonst uebersprungen; P00 von GroundML deckt denselben Weg ab)."""
from __future__ import annotations

import json
import sys

import pytest

from groundml import lernen
from groundml import paket as pk
from tests.groundtunnel import groundtunnel_ordner


@pytest.fixture(scope="module")
def gt_paket(tmp_path_factory):
    ordner = groundtunnel_ordner()
    if ordner is None:
        pytest.skip("GroundTunnel liegt nicht neben GroundML")
    if str(ordner) not in sys.path:
        sys.path.insert(0, str(ordner))
    try:
        import ifcopenshell  # noqa: F401  (GroundTunnel schreibt in der Auswertung das Modell als IFC)
        from groundtunnel import ablauf, p00, paket_ml
        from groundtunnel import projekt as pj
        from groundtunnel.arbeitsplatz import Arbeitsplatz
        from groundtunnel.demo import vorschlag_uebernehmen
        from groundtunnel.woerterbuch import standard
    except ImportError as e:
        pytest.skip(f"GroundTunnel ohne seine Abhaengigkeiten: {e}")
    basis = tmp_path_factory.mktemp("gt")
    w = standard()
    ap = Arbeitsplatz(basis / "arbeit", w)
    pj.speichern(ap.wurzel, pj.pruefen(p00.PROJEKT, p00.AUSWERTUNG, w), w)
    for thema, (name, daten) in p00.dateien().items():
        if thema not in ("bohrungen", "bohrprofile", "sondierungen"):
            vorschlag_uebernehmen(ap, thema, name, p00.tbm_csv(je_ring=4) if thema == "tbm_sensoren" else daten)
    # das Paket aus GroundModel (B2 ungeprueft) so, wie die Seite es mit ?pkg= uebergibt: als ZIP
    import io
    import zipfile
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for pfad, daten in p00.groundmodel_paket().items():
            z.writestr(pfad, daten)
    pr = ap.paket_uebernehmen("groundmodel.zip", puffer.getvalue())
    assert pr["gueltig"], pr["befunde"]
    ablauf.paket_themen_uebernehmen(ap, pr)
    ablauf.auswerten(ap)
    return paket_ml.schreiben(ap, basis / "fuer_ml")


def test_groundml_liest_das_paket_von_groundtunnel(gt_paket):
    p = pk.lesen(gt_paket["ziel"])
    assert p.gueltig, p.befunde
    assert p.kette() == ["ground-tunnel", "ground-model"]
    herkunft = p.herkunft("ground-model")
    assert herkunft["bohrungen"]["B2"]["geprueft"] is False
    sb = p.tabelle("schichtberichte")                    # GroundTunnel GT26: nur Zeit, Ring, Station, Taetigkeit
    assert sb is not None and {"ring_von", "ring_bis", "taetigkeit"} <= set(sb.columns)
    assert not {"schicht", "bemerkung", "stillstandsgrund", "geologie_beobachtet"} & set(sb.columns)


def test_groundml_lernt_und_gibt_weiter(gt_paket, tmp_path):
    b = lernen.ausfuehren(gt_paket["ziel"], tmp_path / "ml", bootstrap=100)
    assert b["kette"] == ["ground-tunnel", "ground-model"] and b["fenster"] >= 3
    # ungepruefte Bohrung bleibt drin und ist genannt (ML9), sofern ihr Fenster gueltig ist
    assert set(b["ungeprueft"]) <= {"B2"}
    assert not any("Wörterbuch" in h for h in b["hinweise"]), b["hinweise"]       # Vertrag 0.4: jede Spalte bekannt
    modelle = {z["modell"]: z for z in b["bewertung"]}
    assert "Baseline: Längsschnitt ohne diese Bohrung" in modelle
    assert modelle["Längsschnitt wie gezeichnet (nicht unabhängig)"]["huerde"] is False
    z = b["band"]["zusammenfassung"]                      # M5 mit den echten Schichtberichten von GroundTunnel
    assert z["berichte"] and z["abdeckung_berichte"] > 0.9 and sum(z["je_klasse"].values()) == z["ausserhalb"]
    m = json.loads((tmp_path / "ml" / pk.MANIFEST).read_text(encoding="utf-8"))
    assert (m["from"], m["next"]) == ("ground-ml", "ground-twin")
    assert pk.lesen(tmp_path / "ml").kette() == ["ground-ml", "ground-tunnel", "ground-model"]
