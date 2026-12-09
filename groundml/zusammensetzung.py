"""Zusammensetzung der Ortsbrust als Regression (M6, docs/02 §7; Vault: Procedure Plan D3.3 B, D7.1 B; Zhao et al.
2019a: Anteile der Bodenarten statt einer Klasse).

Ziel je Referenzfenster: der beobachtete Anteil jeder Einheit an der Ortsbrust (`ortsbrust_anteil[<Einheit>]`,
flaechengewichtet an der Bohrung, F06; im Paket in %, wie das Woerterbuch sagt, hier als Bruchteil gerechnet). Ein Modell fuer alle Anteile zugleich (Mehrfachausgabe), Vorhersagen auf [0, 1]
begrenzt und auf Summe 1 gebracht:
- **Ridge** (L2) auf standardisierten Merkmalen, das einfachere Modell;
- **Random Forest** (Regression, 300 Baeume).
Baselines: der mittlere Anteil der Lernfenster und der **Laengsschnitt ohne diese Bohrung** (Anteile der naechsten
anderen Bohrung nach Station, wie ML3). Leave-one-borehole-out, mittlerer absoluter Fehler (MAE) je Anteil mit
Bootstrap ueber Bohrungen; aus den vorhergesagten Anteilen auch die Klasse (≥ 75 % eine Einheit, sonst gemischt).
Je Ring: die vorhergesagten Anteile neben denen des Laengsschnitts (dort eine Prognose).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import balanced_accuracy_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import tabellen as tb
from .woerterbuch import Woerterbuch, standard

ANTEIL = re.compile(r"^ortsbrust_anteil\[(.+)\]$")
DOMINANZ = 0.75
MODELLE = ("Ridge (L2)", "Random Forest (Regression)")
MITTEL = "Baseline: mittlerer Anteil"
LAENGS = "Baseline: Längsschnitt ohne diese Bohrung"


def anteil_spalten(df: pd.DataFrame) -> dict[str, str]:
    return {m.group(1): c for c in df.columns if (m := ANTEIL.match(c))}


def _faktor(w: Woerterbuch | None = None) -> float:
    """Anteile in Bruchteilen: die Einheit steht im Woerterbuch (ortsbrust_anteil in %), nie geraten."""
    g, _, _ = (w or standard()).spalte("ortsbrust_anteil[x]")
    einheit = (g.einheit if g is not None else None) or ""
    if einheit == "%":
        return 0.01
    if einheit in ("", "-", "1"):
        return 1.0
    raise ValueError(f"Einheit von ortsbrust_anteil unbekannt: {einheit}")


def _anteile(df: pd.DataFrame, spalten: list[str]) -> np.ndarray:
    """Anteile als Bruchteile; eine leere Zelle neben anderen Anteilen ist 0 (GroundTunnel laesst Einheiten ohne Anteil
    leer), eine Zeile ganz ohne Anteil bleibt unbekannt (NaN)."""
    A = df[spalten].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=float) * _faktor()
    leer = ~np.isfinite(A).any(axis=1)
    A = np.nan_to_num(A, nan=0.0)
    A[leer] = np.nan
    return A


def _modell(name: str, seed: int):
    if name.startswith("Ridge"):
        return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=1.0))
    return make_pipeline(SimpleImputer(strategy="median"),
                         RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=seed))


def _normieren(P: np.ndarray) -> np.ndarray:
    P = np.clip(P, 0.0, 1.0)
    s = P.sum(axis=1, keepdims=True)
    return np.where(s > 0, P / np.where(s > 0, s, 1.0), 1.0 / P.shape[1])


def klasse_aus(P: np.ndarray, einheiten: list[str]) -> list[str]:
    return [einheiten[int(np.argmax(p))] if np.max(p) >= DOMINANZ else "gemischt" for p in P]


def _mae_bootstrap(fehler: np.ndarray, gruppen: np.ndarray, n: int, seed: int) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    eindeutig = np.unique(gruppen)
    werte = []
    for _ in range(n):
        zug = np.concatenate([np.flatnonzero(gruppen == g) for g in rng.choice(eindeutig, len(eindeutig))])
        werte.append(float(np.mean(fehler[zug])))
    return float(np.percentile(werte, 2.5)), float(np.percentile(werte, 97.5))


def bewerten(fenster_ref: pd.DataFrame, merkmale: list[str], bohrungen_anteile: pd.DataFrame | None = None, *,
             bootstrap: int = 500, seed: int = 0) -> dict | None:
    """Leave-one-borehole-out der Anteile. fenster_ref: die gueltigen Referenzfenster (Zeilen der Fenstertabelle);
    bohrungen_anteile: je Bohrung Station und Anteile (auch ohne gueltiges Fenster) fuer die Baseline Laengsschnitt."""
    spalten = anteil_spalten(fenster_ref)
    if not spalten or len(fenster_ref) < 4:
        return None
    einheiten = sorted(spalten)
    Y = _anteile(fenster_ref, [spalten[e] for e in einheiten])
    X = fenster_ref[merkmale].apply(pd.to_numeric, errors="coerce").to_numpy()
    gruppen = fenster_ref[tb.GRUPPE].astype(str).to_numpy()
    stationen = pd.to_numeric(fenster_ref["station"], errors="coerce").to_numpy()
    wahr_klasse = fenster_ref[tb.KLASSE].astype(str).tolist()
    vorh = {n: np.zeros_like(Y) for n in (*MODELLE, MITTEL)}
    for g in np.unique(gruppen):
        test, lern = gruppen == g, gruppen != g
        vorh[MITTEL][test] = Y[lern].mean(axis=0)
        for name in MODELLE:
            vorh[name][test] = _normieren(_modell(name, seed).fit(X[lern], Y[lern]).predict(X[test]))
    if bohrungen_anteile is not None and len(bohrungen_anteile):
        b = bohrungen_anteile
        P = np.zeros_like(Y)
        ok = True
        for i, (g, s) in enumerate(zip(gruppen, stationen)):
            andere = b[b[tb.GRUPPE].astype(str) != g]
            if andere.empty:
                ok = False
                break
            naechste = andere.iloc[int(np.argmin(np.abs(pd.to_numeric(andere["station"]).to_numpy() - s)))]
            P[i] = _anteile(naechste.to_frame().T, [spalten[e] for e in einheiten])[0]
            if not np.isfinite(P[i]).all():           # die naechste Bohrung hat keine Anteile: keine Baseline
                ok = False
                break
        if ok:
            vorh[LAENGS] = _normieren(P)
    zeilen = []
    for name, P in vorh.items():
        fehler = np.abs(P - Y).mean(axis=1)
        lo, hi = _mae_bootstrap(fehler, gruppen, bootstrap, seed)
        kl = klasse_aus(P, einheiten)
        zeilen.append({"modell": name, "baseline": name in (MITTEL, LAENGS), "mae": float(fehler.mean()),
                       "mae_lo": lo, "mae_hi": hi,
                       "mae_je_einheit": {e: float(np.abs(P[:, j] - Y[:, j]).mean()) for j, e in enumerate(einheiten)},
                       "balanced_accuracy_klasse": float(balanced_accuracy_score(wahr_klasse, kl))})
    huerde = min(z["mae"] for z in zeilen if z["baseline"])
    kandidaten = [z for z in zeilen if not z["baseline"] and z["mae"] < huerde]
    gewaehlt = None
    if kandidaten:
        beste = min(kandidaten, key=lambda z: z["mae"])
        se = (beste["mae_hi"] - beste["mae_lo"]) / 3.92
        gewaehlt = next(z["modell"] for z in zeilen if z in kandidaten and z["mae"] <= beste["mae"] + se)
    return {"einheiten": einheiten, "bewertung": zeilen, "gewaehlt": gewaehlt, "huerde_mae": huerde,
            "fenster": int(len(Y)), "merkmale": merkmale}


def je_ring(fenster_ref: pd.DataFrame, ringe: pd.DataFrame, merkmale: list[str], modell: str,
            seed: int = 0) -> pd.DataFrame:
    """Vorhergesagte Anteile je Ring mit dem gewaehlten Modell, auf allen Referenzfenstern gelernt."""
    spalten = anteil_spalten(fenster_ref)
    einheiten = sorted(spalten)
    X = fenster_ref[merkmale].apply(pd.to_numeric, errors="coerce").to_numpy()
    Y = _anteile(fenster_ref, [spalten[e] for e in einheiten])
    Xr = ringe[merkmale].apply(pd.to_numeric, errors="coerce").to_numpy()
    P = _normieren(_modell(modell, seed).fit(X, Y).predict(Xr))
    return pd.DataFrame(P, columns=[f"anteil[{e}]" for e in einheiten])


def mit_laengsschnitt(P: pd.DataFrame, ringe: pd.DataFrame, abstand: np.ndarray, baender) -> list[dict]:
    """Mittlerer absoluter Unterschied der vorhergesagten Anteile zu denen des Laengsschnitts je Abstandsband."""
    spalten = anteil_spalten(ringe)
    einheiten = [c[len("anteil["):-1] for c in P.columns]
    if not all(e in spalten for e in einheiten):
        return []
    L = _anteile(ringe, [spalten[e] for e in einheiten])
    d = np.abs(P.to_numpy() - L).mean(axis=1)
    a = np.asarray(abstand, dtype=float)
    out = []
    for lo, hi in zip(baender[:-1], baender[1:]):
        drin = np.isfinite(a) & (a >= lo) & (a < hi) & np.isfinite(d)
        out.append({"band": f"{lo:g}–{hi:g} m" if np.isfinite(hi) else f"> {lo:g} m", "ringe": int(drin.sum()),
                    "unterschied": float(d[drin].mean()) if drin.any() else None})
    return out
