"""Versatzstudie, Interpolation als Huerde und Haltung des Stuetzdrucks (ML29) am synthetischen P00."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from groundml import bewertung as bw
from groundml import haltung as ht
from groundml import tabellen as tb
from groundml import versatz as vs


@pytest.fixture(scope="module")
def fenster(p00_paket):
    return p00_paket.tabelle("bohrungsfenster")


def _lda():
    return {"LDA": bw.LDALearner()}                  # ein Lerner genuegt fuer die Regeln; schneller als alle drei


def test_grenze_baut_den_ausschluss_wie_groundtunnel(fenster):
    """Bei 25 m entsteht genau der Ausschluss von GroundTunnel; ohne Grenze fallen nur die Versatzgruende weg."""
    bei_25 = vs.mit_grenze(fenster, 25.0)
    assert (bei_25["ausschluss"].fillna("") == fenster["ausschluss"].fillna("")).all()
    ohne = vs.mit_grenze(fenster, None)
    assert not ohne["ausschluss"].str.contains("Versatz").any()
    assert (ohne["ausschluss"] == fenster["ausschluss_ohne_versatz"].fillna("")).all()
    eng = vs.mit_grenze(fenster, 10.0)
    assert (eng["ausschluss"] != "").sum() > (bei_25["ausschluss"] != "").sum()


def test_ohne_spalte_von_gt47_keine_studie(fenster):
    b = vs.studie(fenster.drop(columns=["ausschluss_ohne_versatz"]))
    assert b["moeglich"] is False and "ältere Version von GroundTunnel" in b["grund"]
    with pytest.raises(ValueError):
        vs.mit_grenze(fenster.drop(columns=["ausschluss_ohne_versatz"]), 25.0)


def test_studie_a_bis_d(fenster):
    b = vs.studie(fenster, gitter=(15.0, 25.0, None), lerner=_lda(), bootstrap=50)
    a = {z["name"]: z for z in b["a_referenz_erweitert"]}
    assert set(a) == {"≤ 15 m", "≤ 25 m", "ohne Grenze"}
    assert a["ohne Grenze"]["bohrungen"] > a["≤ 25 m"]["bohrungen"] >= a["≤ 15 m"]["bohrungen"]
    assert any(r["modell"] == bw.INTERPOLATION and r["huerde"] for r in a["≤ 25 m"]["bewertung"])
    # b) dieselbe Testmenge fuer jede Grenze, die Huerden nur einmal
    t = b["b_lernen_weiter"]["testmenge"]
    assert t["fenster"] == a["≤ 25 m"]["fenster"] and t["bohrungen"] == a["≤ 25 m"]["bohrungen"]
    grenzen = b["b_lernen_weiter"]["grenzen"]
    assert [z["name"] for z in grenzen] == ["≤ 15 m", "≤ 25 m", "ohne Grenze"]
    assert grenzen[-1]["lernbohrungen_max"] > grenzen[1]["lernbohrungen_max"]
    assert {h["modell"] for h in b["b_lernen_weiter"]["huerden"]} == {bw.LAENGSSCHNITT, bw.INTERPOLATION}
    # c) die fernen Bohrungen (38 m) stehen in einem eigenen Band
    assert "25–50 m" in {z["band"] for z in b["c_treffer_je_band"]}
    # d) nahe Bohrungen haben oefter dieselbe Einheit als ferne (Schichten ueber Hunderte Meter)
    d = {z["band"]: z for z in b["d_paare"]["baender"]}
    assert d["> 200 m"]["gleich"] < max(z["gleich"] for z in d.values())
    assert all(z["lo"] is None or z["lo"] <= z["gleich"] <= z["hi"] for z in d.values())
    assert vs.text(b)[0].startswith("a)")


def test_die_studie_waehlt_nichts(fenster):
    """Die Grenze der Bewertung wird nie nach der Testleistung gewaehlt: die Studie gibt keine Empfehlung."""
    b = vs.studie(fenster, gitter=(25.0,), lerner=_lda(), bootstrap=20)
    assert "empfehlung" not in b and "nie nach der Testleistung" in b["regeln"]["wahl"]


def test_interpolation_ist_huerde_in_der_bewertung(referenz):
    bew = bw.bewerten(referenz.tabelle, {}, bohrungen=referenz.bohrungen, bootstrap=50)
    e = bew.ergebnis(bw.INTERPOLATION)
    assert e.baseline and e.unabhaengig
    # P00: zwischen zwei gleichen Nachbarn trifft die Interpolation; besser als die haeufigste Klasse
    assert e.metriken["balanced_accuracy"] > bew.ergebnis(bw.MEHRHEIT).metriken["balanced_accuracy"]


def test_interpolation_fehlt_mit_hinweis(p00_paket):
    f = p00_paket.tabelle("bohrungsfenster").drop(columns=["interpolation_einheit"])
    ref = tb.referenz(f)
    bew = bw.bewerten(ref.tabelle, {}, bohrungen=ref.bohrungen, bootstrap=20)
    assert bw.INTERPOLATION not in [e.name for e in bew.ergebnisse]
    assert any("interpolation_einheit" in h for h in bew.hinweise)


def test_haltung_nahe_den_uebergaengen(p00_paket):
    """P00: wo der wahre Boden von der Prognose abweicht, haelt der Fahrer den Druck schlechter (synthetisch
    eingebaut); diese Zonen liegen an den Uebergaengen des Laengsschnitts, der Test findet sie."""
    b = ht.auswerten(p00_paket.tabelle("ringtabelle"))
    assert b["moeglich"] and b["uebergaenge"] >= 2
    for teil in ("groessen", "empfindlichkeit"):
        g = b[teil]["stuetzdruck_haltung[median]"]
        assert g["median_nahe"] > 1.5 * g["median_homogen"] and g["unterschied"] > 0, teil
        # nur 5 Uebergaenge: benachbarte Verschiebungen ueberdecken die Zonen noch, p kommt kaum unter 0,05
        assert 0 < g["p"] < 0.15, teil
    assert b["groessen"]["stuetzdruck_abweichung_median"]["betrag"] is True
    assert ht.text(b)[0].startswith("Haltung des Stützdrucks")


def test_haltung_ohne_spalten():
    b = ht.auswerten(pd.DataFrame({"ring": [1, 2], "ortsbrust_einheit": ["a", "b"]}))
    assert b["moeglich"] is False and "in GroundTunnel fehlen die Angaben zum Stützdruck" in b["grund"]


def test_permutation_ohne_wirkung_ist_nicht_signifikant():
    rng = np.random.default_rng(3)
    x = rng.normal(10, 2, 400)
    nahe = np.zeros(400, bool)
    nahe[[50, 51, 52, 53, 54, 200, 201, 202, 203, 204, 330, 331, 332, 333, 334]] = True
    assert ht.permutationstest(x, nahe)["p"] > 0.05


def test_permutation_findet_eine_starke_wirkung_an_vielen_uebergaengen():
    rng = np.random.default_rng(4)
    x = rng.normal(10, 2, 600)
    nahe = np.zeros(600, bool)
    for g in (37, 95, 160, 201, 268, 330, 377, 441, 502, 571):     # 10 Uebergaenge, unregelmaessig (regelmaessige
        nahe[g - 4:g + 4] = True                                    # kehren bei Verschiebung um ihren Abstand wieder)
    x[nahe] += 6
    t = ht.permutationstest(x, nahe)
    assert t["unterschied"] > 4 and t["p"] < 0.01


def test_lerner_ohne_zweite_klasse_im_fold_wird_nicht_bewertet(referenz):
    """Liegt eine Klasse an nur einer Bohrung, hat ihr Fold eine Klasse im Lernteil: die logistische Regression lernt
    dort nicht, Orange laesst ihre Vorhersagen leer. Sie darf nicht mit Zufallswerten bewertet werden."""
    from Orange.classification import LogisticRegressionLearner
    t = referenz.tabelle
    y, g = t.Y.astype(int), t.get_column(tb.GRUPPE)
    erste = [np.flatnonzero(g == b)[0] for b in np.unique(g)]
    klasse_a = [i for i in erste if y[i] == y[erste[0]]][:2]
    klasse_b = [i for i in erste if y[i] != y[erste[0]]][:1]
    klein = t[np.array(klasse_a + klasse_b)]
    bew = bw.bewerten(klein, {"LR": LogisticRegressionLearner()}, bohrungen=referenz.bohrungen, bootstrap=20)
    assert "LR" not in [e.name for e in bew.ergebnisse]
    assert any(h.startswith("LR: im leave-one-borehole-out nicht lernbar") for h in bew.hinweise)
    for e in bew.ergebnisse:
        assert 0.0 <= e.metriken["balanced_accuracy"] <= 1.0


def test_paare_nur_mit_beschriebener_ortsbrust(fenster):
    """d) Zwei Bohrungen, die beide ueber der Ortsbrust enden, stimmen nicht ueberein: "unter Endteufe" ist keine
    Einheit, und eine Bohrung, die zu wenig der Ortsbrust erfasst, faellt wie in GroundTunnel heraus."""
    f = fenster.copy()
    ids = f[tb.GRUPPE].drop_duplicates().tolist()
    f.loc[f[tb.GRUPPE] == ids[0], tb.KLASSE] = "unter Endteufe"
    f.loc[f[tb.GRUPPE] == ids[1], vs.SPALTE] = "Bohrung erfasst nur 40 % der Ortsbrust"
    alle = vs.paare(fenster, halbbreite=5.0, bootstrap=20, seed=0)
    ohne = vs.paare(f, halbbreite=5.0, bootstrap=20, seed=0)
    assert ohne["ohne_ortsbrust"] == alle["ohne_ortsbrust"] + 2
    assert ohne["bohrungen"] == alle["bohrungen"] - 2


def test_grenze_mit_einer_lernbaren_klasse_wird_nicht_bewertet(fenster):
    """a) Mit weniger als zwei Klassen an je zwei Bohrungen misst leave-one-borehole-out nichts."""
    a = vs.referenz_erweitert(fenster, None, halbbreite=5.0, merkmale=None, lerner=_lda(), gitter=(0.5,),
                              bootstrap=20, seed=0, melden=lambda x: None)
    assert "bewertung" not in a[0] and "fehler" in a[0]
