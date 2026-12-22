"""Klassen an nur einer Bohrung (ML29): nicht in der Bewertung, einzeln berichtet."""
import numpy as np
import pytest

from groundml import bewertung as bw
from groundml import lernen as ln
from groundml import tabellen as tb
from groundml import versatz as vs
from groundml.woerterbuch import standard


@pytest.fixture(scope="module")
def mit_einzelfall(p00_paket):
    """P00 mit einem Fenster, dessen Bohrung als einzige Kies beobachtet."""
    f = p00_paket.tabelle("bohrungsfenster").copy()
    gueltig = f[(f["halbbreite"] == 5) & (f["ausschluss"].fillna("") == "")]
    haeufig = gueltig["ortsbrust_einheit"].value_counts().index[0]
    b = gueltig.loc[gueltig["ortsbrust_einheit"] == haeufig, "bohrung_id"].iloc[0]
    f.loc[f["bohrung_id"] == b, "ortsbrust_einheit"] = "Kies"
    return f, b


def test_einzelne_klasse_steht_nicht_in_der_bewertung(mit_einzelfall):
    f, b = mit_einzelfall
    ref, alle = tb.referenz(f), tb.referenz(f, nur_lernbare=False)
    assert ref.einzelklassen == ["Kies"] and list(ref.einzelfaelle["bohrung_id"]) == [b]
    assert "Kies" not in ref.tabelle.domain.class_var.values and "Kies" in alle.tabelle.domain.class_var.values
    assert len(ref.tabelle) + 1 == len(alle.tabelle) and alle.einzelfaelle is None
    assert ref.alle_gruppen == alle.alle_gruppen and b in ref.alle_gruppen
    assert any("nur einer Bohrung (Kies)" in h for h in ref.hinweise)
    bew = bw.bewerten(ref.tabelle, {}, bohrungen=ref.bohrungen, bootstrap=20)
    assert b not in set(bew.gruppen) and bew.klassen == list(ref.tabelle.domain.class_var.values)


def test_einzelfall_wird_berichtet(mit_einzelfall):
    f, b = mit_einzelfall
    ref = tb.referenz(f)
    z, = ln.einzelfaelle(ref, {"LDA": bw.LDALearner()}, standard())
    assert z["bohrung_id"] == b and z["beobachtet"] == "Kies"
    assert z["modelle"]["LDA"]["vorhersage"] in ref.tabelle.domain.class_var.values
    assert 0 < z["modelle"]["LDA"]["p"] <= 1 and isinstance(z["anwendbar"], bool)
    assert ln.einzelfaelle(tb.referenz(f, nur_lernbare=False), {}, standard()) == []


def test_ohne_zwei_lernbare_klassen_bleibt_alles_zusammen(p00_paket):
    f = p00_paket.tabelle("bohrungsfenster").copy()
    erste = f["bohrung_id"].drop_duplicates()
    f["ortsbrust_einheit"] = f["bohrung_id"].map({b: f"Boden {i}" for i, b in enumerate(erste)})
    ref = tb.referenz(f)
    assert ref.einzelfaelle is None and any("weniger als zwei Klassen" in h for h in ref.hinweise)


def test_lernbar_zaehlt_bohrungen_nicht_fenster():
    import pandas as pd
    k, g = pd.Series(["a", "a", "b", "b", None]), pd.Series(["B1", "B1", "B2", "B3", "B4"])
    assert tb.lernbar(k, g) == ["b"]


def test_versatzstudie_nennt_den_einzelfall(mit_einzelfall):
    f, _ = mit_einzelfall
    a = vs.studie(f, gitter=(None,), lerner={"LDA": bw.LDALearner()}, bootstrap=20)["a_referenz_erweitert"][0]
    assert a["klassen"]["Kies"] == {"fenster": 1, "bohrungen": 1} and "Kies" not in a["lernbare_klassen"]
    assert a["fenster"] == a["fenster_bewertet"] + 1 and np.isfinite(a["huerde"])
