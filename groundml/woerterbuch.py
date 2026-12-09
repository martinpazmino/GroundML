"""Data Dictionary der Ground Family (ground-dict) und die Rollen, die GroundML daraus fuer Orange ableitet (docs/03 §2).

Das Woerterbuch gehoert GroundTunnel (dictionary/ground-dict.json dort); GroundML liest eine Kopie derselben Version
(groundml/daten, Herkunft in docs/04 §3). Eine Spalte der Tabellen von GroundTunnel heisst wie ihre Groesse, mit einem
Zusatz fuer die Kennzahl je Ring (``tpi_median``, ``tpi_iqr``), einer Instanz (``ortsbrust_anteil[Sand]``) oder
beidem (``stuetzdruck[oben]_median``, wie GroundTunnel es schreibt; ``stuetzdruck_median[oben]`` wird ebenso gelesen).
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
                             "77374c6eba84b63036dff061562732267988e3e973f3345f60164339b862eb72"),
        "ground-package-0.1.schema.json": ("schemas/ground-package-0.1.schema.json",
                                           "8737dc31385b8c25cdf1394fb2e9cdedcb81a16f580f2ebc8ad124ff67f43c2b"),
    },
}
ZUSAETZE = ("median", "iqr")
_SPALTE = re.compile(r"^(?P<id>[a-z][a-z0-9_]*?)(?:_(?P<zusatz>median|iqr))?(?:\[(?P<instanz>[^\]]+)\])?$")
# so schreibt GroundTunnel die Kennzahl einer Instanz: erst die Instanz, dann der Zusatz (stuetzdruck[oben]_median)
_SPALTE_INSTANZ_ZUSATZ = re.compile(r"^(?P<id>[a-z][a-z0-9_]*)\[(?P<instanz>[^\]]+)\]_(?P<zusatz>median|iqr)$")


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
                                           g.get("rolle", ""), dict(g.get("klasse_thema") or {}))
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
        m = _SPALTE.match(name) or _SPALTE_INSTANZ_ZUSATZ.match(name)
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
