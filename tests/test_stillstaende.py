"""Nebenanalyse Z5 (ML24): Stillstaende je Ring nahe den Uebergaengen, auf einer erfundenen Ringtabelle (nie
Projektdaten, ML7)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from groundml import datenlage as dl
from groundml import stillstaende as st


def ringtabelle(n_nahe: int = 12, n_wartung: int = 3) -> pd.DataFrame:
    """200 Ringe, Einheit wechselt an den Ringen 51, 101 und 151; Stillstaende an den Grenzen, Wartung in der Zone."""
    ring = np.arange(1, 201)
    einheit = np.select([ring <= 50, ring <= 100, ring <= 150], ["Sand", "Ton", "Sand"], "Mergel")
    still = np.zeros(200)
    grenzen = [50, 51, 100, 101, 150, 151, 49, 52, 99, 102, 149, 152, 48, 53]
    still[[g - 1 for g in grenzen[:n_nahe]]] = 60.0
    wartung = np.zeros(200)
    wartung[[24, 74, 124][:n_wartung]] = 120.0
    deckung = np.where(ring > 190, "nein", "ja")
    still[ring > 190] = np.nan
    wartung[ring > 190] = np.nan
    return pd.DataFrame({"ring": ring, "station_schneidrad": 1000 + 1.5 * ring, "ortsbrust_einheit": einheit,
                         "schichtbericht_deckung": deckung, "taetigkeit_dauer[stillstand]": still,
                         "taetigkeit_dauer[wartung]": wartung, "ereignis_dauer[maschine]": np.zeros(200)})


def test_uebergaenge_abstand_in_ringen():
    abstand, wechsel = st.uebergaenge(["A", "A", "A", "B", "B", None, "B", "C"])
    assert [w["position"] for w in wechsel] == [3, 7] and wechsel[0]["von"] == "A"
    assert abstand[2] == 0 and abstand[3] == 0 and abstand[0] == 2 and np.isnan(abstand[5]) and abstand[6] == 0


def test_haeufung_an_grenzen_wird_getestet_ab_zehn_ringen():
    b, spalten = st.auswerten(ringtabelle())
    a = b["arten"]["taetigkeit_dauer[stillstand]"]
    assert a["ringe_mit"] == 12 >= dl.MIN_EREIGNISSE_TEST and a["auswertung"] == "Test"
    assert a["vergleich"]["nahe"]["ringe_mit"] == 12 and a["vergleich"]["homogen"]["ringe_mit"] == 0
    assert a["test"]["p"] < 0.05 and a["test"]["verschiebungen"] == 199
    assert a["test_empfindlichkeit"]["p"] is not None
    assert len(spalten["uebergang_abstand_ringe"]) == 200


def test_unter_zehn_ringen_nur_faelle_und_nicht_berichtet_ist_nie_null():
    b, _ = st.auswerten(ringtabelle())
    w = b["arten"]["taetigkeit_dauer[wartung]"]
    assert w["auswertung"] == "beschreibend" and "test" not in w and w["ringe_mit"] == 3
    assert w["nicht_berichtet"] == 10 and w["berichtet"] == 190
    # ohne Deckung zaehlt auch eine 0 nicht als berichtet
    r = ringtabelle()
    r.loc[r["ring"] > 190, "taetigkeit_dauer[wartung]"] = 0.0
    assert st.auswerten(r)[0]["arten"]["taetigkeit_dauer[wartung]"]["berichtet"] == 190
    # Ereignisse haben keine Deckung: Werte zaehlen, NaN nicht
    assert b["arten"]["ereignis_dauer[maschine]"]["berichtet"] == 200
    faelle = [f for f in b["faelle"] if f["art"] == "taetigkeit_dauer[wartung]"]
    assert len(faelle) == 3 and not any(f["nahe"] for f in faelle) and faelle[0]["uebergang"] == "Sand → Ton"


def test_kein_test_ohne_uebergang_und_ohne_spalten():
    r = ringtabelle()
    r["ortsbrust_einheit"] = "Sand"
    b, _ = st.auswerten(r)
    assert b["uebergaenge"] == 0 and b["arten"]["taetigkeit_dauer[stillstand]"]["auswertung"] == "beschreibend"
    assert b["hinweise"]
    b, spalten = st.auswerten(r[["ring", "ortsbrust_einheit"]])
    assert b["arten"] == {} and b["hinweis"] and spalten == {}


def test_reihenfolge_der_eingabe_bleibt():
    r = ringtabelle().sample(frac=1.0, random_state=0)
    _, spalten = st.auswerten(r)
    erwartet = st.uebergaenge(ringtabelle()["ortsbrust_einheit"])[0]
    assert np.array_equal(spalten["uebergang_abstand_ringe"], erwartet[r["ring"].to_numpy() - 1])


def test_kurzfassung():
    b, _ = st.auswerten(ringtabelle())
    z = st.text(b)
    assert z[0].startswith("Z5 Stillstände: 3 Übergänge") and any("p = " in x for x in z)
    assert any("(beschreibend)" in x for x in z)
    assert st.text({"arten": {}, "hinweis": "x"}) == ["Z5 Stillstände: x"]


def test_advance_report_deckt_und_ist_eine_art():
    """GT42: ohne Schichtberichte kommt der Stillstand je Ring aus dem Advance Report; gedeckt ist ein Ring mit
    Schichtbericht oder Advance Report, ohne beides «nicht berichtet»."""
    r = ringtabelle().drop(columns=["taetigkeit_dauer[wartung]"])
    r["schichtbericht_deckung"] = "nein"
    r["maschinenbericht_deckung"] = np.where(r["ring"] > 180, "nein", "ja")
    masch = np.zeros(200)
    masch[[49, 50, 99]] = 45.0
    masch[r["ring"].to_numpy() > 180] = np.nan
    r["maschinenbericht_stillstand"] = masch
    b, _ = st.auswerten(r)
    m = b["arten"]["maschinenbericht_stillstand"]
    assert m["berichtet"] == 180 and m["nicht_berichtet"] == 20 and m["ringe_mit"] == 3
    assert m["auswertung"] == "beschreibend" and m["vergleich"]["nahe"]["ringe_mit"] == 3
    # Taetigkeiten zaehlen jetzt ueber den Advance Report als gedeckt (Werte bis Ring 190, Deckung bis 180)
    assert b["arten"]["taetigkeit_dauer[stillstand]"]["berichtet"] == 180
    assert b["bericht_deckung"] == 0.9 and b["schichtbericht_deckung"] == 0.0
    # ein Wert ohne jede Deckung zaehlt nie, auch keine 0
    r.loc[r["ring"] > 180, "maschinenbericht_stillstand"] = 0.0
    assert st.auswerten(r)[0]["arten"]["maschinenbericht_stillstand"]["berichtet"] == 180
    # aeltere Pakete ohne die neuen Spalten: wie bisher
    alt = st.auswerten(ringtabelle())[0]
    assert "maschinenbericht_stillstand" not in alt["arten"] and "maschinenbericht_deckung" not in alt



class _Paket:
    """Nur was datenlage.analysieren liest: eine Ringtabelle, sonst nichts."""
    def __init__(self, ringe):
        self.ringe, self.manifest = ringe, {"project": "p00", "files": []}

    def tabelle(self, thema):
        return self.ringe if thema == "ringtabelle" else None

    def kette(self):
        return ["ground-tunnel"]


def test_datenlage_zaehlt_die_deckung_durch_berichte():
    r = ringtabelle()
    r["schichtbericht_deckung"] = "nein"                    # ohne jede Deckung: nur Ereignisse zaehlen
    b = dl.analysieren(_Paket(r))["belege"]
    assert b["bericht_deckung"] == 0 and b["ringe_mit_stillstand"] == 0
    r["maschinenbericht_deckung"] = "ja"
    r["maschinenbericht_stillstand"] = 0.0
    b = dl.analysieren(_Paket(r))["belege"]
    assert b["bericht_deckung"] == 1 and "maschinenbericht_stillstand" in b["stillstand_spalten"]
    assert b["ringe_mit_stillstand"] == 15                  # 12 an den Grenzen und 3 Wartungen (bis Ring 190)
    e = {a["id"]: a for a in dl.empfehlen({**dl.analysieren(_Paket(r)), "fenster": {}})["ablaeufe"]}
    assert e["z5_stillstaende"]["status"] == dl.MOEGLICH


def _mit_ereignissen(gedeckt) -> pd.DataFrame:
    """Ereignisse wie GroundTunnel GT46 sie schreibt: nur Ringe in einem Berichtszeitraum gedeckt, dort Minuten (auch 0),
    sonst leer. Haeufung an den Grenzen, damit ein falsches 0 ausserhalb einen Unterschied vortaeuschen koennte."""
    r = ringtabelle()
    gedeckt = np.asarray(gedeckt, dtype=bool)
    ev = np.full(200, 0.0)
    ev[[49, 50, 99, 100, 149, 150]] = 30.0
    ev[[19, 29, 129]] = 10.0
    r["ereignis_deckung"] = np.where(gedeckt, "ja", "nein")
    r["ereignis_dauer[maschine]"] = np.where(gedeckt, ev, np.nan)
    return r


def test_ereignisse_nur_gedeckte_ringe_zaehlen():
    """ML28: Berichte decken nur einen Teil der Ringe (hier 1–100). Ringe ausserhalb zaehlen weder nahe noch homogen;
    auch eine 0 dort (altes Paket) zaehlt nicht."""
    ring = np.arange(1, 201)
    r = _mit_ereignissen(ring <= 100)
    b, _ = st.auswerten(r)
    a = b["arten"]["ereignis_dauer[maschine]"]
    assert a["berichtet"] == 100 and a["nicht_berichtet"] == 100 and a["auswertung"] != st.NICHT_PRUEFBAR
    v = a["vergleich"]
    assert v["nahe"]["ringe"] == 15 and v["nahe"]["ringe_mit"] == 3        # Ringe 46–55 und 96–100
    assert v["homogen"]["ringe"] == 85 and v["homogen"]["ringe_mit"] == 2
    assert b["ereignis_deckung"] == 0.5 and b["deckung_nahe"]["ereignis"] == 15 / 30
    r.loc[ring > 100, "ereignis_dauer[maschine]"] = 0.0                     # ungedeckt als 0: zaehlt trotzdem nicht
    assert st.auswerten(r)[0]["arten"]["ereignis_dauer[maschine]"]["berichtet"] == 100
    lage = dl.analysieren(_Paket(_mit_ereignissen(ring <= 100)))["belege"]
    assert lage["ereignis_deckung"] == 0.5 and lage["deckung_nahe"]["ereignis"] == 0.5
    assert lage["z5_arten"]["ereignis_dauer[maschine]"]["pruefbar"]
    e = {x["id"]: x for x in dl.empfehlen({**dl.analysieren(_Paket(_mit_ereignissen(ring <= 100))),
                                           "fenster": {}})["ablaeufe"]}
    assert any("Ereignisberichte decken 50% der Ringe, 50% nahe Grenzen" in g for g in e["z5_stillstaende"]["gruende"])


def test_ohne_ereignisdeckung_nahe_grenzen_nicht_pruefbar():
    """ML28: kein Ring nahe einem Uebergang ist von einem Ereignisbericht gedeckt → nicht pruefbar: kein p, keine
    Werte nahe (leer statt 0), in lernen und analyse gemeldet."""
    ring = np.arange(1, 201)
    r = _mit_ereignissen((ring >= 10) & (ring <= 40))
    b, _ = st.auswerten(r)
    a = b["arten"]["ereignis_dauer[maschine]"]
    assert a["auswertung"] == st.NICHT_PRUEFBAR and a["grund"] == "keine Ereignisdeckung nahe Grenzen"
    assert "test" not in a and a["berichtet"] == 31
    assert a["vergleich"]["nahe"] == {"ringe": 0, "ringe_mit": None, "je_100_ringe": None, "minuten": None,
                                      "minuten_je_ring": None}
    assert a["vergleich"]["verhaeltnis"] is None and b["deckung_nahe"]["ereignis"] == 0
    assert "Stillstände aus Ereignissen: nicht prüfbar (keine Ereignisdeckung nahe Grenzen)" in b["hinweise"]
    assert any("ereignis_dauer[maschine]: nicht prüfbar (keine Ereignisdeckung nahe Grenzen)" in z for z in st.text(b))
    # die Taetigkeiten bleiben pruefbar
    assert b["arten"]["taetigkeit_dauer[stillstand]"]["auswertung"] == "Test"
    lage = dl.analysieren(_Paket(r))
    assert not lage["belege"]["z5_arten"]["ereignis_dauer[maschine]"]["pruefbar"]
    z5 = {x["id"]: x for x in dl.empfehlen({**lage, "fenster": {}})["ablaeufe"]}["z5_stillstaende"]
    assert "Ereignisse: nicht prüfbar (keine Ereignisdeckung nahe Grenzen)" in z5["gruende"]
    assert any("Ereignisberichte decken 16% der Ringe, 0% nahe Grenzen" in g for g in z5["gruende"])
    assert z5["status"] == dl.MOEGLICH                       # wegen der Taetigkeiten
    # nur Ereignisse, und keiner nahe gedeckt: Z5 nicht moeglich
    nur = r.drop(columns=["taetigkeit_dauer[stillstand]", "taetigkeit_dauer[wartung]"])
    z5 = {x["id"]: x for x in dl.empfehlen({**dl.analysieren(_Paket(nur)), "fenster": {}})["ablaeufe"]}["z5_stillstaende"]
    assert z5["status"] == dl.NICHT and z5["fehlt"]
