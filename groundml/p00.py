"""Synthetischer Vortrieb P00 als Paket von GroundTunnel (Datenklasse C: erfunden, nur fuer Tests und Demo).

Die Tabellen haben die Spalten der Ringtabelle und der Bohrungsfenster von GroundTunnel (dort auswertung.py); das
Paket erbt ein Paket von GroundModel mit herkunft.json (Pruefstand der Bohrungen). Gebaut so, dass die Lehren des
Vaults sichtbar werden:
- der wahre Boden wechselt an Grenzen, nahe einer Grenze ist die Ortsbrust gemischt;
- der Laengsschnitt legt jede Grenze in die Mitte zwischen die beiden Bohrungen, die sie einschliessen (eine
  Interpolation): an den Bohrungen stimmt er, dazwischen nicht immer (H12);
- die Kennzahlen je Ring folgen dem Boden mit Rauschen, das von Ring zu Ring traegt (AR(1)): Nachbarringe sind sich
  aehnlich, zufaellige Splits schoenen (H09);
- der Stuetzdruck folgt dem erwarteten Boden (der Bediener stellt ihn nach dem Laengsschnitt ein, L01 Teil B);
- die Anlaufphase verzerrt die ersten Ringe (H08).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .woerterbuch import standard

KLASSEN = ("Quartärer Sand", "Geschiebemergel", "Tertiärer Ton")
# wahre Schichtfolge entlang der Station: (Beginn, Einheit)
SCHICHTEN = ((1000.0, "Quartärer Sand"), (1236.0, "Geschiebemergel"), (1511.0, "Tertiärer Ton"),
             (1797.0, "Quartärer Sand"), (2063.0, "Geschiebemergel"), (2290.0, "Tertiärer Ton"))
GEMISCHT_M = 8.0                       # ±m um eine wahre Grenze: gemischte Ortsbrust
# Mittel je Einheit: TPI [kNm/(mm/U)], FPI [kN/(mm/U)], SE_rot [MJ/m³], Penetration [mm/U]
MITTEL = {"Quartärer Sand": (190.0, 900.0, 7.0, 20.0), "Geschiebemergel": (380.0, 1450.0, 13.0, 12.0),
          "Tertiärer Ton": (300.0, 1250.0, 10.5, 14.0)}
STUETZDRUCK = {"Quartärer Sand": 2.3, "Geschiebemergel": 2.6, "Tertiärer Ton": 2.8}
RINGBREITE = 2.0
START = 1000.0
RINGE = 700
ANLAUF = 40
BOHRUNG_ABSTAND = 70.0


def _einheit(station: float, grenzen: tuple) -> str:
    out = grenzen[0][1]
    for beginn, e in grenzen:
        if station >= beginn:
            out = e
    return out


def wahrer_boden(station: float) -> str:
    for beginn, _ in SCHICHTEN[1:]:
        if abs(station - beginn) <= GEMISCHT_M:
            return "gemischt"
    return _einheit(station, SCHICHTEN)


def bohrungen() -> list[tuple[str, float, float]]:
    """(Kennung, Station, Versatz): alle 70 m, zwei mit grossem Versatz (> 25 m, kein Referenzfenster)."""
    rng = np.random.default_rng(7)
    out = []
    for i, s in enumerate(np.arange(START + 35.0, START + RINGE * RINGBREITE - 20.0, BOHRUNG_ABSTAND), start=1):
        versatz = 38.0 if i in (5, 14) else float(np.round(rng.uniform(-15, 15), 1))
        out.append((f"B{i}", float(s), versatz))
    return out


def laengsschnitt_grenzen() -> tuple:
    """Jede wahre Grenze in die Mitte der Bohrungen, die sie einschliessen (nur Bohrungen mit Fenster zaehlen nicht:
    alle Bohrungen gehen in den Laengsschnitt ein)."""
    stationen = sorted(s for _, s, _ in bohrungen())
    neu = [SCHICHTEN[0]]
    for beginn, e in SCHICHTEN[1:]:
        vorher = max((s for s in stationen if s <= beginn), default=beginn)
        nachher = min((s for s in stationen if s > beginn), default=beginn)
        neu.append(((vorher + nachher) / 2.0, e))
    return tuple(neu)


def ringtabelle(seed: int = 0) -> tuple[pd.DataFrame, list[str]]:
    """Ringtabelle wie GroundTunnel sie schreibt, und der wahre Boden je Ring (nur fuer Tests, nicht im Paket)."""
    rng = np.random.default_rng(seed)
    progn = laengsschnitt_grenzen()
    boh = bohrungen()
    zeilen, wahr = [], []
    rauschen = np.zeros(4)
    for r in range(1, RINGE + 1):
        s = START + (r - 0.5) * RINGBREITE
        w = wahrer_boden(s)
        wahr.append(w)
        if w == "gemischt":
            nachbarn = [_einheit(s - GEMISCHT_M - 1, SCHICHTEN), _einheit(s + GEMISCHT_M + 1, SCHICHTEN)]
            mu = np.mean([MITTEL[n] for n in nachbarn], axis=0)
        else:
            mu = np.array(MITTEL[w])
        rauschen = 0.85 * rauschen + rng.normal(0, 1, 4) * np.array([0.06, 0.05, 0.06, 0.06])
        wert = mu * (1.0 + rauschen)
        anlauf = r <= ANLAUF
        if anlauf:
            wert = wert * np.array([1.25, 1.15, 1.25, 0.8])
        tpi, fpi, se, pen = wert
        erwartet = _einheit(s, progn)
        druck = STUETZDRUCK[erwartet] + rng.normal(0, 0.05)
        drehzahl = 1.4 + rng.normal(0, 0.03)
        name, station_b, _ = min(boh, key=lambda b: abs(b[1] - s))
        zeilen.append({
            "ring": r, "station_von": round(s - RINGBREITE / 2, 3), "station_bis": round(s + RINGBREITE / 2, 3),
            "station_schneidrad": round(s, 3), "anlaufphase": "ja" if anlauf else "nein", "datensaetze_vortrieb": 60,
            "vortriebsgeschwindigkeit_median": pen * drehzahl, "vortriebsgeschwindigkeit_iqr": abs(rng.normal(3, 1)),
            "penetration_median": pen, "penetration_iqr": abs(rng.normal(1.5, 0.4)),
            "schneidraddrehzahl_median": drehzahl, "schneidraddrehzahl_iqr": abs(rng.normal(0.05, 0.01)),
            "schneidraddrehmoment_median": tpi * pen / 1000.0, "schneidraddrehmoment_iqr": abs(rng.normal(0.3, 0.1)),
            "vorschubkraft_median": fpi * pen, "vorschubkraft_iqr": abs(rng.normal(800, 200)),
            "stuetzdruck_median": druck, "stuetzdruck_iqr": abs(rng.normal(0.05, 0.01)),
            "fpi_median": fpi, "fpi_iqr": abs(rng.normal(60, 15)), "tpi_median": tpi, "tpi_iqr": abs(rng.normal(15, 4)),
            "se_rot_median": se, "se_rot_iqr": abs(rng.normal(0.6, 0.15)),
            "ortsbrust_einheit": erwartet, "geo_quelle": "prognose", "naechste_bohrung": name,
            "abstand_bohrung": round(abs(station_b - s), 2), "fenster_id": None,
        })
    return pd.DataFrame(zeilen), wahr


def bohrungsfenster(ringe: pd.DataFrame) -> pd.DataFrame:
    """Fenster ±2, ±5, ±10 m je Bohrung mit den Ausschluessen von GroundTunnel (Versatz > 25 m, Anlaufphase,
    Schichtgrenze des Laengsschnitts im Fenster, weniger als 3 gueltige Ringe)."""
    progn = laengsschnitt_grenzen()
    kennzahlen = [c for c in ringe.columns if c.endswith(("_median", "_iqr"))]
    zeilen = []
    for name, s, versatz in bohrungen():
        for w in (5.0, 2.0, 10.0):
            drin = ringe[(ringe["station_schneidrad"] - s).abs() <= w]
            gueltig = drin[drin["anlaufphase"] == "nein"]
            gruende = []
            if any(abs(b - s) <= w for b, _ in progn[1:]):
                gruende.append("Schichtgrenze im Fenster")
            if abs(versatz) > 25:
                gruende.append(f"Versatz {abs(versatz):.1f} m > 25 m")
            if len(gueltig) < len(drin):
                gruende.append("Anlaufphase")
            if len(gueltig) < 3:
                gruende.append(f"{len(gueltig)} gültige Ringe < 3")
            z = {"fenster_id": f"{name}±{w:g}", "bohrung_id": name, "station": s, "station_unsicher": None,
                 "versatz": versatz, "halbbreite": w, "ringe": ", ".join(str(r) for r in drin["ring"]),
                 "ringe_gueltig": len(gueltig), "ausschluss": "; ".join(gruende), "versatz_bekannt": "ja",
                 "ortsbrust_einheit": wahrer_boden(s), "laengsschnitt_einheit": _einheit(s, progn)}
            for c in kennzahlen:
                z[c] = float(np.median(gueltig[c])) if len(gueltig) else np.nan
            zeilen.append(z)
    return pd.DataFrame(zeilen)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def paket(ordner: Path | str, seed: int = 0, ungeprueft: tuple[str, ...] = ("B3",)) -> tuple[Path, list[str]]:
    """Schreibt das Paket von GroundTunnel fuer P00 (mit geerbtem Paket von GroundModel) und gibt das Manifest und den
    wahren Boden je Ring zurueck."""
    ordner = Path(ordner)
    (ordner / "tabellen").mkdir(parents=True, exist_ok=True)
    gm = ordner / "geerbt" / "ground-model"
    gm.mkdir(parents=True, exist_ok=True)
    ringe, wahr = ringtabelle(seed)
    fenster = bohrungsfenster(ringe)
    in_fenster = {}
    for _, f in fenster[(fenster["halbbreite"] == 5.0) & (fenster["ausschluss"] == "")].iterrows():
        for r in str(f["ringe"]).split(", "):
            in_fenster[int(r)] = f["fenster_id"]
    ringe["fenster_id"] = ringe["ring"].map(in_fenster)
    ringe.loc[ringe["fenster_id"].notna(), "geo_quelle"] = "beobachtung"
    ringe.to_parquet(ordner / "tabellen" / "ringtabelle.parquet", index=False)
    fenster.to_parquet(ordner / "tabellen" / "bohrungsfenster.parquet", index=False)
    herkunft = {"app": "ground-model", "projekt": "P00", "ruecklink": "",
                "bohrungen": {b: {"geprueft": b not in ungeprueft} for b, _, _ in bohrungen()}}
    (gm / "herkunft.json").write_text(json.dumps(herkunft, ensure_ascii=False), encoding="utf-8")
    gm_manifest = {"package": "ground-package/0.1", "project": "p00", "from": "ground-model", "next": "ground-tunnel",
                   "dictionary": standard().kennung, "crs": None, "created": "2026-12-08T10:00:00Z",
                   "files": [{"path": "herkunft.json", "type": "Herkunft", "sha256": _sha(gm / "herkunft.json")}],
                   "inherits": []}
    (gm / "ground-package.json").write_text(json.dumps(gm_manifest, ensure_ascii=False), encoding="utf-8")
    manifest = {"package": "ground-package/0.1", "project": "p00", "from": "ground-tunnel", "next": "ground-ml",
                "dictionary": standard().kennung, "crs": "EPSG:25832", "chainage_axis": "p00",
                "created": "2026-12-08T10:05:00Z",
                "files": [{"path": "tabellen/ringtabelle.parquet", "type": "Ringtabelle", "thema": "ringtabelle",
                           "sha256": _sha(ordner / "tabellen" / "ringtabelle.parquet"), "rows": len(ringe)},
                          {"path": "tabellen/bohrungsfenster.parquet", "type": "Bohrungsfenster",
                           "thema": "bohrungsfenster", "sha256": _sha(ordner / "tabellen" / "bohrungsfenster.parquet"),
                           "rows": len(fenster)}],
                "inherits": [{"manifest": "geerbt/ground-model/ground-package.json",
                              "sha256": _sha(gm / "ground-package.json"), "from": "ground-model"}]}
    p = ordner / "ground-package.json"
    p.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return p, wahr
