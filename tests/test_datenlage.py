"""Erster Schritt (ML23): Datenlage des Pakets und empfohlene Ablaeufe des Vorgehensplans, auf P00 und dem Beispiel."""
import copy
import json
from pathlib import Path

import pandas as pd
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


def kriterium(stufe, anfang):
    return next(x for x in stufe["kriterien"] if x["was"].startswith(anfang))


def test_datenstufe_des_beispiels(beispiel):
    """Alles fuer Stufe 2 da, nur die Abtastung nicht (20 Datensaetze je Ring): also Stufe 1, und die Ablaeufe bleiben (ML35)."""
    b = dl.pruefen(beispiel)
    st = b["stufe"]
    assert st["stufe"] == 1 and [x["was"] for x in st["kriterien"] if x["stufe"] == 2 and not x["erfuellt"]] == [
        "Abtastung der Maschinendaten"]
    assert kriterium(st, "Abtastung")["hier"] == "etwa 150 s" and kriterium(st, "Bohrungen")["hier"] == "15"
    assert "Datenstufe 1 von 3" in dl.text(b) and "für Stufe 2 fehlt oder ist offen: Abtastung" in dl.text(b)


@pytest.mark.parametrize("aendern, stufe, offen", [
    (lambda r, f: r.assign(datensaetze_vortrieb=286), 2, None),                          # 47,5 min / 285 = 10 s
    (lambda r, f: r.assign(datensaetze_vortrieb=2851), 2, "Rohdaten"),                   # 1 s: Stufe 3 bleibt offen
    (lambda r, f: r.assign(datensaetze_vortrieb=286, stuetzdruck_median=None), 1, "Drehmoment"),
    (lambda r, f: r.drop(columns=["vortrieb_beginn"]), 1, "Abtastung"),
    (lambda r, f: r.drop(columns=["station_ring", "station_schneidrad"]), 0, "Station")])
def test_datenstufe_nach_dem_was_fehlt(beispiel, aendern, stufe, offen):
    r, f = beispiel.tabelle("ringtabelle"), beispiel.tabelle("bohrungsfenster")
    neu = aendern(r.assign(vortrieb_ende=r["vortrieb_beginn"] + pd.Timedelta(minutes=47.5)), f)
    lage = dl.analysieren(beispiel)
    lage["ringe"] = {**lage["ringe"], "station": "station_ring" in neu}
    st = dl.datenstufe(lage, neu, f)
    assert st["stufe"] == stufe and st["stufe"] < 3
    if offen == "Rohdaten":
        assert kriterium(st, "Rohdaten")["erfuellt"] is None and kriterium(st, "Dichte")["erfuellt"] is None
    elif offen:
        assert not kriterium(st, offen)["erfuellt"]


def test_abtastung_ueberschaetzt_nur_bei_pausen(beispiel):
    """Eine lange Pause in vielen Ringen macht die Daten nicht gröber."""
    r = beispiel.tabelle("ringtabelle")
    r = r.assign(datensaetze_vortrieb=286, vortrieb_ende=r["vortrieb_beginn"] + pd.Timedelta(minutes=47.5))
    pause = r.index[: int(len(r) * 0.8)]
    r.loc[pause, "vortrieb_ende"] += pd.Timedelta(hours=3)
    assert dl._abtastung(r) == 10.0


def test_anteil_knapp_darunter_steht_nicht_als_erfuellt():
    assert dl._prozent(0.896) == "89 %" and dl._prozent(0.9) == "90 %" and dl._prozent(1.0) == "100 %"


def test_datenstufe_ohne_ringe():
    lage = {"ringe": {"anzahl": 0}, "fenster": {}, "belege": {"bericht_deckung": None}}
    st = dl.datenstufe(lage, None, None)
    assert st["stufe"] == 0 and all(not x["erfuellt"] for x in st["kriterien"])
