"""Vorschubkraft und FPI ohne die Kraft des Stuetzdrucks (ML36, docs/02 §15; Vault: Decision Log 2026-12-25, F02).

Im Fluessigkeits- und Erddruckschild haelt ein grosser Teil der Vorschubkraft nur dem Stuetzdruck das Gleichgewicht:
F = p · A + Rest. Der Stuetzdruck folgt der Tiefe und dem Laengsschnitt; die rohe Kraft und der rohe FPI zeigen darum
vor allem die Tiefe, nicht den Widerstand des Bodens. Aussagen ueber den Boden nutzen deshalb

    F_ohne = F − p · A        FPI_ohne = (F − p · A) / Penetration

- **p** ist der Stuetzdruck an der Firste, sonst das Mittel der Drucksensoren (Median je Ring, bar).
- **A** steht nicht im Paket, folgt aber aus zwei Spalten: GroundTunnel rechnet SE_rot = 2π · T / (A · Penetration), also
  A = 2π · TPI / SE_rot. Nur wenn das an (fast) allen Ringen dieselbe Flaeche gibt, wird sie genutzt.
- Gerechnet wird mit den Medianen je Ring; das Fenster ist wie bei GroundTunnel der Median seiner gueltigen Ringe.
- Geht es nicht (Spalte fehlt, Flaeche nicht eindeutig, Stuetzkraft groesser als die Vorschubkraft), bleibt der rohe FPI
  und der Bericht nennt den Grund. Nichts wird geschaetzt.

Grenzen: Der Rest enthaelt noch Schildreibung und Nachlaeuferzug. Er ist die kleine Differenz zweier grosser Zahlen: wenige
Prozent Fehler in Druck oder Flaeche (Firste oder Achse, Ausbruch oder Schild) lassen einen Teil der Tiefe stehen oder
ziehen zu viel ab. Ein Befund je Klassenpaar gilt deshalb nur als fest, wenn er auch mit SPIEL weniger und mehr
Stuetzkraft derselbe bleibt. Ein Rest ≤ 0 bleibt stehen und wird gezaehlt.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

INSTANZ = "ohne_stuetzkraft"
FPI, KRAFT, PENETRATION = "fpi_median", "vorschubkraft_median", "penetration_median"
FPI_OHNE, KRAFT_OHNE = f"{FPI}[{INSTANZ}]", f"{KRAFT}[{INSTANZ}]"
PAARE = ((KRAFT, KRAFT_OHNE), (FPI, FPI_OHNE))
NAMEN = {KRAFT_OHNE: "Vorschubkraft ohne Stützkraft", FPI_OHNE: "Vorschubkraft ohne Stützkraft je Penetration"}
DRUCK = ("stuetzdruck_firste_median", "stuetzdruck_median")           # die erste vorhandene; sonst Mittel der Sensoren
KN_JE_BAR_M2 = 100.0
# vor dem ersten Lauf festgelegt (docs/02 §5)
FLAECHE_TOLERANZ, MIN_ANTEIL = 0.01, 0.95       # A gleich auf 1 % an ≥ 95 % der Ringe; Rest > 0 an ≥ 95 % der Ringe
DURCHMESSER = (1.0, 20.0)                       # m, Bereich des Ausbruchdurchmessers im Woerterbuch
# nach dem ersten Lauf auf einem echten Vortrieb ergaenzt (docs/02 §15): Druck an Firste oder Achse, Schild oder Ausbruch
SPIEL = 0.10


def _zahlen(d: pd.DataFrame, spalte: str) -> pd.Series:
    return pd.to_numeric(d[spalte], errors="coerce")


def flaeche(ringe: pd.DataFrame) -> tuple[float | None, str | None]:
    """(Flaeche der Ortsbrust in m², None) aus TPI und SE_rot, oder (None, Grund)."""
    if not {"tpi_median", "se_rot_median"} <= set(ringe.columns):
        return None, "ohne TPI und spezifische Energie ist die Fläche der Ortsbrust nicht bekannt"
    se = _zahlen(ringe, "se_rot_median")
    a = (2 * math.pi * _zahlen(ringe, "tpi_median") / se.where(se > 0)).dropna()
    if a.empty:
        return None, "ohne TPI und spezifische Energie ist die Fläche der Ortsbrust nicht bekannt"
    m = float(a.median())
    if m <= 0 or ((a / m - 1).abs() <= FLAECHE_TOLERANZ).mean() < MIN_ANTEIL:
        return None, "TPI und spezifische Energie geben keine einheitliche Fläche der Ortsbrust"
    if not DURCHMESSER[0] <= 2 * math.sqrt(m / math.pi) <= DURCHMESSER[1]:
        return None, f"die Fläche aus TPI und spezifischer Energie ({m:.1f} m²) ist keine Ortsbrust"
    return m, None


def druck(ringe: pd.DataFrame) -> tuple[pd.Series | None, str | None]:
    """(Stuetzdruck je Ring in bar, woher): Firste vor Sensor; gibt es nur einzelne Sensoren, ihr Mittel."""
    for c in DRUCK:
        if c in ringe.columns:
            return _zahlen(ringe, c), c
        sensoren = [x for x in ringe.columns if x.startswith(c + "[")]
        if sensoren:
            return ringe[sensoren].apply(pd.to_numeric, errors="coerce").mean(axis=1), f"{c}[…]"
    return None, None


def _nummern(text) -> list[int]:
    return [int(x) for x in str(text or "").replace(";", ",").split(",") if x.strip().isdigit()]


def _im_fenster(ringe: pd.DataFrame, fenster: pd.DataFrame, spalte: str) -> list[float]:
    """Median der gueltigen Ringe je Fenster, wie GroundTunnel ihn fuer jede andere Kennzahl schreibt."""
    r = ringe
    if "anlaufphase" in r.columns:
        r = r[r["anlaufphase"].astype(str) != "ja"]
    if "datensaetze_vortrieb" in r.columns:
        r = r[_zahlen(r, "datensaetze_vortrieb") > 0]
    werte = _zahlen(r, spalte).groupby(_zahlen(r, "ring")).first()
    return [float(w.median()) if len(w := werte.reindex(_nummern(t)).dropna()) else math.nan for t in fenster["ringe"]]


def ergaenzen(ringe: pd.DataFrame, fenster: pd.DataFrame | None) -> tuple[pd.DataFrame, pd.DataFrame | None, dict]:
    """Beide Tabellen mit den Spalten ohne Stuetzkraft und die Angaben dazu; geht es nicht, unveraendert mit Grund."""
    def nicht(grund: str):
        return ringe, fenster, {"moeglich": False, "grund": grund}
    if not {KRAFT, PENETRATION} <= set(ringe.columns):
        return nicht("Vorschubkraft oder Penetration fehlt in der Ringtabelle")
    p, woher = druck(ringe)
    if p is None:
        return nicht("der Stützdruck fehlt in der Ringtabelle")
    a, grund = flaeche(ringe)
    if a is None:
        return nicht(grund)
    f, pen = _zahlen(ringe, KRAFT), _zahlen(ringe, PENETRATION)
    rest = f - p * a * KN_JE_BAR_M2
    da = rest.notna() & (f > 0)
    if not da.any():
        return nicht("kein Ring mit Vorschubkraft und Stützdruck zugleich")
    if (rest[da] > 0).mean() < MIN_ANTEIL:
        return nicht(f"die Stützkraft ist an {(rest[da] <= 0).mean():.0%} der Ringe größer als die Vorschubkraft: "
                     "Druck, Fläche oder Kraft passen nicht zusammen")
    neu = ringe.copy()
    neu[KRAFT_OHNE] = rest
    neu[FPI_OHNE] = rest / pen.where(pen > 0)
    if fenster is not None and "ringe" in fenster.columns:
        fenster = fenster.copy()
        for c in (KRAFT_OHNE, FPI_OHNE):
            fenster[c] = _im_fenster(neu, fenster, c)
    anteil = (p * a * KN_JE_BAR_M2 / f)[da]
    return neu, fenster, {
        "moeglich": True, "grund": None, "druck": woher, "flaeche_m2": a, "ringe": int(da.sum()),
        "ringe_ohne_rest": int((rest[da] <= 0).sum()), "anteil": float(anteil.median()),
        "anteil_p5": float(anteil.quantile(0.05)), "anteil_p95": float(anteil.quantile(0.95))}


def tabellen(paket) -> tuple[pd.DataFrame | None, pd.DataFrame | None, dict]:
    """(Bohrungsfenster, Ringtabelle, Angaben) eines Pakets, mit den Spalten ohne Stuetzkraft, wo es geht. Der eine Weg,
    auf dem Kern, Seite und Widgets die beiden Tabellen lesen."""
    fenster, ringe = paket.tabelle("bohrungsfenster"), paket.tabelle("ringtabelle")
    if ringe is None:
        return fenster, ringe, {"moeglich": False, "grund": "keine Ringtabelle im Paket"}
    ringe, fenster, info = ergaenzen(ringe, fenster)
    return fenster, ringe, info


def _richtung(p: dict | None) -> int | None:
    """+1 oder −1, wo das Intervall die Null ausschliesst, sonst 0; None ohne Wert."""
    return None if p is None else 0 if p["lo"] <= 0 <= p["hi"] else int(np.sign(p["delta"]))


def vergleich(ringe: pd.DataFrame, fenster: pd.DataFrame, klasse: str, effektstaerken, **kw) -> list[dict]:
    """Je Groesse und Klassenpaar Cliff's delta roh und ohne Stuetzkraft: was davon nur der Stuetzdruck ist (RQ1).
    ``fest``: die Richtung ohne Stuetzkraft bleibt dieselbe, wenn SPIEL weniger oder mehr abgezogen wird."""
    def paare(f: pd.DataFrame) -> dict:
        spalten = [c for paar in PAARE for c in paar if c in f.columns]
        return {m["merkmal"]: m["paare"] for m in effektstaerken(f, spalten, klasse, **kw)["merkmale"]}

    e, andere = paare(fenster), []
    kraft, pen = _zahlen(ringe, KRAFT), _zahlen(ringe, PENETRATION)
    for faktor in (1 - SPIEL, 1 + SPIEL):
        rest = kraft - faktor * (kraft - _zahlen(ringe, KRAFT_OHNE))
        r = ringe.assign(**{KRAFT_OHNE: rest, FPI_OHNE: rest / pen.where(pen > 0)})
        f = fenster.assign(**{c: _im_fenster(r, fenster, c) for c in (KRAFT_OHNE, FPI_OHNE)})
        andere.append({(g, p["klasse_a"], p["klasse_b"]): p for g, liste in paare(f).items() for p in liste})
    zeilen = []
    for roh, ohne in PAARE:
        rechts = {(p["klasse_a"], p["klasse_b"]): p for p in e.get(ohne, [])}
        for r in e.get(roh, []):
            o = rechts.get((r["klasse_a"], r["klasse_b"]))
            if o is None:
                continue
            sr, so = _richtung(r), _richtung(o)
            zeilen.append({"groesse": roh, "klasse_a": r["klasse_a"], "klasse_b": r["klasse_b"],
                           "roh": {k: r[k] for k in ("delta", "lo", "hi")}, "ohne": {k: o[k] for k in ("delta", "lo", "hi")},
                           "befund": "dreht" if sr * so < 0 else "gleich" if sr and sr == so else
                                     "nur roh" if sr else "nur ohne Stützkraft" if so else "keine Trennung",
                           "fest": all(_richtung(x.get((ohne, r["klasse_a"], r["klasse_b"]))) == so for x in andere)})
    return zeilen


def text(info: dict) -> list[str]:
    """Kurzfassung fuer die Kommandozeile."""
    if not info["moeglich"]:
        return [f"Stützkraft nicht abgezogen: {info['grund']}"]
    zeilen = [f"Stützkraft: {info['anteil']:.0%} der Vorschubkraft (P5–P95 {info['anteil_p5']:.0%}–{info['anteil_p95']:.0%}; "
              f"{info['druck']} × {info['flaeche_m2']:.1f} m²)"]
    v = [z for z in info.get("vergleich", []) if z["groesse"] == FPI]
    if v:
        n = {b: sum(z["befund"] == b for z in v) for b in ("dreht", "nur roh", "gleich", "nur ohne Stützkraft")}
        zeilen.append(f"FPI über {len(v)} Klassenpaare, roh gegen ohne Stützkraft: {n['gleich']} trennen gleich, "
                      f"{n['nur roh']} nur roh, {n['nur ohne Stützkraft']} nur ohne, {n['dreht']} mit umgekehrtem Vorzeichen; "
                      f"{sum(not z['fest'] for z in v)} davon nicht fest (anders bei ±{SPIEL:.0%} Stützkraft)")
    return zeilen


def hinweise(info: dict, merkmale: list[str]) -> list[str]:
    """Was neben dem Ergebnis stehen muss, wenn ein Merkmal die Kraft des Stuetzdrucks noch enthaelt."""
    roh = [m for m in merkmale if m in (KRAFT, FPI)]
    if not roh:
        return []
    if info["moeglich"]:
        return [f"{', '.join(roh)} enthält die Kraft des Stützdrucks ({info['anteil']:.0%} der Vorschubkraft) und zeigt damit "
                "auch die Tiefe; für Aussagen über den Boden die Spalten ohne Stützkraft wählen"]
    return [f"{', '.join(roh)} enthält die Kraft des Stützdrucks und kann statt des Bodens die Tiefe zeigen; "
            f"nicht abgezogen: {info['grund']}"]
