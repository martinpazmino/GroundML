"""Was neben dem Ergebnis steht (ML30): Sicherheit gegen die Huerde, Lauf ohne Stuetzdruck, Luecken der Ringe, robuste
Pakete. Die Daten sind synthetisch (P00) oder Zufall."""
from __future__ import annotations

import io
import json
import zipfile

import numpy as np
import pytest

from groundml import bewertung as bw
from groundml import kennwerte as kw
from groundml import lernen as ln
from groundml import paket as pk
from groundml import pruefungen as pf
from groundml import tabellen as tb
from groundml import versatz as vs


def _bew(wahr, **vorhersagen):
    """Bewertung aus fertigen Vorhersagen; Namen mit h_ sind Huerden."""
    wahr = np.asarray(wahr)
    k = int(wahr.max()) + 1
    erg = []
    for n, v in vorhersagen.items():
        v = np.asarray(v)
        p = np.zeros((len(v), k))
        p[v >= 0, v[v >= 0]] = 1
        erg.append(bw.Ergebnis(n, n.startswith("h_"), True, bw._metriken(wahr, v, p, k), {}, {}, {}, v, p))
    return bw.Bewertung([f"K{i}" for i in range(k)], np.array([f"B{i}" for i in range(len(wahr))]), wahr, erg, None)


def test_gegen_die_huerde_unterscheidet_zufall_von_signal():
    wahr = np.tile([0, 1, 2], 8)
    huerde = np.where(np.arange(24) % 2 == 0, wahr, (wahr + 1) % 3)
    klar = pf.gegen_huerde(_bew(wahr, h_a=huerde, gut=wahr), bootstrap=300)
    assert klar["huerde"] == "h_a" and klar["modelle"]["gut"]["lo"] > 0 and klar["p"] < 0.01
    knapp = huerde.copy()
    knapp[1] = wahr[1]                                              # ein Fenster besser: schlaegt die Huerde, mehr nicht
    schwach = pf.gegen_huerde(_bew(wahr, h_a=huerde, gut=knapp), bootstrap=300)
    assert schwach["modelle"]["gut"]["unterschied"] > 0 and schwach["modelle"]["gut"]["lo"] <= 0 and schwach["p"] > 0.2


def test_p_wert_ist_bei_zufall_gleichverteilt():
    """Drei Modelle ohne Signal gegen eine Huerde ohne Signal: p < 0.05 hoechstens etwa so oft, wie es heisst."""
    treffer = 0
    for seed in range(60):
        r = np.random.default_rng(seed)
        wahr = r.integers(0, 3, 15)
        b = _bew(np.r_[wahr, 0, 1, 2], h_a=r.integers(0, 3, 18), a=r.integers(0, 3, 18), b=r.integers(0, 3, 18), c=r.integers(0, 3, 18))
        treffer += pf.gegen_huerde(b, bootstrap=20, seed=seed)["p"] < 0.05
    assert treffer <= 8


def test_fremde_einheit_der_baseline_wird_nicht_erfunden(p00_paket):
    """Nennt die Interpolation eine Einheit, die keine Klasse der Referenz ist, steht diese im Bericht."""
    f = p00_paket.tabelle("bohrungsfenster")
    gut = f.index[f["ausschluss"].fillna("") == ""]
    f.loc[f["bohrung_id"] == f.loc[gut[0], "bohrung_id"], "interpolation_einheit"] = "unter Endteufe"
    referenz = tb.referenz(f)
    bew = bw.bewerten(referenz.tabelle, {"LDA": bw.LDALearner()}, bohrungen=referenz.bohrungen, bootstrap=20)
    aussen = [e for e in bew.ergebnisse if e.ohne_klasse]
    assert [e.name for e in aussen] == [bw.INTERPOLATION]
    lobo = ln.lobo_je_fenster(referenz.tabelle, bew)["vorhersagen"]
    for e in aussen:
        i = np.flatnonzero(e.vorhersage < 0)
        assert len(i) == e.ohne_klasse and all(lobo[e.name][j] == "unter Endteufe" for j in i)


def test_metriken_mit_fremder_einheit_haengen_nicht_an_der_reihenfolge():
    wahr, vorh = np.array([0, 0, 1, 1, 2, 2]), np.array([0, -1, 1, 1, 2, 0])
    a = bw._metriken(wahr, vorh, np.zeros((6, 3)), 3)
    um = np.array([2, 0, 1])
    b = bw._metriken(um[wahr], np.where(vorh < 0, -1, um[vorh]), np.zeros((6, 3)), 3)
    assert all(a[m] == pytest.approx(b[m]) for m in a) and a["balanced_accuracy"] == pytest.approx(2 / 3)


def test_ring_ohne_messwerte_bekommt_keine_vorhersage(p00_paket, referenz):
    ringe = p00_paket.tabelle("ringtabelle")
    m = [a.name for a in referenz.tabelle.domain.attributes]
    ringe.loc[ringe.index[:5], m] = np.nan
    ringe.loc[ringe.index[5], m[0]] = np.nan
    r = ln.je_ring(referenz.tabelle, tb.ringe(ringe, referenz.tabelle), bw.LDALearner())
    assert r["vorhersage"][:5] == [None] * 5 and r["mengen"][:5] == [[]] * 5 and np.isnan(r["proba"][:5]).all()
    assert r["vorhersage"][5] is not None and not r["anwendbarkeit"]["innen"][:6].any()
    assert r["fehlend"].tolist()[:7] == [len(m)] * 5 + [1, 0]


def test_versatzstudie_vergleicht_dieselben_fenster(p00_paket):
    """Teil b: jede Grenze zaehlt dieselben Fenster, auch wenn eine kleine Grenze in einem Fold nicht lernen kann; ohne
    Bohrung in der kleinsten Grenze steht dort ein Grund statt eines Abbruchs."""
    f = p00_paket.tabelle("bohrungsfenster").copy()
    weit = f["versatz"].abs() <= 10
    f.loc[weit, "versatz"] = 12.0
    b = vs.studie(f, bootstrap=20, lerner={"LDA": bw.LDALearner()})
    grenzen = b["b_lernen_weiter"]["grenzen"]
    ohne = [z for z in grenzen if z.get("fehler")]
    assert ohne and "fehler" in ohne[0] and len({z["fenster_bewertet"] for z in grenzen if not z.get("fehler")}) == 1


def test_kleine_klassen_koennen_nichts_trennen():
    """Zwei gegen zwei Fenster: der Bootstrap gibt [1, 1], der exakte Test kommt nie unter 0.05."""
    import pandas as pd
    d = pd.DataFrame({"x": [1.0, 2, 3, 4, *range(10, 18)], "k": list("AABB") + ["C"] * 8})
    z = kw.effektstaerken(d, ["x"], "k", bootstrap=50)["merkmale"][0]
    assert z["getrennte_paare"] == 3 and z["getrennt_belastbar"] == 2


def test_lauf_ist_aus_dem_paket_wiederholbar(p00):
    b = ln.ausfuehren(p00[0], bootstrap=20, seed=3, lerner={"LDA": bw.LDALearner()})
    lauf = b["lauf"]
    assert lauf["seed"] == 3 and lauf["bootstrap"] == 20 and lauf["ohne_ungepruefte"] is False
    assert {"Orange3", "scikit-learn", "numpy", "pandas"} <= set(lauf["bibliotheken"]) and len(lauf["code"]) == 12
    o = b["ohne_stuetzdruck"]
    assert "stuetzdruck_median" not in o["merkmale"] and o["bewertung"] and "gewaehlt" in o
    assert b["gegen_huerde"]["modelle"]["LDA"]["lo"] <= b["gegen_huerde"]["modelle"]["LDA"]["hi"]
    assert b["konform"]["nicht_gelernt"] == sorted({e["beobachtet"] for e in b["einzelfaelle"]})
    assert b["huerde_naechste_bohrung"]["balanced_accuracy"] is not None
    z = b["band"]["zusammenfassung"]["zufall"]
    assert z is None or z["laeufe_ab_k"] >= 0


def _zip(manifest) -> bytes:
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        z.writestr("ground-package.json", manifest if isinstance(manifest, (str, bytes)) else json.dumps(manifest))
    return puffer.getvalue()


@pytest.fixture
def client(tmp_path):
    from fastapi.testclient import TestClient

    from groundml.server import app_bauen
    return TestClient(app_bauen(tmp_path / "arbeit"))


def _manifest(p00):
    return json.loads(p00[0].read_text(encoding="utf-8")) if p00[0].is_file() else json.loads((p00[0] / pk.MANIFEST).read_text("utf-8"))


@pytest.mark.parametrize("art", ["liste", "erbt_text", "erbt_sich", "latin"])
def test_defektes_paket_macht_die_seite_nicht_unbrauchbar(client, p00, art):
    m = _manifest(p00)
    if art == "liste":
        m = [1, 2]
    elif art == "erbt_text":
        m["inherits"] = ["x"]
    elif art == "erbt_sich":
        m["inherits"] = [{"manifest": pk.MANIFEST, "sha256": "0" * 64, "from": "ground-model"}]
    else:
        m = "ä".encode("latin-1") * 9
    r = client.post("/api/paket", files={"datei": ("a.zip", _zip(m))})
    assert r.status_code in (200, 422), r.text
    assert client.get("/api/pakete").status_code == 200
    for p in client.get("/api/pakete").json():
        assert client.delete(f"/api/paket/{p['id']}").status_code == 200


def test_geerbter_pfad_bleibt_im_paket(p00):
    m = _manifest(p00)
    m["inherits"] = [{"manifest": "/etc/hostname", "sha256": "0" * 64, "from": "ground-model"}]
    b = pk.pruefen(m, p00[0].parent if p00[0].is_file() else p00[0])
    assert any("unsicherer Pfad" in x for x in b) and not any("sha256" in x for x in b)


def test_schreiben_nur_von_der_eigenen_seite(client):
    fremd = {"Sec-Fetch-Site": "cross-site"}
    assert client.post("/api/paket", files={"datei": ("a.zip", b"x")}, headers=fremd).status_code == 403
    assert client.post("/api/paket", files={"datei": ("a.zip", b"x")}).status_code == 422
    assert client.get("/api/pakete", headers=fremd).status_code == 200


def test_normiertes_band_braucht_zwei_bohrungen_und_eine_bekannte_klasse():
    import pandas as pd

    from groundml import band
    rng = np.random.default_rng(1)
    n = 30
    ref = pd.DataFrame({"y": rng.normal(50, 1, n), "vortriebsgeschwindigkeit_median": rng.normal(40, 5, n),
                        "_klasse": ["A"] * 20 + ["B"] * 10, "_bohrung": ["B1", "B2"] * 10 + ["B3"] * 10})
    s = "vortriebsgeschwindigkeit_median"
    r = band.normalisieren(ref, ref[["y", s]].iloc[:3], "y", pd.Series(["A", "B", "Fremd"]), sollwerte=(s,))
    assert set(r["band"]) == {"A"}                                 # B kommt nur aus einer Bohrung
    assert np.isfinite(r["residuum"][:2]).all() and np.isnan(r["residuum"][2])


def test_paket_loeschen_nennt_oder_loescht_die_laeufe(tmp_path, monkeypatch):
    from groundml.arbeitsplatz import Arbeitsplatz
    ap = Arbeitsplatz(tmp_path)
    for i, mit in enumerate((False, True)):
        id, lauf = f"{i}" * 12, f"a{i}" * 6
        (ap.wurzel / "pakete" / id).mkdir(parents=True)
        (ap.wurzel / "laeufe" / lauf / "paket").mkdir(parents=True)
        monkeypatch.setattr(ap, "laeufe", lambda _=None, lauf=lauf: [{"id": lauf, "zustand": "fertig"}])
        antwort = ap.paket_entfernen(id, mit_laeufen=mit)
        assert antwort["daten_noch_in_laeufen"] == ([] if mit else [lauf])
        assert (ap.wurzel / "laeufe" / lauf).exists() is not mit
