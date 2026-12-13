"""Sollwerte nur als Kovariate (H06) und Meldungen der Maschine als Beleg in der Abweichungspruefung (Issue #6)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from groundml import band as bd, tabellen as tb


def _fenster() -> pd.DataFrame:
    rng = np.random.default_rng(1)
    n = 12
    return pd.DataFrame({"tpi_median": rng.normal(300, 20, n), "stuetzdruck_median": rng.normal(2.5, 0.1, n),
                         "vortriebsgeschwindigkeit_soll_median": rng.normal(40, 3, n),
                         "ortsbrust_einheit": ["Sand"] * 6 + ["Ton"] * 6, "bohrung_id": [f"B{i % 4}" for i in range(n)]})


def test_sollwert_ist_nie_merkmal():
    df = _fenster()
    with pytest.raises(tb.LeckageFehler, match="Sollwert vortriebsgeschwindigkeit_soll"):
        tb.rollen(df, "bohrungsfenster", merkmale=["tpi_median", "vortriebsgeschwindigkeit_soll_median"])
    r = tb.rollen(df, "bohrungsfenster", merkmale="alle")
    assert "vortriebsgeschwindigkeit_soll_median" not in r.merkmale and "stuetzdruck_median" in r.merkmale
    zeile = next(z for z in tb.spalten_rollen(df, "bohrungsfenster") if z["spalte"] == "vortriebsgeschwindigkeit_soll_median")
    assert "Kovariate" in (zeile.get("grund") or "")


def test_sollwerte_sind_kovariaten_des_bands():
    assert bd.sollwert_spalten(_fenster()) == ["stuetzdruck_median", "vortriebsgeschwindigkeit_soll_median"]


def _pruefen(ereignisse: pd.DataFrame | None):
    ringe = pd.DataFrame({"ring": np.arange(1, 41), "se_rot_median": [10.0] * 40, "anlaufphase": ["nein"] * 40})
    ringe.loc[(ringe["ring"] >= 20) & (ringe["ring"] <= 23), "se_rot_median"] = 30.0      # vier Ringe ueber dem Band
    band = {"Sand": {"lo": 8.0, "hi": 12.0, "band": True}}
    berichte = pd.DataFrame({"ring_von": [1], "ring_bis": [40], "taetigkeit": ["vortrieb"]})
    return bd.pruefen(ringe, band, "se_rot_median", pd.Series(["Sand"] * 40), berichte_df=berichte,
                      ereignisse_df=bd.ereignisse(ereignisse))


@pytest.mark.parametrize("klasse,erwartet", [("maschine", "maschine"), ("logistik", "betrieb"),
                                             ("unklassifiziert", "geologie_moeglich")])
def test_meldung_als_beleg(klasse, erwartet):
    ev = pd.DataFrame({"ring_von": [19], "ring_bis": [19], "ereignis_klasse": [klasse], "ereignis_code": ["M101"],
                       "dauer": [3.0]})
    lauf = _pruefen(ev)["laeufe"][0]
    assert lauf["klasse"] == erwartet
    if erwartet != "geologie_moeglich":
        assert "Meldung M101" in lauf["grund"]


def test_ohne_meldungen_wie_bisher():
    assert _pruefen(None)["laeufe"][0]["klasse"] == "geologie_moeglich"
    weit = pd.DataFrame({"ring_von": [5], "ring_bis": [5], "ereignis_klasse": ["maschine"]})
    assert _pruefen(weit)["laeufe"][0]["klasse"] == "geologie_moeglich"          # ausserhalb ±2 Ringe
