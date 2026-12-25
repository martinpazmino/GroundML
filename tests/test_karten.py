"""Erklaerungen (ML34): GroundML liest die Karten von GroundTunnel und haelt sich daran: jedes Merkmal und jedes Widget hat
eine Karte oder steht offen in der Liste ohne Karte, und kein Text der Seite traegt interne Kennungen."""
from __future__ import annotations

import importlib
import json
import re

import pytest
from fastapi.testclient import TestClient

from groundml import DATEN, PAKETORDNER
from groundml import tabellen as tb
from groundml.server import app_bauen
from groundml.woerterbuch import standard

WEB = PAKETORDNER / "web"
KARTEN = json.loads((DATEN / "ground-cards.json").read_text(encoding="utf-8"))
IDS = {k["id"] for k in KARTEN["karten"]}
# Entscheidungen, Hypothesen, Formelseiten, Forschungsfragen: im Code und in den Dokumenten, nie auf der Seite
KENNUNG = re.compile(r"\b(ML\d+|GT\d+|D\d\.\d|H(0\d|1[0-4])|F(0\d|1[0-4])|RQ\d|Z5|L01)\b")
MIT_BEZUG = {"frage", "vorgehensplan", "schritt"}            # eigener Abschnitt »Bezug zum Vorgehensplan der Arbeit«


def test_jedes_standardmerkmal_hat_eine_karte():
    w = standard()
    mit_karte = {g for k in KARTEN["karten"] for g in k["groessen"]}
    assert {w.spalte(m)[0].id for m in tb.STANDARD_MERKMALE} <= mit_karte


def test_jedes_widget_hat_eine_karte_oder_steht_in_der_liste():
    js = (WEB / "widgets.js").read_text(encoding="utf-8")
    block = js[js.index("const KARTEN_ZU = {"):js.index("function fensterZeigen")]
    ohne = set(re.findall(r'"(\w+)"', block[block.index("OHNE_KARTE"):]))
    zu = {k: re.findall(r'"(\w+)"', v) for k, v in re.findall(r"(\w+): \[([^\]]*)\]", block[:block.index("OHNE_KARTE")])}
    app = (WEB / "app.js").read_text(encoding="utf-8")
    knoten = set(re.findall(r'\{ id: "(\w+)", name: "[^"]+", kat:', app))
    assert len(knoten) >= 15 and set(zu) | ohne == knoten and not set(zu) & ohne
    assert {i for v in zu.values() for i in v} <= IDS


def test_rechenstellen_gibt_es():
    eigene = [i for k in KARTEN["karten"] for i in k["implementierung"] if i.startswith("groundml.")]
    assert eigene
    for stelle in eigene:
        modul, name = stelle.split(":")
        assert hasattr(importlib.import_module(modul), name), stelle


def kennungen_im_skript(text: str) -> list[str]:
    ohne = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    ohne = re.sub(r"(^|\s)//.*", "", ohne)
    return [m.group(0) for t in re.findall(r'"[^"\n]*"|`[^`]*`', ohne) for m in KENNUNG.finditer(t)]


@pytest.mark.parametrize("datei", ["app.js", "widgets.js", "diagramme.js", "ueberblick.js", "karten.js"])
def test_seite_ohne_interne_kennungen(datei):
    assert kennungen_im_skript((WEB / datei).read_text(encoding="utf-8")) == []


def test_pruefung_der_kennungen_greift():
    assert kennungen_im_skript('x = { text: "Beharrung (F14)" };  // ML32\n/* H10 */ y = `RQ2: ${a}`;') == ["F14", "RQ2"]


def _texte(x, schluessel=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _texte(v, k)
    elif isinstance(x, list):
        for v in x:
            yield from _texte(v, schluessel)
    elif isinstance(x, str) and schluessel not in MIT_BEZUG:
        yield x


def kennungen_im_bericht(bericht: dict) -> list[str]:
    return sorted({t for t in _texte(bericht) if KENNUNG.search(t)})


def test_route(tmp_path):
    r = TestClient(app_bauen(tmp_path)).get("/api/karten")
    assert r.status_code == 200 and r.json() == KARTEN
