"""Erster Schritt (ML23): Datenlage des Pakets und empfohlene Ablaeufe des Vorgehensplans, auf P00 und dem Beispiel."""
import copy
import json
from pathlib import Path

import pytest

from groundml import datenlage as dl
from groundml import paket as pk

BEISPIEL = Path(__file__).parents[1] / "beispiel" / "paket"


def stand(bericht, id_):
    return next(a for a in bericht["empfehlung"]["ablaeufe"] if a["id"] == id_)


@pytest.fixture(scope="module")
def beispiel():
    p = pk.lesen(BEISPIEL)
    if not p.gueltig:
        pytest.skip("Beispielpaket mit umgewandelten Zeilenenden (Windows)")
    return p


def test_p00_alle_ablaeufe_mit_grund_und_json(p00_paket):
    b = dl.pruefen(p00_paket)
    json.dumps(b)
    assert b["ringe"]["anzahl"] > 0 and b["merkmale"]["standard"]
    ids = [a["id"] for a in b["empfehlung"]["ablaeufe"]]
    assert ids == ["rq1_fenster", "rq1_zonen", "rq2_lobo", "unsicherer_teil", "rq3_band", "h06_sollwerte",
                   "zusammensetzung", "z5_stillstaende"]
    for a in b["empfehlung"]["ablaeufe"]:
        assert a["status"] in (dl.MOEGLICH, dl.EINGESCHRAENKT, dl.NICHT) and a["gruende"]
        assert a["vorgehensplan"].startswith("Phase") and a["frage"]
        if a["status"] == dl.NICHT:
            assert a["fehlt"]                                   # nie nur "geht nicht" ohne zu sagen, was fehlt
    assert b["empfehlung"]["lernen_moeglich"] and stand(b, "rq2_lobo")["status"] != dl.NICHT


def test_beispiel_traegt_jeden_ablauf(beispiel):
    """Der Beispielvortrieb ist vollstaendig (GroundTunnel GT45): jeder Ablauf moeglich, kein Hinweis."""
    b = dl.pruefen(beispiel)
    e = b["empfehlung"]
    assert [a["id"] for a in e["ablaeufe"] if a["status"] != dl.MOEGLICH] == [], e["ablaeufe"]
    assert e["hinweise"] == [] and e["lernen_moeglich"]
    assert all(v["fenster"] >= dl.GUT_FENSTER_KLASSE for v in b["fenster"]["5"]["klassen"].values())
    assert b["ringe"]["mit_maschinendaten"] == b["ringe"]["anzahl"] and b["belege"]["bericht_deckung"] == 1


def test_zu_schmales_fenster_schlaegt_eine_andere_halbbreite_vor(beispiel):
    b = dl.pruefen(beispiel, halbbreite=2.0)
    e = b["empfehlung"]
    assert not e["lernen_moeglich"] and e["halbbreite_vorschlag"] == 5.0
    assert stand(b, "rq2_lobo")["status"] == dl.NICHT and stand(b, "rq3_band")["status"] == dl.NICHT
    assert any("±5 m schon" in h for h in e["hinweise"])


def test_ohne_belege_und_ohne_sollwerte(p00_paket):
    lage = dl.analysieren(p00_paket)
    ohne = copy.deepcopy(lage)
    ohne["belege"].update(schichtberichte=0, ereignisse=0, ereignis_klassen={}, stillstand_spalten=[],
                          ringe_mit_stillstand=0)
    ohne["merkmale"]["sollwerte"] = []
    e = {a["id"]: a for a in dl.empfehlen(ohne)["ablaeufe"]}
    assert e["rq3_band"]["status"] == dl.EINGESCHRAENKT and any("nicht prüfbar" in g for g in e["rq3_band"]["gruende"])
    assert e["h06_sollwerte"]["status"] == dl.NICHT and e["z5_stillstaende"]["status"] == dl.NICHT


def test_lernen_beginnt_mit_der_datenlage_und_bricht_ohne_rq2_ab(beispiel):
    from groundml.lernen import SCHRITTE, ausfuehren
    assert SCHRITTE[:3] == ("paket", "datenlage", "referenz")
    with pytest.raises(pk.PaketFehler, match="groundml analyse"):
        ausfuehren(BEISPIEL, halbbreite=2.0, bootstrap=50)


def test_kommandozeile(beispiel, capsys):
    from groundml.__main__ import main
    assert main(["analyse", str(BEISPIEL)]) == 0
    out = capsys.readouterr().out
    assert "Empfohlene Abläufe" in out and "leave-one-borehole-out" in out
    assert main(["analyse", str(BEISPIEL), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["profil"] == dl.PROFIL
