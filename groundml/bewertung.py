"""Bewertung auf dem sicheren Teil: leave-one-borehole-out, Baselines, Metriken mit Bootstrap ueber Bohrungen,
Wahl nach der Ein-Standardfehler-Regel (docs/02 §3, Vault: Procedure Plan D7.2–D7.6, Decision Log 2026-11-06).

- Jede Bohrung (ihr Fenster) wird einmal herausgenommen; das ist der Hauptentwurf (D7.3 A). Zufaellige Splits nur, um
  zu zeigen, wie sie das Ergebnis schoenen (H09), nie als Ergebnis.
- Zwei Baselines sind Pflicht: die haeufigste Klasse und der Laengsschnitt. Ein Modell bleibt nur, wenn es beide
  schlaegt; RQ2 fragt, ob die Maschine dem Laengsschnitt etwas hinzufuegt. Der Laengsschnitt ist aus denselben
  Bohrungen gezeichnet: an einer Bohrung stimmt er (fast) von selbst (Vault H12, Vorbehalt). Fair ist deshalb der
  Laengsschnitt *ohne* die herausgenommene Bohrung: die beobachtete Einheit der naechsten anderen Bohrung entlang der
  Station (so legt eine Interpolation eine Grenze zwischen zwei Bohrungen). Der gezeichnete Laengsschnitt wird
  berichtet, aber als nicht unabhaengig gekennzeichnet und nicht als Huerde benutzt (docs/05 ML3).
- Metriken: balanced accuracy und macro-F1 als Hauptmass, Cohens κ, Brier-Score (Kalibrierung), Recall je Klasse; je
  Metrik ein 95-%-Bootstrap-Intervall ueber die Bohrungen (nicht ueber Ringe: Nachbarringe sind nicht unabhaengig).
- Wahl: das einfachste Modell innerhalb eines Standardfehlers des besten (Hastie et al. 2009); die Reihenfolge der
  Lerner ist die Reihenfolge der Einfachheit.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from Orange.classification import LogisticRegressionLearner, MajorityLearner, RandomForestLearner
from Orange.data import DiscreteVariable, Table
from Orange.evaluation import CrossValidation, CrossValidationFeature, Results
from Orange.preprocess import Normalize
from sklearn.metrics import balanced_accuracy_score, cohen_kappa_score, f1_score

from .tabellen import BASELINE, GRUPPE, KLASSE

MEHRHEIT = "Baseline: häufigste Klasse"
LAENGSSCHNITT = "Baseline: Längsschnitt ohne diese Bohrung"
GEZEICHNET = "Längsschnitt wie gezeichnet (nicht unabhängig)"
METRIKEN = ("balanced_accuracy", "macro_f1", "kappa", "brier")


def standard_lerner(seed: int = 0) -> dict:
    """Lerner in der Reihenfolge der Einfachheit (Vault D7.2: logistische Regression L2 und Random Forest als Kern;
    Gradient Boosting und Deep Learning nicht bei wenigen Dutzend Fenstern). Klassengewichte ausgeglichen; die
    Vorverarbeitung von Orange (Imputation, Skalierung) wird je Fold auf den Lerndaten angepasst, nie auf allen."""
    lr = LogisticRegressionLearner(C=1.0, class_weight="balanced", max_iter=1000,
                                   preprocessors=[*LogisticRegressionLearner.preprocessors, Normalize()])
    lr.name = "Logistische Regression (L2)"
    rf = RandomForestLearner(n_estimators=500, class_weight="balanced", random_state=seed)
    rf.name = "Random Forest"
    return {lr.name: lr, rf.name: rf}


@dataclass
class Ergebnis:
    name: str
    baseline: bool
    unabhaengig: bool                      # zaehlt als Huerde (der gezeichnete Laengsschnitt nicht)
    metriken: dict[str, float]
    intervalle: dict[str, tuple[float, float]]
    standardfehler: dict[str, float]
    recall_je_klasse: dict[str, float]
    vorhersage: np.ndarray                 # Index der Klasse je Zeile (Reihenfolge der Tabelle)
    wahrscheinlichkeiten: np.ndarray       # Zeilen × Klassen


@dataclass
class Bewertung:
    klassen: list[str]
    gruppen: np.ndarray                    # Bohrung je Zeile
    wahr: np.ndarray                       # Index der beobachteten Klasse je Zeile
    ergebnisse: list[Ergebnis]
    gewaehlt: str | None
    hinweise: list[str] = field(default_factory=list)
    results: Results | None = None         # fuer die Widgets von Orange (Confusion Matrix, ROC …)

    def ergebnis(self, name: str) -> Ergebnis:
        return next(e for e in self.ergebnisse if e.name == name)

    def tabelle(self) -> list[dict]:
        zeilen = []
        for e in self.ergebnisse:
            z = {"modell": e.name, "baseline": e.baseline, "huerde": e.baseline and e.unabhaengig,
                 "gewaehlt": e.name == self.gewaehlt}
            for m in METRIKEN:
                z[m] = e.metriken[m]
                z[f"{m}_lo"], z[f"{m}_hi"] = e.intervalle[m]
            zeilen.append(z)
        return zeilen


def _metriken(wahr: np.ndarray, vorh: np.ndarray, proba: np.ndarray, k: int) -> dict[str, float]:
    labels = list(range(k))
    eins = np.eye(k)[wahr.astype(int)]
    return {
        "balanced_accuracy": float(balanced_accuracy_score(wahr, vorh)),
        "macro_f1": float(f1_score(wahr, vorh, labels=sorted(set(wahr.astype(int)) | set(vorh.astype(int))),
                                   average="macro", zero_division=0)),
        "kappa": float(cohen_kappa_score(wahr, vorh, labels=labels)) if len(set(wahr) | set(vorh)) > 1 else 0.0,
        "brier": float(np.mean(np.sum((proba - eins) ** 2, axis=1))),
    }


def _bootstrap(wahr, vorh, proba, gruppen, k, n, seed) -> tuple[dict, dict]:
    """95-%-Intervalle und Standardfehler je Metrik, Bohrungen mit Zuruecklegen gezogen."""
    rng = np.random.default_rng(seed)
    eindeutig = np.unique(gruppen)
    index = {g: np.flatnonzero(gruppen == g) for g in eindeutig}
    werte = {m: [] for m in METRIKEN}
    for _ in range(n):
        zug = np.concatenate([index[g] for g in rng.choice(eindeutig, size=len(eindeutig), replace=True)])
        if len(np.unique(wahr[zug])) < 2:
            continue
        for m, v in _metriken(wahr[zug], vorh[zug], proba[zug], k).items():
            werte[m].append(v)
    intervalle = {m: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) if v else (np.nan, np.nan)
                  for m, v in werte.items()}
    fehler = {m: float(np.std(v, ddof=1)) if len(v) > 1 else np.nan for m, v in werte.items()}
    return intervalle, fehler


def _recall(wahr, vorh, klassen) -> dict[str, float]:
    return {c: float(np.mean(vorh[wahr == i] == i)) for i, c in enumerate(klassen) if np.any(wahr == i)}


def lobo(tab: Table, lerner: list, gruppe: str = GRUPPE) -> Results:
    """leave-one-borehole-out mit Orange: ein Fold je Wert der Gruppe (Test and Score: cross validation by feature)."""
    var = tab.domain[gruppe]
    if not isinstance(var, DiscreteVariable):
        raise ValueError(f"{gruppe} muss diskret sein")
    return CrossValidationFeature(feature=var, store_data=True)(tab, lerner)


def _ohne_bohrung(tab: Table, reihen: np.ndarray, bohrungen, klassen: list[str], gruppe: str) -> np.ndarray:
    """Klasse je Zeile aus dem Laengsschnitt ohne ihre Bohrung: die beobachtete Einheit der naechsten anderen Bohrung
    (nach Station), die eine Klasse der Referenz ist; -1, wenn es keine gibt."""
    gvar = tab.domain[gruppe]
    stationen = tab.get_column("station")[reihen]
    eigene = [gvar.values[int(g)] for g in tab.get_column(gruppe)[reihen]]
    andere = [(str(b), float(s), str(e)) for b, s, e in zip(bohrungen[gruppe], bohrungen["station"], bohrungen[KLASSE])
              if str(e) in klassen]
    out = []
    for g, s in zip(eigene, stationen):
        kandidaten = sorted((abs(st - s), st, e) for b, st, e in andere if b != g)
        out.append(klassen.index(kandidaten[0][2]) if kandidaten else -1)
    return np.array(out)


def _baseline_ergebnis(name, unabhaengig, vorh, wahr, gruppen, reihen, klassen, bootstrap, seed, hinweise):
    k = len(klassen)
    proba = np.zeros((len(vorh), k))
    proba[vorh >= 0, vorh[vorh >= 0]] = 1.0
    if np.any(vorh < 0):
        hinweise.append(f"{name}: {int(np.sum(vorh < 0))} Fenster ohne Klasse der Referenz (zählen als falsch)")
    vorh_eff = np.where(vorh < 0, (wahr + 1) % k, vorh)          # sicher falsch, ohne neue Klasse
    iv, se = _bootstrap(wahr, vorh_eff, proba, gruppen, k, bootstrap, seed)
    return Ergebnis(name, True, unabhaengig, _metriken(wahr, vorh_eff, proba, k), iv, se,
                    _recall(wahr, vorh_eff, klassen), _rueck(vorh_eff, reihen), _rueck(proba, reihen))


def bewerten(tab: Table, lerner: dict | None = None, *, gruppe: str = GRUPPE, baseline: str = BASELINE,
             bohrungen=None, bootstrap: int = 1000, seed: int = 0) -> Bewertung:
    """Alle Lerner und die Baselines mit leave-one-borehole-out auf der Referenztabelle. bohrungen: alle Bohrungen mit
    Station und beobachteter Einheit (tabellen.Referenz.bohrungen) fuer den Laengsschnitt ohne die Bohrung."""
    lerner = lerner if lerner is not None else standard_lerner(seed)
    klassen = list(tab.domain.class_var.values)
    k = len(klassen)
    gruppen_spalte = tab.get_column(gruppe)
    alle = {MEHRHEIT: MajorityLearner(), **lerner}
    res = lobo(tab, list(alle.values()), gruppe)
    reihen = res.row_indices
    wahr = res.actual.astype(int)
    gvar = tab.domain[gruppe]
    gruppen = np.array([gvar.values[int(g)] for g in gruppen_spalte[reihen]])
    hinweise = []
    if len(np.unique(gruppen)) < 5:
        hinweise.append(f"nur {len(np.unique(gruppen))} Bohrungen: Intervalle sehr breit, Ergebnis beschreibend")
    ergebnisse = []
    for i, name in enumerate(alle):
        vorh = res.predicted[i].astype(int)
        proba = res.probabilities[i]
        iv, se = _bootstrap(wahr, vorh, proba, gruppen, k, bootstrap, seed)
        ergebnisse.append(Ergebnis(name, name == MEHRHEIT, True, _metriken(wahr, vorh, proba, k), iv, se,
                                   _recall(wahr, vorh, klassen), _rueck(vorh, reihen), _rueck(proba, reihen)))
    if bohrungen is not None and "station" in tab.domain:
        vorh = _ohne_bohrung(tab, reihen, bohrungen, klassen, gruppe)
        ergebnisse.append(_baseline_ergebnis(LAENGSSCHNITT, True, vorh, wahr, gruppen, reihen, klassen, bootstrap,
                                             seed, hinweise))
    else:
        hinweise.append("ohne Bohrungen und Station: Baseline 'Längsschnitt ohne diese Bohrung' fehlt, die Hürde ist "
                        "nur die häufigste Klasse")
    if baseline in tab.domain:
        bvar = tab.domain[baseline]
        vorh = np.array([klassen.index(bvar.values[int(b)]) if not np.isnan(b) and bvar.values[int(b)] in klassen
                         else -1 for b in tab.get_column(baseline)[reihen]])
        ergebnisse.append(_baseline_ergebnis(GEZEICHNET, False, vorh, wahr, gruppen, reihen, klassen, bootstrap,
                                             seed, hinweise))
    gewaehlt, wahl_hinweise = waehlen(ergebnisse)
    hinweise += wahl_hinweise
    res.learner_names = list(alle)
    return Bewertung(klassen, _rueck(gruppen, reihen), _rueck(wahr, reihen), ergebnisse, gewaehlt, hinweise, res)


def _rueck(werte: np.ndarray, reihen: np.ndarray) -> np.ndarray:
    """Ergebnisse von Orange (Reihenfolge der Folds) zurueck in die Reihenfolge der Tabelle."""
    out = np.empty_like(werte)
    out[reihen] = werte
    return out


def waehlen(ergebnisse: list[Ergebnis], metrik: str = "balanced_accuracy") -> tuple[str | None, list[str]]:
    """Ein-Standardfehler-Regel unter den Modellen, die jede unabhaengige Baseline schlagen."""
    grenze = max((e.metriken[metrik] for e in ergebnisse if e.baseline and e.unabhaengig), default=-np.inf)
    modelle = [e for e in ergebnisse if not e.baseline]
    besser = [e for e in modelle if e.metriken[metrik] > grenze]
    if not besser:
        return None, [f"kein Modell schlägt die Baselines ({metrik} ≤ {grenze:.2f}): die Maschinendaten fügen dem "
                      "Längsschnitt hier nichts hinzu"]
    beste = max(besser, key=lambda e: e.metriken[metrik])
    se = beste.standardfehler.get(metrik, 0.0)
    se = 0.0 if np.isnan(se) else se
    for e in modelle:                                    # Reihenfolge = Einfachheit
        if e in besser and e.metriken[metrik] >= beste.metriken[metrik] - se:
            return e.name, []
    return beste.name, []


def zufall_gegen_block(tab_ringe: Table, lerner, *, gruppe: str = GRUPPE, k: int = 5, seed: int = 0) -> dict:
    """Derselbe Lerner auf den Ringen in den Fenstern: zufaellige k-fache Kreuzvalidierung gegen leave-one-borehole-out
    (H09). Der Unterschied ist das, was zufaellige Splits schoenen; das Ergebnis ist immer das geblockte."""
    klassen = len(tab_ringe.domain.class_var.values)
    out = {}
    for art, res in (("zufaellig", CrossValidation(k=k, stratified=True, random_state=seed)(tab_ringe, [lerner])),
                     ("bohrung", lobo(tab_ringe, [lerner], gruppe))):
        out[art] = _metriken(res.actual.astype(int), res.predicted[0].astype(int), res.probabilities[0], klassen)
    out["schoenung"] = {m: out["zufaellig"][m] - out["bohrung"][m] for m in METRIKEN}
    out["ringe"] = len(tab_ringe)
    return out
