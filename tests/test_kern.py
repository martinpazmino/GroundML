"""Kern ohne Oberflaeche: Woerterbuch, Paket, Tabellen und Leckage, Bewertung, Vertrauen (docs/02, docs/03)."""
from __future__ import annotations

import json
import math
import shutil
import zipfile

import numpy as np
import pandas as pd
import pytest

from groundml import bewertung as bw
from groundml import paket as pk
from groundml import tabellen as tb
from groundml import vertrauen as vt
from groundml import DATEN
from groundml.woerterbuch import QUELLE, Woerterbuch, standard
from tests.groundtunnel import groundtunnel_ordner


# --- Woerterbuch ---------------------------------------------------------------------------------------------------
def test_woerterbuch_version_und_spalten():
    w = standard()
    assert w.kennung == "ground-dict@0.5"
    g, zusatz, inst = w.spalte("tpi_median")
    assert (g.id, zusatz, inst, g.rolle) == ("tpi", "median", None, "antwort")
    assert w.spalte("se_rot_iqr")[0].id == "se_rot" and w.spalte("se_rot_iqr")[1] == "iqr"
    g, _, inst = w.spalte("ortsbrust_anteil[Quartärer Sand]")
    assert g.id == "ortsbrust_anteil" and inst == "Quartärer Sand"
    assert w.spalte("fenster_id")[0].rolle == "schluessel"
    assert w.spalte("erfunden_median") == (None, None, None)
    # eine Instanz mit Kennzahl: GroundTunnel schreibt sie als stuetzdruck[oben]_median (docs/07 §1 dort)
    for name in ("stuetzdruck[oben]_median", "stuetzdruck_median[oben]"):
        g, zusatz, inst = w.spalte(name)
        assert (g.id, zusatz, inst, g.rolle) == ("stuetzdruck", "median", "oben", "sollwert"), name
    assert w.spalte("pressendruck[Gruppe A]_iqr")[:2] == (w.groesse("pressendruck"), "iqr")
    assert w.spalte("erfunden[oben]_median") == (None, None, None)
    # dieselbe Groesse: im Bohrungsfenster Beobachtung, im Ring Prognose
    e = w.groesse("ortsbrust_einheit")
    assert e.klasse_in("bohrungsfenster") == "beobachtung" and e.klasse_in("ringtabelle") == "prognose"


def test_woerterbuch_versionen_passen():
    w = standard()
    assert w.passt("ground-dict@0.5") and w.passt("ground-dict@0.5.0")
    assert not w.passt("ground-dict@0.4") and not w.passt("ground-dict@0.6") and not w.passt("x")
    eins = Woerterbuch({**w.daten, "version": "1.2.0"})
    assert eins.passt("ground-dict@1.1") and eins.passt("ground-dict@1.2") and not eins.passt("ground-dict@1.3")


def test_kopien_von_groundtunnel_unveraendert():
    """ML10: Woerterbuch und Paketschema sind byte-gleiche Kopien; eine Aenderung hier waere still (docs/04 §3)."""
    for name, (_, sha) in QUELLE["dateien"].items():
        assert pk.sha256_datei(DATEN / name) == sha, name


def test_kopien_gleich_wie_in_groundtunnel():
    """Liegt GroundTunnel daneben (oder GROUNDML_GROUNDTUNNEL), muessen die Kopien dieselben Bytes haben."""
    gt = groundtunnel_ordner()
    if gt is None:
        pytest.skip("GroundTunnel liegt nicht neben GroundML")
    for name, (pfad, _) in QUELLE["dateien"].items():
        assert pk.sha256_datei(gt / pfad) == pk.sha256_datei(DATEN / name), f"{pfad} in GroundTunnel ist neuer: kopieren"


# --- Paket -----------------------------------------------------------------------------------------------------------
def test_p00_paket_gueltig_mit_kette(p00_paket):
    assert p00_paket.gueltig, p00_paket.befunde
    assert p00_paket.kette() == ["ground-tunnel", "ground-model"]
    assert p00_paket.herkunft("ground-model")["bohrungen"]["B3"]["geprueft"] is False
    assert p00_paket.tabelle("ringtabelle") is not None and p00_paket.tabelle("bohrungsfenster") is not None


def test_paket_befunde(p00, tmp_path):
    ordner = tmp_path / "kopie"
    shutil.copytree(p00[0].parent, ordner)
    (ordner / "tabellen" / "ringtabelle.parquet").write_bytes(b"verfaelscht")
    assert "files/tabellen/ringtabelle.parquet: sha256 stimmt nicht" in pk.lesen(ordner).befunde
    m = json.loads((ordner / "ground-package.json").read_text("utf-8"))
    m["dictionary"] = "ground-dict@0.2"
    assert any("passt nicht" in b for b in pk.pruefen(m, None))
    m["next"] = m["from"]
    assert "next ist dieselbe App wie from" in pk.pruefen(m, None)


def test_zip_lesen_und_unsichere_pfade(p00, tmp_path):
    z = tmp_path / "paket.zip"
    with zipfile.ZipFile(z, "w") as f:
        for p in p00[0].parent.rglob("*"):
            if p.is_file():
                f.write(p, "paket/" + p.relative_to(p00[0].parent).as_posix())
    assert pk.lesen(z, ablage=tmp_path / "aus").gueltig
    for name in ("../boese.json", "/etc/boese", "a/../../b", "C:/boese"):
        b = tmp_path / "boese.zip"
        with zipfile.ZipFile(b, "w") as f:
            f.writestr(name, "{}")
        with pytest.raises(pk.PaketFehler, match="unsicherer Pfad"):
            pk.lesen(b, ablage=tmp_path / "aus2")


# --- Tabellen und Leckage --------------------------------------------------------------------------------------------
def test_rollen_aus_dem_woerterbuch(referenz):
    t = referenz.tabelle
    assert [a.name for a in t.domain.attributes] == list(tb.STANDARD_MERKMALE)
    assert t.domain.class_var.name == "ortsbrust_einheit"
    metas = [m.name for m in t.domain.metas]
    assert "station" in metas and "bohrung_id" in metas and "fenster_id" in metas      # Schluessel nie Merkmal
    assert t.domain["tpi_median"].attributes == {"groesse": "tpi", "klasse": "interpretation", "rolle": "antwort",
                                                  "einheit": "kNm/(mm/U)", "kennzahl": "median"}
    assert not any("Wörterbuch" in h for h in referenz.hinweise)     # 0.4: jede Spalte steht in ihrem Thema


def test_spalten_ausserhalb_des_woerterbuchs_oder_themas(p00_paket):
    """Eine Spalte ohne Groesse oder mit einer Groesse eines anderen Themas ist nie Merkmal, nur Meta mit Hinweis."""
    f = p00_paket.tabelle("bohrungsfenster").copy()
    f["erfunden"] = 1.0
    f["abstand_bohrung"] = 1.0                         # Groesse der Ringtabelle, nicht des Bohrungsfensters
    r = tb.rollen(f, "bohrungsfenster", klasse=tb.KLASSE, merkmale="alle")
    assert "erfunden" not in r.merkmale and "abstand_bohrung" not in r.merkmale and "tpi_median" in r.merkmale
    assert any(h == "nicht im Wörterbuch, nur Meta: erfunden" for h in r.hinweise)
    assert any("nicht im Thema bohrungsfenster" in h and "abstand_bohrung" in h for h in r.hinweise)
    with pytest.raises(tb.LeckageFehler, match="gehört nicht zum Thema"):
        tb.rollen(f, "bohrungsfenster", klasse=tb.KLASSE, merkmale=["tpi_median", "abstand_bohrung"])


def test_leckage_wird_abgewiesen(p00_paket):
    fenster, ringe = p00_paket.tabelle("bohrungsfenster"), p00_paket.tabelle("ringtabelle")
    with pytest.raises(tb.LeckageFehler, match="Schlüssel lässt das Modell die Lage"):
        tb.rollen(fenster, "bohrungsfenster", merkmale=["tpi_median", "station"])
    with pytest.raises(tb.LeckageFehler, match="nicht im Wörterbuch"):
        tb.rollen(fenster.assign(erfunden=1.0), "bohrungsfenster", merkmale=["erfunden"])
    with pytest.raises(tb.LeckageFehler, match="Rolle qualitaet"):
        tb.rollen(fenster, "bohrungsfenster", merkmale=["ringe_gueltig"])            # Datenqualitaet, kein Boden
    with pytest.raises(tb.LeckageFehler, match="Prognose .* zirkulär|prognose, keine Beobachtung"):
        tb.rollen(ringe, "ringtabelle", klasse="ortsbrust_einheit")          # Laengsschnitt als Label: zirkulaer


def test_referenz_schliesst_aus_und_markiert(p00_paket, referenz):
    fenster = p00_paket.tabelle("bohrungsfenster")
    f5 = fenster[fenster["halbbreite"] == 5.0]
    assert len(referenz.tabelle) == int((f5["ausschluss"] == "").sum())
    assert {a["fenster_id"] for a in referenz.ausgeschlossen} == set(f5.loc[f5["ausschluss"] != "", "fenster_id"])
    assert referenz.ungeprueft == ["B3"]
    ohne = tb.referenz(fenster, herkunft=p00_paket.herkunft("ground-model"), ohne_ungepruefte=True)
    assert len(ohne.tabelle) == len(referenz.tabelle) - 1
    assert len(referenz.tabelle.attributes["groundml_bohrungen"]) == f5["bohrung_id"].nunique()


def test_ringe_haben_dieselben_merkmale(p00_paket, referenz):
    r = tb.ringe(p00_paket.tabelle("ringtabelle"), referenz.tabelle)
    assert r.domain.attributes == referenz.tabelle.domain.attributes
    assert r.domain.class_var.values == referenz.tabelle.domain.class_var.values and np.all(np.isnan(r.Y))
    assert "laengsschnitt_einheit" in r.domain and "abstand_bohrung" in r.domain


# --- Bewertung -------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def bewertung(referenz):
    return bw.bewerten(referenz.tabelle, bohrungen=referenz.bohrungen, bootstrap=200)


def test_leave_one_borehole_out(bewertung, referenz):
    res = bewertung.results
    gruppen = bewertung.gruppen
    for f in res.folds:                                       # je Fold genau eine Bohrung
        assert len({gruppen[i] for i in res.row_indices[f]}) == 1
    assert len(res.folds) == len(np.unique(gruppen)) == len(referenz.tabelle)
    assert res.learner_names[0] == bw.MEHRHEIT


def test_baselines_und_wahl(bewertung):
    namen = [e.name for e in bewertung.ergebnisse]
    assert {bw.MEHRHEIT, bw.LAENGSSCHNITT, bw.GEZEICHNET} <= set(namen)
    gez = bewertung.ergebnis(bw.GEZEICHNET)
    assert gez.baseline and not gez.unabhaengig                # aus derselben Bohrung gezeichnet: keine Huerde
    huerde = max(e.metriken["balanced_accuracy"] for e in bewertung.ergebnisse if e.baseline and e.unabhaengig)
    assert bewertung.gewaehlt == "LDA (Schrumpfung)"                # das einfachste innerhalb eines SE (D7.2)
    assert bewertung.ergebnis(bewertung.gewaehlt).metriken["balanced_accuracy"] > huerde
    for e in bewertung.ergebnisse:
        lo, hi = e.intervalle["balanced_accuracy"]
        assert 0 <= lo <= hi <= 1


def test_ohne_signal_kein_modell(referenz):
    t = referenz.tabelle.copy()
    with t.unlocked():
        t.X[:] = np.random.default_rng(1).normal(size=t.X.shape)       # Merkmale ohne Bezug zum Boden
    b = bw.bewerten(t, bohrungen=referenz.bohrungen, bootstrap=100)
    assert b.gewaehlt is None and any("kein Modell schlägt" in h for h in b.hinweise)


def test_zufaellige_splits_schoenen(p00_paket, referenz):
    """H09: dieselben Ringe, derselbe Lerner: zufaellige Splits zeigen mehr als leave-one-borehole-out."""
    rf = tb.ringe_in_fenstern(p00_paket.tabelle("ringtabelle"), p00_paket.tabelle("bohrungsfenster"), referenz.tabelle)
    from Orange.classification import RandomForestLearner
    h = bw.zufall_gegen_block(rf, RandomForestLearner(n_estimators=100, random_state=0))
    assert h["schoenung"]["balanced_accuracy"] > 0.05 and h["ringe"] == len(rf)


# --- Vertrauen -------------------------------------------------------------------------------------------------------
def test_konforme_schwelle_und_mengen():
    assert vt.schwelle(np.arange(10) / 10, 0.2) == pytest.approx(0.8)        # ceil(11·0.8) = 9 → 9. kleinster
    assert vt.schwelle(np.array([0.1, 0.2]), 0.2) == math.inf                  # zu wenige: alle Klassen
    m = vt.mengen(np.array([[0.7, 0.2, 0.1], [0.4, 0.35, 0.25]]), ["a", "b", "c"], 0.65)
    assert m == [["a"], ["a", "b"]]


def test_abdeckung_lobo(bewertung):
    g = bewertung.ergebnis("Logistische Regression (L2)")
    a = vt.abdeckung_lobo(g.wahrscheinlichkeiten, bewertung.wahr, bewertung.gruppen, 0.2)
    assert a["n"] == len(bewertung.wahr) and 0.6 <= a["abdeckung"] <= 1.0


def test_anwendbarkeit():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(20, 3))
    gruppen = np.repeat(np.arange(10), 2)
    a = vt.anwendbarkeit(X, gruppen, np.vstack([X[:3] + 0.01, [[25.0, 25.0, 25.0]]]))
    assert list(a["innen"]) == [True, True, True, False] and a["di"][-1] > a["schwelle"]


def test_uebereinstimmung_nach_abstand():
    df = vt.nach_abstand(["a", "a", "b", "b"], ["a", "a", "a", "b"], np.array([1.0, 3.0, 30.0, 60.0]), bootstrap=50)
    z = df.set_index("band")
    assert z.loc["0–5 m", "ringe"] == 2 and z.loc["0–5 m", "uebereinstimmung"] == 1.0
    assert z.loc["25–50 m", "uebereinstimmung"] == 0.0 and z.loc["50–100 m", "uebereinstimmung"] == 1.0
    assert np.isnan(z.loc["> 100 m", "uebereinstimmung"])


def test_kennzahlen_der_tabellen_sind_zahlen(p00_paket):
    """Die Tabelle von GroundTunnel traegt die Kennzahlen als Zahl (sonst waeren sie still kein Merkmal)."""
    r = p00_paket.tabelle("ringtabelle")
    assert all(pd.api.types.is_numeric_dtype(r[c]) for c in tb.STANDARD_MERKMALE)
