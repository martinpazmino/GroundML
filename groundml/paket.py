"""Pakete der Ground Family (ground-package/0.1): lesen, pruefen, schreiben (docs/04).

GroundML liest das Paket von GroundTunnel (from ground-tunnel, next ground-ml): die Ringtabelle und die
Bohrungsfenster als Tabellen der Themen ``ringtabelle`` und ``bohrungsfenster``; es erbt das Paket von GroundModel
(``inherits``), aus dem der Pruefstand der Bohrungen kommt. GroundML schreibt sein eigenes Paket (from ground-ml,
next ground-twin) mit der Vorhersage je Ring und der Bewertung; es erbt das Paket, aus dem es gelernt hat.

Ein ZIP wird sicher entpackt (kein absoluter Pfad, kein ``..``, kein Laufwerk, kein Link). Geprueft wird wie in
GroundTunnel (dort paket.py): Schema, sha256 jeder Datei, Version des Woerterbuchs, lokale geerbte Manifeste.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import jsonschema
import pandas as pd

from . import APP, DATEN
from .woerterbuch import Woerterbuch, standard

PAKET = "ground-package/0.1"
MANIFEST = "ground-package.json"
SCHEMA = DATEN / "ground-package-0.1.schema.json"
MAX_KETTE = 10                                     # so viele Pakete darf eine Erbfolge haben
MAX_ENTPACKT = 2 * 1024 ** 3                       # ein Paket entpackt hoechstens 2 GB


class PaketFehler(ValueError):
    pass


def sha256_datei(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _schema() -> dict:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def pruefen(manifest: dict, ordner: Path | None, w: Woerterbuch | None = None) -> list[str]:
    """Befunde zu einem Manifest (leer = gueltig); mit Ordner auch die Dateien und geerbten Manifeste."""
    w = w or standard()
    if not isinstance(manifest, dict):
        return [f"{MANIFEST} ist kein JSON-Objekt"]
    befunde = [f"{'/'.join(str(x) for x in e.path) or 'manifest'}: {e.message}"
               for e in sorted(jsonschema.Draft202012Validator(_schema()).iter_errors(manifest), key=str)]
    if befunde:
        return befunde
    if not w.passt(manifest["dictionary"]):
        befunde.append(f"dictionary: {manifest['dictionary']} passt nicht zu {w.kennung} (GroundML)")
    try:
        if datetime.fromisoformat(manifest["created"].replace("Z", "+00:00")).tzinfo is None:
            befunde.append("created: ohne Zeitzone")
    except ValueError:
        befunde.append(f"created: kein Zeitpunkt nach ISO 8601: {manifest['created']!r}")
    befunde += [f"files/{f['path']}: unbekanntes Thema {f['thema']!r}" for f in manifest["files"]
                if "thema" in f and f["thema"] not in {t["id"] for t in w.daten["themen"]}]
    if manifest["next"] == manifest["from"]:
        befunde.append("next ist dieselbe App wie from")
    if ordner is not None:
        for f in manifest["files"]:
            p = ordner / f["path"]
            if not p.is_file():
                befunde.append(f"files/{f['path']}: fehlt")
            elif "sha256" in f and sha256_datei(p) != f["sha256"]:
                befunde.append(f"files/{f['path']}: sha256 stimmt nicht")
        for e in manifest["inherits"]:
            if e["manifest"].lower().startswith(("http://", "https://")):
                continue                                         # entfernt: prueft, wer es holt
            if unsicherer_pfad(e["manifest"]):
                befunde.append(f"inherits: unsicherer Pfad {e['manifest']!r}")
                continue
            p = ordner / e["manifest"]
            if not p.is_file():
                befunde.append(f"inherits/{e['manifest']}: fehlt")
            elif sha256_datei(p) != e["sha256"]:
                befunde.append(f"inherits/{e['manifest']}: sha256 stimmt nicht")
    return befunde


@dataclass
class Paket:
    ordner: Path
    manifest: dict
    befunde: list[str]
    geerbt: list["Paket"] = field(default_factory=list)

    @property
    def gueltig(self) -> bool:
        return not self.befunde

    @property
    def von(self) -> str:
        return self.manifest.get("from", "")

    def alle_befunde(self) -> list[str]:
        """Befunde dieses Pakets und seiner geerbten Pakete; die geerbten machen dieses nicht ungueltig."""
        return [*self.befunde, *(x for g in self.geerbt for x in g.alle_befunde())]

    def datei(self, *, thema: str | None = None, typ: str | None = None) -> Path | None:
        for f in self.manifest.get("files", []):
            if (thema is None or f.get("thema") == thema) and (typ is None or f.get("type") == typ):
                return self.ordner / f["path"]
        return None

    def tabelle(self, thema: str) -> pd.DataFrame | None:
        """Tabelle eines Themas (Parquet oder CSV); None, wenn das Paket sie nicht hat."""
        p = self.datei(thema=thema)
        if p is None:
            return None
        return pd.read_parquet(p) if p.suffix.lower() == ".parquet" else pd.read_csv(p)

    def kette(self) -> list[str]:
        """Herkunft als Kette der Apps, die neueste zuerst (ground-tunnel ← ground-model)."""
        return [self.von] + [a for g in self.geerbt for a in g.kette()]

    def herkunft(self, app: str) -> dict:
        """herkunft.json des naechsten geerbten Pakets dieser App (Pruefstand der Bohrungen aus GroundModel)."""
        for p in [self, *[x for g in self.geerbt for x in g._alle()]]:
            if p.von == app:
                h = p.datei(typ="Herkunft")
                return json.loads(h.read_text(encoding="utf-8")) if h and h.is_file() else {}
        return {}

    def _alle(self) -> list["Paket"]:
        return [self, *[x for g in self.geerbt for x in g._alle()]]


def unsicherer_pfad(name: str) -> bool:
    """Ein relativer Pfad eines Pakets darf nicht aus dem Paket fuehren: kein absoluter Pfad, kein Backslash, kein
    '..', kein Laufwerksbuchstabe, nicht leer."""
    teile = Path(name).parts
    return (not name or name.startswith(("/", "\\")) or "\\" in name or ".." in teile
            or bool(re.match(r"^[A-Za-z]:", name)))


def _entpacken(zip_pfad: Path, ziel: Path) -> None:
    with zipfile.ZipFile(zip_pfad) as z:
        eintraege = [i for i in z.infolist() if not i.is_dir()]
        if sum(i.file_size for i in eintraege) > MAX_ENTPACKT:
            raise PaketFehler("ZIP entpackt zu gross")
        for i in eintraege:
            if unsicherer_pfad(i.filename) or stat.S_ISLNK(i.external_attr >> 16):
                raise PaketFehler(f"unsicherer Pfad im ZIP: {i.filename!r}")
        for i in eintraege:
            p = ziel / i.filename
            p.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as quelle, open(p, "wb") as senke:
                shutil.copyfileobj(quelle, senke)


def lesen(pfad: Path | str, w: Woerterbuch | None = None, *, ablage: Path | None = None,
          _kette: tuple[Path, ...] = ()) -> Paket:
    """Paket aus einem Ordner, einem Manifest oder einem ZIP; ein ZIP wird nach ``ablage`` (sonst in einen
    temporaeren Ordner) entpackt. Geerbte lokale Pakete werden mitgelesen."""
    pfad = Path(pfad)
    if pfad.is_file() and pfad.suffix.lower() == ".zip":
        ziel = ablage or Path(tempfile.mkdtemp(prefix="groundml-"))
        _entpacken(pfad, ziel)
        manifeste = sorted(ziel.rglob(MANIFEST), key=lambda p: len(p.parts))
        if not manifeste:
            raise PaketFehler(f"{MANIFEST} fehlt im ZIP")
        pfad = manifeste[0]
    if pfad.is_dir():
        pfad = pfad / MANIFEST
    if not pfad.is_file():
        raise PaketFehler(f"kein {MANIFEST}: {pfad}")
    try:
        manifest = json.loads(pfad.read_text(encoding="utf-8"))
    except ValueError as e:                                      # kein JSON oder kein UTF-8
        raise PaketFehler(f"{MANIFEST} ist kein JSON: {e}") from e
    if not isinstance(manifest, dict):
        raise PaketFehler(f"{MANIFEST} ist kein JSON-Objekt")
    ordner = pfad.parent
    paket = Paket(ordner, manifest, pruefen(manifest, ordner, w))
    _kette = (*_kette, pfad.resolve())
    for e in manifest["inherits"] if isinstance(manifest.get("inherits"), list) else []:
        name = e.get("manifest") if isinstance(e, dict) else None
        if not isinstance(name, str) or re.match(r"^[a-z]+://", name) or unsicherer_pfad(name):
            continue                                             # steht in den Befunden oder liegt entfernt
        p = ordner / name
        if p.resolve() in _kette:
            paket.befunde.append(f"inherits/{name}: das Paket erbt sich selbst")
        elif len(_kette) >= MAX_KETTE:
            paket.befunde.append(f"inherits/{name}: Kette länger als {MAX_KETTE} Pakete")
        elif p.is_file():
            paket.geerbt.append(lesen(p, w, _kette=_kette))
    return paket


def schreiben(ordner: Path | str, projekt: str, dateien: list[dict], *, crs: str | None, erbt: list[dict] | None = None,
              naechste: str | None = "ground-twin", w: Woerterbuch | None = None,
              erstellt: datetime | None = None) -> Path:
    """Manifest des Pakets von GroundML schreiben (atomar), erst wenn es die Pruefung besteht."""
    ordner = Path(ordner)
    w = w or standard()
    m = {"package": PAKET, "project": projekt, "from": APP, "next": naechste, "dictionary": w.kennung, "crs": crs,
         "created": (erstellt or datetime.now(timezone.utc)).astimezone(timezone.utc).replace(microsecond=0)
         .isoformat().replace("+00:00", "Z"),
         "files": dateien, "inherits": erbt or []}
    befunde = pruefen(m, ordner, w)
    if befunde:
        raise PaketFehler("; ".join(befunde))
    p = ordner / MANIFEST
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    return p


def kopieren(p: Paket, ziel: Path) -> None:
    """Ein gelesenes Paket mit seinen Dateien und den lokal geerbten Paketen nach ``ziel``, mit denselben relativen
    Pfaden: so bleibt die Kette (ground-ml ← ground-tunnel ← ground-model) mit ihren Daten pruefbar."""
    ziel.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(p.ordner / MANIFEST, ziel / MANIFEST)
    for f in p.manifest.get("files", []):
        q = p.ordner / f["path"]
        if q.is_file():
            (ziel / f["path"]).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(q, ziel / f["path"])
    basis = p.ordner.resolve()
    for g in p.geerbt:
        unter = g.ordner.resolve()
        if not unter.is_relative_to(basis):
            raise PaketFehler(f"geerbtes Paket liegt außerhalb des Pakets: {g.ordner}")
        kopieren(g, ziel / unter.relative_to(basis))


def datei_eintrag(ordner: Path, pfad: str, typ: str, *, thema: str | None = None, zeilen: int | None = None) -> dict:
    e: dict = {"path": pfad, "type": typ}
    if thema:
        e["thema"] = thema
    e["sha256"] = sha256_datei(ordner / pfad)
    if zeilen is not None:
        e["rows"] = zeilen
    return e
