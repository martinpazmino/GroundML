"""ML32, ML33 (docs/02 §6): Zuordnung der Einheiten des Laengsschnitts, Stufen konstanter Sollwerte, Gegenprobe der
Abweichungspruefung gegen den Sollwert des Bands und gegen den Zufall. Alles synthetisch (ML7)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from groundml import band as bd
from groundml import gegenprobe as gp
from groundml import lernen as ln
from groundml import paket as pk
from groundml import tabellen as tb
from groundml import zuordnung as zo
from groundml.__main__ import gegenprobe_text


# --- Zuordnung ------------------------------------------------------------------------------------------------------
def _schnitt() -> pd.DataFrame:
    return pd.DataFrame({
        "ring": [1, 2, 3, 4], "station_schneidrad": [2.0, 4.0, 6.0, 8.0],
        "ortsbrust_anteil[Feinsand]": [50.0, 100.0, 30.0, np.nan], "ortsbrust_anteil[Mittelsand]": [50.0, np.nan, 20.0, np.nan],
        "ortsbrust_anteil[Beckenton]": [np.nan, np.nan, 50.0, np.nan],
        "ortsbrust_einheit": ["gemischt", "Feinsand", "gemischt", None]})


ZIEL = {"Feinsand": "Sand", "Mittelsand": "Sand", "Beckenton": "Ton"}


def test_anteile_addieren_dann_75_prozent():
    r = zo.ringe(_schnitt(), ZIEL)
    assert list(r[tb.KLASSE])[:3] == ["Sand", "Sand", "gemischt"] and pd.isna(r[tb.KLASSE].iloc[3])   # zwei Sande: Sand
    assert r["ortsbrust_anteil[Sand]"].tolist()[:3] == [100.0, 100.0, 50.0]
    assert np.isnan(r["ortsbrust_anteil[Sand]"].iloc[3])                      # ohne Angabe bleibt ohne Angabe
    assert "ortsbrust_anteil[Feinsand]" not in r and list(_schnitt()[tb.KLASSE])[0] == "gemischt"


def test_laengsschnitt_an_der_bohrung_wird_mit_uebersetzt():
    f = pd.DataFrame({"bohrung_id": ["B1", "B2", "B3"], "station": [2.2, 4.1, 6.0], tb.KLASSE: ["Sand", "Sand", "Ton"],
                      tb.BASELINE: ["gemischt", "Feinsand", "gemischt"]})
    n = zo.fenster(f, _schnitt(), ZIEL)
    assert list(n[tb.BASELINE]) == ["Sand", "Sand", "gemischt"] and list(n[tb.KLASSE]) == list(f[tb.KLASSE])


def test_einheiten_ohne_klasse_werden_genannt():
    f = pd.DataFrame({tb.KLASSE: ["Sand", "Ton"], "ortsbrust_anteil[Sand]": [100.0, 0.0]})
    assert zo.ohne_klasse(_schnitt(), f) == {"Feinsand": 1}
    assert zo.ohne_klasse(zo.ringe(_schnitt(), ZIEL), f) == {}
    assert zo.unbenutzt(_schnitt(), {**ZIEL, "Fiensand": "Sand"}) == ["Fiensand"]


@pytest.mark.parametrize("text, fehler", [
    ("", "leer"), ("a;b\nx;y\n", "braucht die Spalten"), ("laengsschnitt;bohrungen\nS;Sand\nS;Ton\n", "mehrfach"),
    ("laengsschnitt;bohrungen\nS;\n", "leerer Name"), ("laengsschnitt;bohrungen\nS;gemischt\n", "keine Einheit")])
def test_datei_muss_eindeutig_sein(tmp_path, text, fehler):
    p = tmp_path / "z.csv"
    p.write_text(text, encoding="utf-8")
    with pytest.raises(zo.ZuordnungFehler, match=fehler):
        zo.lesen(p)


def test_datei_mit_komma_im_namen(tmp_path):
    p = tmp_path / "z.csv"
    p.write_text("laengsschnitt;bohrungen\nKies, sandig;Kies\n", encoding="utf-8-sig")
    assert zo.lesen(p) == {"Kies, sandig": "Kies"}


def test_lernen_mit_umbenannten_einheiten(p00, monkeypatch, tmp_path):
    """Heisst derselbe Boden im Laengsschnitt anders, prueft das Band diese Ringe nicht (und sagt es); mit der Zuordnung
    kommt dasselbe Ergebnis heraus wie unter gleichen Namen."""
    echt = pk.Paket.tabelle

    def umbenannt(self, thema):
        t = echt(self, thema)
        if t is None or thema not in ("ringtabelle", "bohrungsfenster"):
            return t
        neu = {k: f"{k} (Schnitt)" for k in {*t[tb.KLASSE].dropna(), *t.get(tb.BASELINE, pd.Series(dtype=object)).dropna()}
               if k != "gemischt"}
        if thema == "bohrungsfenster":
            return t.assign(**{tb.BASELINE: t[tb.BASELINE].map(lambda x: neu.get(x, x))})
        t = t.rename(columns={c: f"ortsbrust_anteil[{c[17:-1]} (Schnitt)]" for c in t.columns
                              if c.startswith("ortsbrust_anteil[")})
        return t.assign(**{tb.KLASSE: t[tb.KLASSE].map(lambda x: neu.get(x, x))})

    from groundml.bewertung import LDALearner
    lerner = {"LDA": LDALearner()}
    vorher = ln.ausfuehren(p00[0], lerner=lerner, bootstrap=50)
    monkeypatch.setattr(pk.Paket, "tabelle", umbenannt)
    ohne = ln.ausfuehren(p00[0], lerner=lerner, bootstrap=50)
    einheiten = [c[17:-1] for c in pk.lesen(p00[0]).tabelle("ringtabelle").columns if c.startswith("ortsbrust_anteil[")]
    mit = ln.ausfuehren(p00[0], lerner=lerner, bootstrap=50,
                        zuordnung={e: e.replace(" (Schnitt)", "") for e in einheiten})
    z0, z1, z2 = (b["band"]["zusammenfassung"] for b in (vorher, ohne, mit))
    assert z1["ringe_mit_band"] < z0["ringe_mit_band"] and any("--zuordnung" in h for h in ohne["hinweise"])
    assert z2 == z0 and mit["bewertung"] == vorher["bewertung"] and mit["band"]["laeufe"] == vorher["band"]["laeufe"]
    assert not any("--zuordnung" in h for h in mit["hinweise"]) and mit["zuordnung"]["einheiten"]
    with pytest.raises(zo.ZuordnungFehler, match="kennt nicht"):
        ln.ausfuehren(p00[0], lerner=lerner, bootstrap=50, zuordnung={"Torf": "Sand"})


# --- Stufen eines meist konstanten Sollwerts ------------------------------------------------------------------------
def test_stufe_eines_konstanten_sollwerts():
    """Bleibt der Sollwert an den meisten Ringen gleich, ist die robuste Streuung 0; die Stufe zaehlt trotzdem."""
    x = np.r_[np.full(30, 2.0), np.full(30, 1.5), np.full(30, 1.52)]
    st = bd.stufen(pd.DataFrame({"ring": np.arange(1, 91), "schneidraddrehzahl_median": x}))
    assert [(s["ring"], s["vorher"], s["nachher"]) for s in st] == [(31, 2.0, 1.5)]       # 1,3 % sind keine Stufe


def test_stufe_im_rauschen_braucht_vier_sigma():
    rng = np.random.default_rng(1)
    x = 2.0 + rng.normal(0, 0.1, 200)                                          # Rauschen ueber 5 %, aber keine Stufe
    x[100:] += 1.5
    st = bd.stufen(pd.DataFrame({"ring": np.arange(200), "stuetzdruck_median": x}))
    assert [s["ring"] for s in st] == [100]


# --- gegen den Sollwert des Bands -----------------------------------------------------------------------------------
def _soll(anteil):
    rng = np.random.default_rng(3)
    n = 1000
    return gp.gegen_soll(np.arange(n), np.array(["Sand"] * n), np.ones(n, bool), rng.random(n) < anteil, 0.2)


def test_ueberschuss_nur_ueber_dem_sollwert():
    normal, viel = _soll(0.2), _soll(0.4)
    assert [z["klasse"] for z in normal] == [None, "Sand"] and not normal[0]["ueberschuss"] and viel[0]["ueberschuss"]
    wenig = gp.gegen_soll(np.arange(60), np.array(["Ton"] * 60), np.ones(60, bool), np.ones(60, bool), 0.2)
    assert wenig[0]["ki95"] is None and wenig[0]["ueberschuss"] is None        # zu wenige Bloecke: kein Urteil


# --- gegen den Zufall -----------------------------------------------------------------------------------------------
N = 1200


def _protokoll(rng, dichte, lang):
    """Schichtberichte ueber alle Ringe; dichte: Anteil der Ringe mit kurzem Stillstand, lang: Ringe mit einem langen."""
    kurz = np.flatnonzero(rng.random(N) < dichte)
    return bd.berichte(pd.DataFrame({
        "ring_von": np.r_[np.arange(N), kurz, lang], "ring_bis": np.r_[np.arange(N), kurz, lang],
        "taetigkeit": ["Vortrieb"] * N + ["Stillstand"] * (len(kurz) + len(lang)),
        "dauer": np.r_[np.full(N, 45.0), np.full(len(kurz), 40.0), np.full(len(lang), 300.0)]}))


def _pruefen(starts, ber, laenge=4):
    y = np.full(N, 10.0)
    for s in starts:
        y[s:s + laenge] = 20.0
    rt = pd.DataFrame({"ring": np.arange(N), "se_rot_median": y})
    band = {"Sand": {"band": True, "lo": 5.0, "hi": 15.0}}
    return bd.pruefen(rt, band, "se_rot_median", pd.Series(["Sand"] * N), berichte_df=ber)


def test_dichtes_protokoll_erklaert_alles_auch_zufaellig():
    """Die Falle aus S19: die geplante Regel erklaert fast jeden Lauf, verschobene Belege aber auch."""
    rng = np.random.default_rng(5)
    z = _pruefen(np.arange(20, 1180, 40) + rng.integers(0, 20, 29), _protokoll(rng, 0.35, [3]))["zusammenfassung"]
    g = z["gegen_zufall"]["regeln"]["geplant"]
    assert z["h10_anteil_erklaert"] > 0.9 and g["anteil"] > 0.9 and g["zufall"] > 0.9 and not g["ueber_zufall"]
    assert z["urteil"]["gestuetzt"] is False and "nicht gestützt" in z["urteil"]["text"]


def test_echte_ursache_am_rand_wird_erkannt():
    rng = np.random.default_rng(6)
    starts = np.arange(20, 1180, 40) + rng.integers(0, 20, 29)
    z = _pruefen(starts, _protokoll(rng, 0.35, starts[::2] - 1))["zusammenfassung"]["gegen_zufall"]["regeln"]
    assert z["rand"]["ueber_zufall"] and z["rand"]["anteil"] > 0.5 and z["rand"]["zufall"] < 0.2
    assert not z["geplant"]["ueber_zufall"]                                     # dieselben Ursachen, die Regel sieht sie nicht


def test_ohne_ursache_selten_ueber_dem_zufall():
    """Groesse des Tests: ohne Zusammenhang schlaegt die Regel am Rand selten an (Grenze 0,025)."""
    treffer = 0
    for seed in range(60):
        rng = np.random.default_rng(seed)
        lang = np.sort(rng.choice(N, 60, replace=False))
        z = _pruefen(np.arange(20, 1180, 40) + rng.integers(0, 30, 29), _protokoll(rng, 0.2, lang))["zusammenfassung"]
        treffer += z["gegen_zufall"]["regeln"]["rand"]["ueber_zufall"]
    assert treffer <= 5                                                       # P(> 5 | n = 60, p = 0,025) ≈ 0,003


def test_alle_laeufe_erklaert_ohne_scheingenaues_intervall():
    dicht = gp._regel(np.ones((12, 100), bool), np.ones(12), bootstrap=100, seed=0)
    assert dicht["ki95"] is None and not dicht["ueber_zufall"]                 # verschoben auch alles erklaert
    selten = np.zeros((12, 100), bool)
    selten[:, 0] = True
    assert gp._regel(selten, np.ones(12), bootstrap=100, seed=0)["ueber_zufall"]


def test_verschiebung_wie_langsam_gerechnet():
    rng = np.random.default_rng(2)
    b, stellen = rng.random(50) < 0.2, [np.array([3, 4, 9]), np.array([20]), np.array([48, 49])]
    schnell = gp._treffer(b, stellen)
    for s in range(50):
        assert [bool(np.roll(b, s)[i].any()) for i in stellen] == schnell[:, s].tolist()


def test_geplante_regel_ist_die_der_einordnung(p00_paket, referenz):
    """Ohne Verschiebung zaehlt die Gegenprobe genau die Laeufe als erklaert, die die Pruefung so einordnet (hier
    liegt jedes Fenster ganz im Bereich mit Band)."""
    rt = p00_paket.tabelle("ringtabelle")
    b, _ = ln._band(rt, p00_paket.tabelle("bohrungsfenster"), referenz, p00_paket, halbbreite=5.0)
    g = b["zusammenfassung"]["gegen_zufall"]
    ber = bd.berichte(p00_paket.tabelle("schichtberichte"))
    grenzen = (int(rt["ring"].min()), int(rt["ring"].max()))
    anlauf = set(rt.loc[rt["anlaufphase"].astype(str) == "ja", "ring"])
    im = [l for l in b["laeufe"] if bd._abgedeckt(l["von"], l["bis"], ber, grenzen)[0]
          and not set(range(l["von"], l["bis"] + 1)) & anlauf]
    assert g["laeufe"] == len(im) > 0
    assert g["regeln"]["geplant"]["anteil"] == pytest.approx(np.mean([l["klasse"] in ("maschine", "betrieb") for l in im]))


def test_belege_auf_nicht_pruefbaren_ringen_verzerren_nicht():
    """Lange Stillstaende nur dort, wo die Klasse kein Band hat: sie duerfen weder erklaeren noch den Zufall heben."""
    rng = np.random.default_rng(7)
    y = np.full(N, 10.0)
    for s in np.arange(20, 580, 30):
        y[s:s + 4] = 20.0
    kl = pd.Series(np.where(np.arange(N) < 600, "Sand", "Kies"))
    lang = np.sort(rng.choice(np.arange(610, N), 200, replace=False))
    z = bd.pruefen(pd.DataFrame({"ring": np.arange(N), "se_rot_median": y}), {"Sand": {"band": True, "lo": 5.0, "hi": 15.0}},
                   "se_rot_median", kl, berichte_df=_protokoll(rng, 0.0, lang))["zusammenfassung"]["gegen_zufall"]
    assert z["bereich_ringe"] == 600 and z["regeln"]["rand"]["anteil"] == z["regeln"]["rand"]["zufall"] == 0


def test_ohne_belege_kein_vergleich():
    z = _pruefen([50, 200], None)["zusammenfassung"]
    assert z["gegen_zufall"]["regeln"] == {} and "keine Belege" in z["gegen_zufall"]["grund"]
    assert z["urteil"]["gestuetzt"] is None and len(gegenprobe_text(z)) == 3
