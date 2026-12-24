"""M4–M6 und RQ1 (docs/02 §6–§8): Erwartungsband und Abweichungspruefung, Robustheit, Zusammensetzung, Kennzahlen je
Klasse. P00 kennt die Ursache jeder seiner Abweichungen (groundml/p00.py); die Tests pruefen, dass jede an ihren Platz
kommt, und die Regeln einzeln an kleinen Beispielen."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from Orange.data import ContinuousVariable, DiscreteVariable, Domain, Table

from groundml import band as bd
from groundml import kennwerte as kw
from groundml import lernen as ln
from groundml import p00 as p0
from groundml import robust as rb
from groundml import tabellen as tb
from groundml import zusammensetzung as zs
from groundml.bewertung import LDALearner


# --- M5: Erwartungsband und Abweichungspruefung ----------------------------------------------------------------------
@pytest.fixture(scope="module")
def m5(p00_paket, referenz):
    rt = p00_paket.tabelle("ringtabelle")
    band, spalten = ln._band(rt, p00_paket.tabelle("bohrungsfenster"), referenz, p00_paket, halbbreite=5.0)
    return band, spalten, rt


def _lauf(band, ring):
    return next((l for l in band["laeufe"] if l["von"] <= ring <= l["bis"]), None)


def test_band_je_klasse_konform_ausgeglichen(m5):
    band = m5[0]
    assert band["groesse"] == bd.ANTWORT
    for klasse, b in band["baender"][bd.ANTWORT].items():
        assert b["band"] and b["p10"] < b["median"] < b["p90"], klasse
        assert b["bohrungen"] >= bd.MIN_BOHRUNGEN and b["ringe"] >= bd.MIN_RINGE
        # das nominale Band deckt an einer fremden Bohrung weniger als 80 %; der konforme Ausgleich hebt es an
        assert b["abdeckung_konform"] >= b["abdeckung_nominal"]
        assert b["lo"] == pytest.approx(b["p10"] - b["q_konform"]) and b["hi"] == pytest.approx(b["p90"] + b["q_konform"])


@pytest.mark.parametrize("ring, klasse, text", [
    (174, "maschine", "Werkzeugwechsel"),                    # Verschleiss vor dem Werkzeugwechsel an Ring 177
    (349, "betrieb", "Stufe im Stützdruck"),                 # der Bediener hebt den Stuetzdruck um 1,5 bar
    (20, "betrieb", "Anlaufphase"),                          # H08
    (628, "nicht_pruefbar", "keine Schichtberichte"),        # Ausreisser in der Luecke der Berichte
    (462, "geologie_moeglich", "ohne Beleg"),                # Linse Geschiebemergel, im Laengsschnitt nicht gezeichnet
    (395, "geologie_moeglich", "ohne Beleg"),                # die wahre Grenze liegt hinter der gezeichneten
])
def test_p00_jede_ursache_an_ihrem_platz(m5, ring, klasse, text):
    band, spalten, rt = m5
    l = _lauf(band, ring)
    assert l is not None and l["klasse"] == klasse and text in l["grund"], l
    i = int(np.flatnonzero(rt["ring"].to_numpy() == ring)[0])
    assert spalten["band_flag"][i] == "ja" and spalten["abweichung"][i] == klasse


def test_zusammenfassung_h10(m5):
    z = m5[0]["zusammenfassung"]
    assert sum(z["je_klasse"].values()) == z["ausserhalb"] > 0
    assert z["h10_anteil_erklaert"] == pytest.approx((z["je_klasse"]["maschine"] + z["je_klasse"]["betrieb"])
                                                     / z["ausserhalb"])
    k = [z["geologie_moeglich_je_k"][str(x)] for x in bd.K_EMPFINDLICHKEIT]
    assert k == sorted(k, reverse=True) and k[1] == z["je_klasse"]["geologie_moeglich"]
    assert 0 < z["abdeckung_berichte"] < 1                       # P00 hat eine Luecke in den Berichten
    assert 0 <= z["markov"]["p_ausserhalb_bleibt"] <= 1


def test_ohne_berichte_wird_nichts_geologisch_gedeutet(m5):
    band, _, rt = m5
    erg = bd.pruefen(rt, band["baender"][bd.ANTWORT], bd.ANTWORT, rt[tb.KLASSE], berichte_df=None)
    klassen = {l["klasse"] for l in erg["laeufe"]}
    assert "geologie_moeglich" not in klassen and "maschine" not in klassen and "nicht_pruefbar" in klassen
    assert erg["zusammenfassung"]["berichte"] is False


def _reihe(n=60, sprung=0.5):
    rng = np.random.default_rng(0)
    ringe = pd.DataFrame({"ring": np.arange(1, n + 1), "se_rot_median": 10 + rng.normal(0, 0.1, n),
                          "stuetzdruck_median": 2.5 + rng.normal(0, 0.01, n)})
    ringe.loc[ringe["ring"].between(30, 35), "se_rot_median"] = 13.0
    ringe.loc[ringe["ring"] >= 30, "stuetzdruck_median"] += sprung
    band = {"A": {"band": True, "lo": 9.0, "hi": 11.0}}
    berichte = pd.DataFrame({"ring_von": [1], "ring_bis": [n], "taetigkeit": ["vortrieb"]})
    return ringe, band, pd.Series(["A"] * n), berichte


def test_stufe_erklaert_nur_in_richtung_des_sollwerts():
    """Eine Stufe im Sollwert erklaert einen Lauf nur, wenn ihr Beitrag in Richtung der Ueberschreitung zeigt und
    mindestens die Haelfte deckt (F09; sonst koennte eine Stufe an einer Grenze die Geologie wegerklaeren)."""
    ringe, band, kl, ber = _reihe()
    deckt = np.where(ringe["ring"].between(30, 35), 2.5, 0.0)
    gegen = np.where(ringe["ring"].between(30, 35), -2.5, 0.0)
    zu_klein = np.where(ringe["ring"].between(30, 35), 0.5, 0.0)
    assert bd.pruefen(ringe, band, "se_rot_median", kl, berichte_df=ber, sollwert_beitrag=deckt)["laeufe"][0]["klasse"] \
        == "betrieb"
    for beitrag in (gegen, zu_klein):
        lauf = bd.pruefen(ringe, band, "se_rot_median", kl, berichte_df=ber, sollwert_beitrag=beitrag)["laeufe"][0]
        assert lauf["klasse"] == "geologie_moeglich", lauf


def _stufen(drehzahl):
    ringe = pd.DataFrame({"ring": np.arange(1, len(drehzahl) + 1), "schneidraddrehzahl_median": drehzahl})
    return [(s["ring"], s["vorher"], s["nachher"]) for s in bd.stufen(ringe)]


def test_stufe_eines_sonst_konstanten_sollwerts():
    """ML32: Steht der Sollwert in den meisten Ringen still, ist die robuste Streuung null; dann zaehlt eine Aenderung von
    mehr als 5 %. Vorher fand die Pruefung dort nie eine Stufe."""
    halb = np.repeat([1.5, 2.5], 100)
    assert _stufen(halb) == [(101, 1.5, 2.5)]
    assert _stufen(halb[::-1]) == [(101, 2.5, 1.5)]
    assert _stufen(np.repeat([2.0, 2.08], 100)) == []                                  # 4 %: keine Stufe
    assert _stufen(np.repeat([2.0, 2.12], 100)) == [(101, 2.0, 2.12)]                  # 6 %
    assert _stufen(np.full(200, 1.5)) == []
    mit_luecke = halb.copy()
    mit_luecke[[20, 100]] = np.nan                                                     # an der Luecke gibt es keinen Vergleich
    assert _stufen(mit_luecke) == []
    rest = np.repeat([0.3, 0.1 + 0.2], 100)                                            # Rundungsrest ist keine Bewegung
    assert _stufen(np.concatenate([rest, np.full(100, 0.4)])) == [(201, 0.1 + 0.2, 0.4)]


def test_stufe_eines_bewegten_sollwerts_bleibt_die_alte_regel():
    x = np.repeat([1.5, 2.5], 100) + np.random.default_rng(0).normal(0, 0.01, 200)
    assert [s[0] for s in _stufen(x)] == [101]
    x = np.repeat([1.5, 1.7], 100) + np.random.default_rng(0).normal(0, 0.1, 200)      # 13 %, aber im Rauschen
    assert 101 not in [s[0] for s in _stufen(x)]


def test_ausserhalb_je_klasse_gegen_den_anteil_des_bands():
    """ML32: Der Anteil ueber alle Klassen (18 %) liegt unter 20 % und verdeckt B mit 45 %; die Anlaufphase zaehlt nicht
    mit, weil das Band ohne sie entsteht."""
    n = {"A": 600, "B": 300, "C": 50}                                                  # C hat kein Band
    kl = np.repeat(list(n), list(n.values()))
    nr = np.arange(1, len(kl) + 1)
    y = np.where(kl == "A", np.where(nr % 20 == 0, 5.0, 0.0), np.where(nr % 20 < 9, 5.0, 0.0))
    ringe = pd.DataFrame({"ring": nr, "se_rot_median": y})
    band = {c: {"band": True, "lo": -1.0, "hi": 1.0} for c in "AB"} | {"C": {"band": False}}
    z = bd.pruefen(ringe, band, "se_rot_median", pd.Series(kl))["zusammenfassung"]
    alle, a, b = z["gegen_soll"]
    assert z["anteil_ausserhalb"] < alle["soll"] == 0.2 and not alle["ueberschuss"] and not a["ueberschuss"]
    assert (b["klasse"], b["ringe"], b["ausserhalb"], b["ueberschuss"]) == ("B", 300, 135, True) and b["ki95"][0] > 0.2
    assert z["urteil"]["stand"] == "mehr" and "B" in z["urteil"]["text"]
    ringe["anlaufphase"] = np.where(kl == "B", "ja", "nein")
    z = bd.pruefen(ringe, band, "se_rot_median", pd.Series(kl))["zusammenfassung"]
    assert [s["klasse"] for s in z["gegen_soll"]] == [None, "A"] and z["urteil"]["stand"] == "nicht_mehr"


def test_genau_der_anteil_des_bands_ist_kein_ueberschuss():
    """1 − 0,8 ist als Gleitkommazahl kleiner als 0,2: gerundet, sonst laege genau ein Fuenftel darueber."""
    nr = np.arange(500)
    ringe = pd.DataFrame({"ring": nr, "se_rot_median": np.where(nr % 5 == 0, 5.0, 0.0)})
    z = bd.pruefen(ringe, {"A": {"band": True, "lo": -1.0, "hi": 1.0}}, "se_rot_median", pd.Series(["A"] * 500))["zusammenfassung"]
    assert z["gegen_soll"][0]["anteil"] == 0.2 and not z["gegen_soll"][0]["ueberschuss"] and z["urteil"]["stand"] == "nicht_mehr"


def test_beleg_reihenfolge_maschine_vor_betrieb():
    ringe, band, kl, ber = _reihe()                                                   # Stufe und Wartung: Maschine zuerst
    ber = pd.concat([ber, pd.DataFrame({"ring_von": [37], "ring_bis": [37], "taetigkeit": ["Wartung"]})])
    lauf = bd.pruefen(ringe, band, "se_rot_median", kl, berichte_df=bd.berichte(ber))["laeufe"][0]
    assert lauf["klasse"] == "maschine" and "Wartung an Ring 37" in lauf["grund"]      # ±2 Ringe um 30–35


def test_kurze_laeufe_und_k():
    ringe, band, kl, ber = _reihe(sprung=0.0)                                         # ohne Stufe im Sollwert
    ringe.loc[ringe["ring"].between(32, 35), "se_rot_median"] = 10.0                 # Lauf nur 30–31
    for k, erwartet in ((2, "geologie_moeglich"), (3, "unerklaert_kurz")):
        lauf = bd.pruefen(ringe, band, "se_rot_median", kl, berichte_df=ber, k=k)["laeufe"][0]
        assert (lauf["von"], lauf["bis"], lauf["klasse"]) == (30, 31, erwartet)


def test_berichte_nur_ring_zeit_taetigkeit():
    roh = pd.DataFrame({"ring_von": [1], "ring_bis": [3], "taetigkeit": [" Wartung "], "schicht": ["Früh"],
                        "bemerkung": ["frei"], "stillstandsgrund": ["x"], "zeit_von": ["06:00"]})
    d = bd.berichte(roh)
    assert set(d.columns) <= set(bd.BERICHT_SPALTEN) and "schicht" not in d.columns and d["taetigkeit"][0] == "wartung"
    assert bd.berichte(None) is None and bd.berichte(pd.DataFrame({"x": [1]})) is None


def test_laeufe_markov_konform():
    assert bd.laeufe(np.array([1, 2, 3, 5, 6, 9]), np.array([1, 1, 0, 1, 1, 1], bool)) == [(1, 2), (5, 6), (9, 9)]
    m = bd.markov(np.array([1, 1, 1, 0, 0, 1, 1, 0], bool))
    assert m["p_ausserhalb_bleibt"] == pytest.approx(3 / 5) and m["mittlere_lauflaenge"] == pytest.approx(2.5)
    assert bd._konformes_q(np.arange(10) / 10) == pytest.approx(0.8)       # Rang ceil(11·0.8) = 9
    assert bd._konformes_q(np.array([0.1, 0.2])) == math.inf


def test_schichtberichte_im_p00_ohne_personen(p00_paket):
    d = p00_paket.tabelle("schichtberichte")
    assert d is not None and len(d) and not ({"schicht", "bemerkung", "name", "stillstandsgrund"} & set(d.columns))
    assert set(d["taetigkeit"]) >= {"vortrieb", "werkzeugwechsel", "stillstand", "wartung"}


# --- M4: Robustheit --------------------------------------------------------------------------------------------------
def _tabelle(n_bohrungen=8, je=3, seed=0):
    """Ein Merkmal trennt die Klassen, eines ist Rauschen; Gruppe = Bohrung."""
    rng = np.random.default_rng(seed)
    n = n_bohrungen * je
    y = np.tile([0, 1, 2], n // 3 + 1)[:n]
    X = np.column_stack([y * 2.0 + rng.normal(0, 0.4, n), rng.normal(0, 1, n)])
    g = np.repeat(np.arange(n_bohrungen), je).astype(float)
    dom = Domain([ContinuousVariable("gut"), ContinuousVariable("rauschen")], DiscreteVariable("k", ["a", "b", "c"]),
                 [DiscreteVariable(tb.GRUPPE, [f"B{i}" for i in range(n_bohrungen)])])
    return Table.from_numpy(dom, X, y.astype(float), g[:, None])


def test_nndm_entfernt_nichts_bei_naher_vorhersage():
    st = np.arange(0, 1001, 100.0)
    n = rb.nndm(st, np.arange(len(st)), np.arange(0, 1001, 2.0))
    assert n["entfernt"] == 0 and max(n["abstand_vorhersage"]) <= 50


def test_nndm_entfernt_bei_ferner_vorhersage():
    st = np.array([0, 5, 300, 305, 600, 605, 900, 905], float)           # Paare dicht beieinander
    n = rb.nndm(st, np.arange(len(st)), np.array([150.0, 450.0, 750.0]))
    assert n["entfernt"] > 0 and np.median(n["abstand_cv"]) > 5
    assert all(i not in set(l) for i, l in enumerate(n["lernen"]))


def test_verschachtelt_und_wichtigkeit():
    t = _tabelle()
    v = rb.verschachtelt(t)
    assert sum(v["c_haeufigkeit"].values()) == 8 and 0.5 < v["balanced_accuracy"] <= 1 and v["budget"] == 4
    w = rb.wichtigkeit(t, LDALearner(), wiederholungen=10)
    verlust = {z["merkmal"]: z["verlust"] for z in w["merkmale"]}
    assert verlust["gut"] > 0.2 > verlust["rauschen"] and w["merkmale"][0]["merkmal"] == "gut"
    assert sum(w["gewichte"].values()) == pytest.approx(1.0) and min(w["gewichte"].values()) >= 0


def test_mit_folds_gleich_lobo_ohne_entfernen(referenz):
    t = referenz.tabelle
    gr = ln._gruppen(t)
    lernen = [np.flatnonzero(gr != gr[i]) for i in range(len(t))]
    z = rb.mit_folds(t, {"LDA": LDALearner()}, lernen, bootstrap=50)[0]
    from groundml import bewertung as bw
    b = bw.bewerten(t, {"LDA": LDALearner()}, bohrungen=referenz.bohrungen, bootstrap=50)
    assert z["balanced_accuracy"] == pytest.approx(b.ergebnis("LDA").metriken["balanced_accuracy"])


def test_metriken_wie_sklearn():
    from sklearn.metrics import balanced_accuracy_score, cohen_kappa_score, f1_score

    from groundml.bewertung import _metriken
    rng = np.random.default_rng(1)
    for _ in range(300):
        k, n = int(rng.integers(2, 6)), int(rng.integers(2, 30))
        w, v = rng.integers(0, k, n), rng.integers(0, k, n)
        m = _metriken(w, v, rng.dirichlet(np.ones(k), n), k)
        assert m["balanced_accuracy"] == pytest.approx(balanced_accuracy_score(w, v))
        assert m["macro_f1"] == pytest.approx(f1_score(w, v, labels=sorted(set(w) | set(v)), average="macro",
                                                       zero_division=0))
        if len(set(w) | set(v)) > 1:
            assert m["kappa"] == pytest.approx(cohen_kappa_score(w, v, labels=list(range(k))))


# --- M6: Zusammensetzung ---------------------------------------------------------------------------------------------
def test_zusammensetzung_p00(p00_paket, referenz):
    f = p00_paket.tabelle("bohrungsfenster")
    fr = ln._gueltige_fenster(f, referenz.tabelle, 5.0)
    merkmale = [a.name for a in referenz.tabelle.domain.attributes]
    z = zs.bewerten(fr, merkmale, ln._bohrungen_anteile(f, 5.0), bootstrap=100)
    assert z["einheiten"] == sorted(p0.KLASSEN) and len(z["bewertung"]) == 4
    mae = {r["modell"]: r["mae"] for r in z["bewertung"]}
    assert all(0 <= x <= 1 for x in mae.values()) and min(mae[m] for m in zs.MODELLE) < mae[zs.MITTEL]
    assert z["huerde_mae"] == min(mae[zs.MITTEL], mae[zs.LAENGS])
    assert z["gewaehlt"] is None or mae[z["gewaehlt"]] < z["huerde_mae"]
    P = zs.je_ring(fr, p00_paket.tabelle("ringtabelle"), merkmale, "Ridge (L2)")
    assert P.shape == (700, 3) and np.allclose(P.sum(axis=1), 1.0) and (P.to_numpy() >= 0).all()


def test_normieren_und_klasse():
    P = zs._normieren(np.array([[1.2, -0.1, 0.3], [0.0, 0.0, 0.0]]))
    assert np.allclose(P.sum(axis=1), 1) and (P >= 0).all()
    assert zs.klasse_aus(np.array([[0.8, 0.2], [0.6, 0.4]]), ["a", "b"]) == ["a", "gemischt"]


# --- RQ1: Kennzahlen je Klasse ---------------------------------------------------------------------------------------
def test_cliffs_delta():
    assert kw.cliffs_delta([1, 2, 3], [4, 5, 6]) == -1.0
    assert kw.cliffs_delta([1, 2], [1, 2]) == 0.0
    assert kw.cliffs_delta([1, 2], [1, 3]) == pytest.approx(-0.25)
    assert math.isnan(kw.cliffs_delta([], [1]))


def test_effektstaerken_rangfolge(p00_paket, referenz):
    fr = ln._gueltige_fenster(p00_paket.tabelle("bohrungsfenster"), referenz.tabelle, 5.0)
    merkmale = [a.name for a in referenz.tabelle.domain.attributes]
    e = kw.effektstaerken(fr, merkmale, tb.KLASSE, bootstrap=100)
    werte = [z["mittel_abs_delta"] for z in e["merkmale"]]
    assert werte == sorted(werte, reverse=True) and e["einheit"] == "Fenster"
    for z in e["merkmale"]:
        assert all(-1 <= p["delta"] <= 1 and p["lo"] <= p["hi"] for p in z["paare"])
        assert z["getrennte_paare"] <= z["paare_n"]


def test_pelt_findet_eine_stufe():
    rng = np.random.default_rng(0)
    y = np.concatenate([np.zeros(50), np.full(50, 5.0)]) + rng.normal(0, 0.1, 100)
    assert kw.pelt(y, kw.STRAFE * 0.01 * math.log(100)) == [50]
    assert kw.pelt(np.zeros(100) + rng.normal(0, 0.1, 100), kw.STRAFE * 0.01 * math.log(100)) == []
    assert kw.pelt(y[:8], 1.0) == []                                           # kuerzer als zwei Abschnitte


def test_wechselpunkte_p00(p00_paket):
    rt = p00_paket.tabelle("ringtabelle")
    w = kw.wechselpunkte(rt, bd.ANTWORT, rt[tb.KLASSE])
    assert w["strafe_faktor"] == kw.STRAFE and set(w["laeufe"]) == {str(f) for f in kw.STRAFE_EMPFINDLICHKEIT}
    anzahl = [len(w["laeufe"][str(f)]["wechselpunkte"]) for f in kw.STRAFE_EMPFINDLICHKEIT]
    assert anzahl == sorted(anzahl, reverse=True)                              # mehr Strafe, weniger Wechsel
    # P00: die wahren Grenzen liegen hinter den gezeichneten, die Antwort aendert sich nach der Grenze
    assert w["nach_der_grenze"] > w["vor_der_grenze"]
