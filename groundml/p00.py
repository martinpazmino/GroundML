"""Synthetischer Vortrieb P00 als Paket von GroundTunnel (Datenklasse C: erfunden, nur fuer Tests und Demo).

Die Tabellen haben die Spalten der Ringtabelle und der Bohrungsfenster von GroundTunnel (dort auswertung.py); das
Paket erbt ein Paket von GroundModel mit herkunft.json (Pruefstand der Bohrungen). Gebaut so, dass die Lehren des
Vaults sichtbar werden:
- der wahre Boden wechselt an Grenzen, nahe einer Grenze ist die Ortsbrust gemischt;
- der Laengsschnitt legt jede Grenze in die Mitte zwischen die beiden Bohrungen, die sie einschliessen (eine
  Interpolation): an den Bohrungen stimmt er, dazwischen nicht immer (H12);
- die Kennzahlen je Ring folgen dem Boden mit Rauschen, das von Ring zu Ring traegt (AR(1)): Nachbarringe sind sich
  aehnlich, zufaellige Splits schoenen (H09);
- der Stuetzdruck folgt dem erwarteten Boden (der Bediener stellt ihn nach dem Laengsschnitt ein, L01 Teil B), und
  Vorschubkraft und Drehmoment steigen mit ihm (F09, Bilgin 2023: der Stuetzdruck verschiebt Schub, Moment und SE);
- die Anlaufphase verzerrt die ersten Ringe (H08);
- Ringe ausserhalb ihres Erwartungsbands mit den vier Ursachen der Abweichungspruefung (D8.3, H10): verschlissene
  Werkzeuge vor einem Werkzeugwechsel (Maschine), eine Stufe im Stuetzdruck (Betrieb), eine Linse, die keine Bohrung
  trifft (unerklaert, vereinbar mit einer geologischen Abweichung), eine Luecke in den Schichtberichten (nicht
  pruefbar);
- Schichtberichte nur mit Ring, Zeit und Taetigkeit: keine Schicht, keine Namen, kein Freitext (DSGVO, § 87 BetrVG).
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
# Linse, die keine Bohrung trifft und der Laengsschnitt nicht kennt (zwischen B14 und B15, ausserhalb jedes Fensters)
LINSEN = ((1917.0, 1933.0, "Geschiebemergel"),)
# Mittel je Einheit: TPI [kNm/(mm/U)], FPI [kN/(mm/U)], SE_rot [MJ/m³], Penetration [mm/U]
MITTEL = {"Quartärer Sand": (190.0, 900.0, 7.0, 20.0), "Geschiebemergel": (380.0, 1450.0, 13.0, 12.0),
          "Tertiärer Ton": (300.0, 1250.0, 10.5, 14.0)}
STUETZDRUCK = {"Quartärer Sand": 2.3, "Geschiebemergel": 2.6, "Tertiärer Ton": 2.8}
RINGBREITE = 2.0
START = 1000.0
RINGE = 700
ANLAUF = 40
BOHRUNG_ABSTAND = 70.0
SCHUB_JE_BAR = 0.40                    # +40 % Vorschubkraft je bar Stuetzdruck ueber dem Ueblichen der Einheit
MOMENT_JE_BAR = 0.25                   # +25 % Drehmoment (und SE) je bar
# Ursachen ausserhalb des Bands (Ringnummern, alle ausserhalb der Fenster ±10 m)
VERSCHLEISS = (172, 176)               # Werkzeuge verschlissen; Werkzeugwechsel an Ring 177
WERKZEUGWECHSEL = 177
DRUCKSTUFE = (347, 353)                # Stuetzdruck +1 bar (Bediener), danach zurueck
DRUCKSTUFE_BAR = 1.5
LUECKE = (601, 640)                    # keine Schichtberichte
LUECKE_AUSREISSER = (628, 630)         # Ringe mit hohen Kennzahlen in der Luecke


def _einheit(station: float, grenzen: tuple) -> str:
    out = grenzen[0][1]
    for beginn, e in grenzen:
        if station >= beginn:
            out = e
    return out


def wahrer_boden(station: float) -> str:
    for von, bis, e in LINSEN:
        if von <= station <= bis:
            return e
    for beginn, _ in SCHICHTEN[1:]:
        if abs(station - beginn) <= GEMISCHT_M:
            return "gemischt"
    return _einheit(station, SCHICHTEN)


def anteile(station: float) -> dict[str, float]:
    """Wahrer Anteil jeder Einheit an der Ortsbrust: rein, an einer Grenze linear 26–74 % (gemischt, < 75 %)."""
    out = {k: 0.0 for k in KLASSEN}
    for von, bis, e in LINSEN:
        if von <= station <= bis:
            out[e] = 1.0
            return out
    for beginn, e in SCHICHTEN[1:]:
        if abs(station - beginn) <= GEMISCHT_M:
            vorher = _einheit(beginn - GEMISCHT_M - 1, SCHICHTEN)
            nachher = e
            a = 0.5 + 0.24 * (station - beginn) / GEMISCHT_M
            out[nachher] += a
            out[vorher] += 1.0 - a
            return out
    out[_einheit(station, SCHICHTEN)] = 1.0
    return out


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
    rng_haltung = np.random.default_rng(seed + 1000)      # eigener Strom: die uebrigen Werte bleiben wie vor ML29
    progn = laengsschnitt_grenzen()
    boh = bohrungen()
    zeilen, wahr = [], []
    rauschen = np.zeros(4)
    druck_rauschen = 0.0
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
        erwartet = _einheit(s, progn)
        druck_rauschen = 0.8 * druck_rauschen + rng.normal(0, 0.07)
        druck = STUETZDRUCK[erwartet] + druck_rauschen
        if DRUCKSTUFE[0] <= r <= DRUCKSTUFE[1]:
            druck += DRUCKSTUFE_BAR
        mehr = druck - STUETZDRUCK[erwartet]
        wert = wert * np.array([1 + MOMENT_JE_BAR * mehr, 1 + SCHUB_JE_BAR * mehr, 1 + MOMENT_JE_BAR * mehr, 1.0])
        if VERSCHLEISS[0] <= r <= VERSCHLEISS[1]:
            wert = wert * np.array([1.35, 1.10, 1.35, 1.0])
        if LUECKE_AUSREISSER[0] <= r <= LUECKE_AUSREISSER[1]:
            wert = wert * np.array([1.40, 1.15, 1.40, 1.0])
        tpi, fpi, se, pen = wert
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
            **_haltung(w != erwartet, druck - STUETZDRUCK[erwartet], rng_haltung),
            "fpi_median": fpi, "fpi_iqr": abs(rng.normal(60, 15)), "tpi_median": tpi, "tpi_iqr": abs(rng.normal(15, 4)),
            "se_rot_median": se, "se_rot_iqr": abs(rng.normal(0.6, 0.15)),
            **{f"ortsbrust_anteil[{k}]": 100.0 if k == erwartet else 0.0 for k in KLASSEN},     # in % (Woerterbuch)
            "ortsbrust_einheit": erwartet, "geo_quelle": "prognose", "naechste_bohrung": name,
            "abstand_bohrung": round(abs(station_b - s), 2), "fenster_id": None,
        })
    return pd.DataFrame(zeilen), wahr


def _haltung(abweichend: bool, abweichung: float, rng) -> dict:
    """Haltung des Stuetzdrucks je Ring wie GroundTunnel GT47 sie schreibt: wo der wahre Boden von der Prognose
    abweicht (zwischen wahrer und prognostizierter Grenze), haelt der Fahrer den Druck schlechter (Hinweis der
    Zwischenpraesentation, H14; synthetisch eingebaut)."""
    median = float(np.clip(rng.normal(30.0 if abweichend else 8.0, 6.0), 0, 100))
    return {"stuetzdruck_abweichung_median": abweichung,
            "stuetzdruck_haltung[median]": round(median, 1),
            "stuetzdruck_haltung[soll]": round(float(np.clip(median + 100 * min(abs(abweichung), 0.5), 0, 100)), 1)}


def _interpolation(name: str, s: float, boh: list) -> tuple[str, str, float]:
    """Wie GroundTunnel GT47: die Ortsbrust aus den beiden Nachbarbohrungen (|Versatz| ≤ 25 m) ohne die Bohrung.
    Synthetisch vereinfacht: gleiche Einheit bei beiden Nachbarn = diese, sonst liegt die Grenze schraeg dazwischen
    = gemischt; am Rand der eine Nachbar."""
    andere = [(n, st) for n, st, v in boh if n != name and abs(v) <= 25]
    links = max(((n, st) for n, st in andere if st <= s), key=lambda x: x[1], default=None)
    rechts = min(((n, st) for n, st in andere if st > s), key=lambda x: x[1], default=None)
    nachbarn = [x for x in (links, rechts) if x is not None]
    einheiten = {wahrer_boden(st) for _, st in nachbarn}
    einheit = einheiten.pop() if len(einheiten) == 1 else "gemischt"
    return einheit, " | ".join(n for n, _ in nachbarn), round(min(abs(st - s) for _, st in nachbarn), 2)


def bohrungsfenster(ringe: pd.DataFrame) -> pd.DataFrame:
    """Fenster ±2, ±5, ±10 m je Bohrung mit den Ausschluessen von GroundTunnel (Versatz > 25 m, Anlaufphase,
    Schichtgrenze des Laengsschnitts im Fenster, weniger als 3 gueltige Ringe)."""
    progn = laengsschnitt_grenzen()
    kennzahlen = [c for c in ringe.columns if c.endswith(("_median", "_iqr"))]
    zeilen = []
    boh = bohrungen()
    for name, s, versatz in boh:
        ip_einheit, ip_bohrungen, ip_abstand = _interpolation(name, s, boh)
        for w in (5.0, 2.0, 10.0):
            drin = ringe[(ringe["station_schneidrad"] - s).abs() <= w]
            gueltig = drin[drin["anlaufphase"] == "nein"]
            gruende = []
            if any(abs(b - s) <= w for b, _ in progn[1:]):
                gruende.append("Schichtgrenze im Fenster")
            if len(gueltig) < len(drin):
                gruende.append("Anlaufphase")
            if len(gueltig) < 3:
                gruende.append(f"{len(gueltig)} gültige Ringe < 3")
            ohne_versatz = list(gruende)
            if abs(versatz) > 25:
                gruende.insert(0, f"Versatz {abs(versatz):.1f} m > 25 m")
            z = {"fenster_id": f"{name}±{w:g}", "bohrung_id": name, "station": s, "station_unsicher": None,
                 "versatz": versatz, "halbbreite": w, "ringe": ", ".join(str(r) for r in drin["ring"]),
                 "ringe_gueltig": len(gueltig), "ausschluss": "; ".join(gruende), "versatz_bekannt": "ja",
                 "ausschluss_ohne_versatz": "; ".join(ohne_versatz), "interpolation_einheit": ip_einheit,
                 "interpolation_bohrungen": ip_bohrungen, "interpolation_abstand": ip_abstand,
                 **{f"ortsbrust_anteil[{k}]": 100.0 * v for k, v in anteile(s).items()},
                 "ortsbrust_einheit": wahrer_boden(s), "laengsschnitt_einheit": _einheit(s, progn)}
            for c in kennzahlen:
                z[c] = float(np.median(gueltig[c])) if len(gueltig) else np.nan
            zeilen.append(z)
    return pd.DataFrame(zeilen)


def schichtberichte() -> pd.DataFrame:
    """Taetigkeiten je Ringbereich wie GroundTunnel sie aus den Schichtberichten uebernimmt, ohne Schicht, Namen und
    Freitext: Vortrieb in Bloecken zu 10 Ringen (ausser in der Luecke), dazu Werkzeugwechsel, Wartung, Stillstand."""
    zeilen = []
    beginn = pd.Timestamp("2026-03-02 06:00")

    def eintrag(von, bis, taetigkeit, dauer, wechsel=None):
        t0 = beginn + pd.Timedelta(hours=1.5 * (von - 1))
        zeilen.append({"datum": t0.strftime("%Y-%m-%d"), "zeit_von": t0.strftime("%H:%M"),
                       "zeit_bis": (t0 + pd.Timedelta(minutes=dauer)).strftime("%H:%M"), "dauer": float(dauer),
                       "ring_von": von, "ring_bis": bis, "station_von": START + (von - 1) * RINGBREITE,
                       "station_bis": START + bis * RINGBREITE, "taetigkeit": taetigkeit,
                       "werkzeugwechsel_anzahl": wechsel})
    for von in range(1, RINGE + 1, 10):
        bis = min(von + 9, RINGE)
        if bis < LUECKE[0] or von > LUECKE[1]:
            eintrag(von, bis, "vortrieb", 900.0)
    eintrag(WERKZEUGWECHSEL, WERKZEUGWECHSEL, "werkzeugwechsel", 240.0, 12)
    eintrag(300, 300, "stillstand", 90.0)
    eintrag(420, 420, "wartung", 180.0)
    return pd.DataFrame(zeilen).sort_values(["ring_von", "taetigkeit"]).reset_index(drop=True)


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
    berichte = schichtberichte()
    berichte.to_parquet(ordner / "tabellen" / "schichtberichte.parquet", index=False)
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
                           "rows": len(fenster)},
                          {"path": "tabellen/schichtberichte.parquet", "type": "Schichtberichte",
                           "thema": "schichtberichte", "sha256": _sha(ordner / "tabellen" / "schichtberichte.parquet"),
                           "rows": len(berichte)}],
                "inherits": [{"manifest": "geerbt/ground-model/ground-package.json",
                              "sha256": _sha(gm / "ground-package.json"), "from": "ground-model"}]}
    p = ordner / "ground-package.json"
    p.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    return p, wahr
