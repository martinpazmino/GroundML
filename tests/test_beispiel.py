"""Der Beispielvortrieb der Ground Family (docs/07, ML20): das Paket von GroundTunnel ist gueltig und vollstaendig,
die Seite laedt es, und ein Lauf bringt jede erfundene Ursache an ihren Platz (GroundTunnel docs/08)."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from groundml import paket as pk
from groundml.arbeitsplatz import BEISPIEL, BEISPIEL_ORDNER, Arbeitsplatz
from groundml.lernen import ausfuehren
from groundml.server import app_bauen

# Ereignisse des Beispielvortriebs (GroundTunnel groundtunnel/beispiel.py): Verschleiss vor dem Werkzeugwechsel an
# Ring 337, Druckstufe des Bedieners ab Ring 580, Sandlinse um die Ringe 790–815, Anlaufphase 60 Ringe
VERSCHLEISS, DRUCKSTUFE, LINSE, ANLAUF = 333, 583, 800, 45


@pytest.fixture(scope="module")
def bericht(tmp_path_factory):
    ziel = tmp_path_factory.mktemp("bsp")
    return ausfuehren(BEISPIEL_ORDNER, ziel, bootstrap=200), ziel


def test_paket_gueltig_mit_kette_und_schichtberichten():
    p = pk.lesen(BEISPIEL_ORDNER)
    assert p.gueltig, p.befunde
    assert p.manifest["project"] == BEISPIEL and p.kette() == ["ground-tunnel", "ground-model"]
    assert {"ringtabelle", "bohrungsfenster", "schichtberichte"} <= {f.get("thema") for f in p.manifest["files"]}
    herkunft = p.herkunft("ground-model")
    assert [k for k, v in herkunft["bohrungen"].items() if not v["geprueft"]] == ["BK 7"]


def test_lauf_bringt_jede_ursache_an_ihren_platz(bericht):
    b, ziel = bericht
    assert b["hinweise"] == [], b["hinweise"]                  # vollstaendig (GroundTunnel GT45): nichts bleibt offen
    assert b["fenster"] == 13 and b["gewaehlt"] and b["zusammensetzung"]["gewaehlt"]
    werte = {z["modell"]: z["balanced_accuracy"] for z in b["bewertung"]}
    assert werte[b["gewaehlt"]] > werte["Baseline: Längsschnitt ohne diese Bohrung"]
    laeufe = b["band"]["laeufe"]

    def klasse(ring):
        return next((l["klasse"], l["grund"]) for l in laeufe if l["von"] <= ring <= l["bis"])
    assert klasse(VERSCHLEISS)[0] == "maschine" and "Werkzeugwechsel" in klasse(VERSCHLEISS)[1]
    assert klasse(DRUCKSTUFE)[0] == "betrieb" and "Stützdruck" in klasse(DRUCKSTUFE)[1]
    assert klasse(LINSE)[0] == "geologie_moeglich"
    assert klasse(ANLAUF)[0] == "betrieb" and "Anlaufphase" in klasse(ANLAUF)[1]
    assert b["band"]["zusammenfassung"]["berichte"] and b["band"]["zusammenfassung"]["abdeckung_berichte"] == 1
    v = pd.read_parquet(ziel / "vorhersage.parquet")
    assert len(v) == 900 and set(v["band_flag"]) <= {"ja", "nein", "kein Band"}


def test_auffaellig_ist_noch_nicht_belegt(bericht):
    """ML32: Im Geschiebemergel liegen 30 % ausserhalb, das Intervall reicht aber unter 20 %: offen, keine Warnung. Die
    Anlaufphase (60 Ringe) zaehlt nicht mit, und der Laengsschnitt nennt nur Einheiten, die an Bohrungen vorkommen."""
    b = bericht[0]
    z = b["band"]["zusammenfassung"]
    alle = z["gegen_soll"][0]
    gm = next(s for s in z["gegen_soll"] if s["klasse"] == "Geschiebemergel")
    assert gm["anteil"] > 0.2 > gm["ki95"][0] and alle["anteil"] < 0.2 and alle["ringe"] == z["ringe_mit_band"] - 60
    assert z["urteil"]["stand"] == "offen" and z["urteil"]["gestuetzt"] is False
    assert b["zuordnung"] == {"einheiten": {}, "ohne_klasse": {}}


def test_anteile_in_prozent_werden_bruchteile(bericht):
    z = bericht[0]["zusammensetzung"]
    assert z is not None and all(0 <= r["mae"] <= 1 for r in z["bewertung"])
    assert z["huerde_mae"] < 0.5                    # in Prozent gelesen waere der Fehler um 30


def test_seite_laedt_das_beispiel(tmp_path):
    ap = Arbeitsplatz(tmp_path / "arbeit")
    c = TestClient(app_bauen(ap.wurzel))
    assert c.get("/api/info").json()["beispiel"]["kennung"] == BEISPIEL
    p = c.post("/api/paket/beispiel").json()
    assert p["id"] == BEISPIEL and p["gueltig"]
    assert c.post("/api/paket/beispiel").json()["id"] == BEISPIEL           # bleibt, wie es ist
    assert [x["id"] for x in c.get("/api/pakete").json()] == [BEISPIEL]
    a = c.get(f"/api/paket/{BEISPIEL}").json()
    assert sum(1 for f in a["fenster"] if f["referenz"]) == 13
    json.dumps(a)
    assert np.isfinite(a["ringe"]["station_von"])


def test_kaputte_kopie_wird_ersetzt_und_zeilenenden_werden_genannt(tmp_path, monkeypatch):
    """Eine ungueltige Kopie im Arbeitsplatz (unter Windows von Git umgewandelte Zeilenenden) wird beim Laden ersetzt;
    ist das Paket im Repository selbst so, nennt der Fehler die Ursache und den Ausweg."""
    import shutil

    from groundml import arbeitsplatz as apl
    from groundml.arbeitsplatz import ArbeitsplatzFehler
    ap = Arbeitsplatz(tmp_path / "arbeit")
    ap.paket_beispiel()
    kaputt = ap._paketordner(BEISPIEL) / "inhalt" / "bericht.json"
    kaputt.write_bytes(kaputt.read_bytes().replace(b"\n", b"\r\n"))
    assert not ap.paket(BEISPIEL).gueltig
    assert ap.paket_beispiel()["gueltig"] and ap.paket(BEISPIEL).gueltig
    kopie = tmp_path / "repo"
    shutil.copytree(BEISPIEL_ORDNER, kopie)
    (kopie / "bericht.json").write_bytes((kopie / "bericht.json").read_bytes().replace(b"\n", b"\r\n"))
    monkeypatch.setattr(apl, "BEISPIEL_ORDNER", kopie)
    with pytest.raises(ArbeitsplatzFehler, match="sha256 stimmt nicht.*core.autocrlf"):
        Arbeitsplatz(tmp_path / "neu").paket_beispiel()


def test_stillstaende_nahe_den_uebergaengen(bericht):
    """Z5 (ML24): im Beispielvortrieb hat der Stillstand der Schichtberichte mindestens 10 Ringe, also den Test
    (D9.2 A); die anderen Arten bleiben Faelle (D9.2 C). Jeder Ring steht in einem Bericht (GroundTunnel GT45)."""
    b, ziel = bericht
    s = b["stillstaende"]
    assert s["uebergaenge"] > 0 and s["ringe_nahe"] > 0 and s["faelle"]
    a = s["arten"]["taetigkeit_dauer[stillstand]"]
    assert a["auswertung"] != "beschreibend" and "test" in a
    assert all(x["auswertung"] == "beschreibend" for k, x in s["arten"].items() if k != "taetigkeit_dauer[stillstand]")
    assert all(x["nicht_berichtet"] == 0 for x in s["arten"].values())
    assert a["vergleich"]["nahe"]["ringe"] + a["vergleich"]["homogen"]["ringe"] == a["berichtet"]
    assert any(f["art"] == "taetigkeit_dauer[werkzeugwechsel]" and f["ring"] in (337, "337") for f in s["faelle"])
    v = pd.read_parquet(ziel / "vorhersage.parquet")
    assert "uebergang_abstand_ringe" in v and (v["uebergang_abstand_ringe"] == 0).sum() == 2 * s["uebergaenge"]
