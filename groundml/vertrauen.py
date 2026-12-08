"""Vertrauen je Ring (docs/02 §4; Vault: Procedure Plan D7.6, D7.7, Phase 8; Decision Log 2026-11-06).

- **Konforme Mengen**: aus den leave-one-borehole-out-Wahrscheinlichkeiten der Referenz die Nichtkonformitaet
  1 − p(beobachtete Klasse); ein Ring bekommt die Menge der Klassen, deren Nichtkonformitaet die Schwelle nicht
  ueberschreitet. Die Abdeckung gilt nur fuer austauschbare Daten; Nachbarringe sind es nicht, deshalb wird sie mit
  leave-one-borehole-out geprueft (jede Bohrung mit der Schwelle der anderen).
- **Bereich der Anwendbarkeit** (Meyer & Pebesma 2021, vereinfacht): Abstand eines Rings zum naechsten Fenster im
  standardisierten Merkmalsraum, geteilt durch den mittleren Abstand der Fenster untereinander (DI); Schwelle = 95-%-
  Quantil der DI der Fenster gegen die jeweils anderen Bohrungen. Ein Ring darueber wird nicht gedeutet.
- **Uebereinstimmung mit dem Laengsschnitt nach Abstand zur Bohrung** (H12), mit Bootstrap-Intervallen; nur Ringe im
  Bereich der Anwendbarkeit.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

BAENDER = (0.0, 5.0, 25.0, 50.0, 100.0, math.inf)


def nichtkonformitaet(proba: np.ndarray, wahr: np.ndarray) -> np.ndarray:
    return 1.0 - proba[np.arange(len(wahr)), wahr.astype(int)]


def schwelle(werte: np.ndarray, alpha: float) -> float:
    """Konforme Schwelle fuer die Irrtumsrate alpha: das ceil((n+1)(1−alpha))-te kleinste Mass (unendlich, wenn n zu
    klein ist, dann enthaelt jede Menge alle Klassen)."""
    n = len(werte)
    rang = math.ceil((n + 1) * (1 - alpha))
    return math.inf if rang > n else float(np.sort(werte)[rang - 1])


def mengen(proba: np.ndarray, klassen: list[str], q: float) -> list[list[str]]:
    return [[klassen[j] for j in range(len(klassen)) if 1.0 - p[j] <= q + 1e-12] for p in proba]


def abdeckung_lobo(proba: np.ndarray, wahr: np.ndarray, gruppen: np.ndarray, alpha: float) -> dict:
    """Abdeckung und mittlere Mengengroesse, wenn jede Bohrung mit der Schwelle aus den anderen Bohrungen bewertet
    wird (nicht austauschbare Ringe: die Garantie gilt nicht von selbst, sie wird gemessen)."""
    s = nichtkonformitaet(proba, wahr)
    getroffen, groesse = [], []
    for g in np.unique(gruppen):
        drin = gruppen == g
        q = schwelle(s[~drin], alpha)
        for p, y in zip(proba[drin], wahr[drin]):
            m = [j for j in range(proba.shape[1]) if 1.0 - p[j] <= q + 1e-12]
            getroffen.append(int(y) in m)
            groesse.append(len(m))
    return {"soll": 1 - alpha, "abdeckung": float(np.mean(getroffen)), "mittlere_groesse": float(np.mean(groesse)),
            "n": len(getroffen)}


def _standardisieren(X_lern: np.ndarray, *Xs: np.ndarray) -> list[np.ndarray]:
    mu = np.nanmean(X_lern, axis=0)
    sd = np.nanstd(X_lern, axis=0)
    sd[~np.isfinite(sd) | (sd == 0)] = 1.0
    return [np.nan_to_num((X - mu) / sd) for X in (X_lern, *Xs)]


def anwendbarkeit(X_lern: np.ndarray, gruppen_lern: np.ndarray, X_neu: np.ndarray,
                  gewichte: np.ndarray | None = None, quantil: float = 0.95) -> dict:
    """DI je neuem Ring und die Schwelle aus den Fenstern (jedes Fenster gegen die anderen Bohrungen)."""
    L, N = _standardisieren(X_lern, X_neu)
    if gewichte is not None:
        L, N = L * gewichte, N * gewichte
    abst_lern = np.sqrt(((L[:, None, :] - L[None, :, :]) ** 2).sum(-1))
    oben = abst_lern[np.triu_indices(len(L), 1)]
    mittel = float(np.mean(oben)) if len(oben) else 1.0
    mittel = mittel if mittel > 0 else 1.0
    di_lern = np.array([np.min(abst_lern[i, gruppen_lern != gruppen_lern[i]], initial=np.inf) / mittel
                        for i in range(len(L))])
    endlich = di_lern[np.isfinite(di_lern)]
    grenze = float(np.quantile(endlich, quantil)) if len(endlich) else math.inf
    di_neu = np.sqrt(((N[:, None, :] - L[None, :, :]) ** 2).sum(-1)).min(axis=1) / mittel
    return {"di": di_neu, "schwelle": grenze, "innen": di_neu <= grenze, "di_lern": di_lern}


def nach_abstand(vorhersage: list | np.ndarray, laengsschnitt: list | np.ndarray, abstand: np.ndarray,
                 innen: np.ndarray | None = None, baender=BAENDER, bootstrap: int = 500, seed: int = 0) -> pd.DataFrame:
    """Anteil der Ringe, deren vorhergesagte Klasse der Einheit des Laengsschnitts entspricht, je Abstandsband zur
    naechsten Bohrung; Intervall aus dem Bootstrap der Ringe des Bandes (beschreibend: Nachbarringe sind abhaengig)."""
    v = np.asarray(vorhersage, dtype=object)
    s = np.asarray(laengsschnitt, dtype=object)
    a = np.asarray(abstand, dtype=float)
    ok = np.array([x is not None and y is not None and x == x and y == y for x, y in zip(v, s)]) & np.isfinite(a)
    if innen is not None:
        ok &= np.asarray(innen, dtype=bool)
    rng = np.random.default_rng(seed)
    zeilen = []
    for lo, hi in zip(baender[:-1], baender[1:]):
        drin = ok & (a >= lo) & (a < hi)
        gleich = (v[drin] == s[drin]).astype(float)
        if len(gleich):
            boot = [rng.choice(gleich, len(gleich)).mean() for _ in range(bootstrap)]
            iv = (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
        else:
            iv = (np.nan, np.nan)
        zeilen.append({"band": f"{lo:g}–{hi:g} m" if math.isfinite(hi) else f"> {lo:g} m", "von_m": lo, "bis_m": hi,
                       "ringe": int(drin.sum()), "uebereinstimmung": float(gleich.mean()) if len(gleich) else np.nan,
                       "lo": iv[0], "hi": iv[1]})
    return pd.DataFrame(zeilen)
