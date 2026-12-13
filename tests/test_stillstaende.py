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
