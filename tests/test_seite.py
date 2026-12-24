"""Seite im Stil von Orange (docs/06): Arbeitsplatz, API, Uebergabe mit ?pkg= als Dateien, Laeufe mit Fortschritt,
Ausgabe; die Seite selbst ohne fremde Quellen (ML8). Alles mit P00 (ML7)."""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from groundml import PAKETORDNER, WURZEL
from groundml import paket as pk
from groundml.arbeitsplatz import Arbeitsplatz, ArbeitsplatzFehler
from groundml.server import app_bauen

WEB = PAKETORDNER / "web"


@pytest.fixture(scope="module")
def ap(tmp_path_factory):
    a = Arbeitsplatz(tmp_path_factory.mktemp("arbeit"))
    a.paket_demo()
    return a


@pytest.fixture(scope="module")
def lauf(ap):
    """Ein fertiger Lauf (im selben Faden gerechnet, damit der Test nicht wartet)."""
    return ap.lauf_starten("p00-0", {"bootstrap": 200}, im_hintergrund=False)


def test_paket_ansicht_zeigt_fenster_mit_grund_und_rollen(ap):
    a = ap.paket_ansicht("p00-0")
    assert a["paket"]["kette"] == ["ground-tunnel", "ground-model"] and a["paket"]["ungeprueft"] == ["B3"]
    ref = [f for f in a["fenster"] if f["referenz"]]
    aus = [f for f in a["fenster"] if not f["referenz"]]
    assert ref and aus and all(f["grund"] for f in aus) and all(f["grund"] is None for f in ref)
    assert {f["geprueft"] for f in a["fenster"]} <= {True, False, None}
    rollen = {s["spalte"]: s for s in a["spalten"]}
    assert rollen["tpi_median"]["merkmal"] and rollen["tpi_median"]["standard"]
    assert not rollen["station"]["merkmal"] and rollen["station"]["grund"].startswith("Schlüssel")
    assert not rollen["laengsschnitt_einheit"]["merkmal"] and rollen["ortsbrust_einheit"]["grund"].startswith("Klasse")
    # andere Halbbreite, ungepruefte heraus
    b = ap.paket_ansicht("p00-0", halbbreite=10.0, ohne_ungepruefte=True)
    assert b["halbbreite"] == 10.0 and any(f["grund"] == "Bohrung in GroundModel ungeprüft" for f in b["fenster"])


def test_lauf_meldet_schritte_und_liefert_alles_fuer_die_seite(ap, lauf):
    z = ap.lauf_zustand(lauf)
    assert z["zustand"] == "fertig" and z["schritte"] == ["paket", "datenlage", "referenz", "kennwerte", "bewertung", "robustheit",
                                                       "vorhersage", "band", "stillstaende", "zusammensetzung", "h09", "ausgabe"]
    e = ap.lauf_ergebnis(lauf)
    b = e["bericht"]
    assert b["gewaehlt"] and set(b["lobo"]["vorhersagen"]) == {z["modell"] for z in b["bewertung"]}
    assert len(b["lobo"]["fenster"]) == b["fenster"] and all(len(v) == b["fenster"] for v in b["lobo"]["vorhersagen"].values())
    assert len(e["ringe"]) == 700 and {"vorhersage", "konforme_menge", "anwendbar", "laengsschnitt_einheit", "band_wert",
                                       "band_lo", "band_hi", "band_flag", "abweichung"} <= set(e["ringe"][0])
    assert {"kennwerte", "robustheit", "band", "zusammensetzung"} <= set(b)
    json.dumps(e)                                              # alles JSON (keine NaN als Zahl)
    daten, name = ap.lauf_zip(lauf)
    assert name.startswith("p00_ground-ml_")
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        m = json.loads(z.read(pk.MANIFEST))
        assert (m["from"], m["next"]) == ("ground-ml", "ground-twin") and "geerbt/ground-tunnel/ground-package.json" in z.namelist()
    assert ap.lauf_csv(lauf).startswith(b"ring,")


@pytest.mark.parametrize("e, teil", [({"halbbreite": 3}, "Halbbreite"), ({"alpha": 0.05}, "Irrtumsrate"),
                                     ({"bootstrap": 7}, "Bootstrap"), ({"lerner": ["svm"]}, "Lerner"),
                                     ({"lerner": []}, "Lerner"), ({"merkmale": []}, "Merkmale")])
def test_nur_was_der_kern_anbietet(e, teil):
    with pytest.raises(ArbeitsplatzFehler, match=teil):
        Arbeitsplatz.einstellungen_pruefen(e)


def test_leckage_im_lauf_ist_ein_fehler_kein_absturz(ap):
    id = ap.lauf_starten("p00-0", {"merkmale": ["station"], "bootstrap": 200}, im_hintergrund=False)
    z = ap.lauf_zustand(id)
    assert z["zustand"] == "fehler" and "Schlüssel" in z["fehler"]
    with pytest.raises(ArbeitsplatzFehler, match="nicht fertig"):
        ap.lauf_zip(id)


def test_pkg_dateien_wie_die_seite_sie_holt(ap, tmp_path):
    """?pkg=: die Seite holt Manifest, Dateien und geerbte Pakete und schickt sie mit relativen Pfaden."""
    inhalt = ap.wurzel / "pakete" / "p00-0" / "inhalt"
    dateien = {p.relative_to(inhalt).as_posix(): p.read_bytes() for p in inhalt.rglob("*") if p.is_file()}
    u = ap.paket_dateien(dateien, "http://localhost:8600/paket/abc/ground-package.json")
    assert u["gueltig"] and u["kette"] == ["ground-tunnel", "ground-model"] and u["name"] == "p00 von ground-tunnel"
    assert ap.paket_dateien(dateien, "x")["id"] == u["id"]                     # dieselben Dateien: dasselbe Paket
    with pytest.raises(ArbeitsplatzFehler, match="unsicherer Pfad"):
        ap.paket_dateien({**dateien, "../boese.txt": b"x"}, "x")
    with pytest.raises(ArbeitsplatzFehler, match="fehlt"):
        ap.paket_dateien({"a.txt": b"x"}, "x")


def test_api_von_ende_zu_ende(tmp_path):
    c = TestClient(app_bauen(tmp_path / "arbeit"))
    assert c.get("/gesund").json() == {"ok": True}
    info = c.get("/api/info").json()
    assert info["app"] == "ground-ml" and info["woerterbuch"] == "ground-dict@0.11"
    assert c.get("/api/pakete").json() == []
    assert c.post("/api/paket/demo").status_code in (404, 405)      # ein Beispiel in der Familie (ML25): kein P00
    p = Arbeitsplatz(tmp_path / "arbeit").paket_demo()               # P00 bleibt Testdaten, nicht auf der Seite
    # dasselbe Paket als ZIP hochgeladen
    puffer = io.BytesIO()
    inhalt = tmp_path / "arbeit" / "pakete" / p["id"] / "inhalt"
    with zipfile.ZipFile(puffer, "w") as z:
        for f in inhalt.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(inhalt).as_posix())
    r = c.post("/api/paket", files={"datei": ("p00.zip", puffer.getvalue(), "application/zip")})
    assert r.status_code == 200 and r.json()["gueltig"]
    assert c.post("/api/paket", files={"datei": ("x.zip", b"kein zip", "application/zip")}).status_code == 422
    assert len(c.get("/api/pakete").json()) == 2
    assert c.get(f"/api/paket/{p['id']}?halbbreite=5").json()["klassen"]
    assert c.post(f"/api/paket/{p['id']}/lauf", json={"halbbreite": 3}).status_code == 422
    l = c.post(f"/api/paket/{p['id']}/lauf", json={"bootstrap": 200, "lerner": ["lr"]}).json()
    assert l["zustand"] in ("wartet", "laeuft")
    for _ in range(240):
        z = c.get(f"/api/lauf/{l['id']}").json()
        if z["zustand"]["zustand"] in ("fertig", "fehler"):
            break
        time.sleep(0.5)
    assert z["zustand"]["zustand"] == "fertig", z["zustand"]
    assert [m["modell"] for m in z["bericht"]["bewertung"] if not m["baseline"]] == ["Logistische Regression (L2)"]
    assert c.get(f"/api/paket/{p['id']}/laeufe").json()[0]["id"] == l["id"]
    assert c.get(f"/api/lauf/{l['id']}/paket.zip").headers["content-type"] == "application/zip"
    assert c.get(f"/api/lauf/{l['id']}/vorhersage.csv").status_code == 200
    assert c.get("/api/lauf/000000000000").status_code == 404 and c.get("/api/paket/gibt-es-nicht").status_code == 404
    assert c.get("/api/paket/..%2Fx").status_code in (400, 404)
    assert c.delete(f"/api/paket/{p['id']}").json() == {"entfernt": p["id"], "daten_noch_in_laeufen": [l["id"]]}   # ML30
    assert c.get("/api/workflow.ows").text.startswith("<?xml")


def test_passwort_schuetzt_alles_ausser_gesund(tmp_path, monkeypatch):
    monkeypatch.setenv("GROUNDML_PASSWORT", "geheim-im-test")
    c = TestClient(app_bauen(tmp_path / "a"))
    assert c.get("/gesund").status_code == 200
    assert c.get("/api/info").status_code == 401
    assert c.get("/api/info", auth=("groundml", "geheim-im-test")).status_code == 200


def test_seite_laedt_nur_eigene_dateien():
    """ML8: keine Bibliothek aus dem Netz; jede Datei, die index.html nennt, liegt in groundml/web."""
    html = (WEB / "index.html").read_text("utf-8")
    quellen = re.findall(r'(?:src|href)="([^"#]+)"', html)
    assert quellen and not [q for q in quellen if re.match(r"^(https?:)?//", q)]
    for q in quellen:
        if q.startswith("/static/"):
            assert (WEB / q[len("/static/"):]).is_file(), q
    for js in WEB.glob("*.js"):
        text = js.read_text("utf-8")
        assert "innerHTML" not in text, f"{js.name}: Daten nur als Text einsetzen"
        assert not re.search(r"""(?:fetch|import)\(\s*["'`]https?://""", text), js.name


@pytest.mark.skipif(shutil.which("node") is None, reason="ohne Node keine Syntaxpruefung")
def test_skripte_der_seite_sind_gueltig():
    for js in WEB.glob("*.js"):
        r = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


def _kennungen(js: str, liste: str) -> list[str]:
    block = js[js.index(f"const {liste} = ["):]
    return re.findall(r'\{ id: "(\w+)"', block[:block.index("\n];")])


def test_jede_ansicht_ist_erreichbar():
    """ML31: jeder Knoten hat ein Widget; Verbindungen, Schritte und Verweise des Ueberblicks nennen nur, was es gibt."""
    app, widgets, ueber = ((WEB / n).read_text("utf-8") for n in ("app.js", "widgets.js", "ueberblick.js"))
    knoten, ansichten = _kennungen(app, "KNOTEN"), _kennungen(app, "ANSICHTEN")
    assert ansichten == ["ueberblick", "workflow"] and len(knoten) == 19
    werk = widgets[widgets.index("const WIDGETS = {"):]
    assert [k for k in knoten if not re.search(rf"^  {k}\(steuerung, haupt, fuss\)", werk, re.M)] == []
    block = app[app.index("const VERBINDUNGEN"):app.index("const SCHRITT_KNOTEN")]
    assert {x for v in re.findall(r'\["(\w+)", "(\w+)", "', block) for x in v} <= set(knoten)
    ziele = {z for liste in re.findall(r'\[((?:"[a-z0-9]+"(?:, )?)+)\]\)', ueber) for z in re.findall(r'"(\w+)"', liste)}
    assert ziele and ziele <= set(knoten)


def test_ueberblick_liest_nur_was_bericht_und_datenlage_haben(ap, lauf):
    """ML31: der Ueberblick rechnet nichts (ML2). Jedes Feld, das er nennt, steht im Bericht oder in der Datenlage."""
    b, a = ap.lauf_ergebnis(lauf)["bericht"], ap.paket_ansicht("p00-0", halbbreite=5.0)
    e = a["datenlage"]["empfehlung"]
    assert {"status"} <= set(e["ablaeufe"][0]) and "lernen_moeglich" in e
    assert {"modell", "gewaehlt", "balanced_accuracy", "balanced_accuracy_lo", "balanced_accuracy_hi"} <= set(b["bewertung"][0])
    assert b["gegen_huerde"]["huerde"] in {z["modell"] for z in b["bewertung"]}
    assert {"ringe_innen", "ringe"} <= set(b["anwendbarkeit"]) and {"abdeckung", "abdeckung_lo", "abdeckung_hi", "soll", "n"} <= set(b["konform"])
    z = b["band"]["zusammenfassung"]
    assert {"ausserhalb", "ringe_mit_band"} <= set(z)
    assert {"maschine", "betrieb", "geologie_moeglich", "unerklaert_kurz", "nicht_pruefbar"} == set(z["je_klasse"])
    assert sum(z["je_klasse"].values()) == z["ausserhalb"]
    assert {"klasse", "ringe", "ausserhalb", "anteil", "soll", "ki95", "ueberschuss"} == set(z["gegen_soll"][0])     # ML32
    assert z["gegen_soll"][0]["klasse"] is None and all(s["klasse"] for s in z["gegen_soll"][1:])                # erst alle, dann je Klasse
    assert {"anteil", "zufall", "p", "laeufe", "ueber_zufall"} <= set(z["gegen_zufall"]["regeln"]["geplant"])
    assert z["urteil"]["stand"] in {"mehr", "nicht_mehr", "offen"} and "gestuetzt" in z["urteil"]
    assert isinstance(b["einordnung"], list) and isinstance(b["hinweise"], list)
    text = (WEB / "ueberblick.js").read_text("utf-8")
    assert 'mehr: "warn", nicht_mehr: "ok", offen: "offen"' in text                 # ML32: nur Belegtes ist eine Warnung
    assert "b.einordnung" in text and "b.hinweise" in text                          # die Vorbehalte stehen immer daneben


@pytest.mark.skipif(shutil.which("node") is None, reason="ohne Node nicht ausfuehrbar")
def test_dezimalkomma_aendert_nur_zahlen():
    """ML31: Saetze des Kerns mit Komma; Paragraphen, Versionen und Kennungen bleiben."""
    js = (WEB / "app.js").read_text("utf-8")
    satz = re.search(r"^const satz = .*$", js, re.M).group(0)
    faelle = {"über der Hürde (+0.14): 95 % [+0.00, +0.37], p = 0.24": "über der Hürde (+0,14): 95 % [+0,00; +0,37], p = 0,24",
              "Versatz 38.0 m > 25 m": "Versatz 38,0 m > 25 m", "F09 §9.4, D6.1 A, ground-dict@0.11": "F09 §9.4, D6.1 A, ground-dict@0.11",
              "Data Dictionary 0.11.0": "Data Dictionary 0.11.0"}
    r = subprocess.run(["node", "-e", f"{satz}\nconsole.log(JSON.stringify({json.dumps(list(faelle))}.map(satz)))"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == list(faelle.values())


def test_jede_route_steht_in_docs_06():
    text = (WURZEL / "docs" / "06_web_page.md").read_text("utf-8")
    routen = {(m, r.path) for r in app_bauen(WURZEL / "arbeit_test_nicht_angelegt").routes
              for m in getattr(r, "methods", None) or [] if r.path.startswith("/api") and m != "HEAD"}
    assert sorted(f"{m} {p}" for m, p in routen if f"`{m} {p}`" not in text) == []


def test_server_startet_ohne_browser_und_start_bat_passt(monkeypatch, capsys):
    """Windows: start.bat startet dieselbe Seite; --kein-browser oeffnet nichts (Cloud, CI)."""
    from groundml import __main__ as cli
    from groundml import server
    aufrufe = []
    monkeypatch.setattr(server, "starten", lambda **k: aufrufe.append(k))
    monkeypatch.setattr("threading.Timer", lambda *a, **k: pytest.fail("Browser trotz --kein-browser"))
    assert cli.main(["server", "--kein-browser", "--port", "8799", "--arbeit", "x"]) == 0
    assert aufrufe == [{"port": 8799, "host": "127.0.0.1", "arbeit": "x"}]
    bat = (WURZEL / "start.bat").read_text("utf-8")
    assert "-m groundml server --port 8700" in bat and "constraints.txt" in bat



def test_ein_beispiel_auch_aus_groundtunnel(tmp_path):
    """ML25: das Paket des Beispielvortriebs, das GroundTunnel weitergibt (?pkg= oder ZIP), ist dasselbe Beispiel:
    es ersetzt die Kopie unter derselben Kennung, und »Beispielvortrieb laden« behaelt es."""
    from groundml.arbeitsplatz import BEISPIEL, BEISPIEL_ORDNER
    a = Arbeitsplatz(tmp_path / "arbeit")
    assert a.paket_beispiel()["quelle"] == "beispiel"
    dateien = {f.relative_to(BEISPIEL_ORDNER).as_posix(): f.read_bytes() for f in BEISPIEL_ORDNER.rglob("*") if f.is_file()}
    u = a.paket_dateien(dateien, "http://localhost:8600/paket/x/ground-package.json")
    assert u["id"] == BEISPIEL and u["gueltig"] and "GroundTunnel" in u["name"]
    assert [p["id"] for p in a.pakete()] == [BEISPIEL]
    assert a.paket_beispiel()["quelle"].startswith("http")          # die weitergegebene Kopie bleibt
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        for pfad, daten in dateien.items():
            z.writestr(pfad, daten)
    assert a.paket_zip("vortrieb.zip", puffer.getvalue())["id"] == BEISPIEL
    assert [p["id"] for p in a.pakete()] == [BEISPIEL]


def test_skripte_mit_version(tmp_path):
    """ML26: jede Datei aus /static/ steht mit ?v=<Hash ihres Inhalts> in der Seite, damit der Browser nach einem Update
    nie alte und neue Skripte mischt; Seite und Skripte mit Cache-Control: no-cache."""
    import hashlib
    c = TestClient(app_bauen(tmp_path / "arbeit"))
    r = c.get("/")
    assert r.headers["cache-control"] == "no-cache"
    for name in ("app.js", "widgets.js", "diagramme.js", "ueberblick.js", "stil.css"):
        v = hashlib.sha256((WEB / name).read_bytes()).hexdigest()[:10]
        assert f'/static/{name}?v={v}"' in r.text
        assert c.get(f"/static/{name}?v={v}").headers["cache-control"] == "no-cache"
