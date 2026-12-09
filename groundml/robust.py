"""Robustheit der Bewertung (M4, docs/02 §3; Vault: Procedure Plan D7.2, D7.3 C, D7.4, D7.7, D7.8).

- **LDA** mit Schrumpfung (D7.2 M1, "core"): das einfachste Modell, vor der logistischen Regression.
- **NNDM-LOO** (D7.3 C; Milà et al. 2022, Algorithmus 1, hier eindimensional entlang der Station): aus dem Lernteil
  jedes Folds werden so lange die naechsten Fenster genommen, bis die Verteilung der Abstaende Test → naechstes
  Lernfenster nicht kleiner ist als die Verteilung der Abstaende, ueber die das Modell vorhersagt (Ring → naechstes
  Fenster). Sind die Vorhersageabstaende kleiner als die der Kreuzvalidierung, ist nichts zu nehmen: dann ist
  leave-one-borehole-out nicht zu optimistisch, und das ist das Ergebnis.
- **Verschachtelte Kreuzvalidierung** (D7.4 A; Varma & Simon 2006) fuer die logistische Regression: aussen
  leave-one-borehole-out, innen leave-one-borehole-out auf den Lernfenstern waehlt C aus {0.01, 0.1, 1, 10}; berichtet
  mit dem Budget des Gitters. Der Random Forest bleibt bei den Voreinstellungen (D7.4 B, Probst et al. 2019).
- **Permutationswichtigkeit** auf zurueckgehaltenen Fenstern (D7.8 A): je Fold das trainierte Modell, im Testfenster
  ein Merkmal durch den Wert eines zufaelligen anderen Fensters ersetzt; Verlust an balanced accuracy. Dieselben
  Gewichte gehen in den Bereich der Anwendbarkeit (D7.7: DI nach Wichtigkeit gewichtet, Meyer & Pebesma 2021).
"""
from __future__ import annotations

import numpy as np
from Orange.data import Table
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import bewertung as bw
from .bewertung import LDALearner  # noqa: F401  (hier beschrieben, dort gebaut)
from .tabellen import GRUPPE

C_GITTER = (0.01, 0.1, 1.0, 10.0)
WIEDERHOLUNGEN = 30


def _gruppen(tab: Table, gruppe: str = GRUPPE) -> np.ndarray:
    var = tab.domain[gruppe]
    return np.array([var.values[int(g)] for g in tab.get_column(gruppe)])


# --- NNDM ------------------------------------------------------------------------------------------------------------
def _ecdf(werte: np.ndarray, r: float) -> float:
    return float(np.mean(werte <= r)) if len(werte) else 0.0


def nndm(stationen: np.ndarray, gruppen: np.ndarray, vorhersage_stationen: np.ndarray) -> dict:
    """Lernmengen je Fenster nach NNDM-LOO entlang der Station. Gibt die Lernindizes je Fenster, die Abstaende und wie
    viele Fenster zusaetzlich zur eigenen Bohrung herausgenommen wurden."""
    s = np.asarray(stationen, dtype=float)
    n = len(s)
    if n < 3 or len(vorhersage_stationen) == 0:
        return {"lernen": [np.flatnonzero(gruppen != gruppen[i]) for i in range(n)], "entfernt": 0,
                "abstand_vorhersage": [], "abstand_cv": []}
    g_vorh = np.array([np.min(np.abs(s - p)) for p in vorhersage_stationen])
    lernen = [set(np.flatnonzero(gruppen != gruppen[i]).tolist()) for i in range(n)]
    phi = float(np.max(g_vorh))
    entfernt = 0

    def d(i):
        return min((abs(s[i] - s[j]) for j in lernen[i]), default=np.inf)
    for _ in range(n * n):
        dist = np.array([d(i) for i in range(n)])
        kandidaten = [i for i in range(n) if dist[i] <= phi and np.isfinite(dist[i])
                      and _ecdf(dist, dist[i]) > _ecdf(g_vorh, dist[i]) and len(lernen[i]) > 2]
        if not kandidaten:
            break
        i = min(kandidaten, key=lambda j: dist[j])
        naechster = min(lernen[i], key=lambda j: abs(s[i] - s[j]))
        lernen[i].discard(naechster)
        entfernt += 1
    dist = np.array([d(i) for i in range(n)])
    return {"lernen": [np.array(sorted(x)) for x in lernen], "entfernt": entfernt,
            "abstand_vorhersage": g_vorh.tolist(), "abstand_cv": dist.tolist()}


def mit_folds(tab: Table, lerner: dict, lernen: list[np.ndarray], *, bootstrap: int = 500, seed: int = 0) -> list[dict]:
    """Jedes Fenster von einem Modell vorhergesagt, das nur seine Lernmenge sah; Metriken mit Intervallen ueber
    Bohrungen wie in der Bewertung."""
    klassen = list(tab.domain.class_var.values)
    k = len(klassen)
    wahr = tab.Y.astype(int)
    gruppen = _gruppen(tab)
    out = []
    for name, l in lerner.items():
        vorh = np.zeros(len(tab), dtype=int)
        proba = np.zeros((len(tab), k))
        for i, idx in enumerate(lernen):
            m = l(tab[idx])
            p = m(tab[i:i + 1], m.Probs)[0]
            proba[i] = p
            vorh[i] = int(np.argmax(p))
        met = bw._metriken(wahr, vorh, proba, k)
        iv, _ = bw._bootstrap(wahr, vorh, proba, gruppen, k, bootstrap, seed)
        out.append({"modell": name, **met, **{f"{m}_lo": v[0] for m, v in iv.items()},
                    **{f"{m}_hi": v[1] for m, v in iv.items()}})
    return out


# --- verschachtelte Kreuzvalidierung ---------------------------------------------------------------------------------
def _lr(c: float) -> object:
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         LogisticRegression(C=c, class_weight="balanced", max_iter=1000))


def _lobo_vorhersage(X, y, gruppen, c) -> np.ndarray:
    vorh = np.empty(len(y), dtype=int)
    for g in np.unique(gruppen):
        test = gruppen == g
        if len(np.unique(y[~test])) < 2:
            vorh[test] = np.bincount(y[~test]).argmax() if (~test).any() else 0
            continue
        vorh[test] = _lr(c).fit(X[~test], y[~test]).predict(X[test])
    return vorh


def verschachtelt(tab: Table, c_gitter=C_GITTER) -> dict:
    """Aussen leave-one-borehole-out, innen leave-one-borehole-out auf den Lernfenstern zum Waehlen von C."""
    X, y = tab.X, tab.Y.astype(int)
    gruppen = _gruppen(tab)
    vorh = np.empty(len(y), dtype=int)
    gewaehlt = {}
    for g in np.unique(gruppen):
        test = gruppen == g
        Xl, yl, gl = X[~test], y[~test], gruppen[~test]
        if len(np.unique(yl)) < 2:
            vorh[test] = yl[0]
            continue
        werte = [(balanced_accuracy_score(yl, _lobo_vorhersage(Xl, yl, gl, c)), -c) for c in c_gitter]
        bester = -max(werte)[1]                        # bei Gleichstand das kleinere C (staerker regularisiert)
        gewaehlt[str(g)] = bester
        vorh[test] = _lr(bester).fit(Xl, yl).predict(X[test])
    fest = _lobo_vorhersage(X, y, gruppen, 1.0)
    return {"modell": "Logistische Regression (C verschachtelt gewählt)", "gitter": list(c_gitter),
            "budget": len(c_gitter), "balanced_accuracy": float(balanced_accuracy_score(y, vorh)),
            "balanced_accuracy_fest_c1": float(balanced_accuracy_score(y, fest)),
            "c_je_bohrung": gewaehlt,
            "c_haeufigkeit": {str(c): int(sum(1 for v in gewaehlt.values() if v == c)) for c in c_gitter}}


# --- Permutationswichtigkeit -----------------------------------------------------------------------------------------
def wichtigkeit(tab: Table, lerner, *, wiederholungen: int = WIEDERHOLUNGEN, seed: int = 0) -> dict:
    """Verlust an balanced accuracy, wenn ein Merkmal im zurueckgehaltenen Fenster durch den Wert eines zufaelligen
    anderen Fensters ersetzt wird (je Fold das trainierte Modell, nie auf den Lerndaten gemessen)."""
    rng = np.random.default_rng(seed)
    gruppen = _gruppen(tab)
    y = tab.Y.astype(int)
    n, f = tab.X.shape
    modelle = {}
    basis = np.empty(n, dtype=int)
    for g in np.unique(gruppen):
        test = np.flatnonzero(gruppen == g)
        m = lerner(tab[np.flatnonzero(gruppen != g)])
        modelle[g] = m
        basis[test] = m(tab[test]).astype(int)
    grund = float(balanced_accuracy_score(y, basis))
    namen = [a.name for a in tab.domain.attributes]
    perms = [rng.permutation(n) for _ in range(wiederholungen)]
    verlust = {name: [] for name in namen}
    for j, name in enumerate(namen):
        vorh = np.empty((wiederholungen, n), dtype=int)
        for g, m in modelle.items():
            test = np.flatnonzero(gruppen == g)
            for t in test:
                X = np.repeat(tab.X[t:t + 1], wiederholungen, axis=0)
                X[:, j] = tab.X[[p[t] for p in perms], j]
                kopie = Table.from_numpy(tab.domain, X, np.repeat(tab.Y[t:t + 1], wiederholungen),
                                         np.repeat(tab.metas[t:t + 1], wiederholungen, axis=0))
                vorh[:, t] = m(kopie).astype(int)
        verlust[name] = [grund - balanced_accuracy_score(y, v) for v in vorh]
    tabelle = [{"merkmal": k, "verlust": float(np.mean(v)), "sd": float(np.std(v, ddof=1))} for k, v in verlust.items()]
    tabelle.sort(key=lambda z: -z["verlust"])
    w = np.array([max(0.0, verlust_mittel) for verlust_mittel in (np.mean(verlust[k]) for k in namen)])
    gewichte = (w / w.sum()) if w.sum() > 0 else np.full(f, 1.0 / f)
    return {"modell": getattr(lerner, "name", type(lerner).__name__), "balanced_accuracy": grund,
            "wiederholungen": wiederholungen, "merkmale": tabelle, "gewichte": dict(zip(namen, gewichte.tolist()))}
