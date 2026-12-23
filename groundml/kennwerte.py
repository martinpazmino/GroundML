"""Welche Kennzahlen trennen die Klassen, und wo aendert sich die Antwort (RQ1, docs/02 §8; Vault: Procedure Plan
Phase 6, D6.1–D6.4, H04).

- **Effektstaerke** je Kennzahl und Klassenpaar: Cliff's delta (D6.2 A, rangbasiert, keine Normalverteilung noetig) auf
  den Fensterwerten (D6.1 A: das Fenster ist die Einheit), mit 95-%-Bootstrap ueber die Fenster jeder Klasse
  (D6.4 B: Effektstaerken mit Intervallen statt p-Werten). Rangfolge nach dem groessten |delta|.
- **Wechselpunkte** entlang der Ringe (D6.3 A): PELT (Killick et al. 2012) auf der Antwort, Kosten = Quadratsumme um
  den Mittelwert eines Abschnitts, Strafe = f · σ² · ln n mit σ aus den Ring-zu-Ring-Differenzen (robust), kleinster
  Abschnitt 5 Ringe. f = 25 auf P00 gewaehlt (zehn Startwerte, F1 gegen die bekannten Wechsel im Mittel: wahre
  Grenzen, Verschleiss, Druckstufe, ±5 Ringe; Plateau 20–40, docs/05 ML17); Empfindlichkeit 12 und 40. Je Grenze des
  Laengsschnitts der naechste Wechselpunkt und sein Versatz in Ringen (negativ: die Antwort aendert sich vor der
  Grenze, H04). Ein Wechselpunkt ist ein Wechsel im Mittel, keine Ursache: Werkzeugverschleiss und eine Stufe im
  Stuetzdruck sind auch Wechsel.
- Rangfolge der Kennzahlen nach dem mittleren |delta| ueber die Klassenpaare (das groesste |delta| erreicht bei
  kleinen Klassen schnell 1 und trennt dann nichts mehr), daneben die Zahl der Paare, deren Intervall 0 ausschliesst.
"""
from __future__ import annotations

import itertools
import math

import numpy as np
import pandas as pd

MIN_ABSCHNITT = 5
STRAFE = 25.0
STRAFE_EMPFINDLICHKEIT = (12.0, 25.0, 40.0)


def cliffs_delta(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) == 0 or len(b) == 0:
        return math.nan
    groesser = (a[:, None] > b[None, :]).sum()
    kleiner = (a[:, None] < b[None, :]).sum()
    return float((groesser - kleiner) / (len(a) * len(b)))


def effektstaerken(fenster: pd.DataFrame, merkmale: list[str], klasse: str, *, bootstrap: int = 500,
                   seed: int = 0) -> dict:
    """Cliff's delta je Kennzahl und Klassenpaar mit Bootstrap ueber die Fenster jeder Klasse."""
    rng = np.random.default_rng(seed)
    klassen = sorted(k for k in fenster[klasse].astype(str).unique() if (fenster[klasse].astype(str) == k).sum() >= 2)
    zeilen = []
    for m in merkmale:
        werte = {k: pd.to_numeric(fenster.loc[fenster[klasse].astype(str) == k, m], errors="coerce").dropna().to_numpy()
                 for k in klassen}
        paare = []
        for k1, k2 in itertools.combinations(klassen, 2):
            a, b = werte[k1], werte[k2]
            if len(a) < 2 or len(b) < 2:
                continue
            d = cliffs_delta(a, b)
            boot = [cliffs_delta(rng.choice(a, len(a)), rng.choice(b, len(b))) for _ in range(bootstrap)]
            paare.append({"klasse_a": k1, "klasse_b": k2, "delta": d, "lo": float(np.percentile(boot, 2.5)),
                          "hi": float(np.percentile(boot, 97.5)), "n_a": int(len(a)), "n_b": int(len(b))})
        if paare:
            staerkstes = max(paare, key=lambda p: abs(p["delta"]))
            getrennt = sum(1 for p in paare if p["lo"] > 0 or p["hi"] < 0)
            # Bei sehr kleinen Klassen zeigt der Bootstrap keine Unsicherheit (volle Trennung gibt [1, 1]): belastbar ist
            # ein Paar erst, wenn der exakte Rangtest bei diesen Umfaengen ueberhaupt unter 5 % kommen kann (ML30)
            belastbar = sum(1 for p in paare if (p["lo"] > 0 or p["hi"] < 0)
                            and 2 / math.comb(p["n_a"] + p["n_b"], p["n_a"]) < 0.05)
            zeilen.append({"merkmal": m, "getrennt_belastbar": belastbar, "mittel_abs_delta": float(np.mean([abs(p["delta"]) for p in paare])),
                           "max_abs_delta": abs(staerkstes["delta"]), "getrennte_paare": getrennt,
                           "paare_n": len(paare), "getrennt_alle": getrennt == len(paare), "paare": paare})
    zeilen.sort(key=lambda z: -z["mittel_abs_delta"])
    return {"klassen": klassen, "merkmale": zeilen, "einheit": "Fenster", "bootstrap": bootstrap}


def pelt(y: np.ndarray, strafe: float, min_abschnitt: int = MIN_ABSCHNITT) -> list[int]:
    """Exakte Wechselpunkte im Mittelwert (PELT, Killick et al. 2012): Indizes, an denen ein neuer Abschnitt beginnt."""
    y = np.asarray(y, float)
    n = len(y)
    if n < 2 * min_abschnitt:
        return []
    s1 = np.concatenate([[0.0], np.cumsum(y)])
    s2 = np.concatenate([[0.0], np.cumsum(y * y)])

    def kosten(a, b):                       # Quadratsumme des Abschnitts y[a:b] um seinen Mittelwert
        return s2[b] - s2[a] - (s1[b] - s1[a]) ** 2 / (b - a)
    F = np.full(n + 1, np.inf)
    F[0] = -strafe
    letzter = np.zeros(n + 1, dtype=int)
    R = [0]
    for t in range(min_abschnitt, n + 1):
        kand = [s for s in R if t - s >= min_abschnitt and np.isfinite(F[s])]
        behalten = set()
        if kand:
            werte = np.array([F[s] + kosten(s, t) + strafe for s in kand])
            j = int(np.argmin(werte))
            F[t], letzter[t] = werte[j], kand[j]
            behalten = {s for s, w in zip(kand, werte) if w - strafe <= F[t]}       # Beschneiden (PELT)
        R = sorted(behalten | {s for s in R if t - s < min_abschnitt} | {t})
    if not np.isfinite(F[n]):
        return []
    punkte, t = [], n
    while t > 0:
        s = int(letzter[t])
        if s > 0:
            punkte.append(s)
        t = s
    return sorted(punkte)


def wechselpunkte(ringe: pd.DataFrame, groesse: str, laengsschnitt: pd.Series, *,
                  faktoren=STRAFE_EMPFINDLICHKEIT, standard: float = STRAFE) -> dict | None:
    """PELT auf einer Antwort entlang der Ringe (ohne Anlaufphase) und der Versatz zu den Grenzen des Laengsschnitts."""
    r = ringe.assign(_klasse=laengsschnitt.astype(str).to_numpy()).sort_values("ring")
    if "anlaufphase" in r.columns:
        r = r[r["anlaufphase"].astype(str) != "ja"]
    y = pd.to_numeric(r[groesse], errors="coerce").to_numpy()
    ok = np.isfinite(y)
    r, y = r[ok], y[ok]
    if len(y) < 4 * MIN_ABSCHNITT:
        return None
    d = np.diff(y)
    sigma = float(np.median(np.abs(d - np.median(d))) * 1.4826 / math.sqrt(2))
    if sigma <= 0:
        return None
    nummern = r["ring"].to_numpy().astype(int)
    kl = r["_klasse"].to_numpy()
    grenzen = [int(nummern[i]) for i in range(1, len(kl)) if kl[i] != kl[i - 1]]
    ergebnis = {}
    for f in faktoren:
        punkte = [int(nummern[i]) for i in pelt(y, f * sigma ** 2 * math.log(len(y)))]
        versatz = []
        for g in grenzen:
            if punkte:
                p = min(punkte, key=lambda x: abs(x - g))
                versatz.append({"grenze_ring": g, "wechselpunkt_ring": p, "versatz_ringe": p - g})
        ergebnis[str(f)] = {"wechselpunkte": punkte, "grenzen": versatz}
    std = ergebnis[str(standard)]
    nahe = [v["versatz_ringe"] for v in std["grenzen"] if abs(v["versatz_ringe"]) <= 25]
    return {"groesse": groesse, "sigma": sigma, "strafe_faktor": standard, "min_abschnitt": MIN_ABSCHNITT,
            "laeufe": ergebnis, "grenzen_laengsschnitt": grenzen,
            "vor_der_grenze": int(sum(1 for v in nahe if v < 0)), "nach_der_grenze": int(sum(1 for v in nahe if v > 0)),
            "an_der_grenze": int(sum(1 for v in nahe if v == 0)), "ohne_wechselpunkt_25": len(grenzen) - len(nahe)}
