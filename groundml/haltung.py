"""Haltung des Stuetzdrucks nahe den Uebergaengen (ML29, neue Hypothese H14 im Vault).

Hinweis der Betreuer (Zwischenpraesentation 16.12.2026): kann der Fahrer den vorgegebenen Stuetzdruck nicht halten,
weicht der Boden wahrscheinlich von der Prognose ab. GroundTunnel (GT47) schreibt je Ring den Anteil der Datensaetze
mehr als eine Toleranz neben dem Soll (``stuetzdruck_haltung[soll]``) und neben dem Median des Rings
(``stuetzdruck_haltung[median]``, die Schwankung, auch ohne Soll messbar) und die Abweichung vom Soll an der Firste.

Gleiche Regel wie die Stillstaende (Z5, D9.2/D9.3): nahe = weniger als FENSTER Ringe zum naechsten Wechsel der
Einheit des Laengsschnitts; Unterschied der Mediane nahe minus homogen; p aus allen zyklischen Verschiebungen der
Reihe entlang der Trasse (die Lage der Uebergaenge bleibt, die Autokorrelation der Reihe auch), einseitig: schlechter
gehalten nahe. Dazu dieselbe Rechnung mit FENSTER_EMPFINDLICHKEIT Ringen (D9.3 B): die Uebergaenge des
Laengsschnitts liegen nicht genau an den wahren Grenzen. Ringe der Anlaufphase zaehlen nicht. Beschreibend; die
Groessen sind Label, nie Merkmal.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .stillstaende import EINHEIT, FENSTER, FENSTER_EMPFINDLICHKEIT, _reihenfolge, uebergaenge

PROFIL = "groundml-haltung/0.1"
GROESSEN = ("stuetzdruck_haltung[median]", "stuetzdruck_haltung[soll]", "stuetzdruck_abweichung_median",
            "stuetzdruck_firste_iqr")
MIN_RINGE = 10                     # je Gruppe (nahe, homogen), sonst nur beschreibend


def _statistik(x: np.ndarray, nahe: np.ndarray) -> float:
    a, b = x[nahe & np.isfinite(x)], x[~nahe & np.isfinite(x)]
    if len(a) < 1 or len(b) < 1:
        return np.nan
    return float(np.median(a) - np.median(b))


def permutationstest(x: np.ndarray, nahe: np.ndarray) -> dict:
    beob = _statistik(x, nahe)
    null = np.array([_statistik(np.roll(x, k), nahe) for k in range(1, len(x))])
    null = null[np.isfinite(null)]
    if not np.isfinite(beob) or not len(null):
        return {"unterschied": None, "p": None, "verschiebungen": int(len(null))}
    return {"unterschied": beob, "p": float((1 + (null >= beob - 1e-12).sum()) / (1 + len(null))),
            "verschiebungen": int(len(null))}


def _vergleich(r: pd.DataFrame, da: list[str], abstand: np.ndarray, fenster: int) -> dict:
    bekannt = np.isfinite(abstand)
    nahe = bekannt & (abstand < fenster)
    einheiten = r[EINHEIT].astype(str).to_numpy()
    out = {}
    for g in da:
        x = pd.to_numeric(r[g], errors="coerce").to_numpy(float)
        if g == "stuetzdruck_abweichung_median":
            x = np.abs(x)                     # Betrag: weit weg vom Soll, egal in welche Richtung
        x = np.where(bekannt, x, np.nan)
        n_nahe, n_hom = int(np.isfinite(x[nahe]).sum()), int(np.isfinite(x[~nahe & bekannt]).sum())
        z = {"betrag": g == "stuetzdruck_abweichung_median", "ringe_nahe": n_nahe, "ringe_homogen": n_hom,
             "median_nahe": float(np.nanmedian(x[nahe])) if n_nahe else None,
             "median_homogen": float(np.nanmedian(x[~nahe & bekannt])) if n_hom else None}
        if n_nahe >= MIN_RINGE and n_hom >= MIN_RINGE:
            z.update(permutationstest(x, nahe))
        else:
            z.update({"unterschied": None, "p": None, "hinweis": f"weniger als {MIN_RINGE} Ringe nahe oder homogen: "
                                                                 "nur beschreibend"})
        z["je_einheit"] = {e: {"ringe": int(np.isfinite(x[einheiten == e]).sum()),
                               "median": float(np.nanmedian(x[einheiten == e]))}
                           for e in sorted(set(einheiten)) if e not in ("", "None", "nan")
                           and np.isfinite(x[einheiten == e]).any()}
        out[g] = z
    return out


def auswerten(ringtab: pd.DataFrame, *, fenster: int = FENSTER,
              empfindlichkeit: int = FENSTER_EMPFINDLICHKEIT) -> dict:
    """Bericht je vorhandener Groesse: Median nahe und homogen, Unterschied, p, Median je Einheit; dasselbe mit dem
    weiteren Fenster der Empfindlichkeit."""
    da = [g for g in GROESSEN if g in ringtab.columns and pd.to_numeric(ringtab[g], errors="coerce").notna().any()]
    if not da:
        return {"profil": PROFIL, "moeglich": False,
                "grund": "das Paket hat keine Haltung des Stützdrucks: in GroundTunnel fehlen die Angaben zum Stützdruck, oder "
                         "es ist eine ältere Version"}
    if EINHEIT not in ringtab.columns:
        return {"profil": PROFIL, "moeglich": False, "grund": f"ohne {EINHEIT} je Ring keine Übergänge"}
    r = _reihenfolge(ringtab)
    if "anlaufphase" in r.columns:
        r = r[r["anlaufphase"].astype(str) != "ja"]
    abstand, wechsel = uebergaenge(r[EINHEIT].to_numpy())
    bekannt = np.isfinite(abstand)
    return {"profil": PROFIL, "moeglich": True, "fenster_ringe": fenster, "empfindlichkeit_ringe": empfindlichkeit,
            "uebergaenge": len(wechsel), "ringe": int(bekannt.sum()),
            "ringe_nahe": int((bekannt & (abstand < fenster)).sum()),
            "regel": f"nahe = < {fenster} Ringe zum Wechsel der Einheit des Längsschnitts (Empfindlichkeit "
                     f"{empfindlichkeit}); Median nahe − homogen; p aus allen zyklischen Verschiebungen, einseitig "
                     "(schlechter gehalten nahe)",
            "mehrfach": f"{2 * len(da)} Vergleiche ({len(da)} Größen, zwei Fenster), p nicht für die Anzahl korrigiert: "
                        "ohne eine vorher festgelegte Hauptgröße erkundend",
            "groessen": _vergleich(r, da, abstand, fenster),
            "empfindlichkeit": _vergleich(r, da, abstand, empfindlichkeit)}


def text(bericht: dict) -> list[str]:
    if not bericht.get("moeglich"):
        return [f"Haltung des Stützdrucks: {bericht.get('grund')}"]
    zeilen = [f"Haltung des Stützdrucks ({bericht['uebergaenge']} Übergänge, {bericht['ringe_nahe']} von "
              f"{bericht['ringe']} Ringen nahe):"]
    for g, z in bericht["groessen"].items():
        p = f", p = {z['p']:.3f}" if z.get("p") is not None else ""
        mn = "–" if z["median_nahe"] is None else f"{z['median_nahe']:.2f}"
        mh = "–" if z["median_homogen"] is None else f"{z['median_homogen']:.2f}"
        e = bericht.get("empfindlichkeit", {}).get(g, {})
        pe = f"; mit {bericht['empfindlichkeit_ringe']} Ringen p = {e['p']:.3f}" if e.get("p") is not None else ""
        zeilen.append(f"   {g}: nahe {mn}, homogen {mh}{p}{pe}")
    if bericht.get("mehrfach"):
        zeilen.append(f"   {bericht['mehrfach']}")
    return zeilen
