"""Data Dictionary der Ground Family (ground-dict) und die Rollen, die GroundML daraus fuer Orange ableitet (docs/03 §2).

Das Woerterbuch gehoert GroundTunnel (dictionary/ground-dict.json dort); GroundML liest eine Kopie derselben Version
(groundml/daten, Herkunft in docs/04 §3). Eine Spalte der Tabellen von GroundTunnel heisst wie ihre Groesse, mit einem
Zusatz fuer die Kennzahl je Ring (``tpi_median``, ``tpi_iqr``) oder einer Instanz (``ortsbrust_anteil[Sand]``).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import DATEN

DATEI = DATEN / "ground-dict.json"
# Herkunft der Kopien (docs/04 §3, ML10): GroundTunnel besitzt Woerterbuch und Paketschema; geaendert wird dort, hier
# nur byte-gleich kopiert und mit sha256 festgehalten (tests/test_kern.py).
QUELLE = {
    "repository": "martinpazmino/GroundTunnel",
    "dateien": {
        "ground-dict.json": ("dictionary/ground-dict.json",
                             "da238f61eed5d1ce931da2d8a80ec232c78b336d3834e8749151301d4952fe85"),
        "ground-package-0.1.schema.json": ("schemas/ground-package-0.1.schema.json",
                                           "8737dc31385b8c25cdf1394fb2e9cdedcb81a16f580f2ebc8ad124ff67f43c2b"),
        "ground-cards.json": ("dictionary/ground-cards.json",
                              "09a7101c9c6504110d37a84294a601585368972487a9219fd50b5d1574812ce1"),
    },
    "seite": {                                                # Erklaerungen der Seite (ML34), in groundml/web
        "karten.js": ("groundtunnel/web/karten.js",
                      "1a2adc84e674bbb4f3adf7f62dbe927f4aff0b38c7bd54be68214e2475dd41ad"),
        "karten.css": ("groundtunnel/web/karten.css",
                       "9a04ecd297aa3df950d85e0d9d4e0901c74f796134d7975ac2e7b85df71ffa04"),
    },
}
ZUSAETZE = ("median", "iqr")
_SPALTE = re.compile(r"^(?P<id>[a-z][a-z0-9_]*?)(?:_(?P<zusatz>median|iqr))?(?:\[(?P<instanz>[^\]]+)\])?$")


class WoerterbuchFehler(ValueError):
    pass


@dataclass(frozen=True)
class Groesse:
    id: str
    name: str
    themen: tuple[str, ...]
    typ: str
    einheit: str | None
    klasse: str                                     # beobachtung, interpretation, prognose, vorgabe
    rolle: str                                      # schluessel, antwort, sollwert, label, kontext, qualitaet
    klasse_thema: dict = field(default_factory=dict, hash=False, compare=False)
    soll_ist: str | None = None                     # soll = Vorgabe des Fahrers, ist = gemessen (wo die TBM beides kennt)

    def klasse_in(self, thema: str | None) -> str:
        """Erkenntnisstufe in einem Thema: dieselbe Spalte kann im Bohrungsfenster Beobachtung und im Ring Prognose
        sein (ortsbrust_einheit)."""
        return (self.klasse_thema or {}).get(thema or "", self.klasse)


class Woerterbuch:
    def __init__(self, daten: dict):
        if daten.get("woerterbuch") != "ground-dict":
            raise WoerterbuchFehler("kein ground-dict")
        self.daten = daten
        self.version: str = daten["version"]
        self._groessen = {g["id"]: Groesse(g["id"], g.get("name", g["id"]), tuple(g.get("themen", [])),
                                           g.get("typ", ""), g.get("einheit"), g.get("klasse", ""),
                                           g.get("rolle", ""), dict(g.get("klasse_thema") or {}),
                                           g.get("soll_ist"))
                          for g in daten["groessen"]}

    @property
    def kennung(self) -> str:
        """ground-dict@<major>.<minor>, wie im Manifest eines Pakets."""
        major, minor, *_ = self.version.split(".")
        return f"ground-dict@{major}.{minor}"

    def groesse(self, id: str) -> Groesse | None:
        return self._groessen.get(id)

    def spalte(self, name: str) -> tuple[Groesse | None, str | None, str | None]:
        """(Groesse, Zusatz, Instanz) einer Tabellenspalte; Groesse None, wenn sie nicht im Woerterbuch steht."""
        g = self._groessen.get(name)
        if g is not None:
            return g, None, None
        m = _SPALTE.match(name)
        if not m:
            return None, None, None
        g = self._groessen.get(m["id"])
        return (g, m["zusatz"], m["instanz"]) if g is not None else (None, None, None)

    def passt(self, kennung: str) -> bool:
        """Darf ein Paket mit dieser Woerterbuchversion gelesen werden (docs/03 §5 von GroundTunnel)? Unter 1.0 muss
        major.minor gleich sein, ab 1.0 der major-Teil, und das Paket darf nicht neuer sein."""
        m = re.fullmatch(r"ground-dict@(\d+)\.(\d+)(?:\.\d+)?", kennung or "")
        if not m:
            return False
        p_major, p_minor = int(m[1]), int(m[2])
        major, minor = (int(x) for x in self.version.split(".")[:2])
        if major == 0:
            return (p_major, p_minor) == (0, minor)
        return p_major == major and p_minor <= minor


def laden(pfad: Path | str) -> Woerterbuch:
    return Woerterbuch(json.loads(Path(pfad).read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def standard() -> Woerterbuch:
    return laden(DATEI)
