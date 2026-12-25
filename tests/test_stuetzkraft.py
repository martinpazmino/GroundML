"""Vorschubkraft und FPI ohne Stuetzkraft (ML36, docs/02 §15): die Rechnung, der Vorrang vor dem rohen FPI, und wann
nicht gerechnet wird. Nur synthetische Daten."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from groundml import datenlage as dl
from groundml import kennwerte as kw
from groundml import paket as pk
from groundml import stuetzkraft as sk
from groundml import tabellen as tb
from groundml.arbeitsplatz import BEISPIEL_ORDNER

A = 50.0                                             # m²


def _ringe(n: int = 120, *, druck=None, rest=None, pen=None, seed: int = 0) -> pd.DataFrame:
    """Ringe, deren Vorschubkraft genau Stuetzdruck · Flaeche + Rest ist."""
    rng = np.random.default_rng(seed)
    druck = rng.uniform(2, 4, n) if druck is None else np.asarray(druck, float)
    rest = rng.uniform(2000, 4000, n) if rest is None else np.asarray(rest, float)
    pen = rng.uniform(10, 20, n) if pen is None else np.asarray(pen, float)
    kraft = druck * A * 100 + rest
    tpi = rng.uniform(100, 200, n)
    return pd.DataFrame({"ring": np.arange(1, n + 1), "anlaufphase": "nein", "datensaetze_vortrieb": 60,
                         "penetration_median": pen, "vorschubkraft_median": kraft, "fpi_median": kraft / pen,
                         "tpi_median": tpi, "se_rot_median": 2 * math.pi * tpi / A, "stuetzdruck_median": druck,
                         "_rest": rest})


def _fenster(je: int, klassen: list[str]) -> pd.DataFrame:
    return pd.DataFrame({"fenster_id": [f"F{i}" for i in range(len(klassen))], tb.KLASSE: klassen,
                         "ringe": [", ".join(str(r) for r in range(i * je + 1, (i + 1) * je + 1))
                                   for i in range(len(klassen))]})


def test_rest_der_kraft_kommt_genau_heraus():
    r = _ringe()
    neu, f, info = sk.ergaenzen(r, _fenster(5, ["Sand"] * 24))
    assert info["moeglich"] and info["flaeche_m2"] == pytest.approx(A) and info["druck"] == "stuetzdruck_median"
    np.testing.assert_allclose(neu[sk.KRAFT_OHNE], r["_rest"])
    np.testing.assert_allclose(neu[sk.FPI_OHNE], r["_rest"] / r["penetration_median"])
    assert info["anteil"] == pytest.approx(float((r["stuetzdruck_median"] * A * 100 / r["vorschubkraft_median"]).median()))
    assert f[sk.KRAFT_OHNE].iloc[0] == pytest.approx(r["_rest"].iloc[:5].median())
    assert sk.FPI_OHNE not in r.columns                             # die gelesene Tabelle bleibt, wie sie war


def test_firste_vor_sensor_und_mittel_einzelner_sensoren():
    r = _ringe()
    assert sk.druck(r.assign(stuetzdruck_firste_median=1.0))[1] == "stuetzdruck_firste_median"
    s = r.drop(columns="stuetzdruck_median").assign(**{"stuetzdruck_median[oben]": 2.0, "stuetzdruck_median[unten]": 3.0})
    p, woher = sk.druck(s)
    assert (p == 2.5).all() and woher == "stuetzdruck_median[…]"


def test_nur_der_druck_unterscheidet_die_klassen():
    """Zwei Klassen in verschiedener Tiefe mit demselben Widerstand: roh trennen Kraft und FPI ganz, ohne Stuetzkraft
    nicht. Ist der Boden in der Tiefe leichter zu loesen, dreht das Vorzeichen."""
    rng = np.random.default_rng(1)
    n, je = 12, 5
    tief = np.repeat([k == "Ton" for k in ["Sand", "Ton"] * (n // 2)], je)
    druck, pen = np.where(tief, 4.0, 2.5) + rng.normal(0, 0.05, n * je), np.full(n * je, 15.0)
    klassen = ["Sand", "Ton"] * (n // 2)

    def befund(rest):
        r, f = _ringe(n * je, druck=druck, rest=rest, pen=pen), _fenster(je, klassen)
        for c in (sk.KRAFT, sk.FPI):                                # wie im Paket: die rohen Werte stehen schon da
            f[c] = sk._im_fenster(r, f, c)
        r, f, info = sk.ergaenzen(r, f)
        z = {z["groesse"]: z for z in sk.vergleich(r, f, tb.KLASSE, kw.effektstaerken, bootstrap=200, seed=0)}
        assert info["moeglich"] and set(z) == {sk.KRAFT, sk.FPI}
        return z
    gleich = befund(rng.normal(3000, 300, n * je))
    assert all(z["roh"]["delta"] == -1 and z["befund"] == "nur roh" and not z["fest"] for z in gleich.values()), gleich
    leichter = befund(np.where(tief, 1500.0, 4000.0) + rng.normal(0, 100, n * je))
    assert all(z["roh"]["delta"] == -1 and z["ohne"]["delta"] == 1 and z["befund"] == "dreht" and z["fest"] for z in leichter.values())
    knapp = befund(np.where(tief, 2500.0, 3000.0) + rng.normal(0, 50, n * je))      # weniger als 10 % der Stuetzkraft (750 kN)
    assert all(z["befund"] == "dreht" and not z["fest"] for z in knapp.values()), knapp


@pytest.mark.parametrize("aendern, grund", [
    (lambda r: r.drop(columns="stuetzdruck_median"), "Stützdruck fehlt"),
    (lambda r: r.drop(columns="vorschubkraft_median"), "Vorschubkraft oder Penetration fehlt"),
    (lambda r: r.drop(columns="se_rot_median"), "Fläche der Ortsbrust nicht bekannt"),
    (lambda r: r.assign(se_rot_median=r["se_rot_median"] * np.linspace(0.8, 1.2, len(r))), "keine einheitliche Fläche"),
    (lambda r: r.assign(se_rot_median=r["se_rot_median"] / 1000), "keine Ortsbrust"),        # falsche Einheit
    (lambda r: r.assign(stuetzdruck_median=r["stuetzdruck_median"] * 2), "größer als die Vorschubkraft"),
    (lambda r: r.assign(stuetzdruck_median=np.nan), "kein Ring mit Vorschubkraft und Stützdruck"),
])
def test_ohne_grundlage_wird_nichts_gerechnet(aendern, grund):
    r = aendern(_ringe())
    neu, _, info = sk.ergaenzen(r, None)
    assert not info["moeglich"] and grund in info["grund"] and neu is r
    assert sk.text(info)[0].startswith("Stützkraft nicht abgezogen")


def test_einzelne_ringe_ohne_rest_bleiben_und_werden_gezaehlt():
    rest = np.full(120, 3000.0)
    rest[:3] = -200.0
    neu, _, info = sk.ergaenzen(_ringe(rest=rest), None)
    assert info["moeglich"] and info["ringe_ohne_rest"] == 3 and (neu[sk.KRAFT_OHNE].iloc[:3] < 0).all()


def test_fenster_rechnen_wie_groundtunnel():
    """Derselbe Weg gibt fuer FPI, TPI und SE genau die Fensterwerte, die GroundTunnel ins Paket geschrieben hat."""
    p = pk.lesen(BEISPIEL_ORDNER)
    ringe, fenster = p.tabelle("ringtabelle"), p.tabelle("bohrungsfenster")
    for c in ("fpi_median", "tpi_median", "se_rot_median", "vorschubkraft_median"):
        np.testing.assert_allclose(sk._im_fenster(ringe, fenster, c), fenster[c].to_numpy(float), rtol=1e-9)


def test_beispiel_nutzt_den_fpi_ohne_stuetzkraft():
    fenster, ringe, info = sk.tabellen(pk.lesen(BEISPIEL_ORDNER))
    assert info["moeglich"] and 0.5 < info["anteil"] < 0.8 and info["ringe_ohne_rest"] == 0
    r = tb.referenz(fenster)
    namen = [a.name for a in r.tabelle.domain.attributes]
    assert sk.FPI_OHNE in namen and sk.FPI not in namen and len(namen) == len(tb.STANDARD_MERKMALE)
    assert sk.hinweise(info, namen) == []
    assert [a.name for a in tb.ringe(ringe, r.tabelle).domain.attributes] == namen
    z = {x["spalte"]: x for x in tb.spalten_rollen(fenster, "bohrungsfenster")}
    assert z[sk.FPI_OHNE]["standard"] and not z[sk.FPI]["standard"] and z[sk.FPI]["merkmal"]
    assert z[sk.FPI_OHNE]["name"] != z[sk.FPI]["name"] and z[sk.FPI_OHNE]["einheit"] == "kN/(mm/U)"


def test_roher_fpi_nur_mit_hinweis(p00_paket):
    """Von Hand gewaehlt bleibt der rohe FPI moeglich, mit Hinweis; ebenso, wenn sich nichts abziehen laesst (in P00
    sind TPI und SE unabhaengig erfunden, es gibt keine einheitliche Flaeche)."""
    _, _, info = sk.tabellen(pk.lesen(BEISPIEL_ORDNER))
    assert "ohne Stützkraft wählen" in sk.hinweise(info, ["fpi_median"])[0]
    fenster, _, info = sk.tabellen(p00_paket)
    assert not info["moeglich"] and tb.standard_merkmale(fenster.columns) == list(tb.STANDARD_MERKMALE)
    assert "keine einheitliche Fläche" in sk.hinweise(info, list(tb.STANDARD_MERKMALE))[0]
    assert sk.hinweise(info, ["tpi_median"]) == []


def test_datenlage_nennt_was_fehlt(p00_paket):
    a = next(x for x in dl.pruefen(p00_paket)["empfehlung"]["ablaeufe"] if x["id"] == "rq1_fenster")
    assert any("Tiefe zeigen" in g for g in a["gruende"])
    a = next(x for x in dl.pruefen(pk.lesen(BEISPIEL_ORDNER))["empfehlung"]["ablaeufe"] if x["id"] == "rq1_fenster")
    assert not any("Stützdruck" in g for g in a["gruende"])
