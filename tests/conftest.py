"""Gemeinsame Daten der Tests: das synthetische Paket P00 (nie Projektdaten, Regel ML7)."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")       # Widgets ohne Bildschirm


@pytest.fixture(scope="session")
def p00(tmp_path_factory):
    from groundml import p00 as p
    ordner = tmp_path_factory.mktemp("p00")
    manifest, wahr = p.paket(ordner)
    return manifest, wahr


@pytest.fixture(scope="session")
def p00_paket(p00):
    from groundml import paket
    return paket.lesen(p00[0])


@pytest.fixture(scope="session")
def referenz(p00_paket):
    from groundml import tabellen
    return tabellen.referenz(p00_paket.tabelle("bohrungsfenster"), herkunft=p00_paket.herkunft("ground-model"))
