"""Was neben dem Ergebnis der Bewertung steht (ML30): wie sicher ein Modell die Huerde schlaegt, dieselbe Bewertung ohne
den Stuetzdruck, wie oft das Band ohne Abweichung anschlaegt, und womit ein Lauf gerechnet ist.

Nichts hier aendert die Wahl des Modells (Ein-Standardfehler-Regel, ML5) oder die Huerde: es sind Angaben zum Lesen."""
from __future__ import annotations

import hashlib
import platform
from importlib import metadata
from pathlib import Path

import numpy as np
from scipy.stats import beta

from . import bewertung as bw

STUETZDRUCK = "stuetzdruck"
BIBLIOTHEKEN = ("Orange3", "scikit-learn", "numpy", "pandas", "scipy")
MIN_PAARE = 20                                        # so viele Ringe ausserhalb mit Nachfolger fuer eine Beharrung


def anteil_intervall(treffer: int, n: int, sicherheit: float = 0.95) -> tuple[float, float]:
    """Exaktes Intervall eines Anteils (Clopper-Pearson)."""
    if n == 0:
        return float("nan"), float("nan")
    a = (1 - sicherheit) / 2
    lo = 0.0 if treffer == 0 else float(beta.ppf(a, treffer, n - treffer + 1))
    hi = 1.0 if treffer == n else float(beta.ppf(1 - a, treffer + 1, n - treffer))
    return lo, hi


def _ba(wahr: np.ndarray, richtig: np.ndarray) -> float:
    """Balanced accuracy aus richtig/falsch je Fenster."""
    n = np.bincount(wahr)
    t = np.bincount(wahr, weights=richtig, minlength=len(n))
    return float(np.mean(t[n > 0] / n[n > 0]))


def gegen_huerde(bew: bw.Bewertung, *, bootstrap: int = 1000, seed: int = 0) -> dict | None:
    """Unterschied jedes Modells zur besten unabhaengigen Baseline, gepaart auf denselben Fenstern: 95-%-Intervall aus
    dem Bootstrap ueber Bohrungen und ein p-Wert fuer das beste Modell. Fuer p tauschen Modell und Huerde je Bohrung
    zufaellig die Vorhersagen; gezaehlt wird das Maximum ueber alle Modelle, damit die Auswahl unter mehreren Modellen
    enthalten ist. p sagt nichts ueber die Wahl der Merkmale."""
    huerden = [e for e in bew.ergebnisse if e.baseline and e.unabhaengig]
    modelle = [e for e in bew.ergebnisse if not e.baseline]
    if not huerden or not modelle:
        return None
    wahr = bew.wahr.astype(int)
    beste = max(huerden, key=lambda e: e.metriken["balanced_accuracy"])
    h = (beste.vorhersage == wahr).astype(float)
    M = np.array([(e.vorhersage == wahr).astype(float) for e in modelle])
    diff = np.array([_ba(wahr, m) - _ba(wahr, h) for m in M])
    rng = np.random.default_rng(seed)
    bohrungen, nr = np.unique(bew.gruppen, return_inverse=True)
    index = [np.flatnonzero(nr == i) for i in range(len(bohrungen))]
    boot = []
    for _ in range(bootstrap):
        z = np.concatenate([index[i] for i in rng.integers(0, len(index), len(index))])
        if len(np.unique(wahr[z])) > 1:
            hz = _ba(wahr[z], h[z])
            boot.append([_ba(wahr[z], m[z]) - hz for m in M])
    boot = np.array(boot)
    groesser, n_perm = 0, max(bootstrap, 999)
    for _ in range(n_perm):
        tausch = rng.random(len(index))[nr] < 0.5
        d = [_ba(wahr, np.where(tausch, h, m)) - _ba(wahr, np.where(tausch, m, h)) for m in M]
        groesser += max(d) >= diff.max() - 1e-12
    return {"huerde": beste.name, "metrik": "balanced_accuracy", "p": (1 + groesser) / (1 + n_perm),
            "regel": "gepaart je Fenster; Intervall: Bootstrap über Bohrungen; p: Tausch je Bohrung, Maximum über die Modelle",
            "modelle": {e.name: {"unterschied": float(d),
                                 "lo": float(np.percentile(boot[:, j], 2.5)) if len(boot) else float("nan"),
                                 "hi": float(np.percentile(boot[:, j], 97.5)) if len(boot) else float("nan")}
                        for j, (e, d) in enumerate(zip(modelle, diff))}}


def einordnung(bew: bw.Bewertung, gegen: dict | None) -> list[str]:
    out = []
    if gegen and bew.gewaehlt:
        z = gegen["modelle"][bew.gewaehlt]
        if z["lo"] <= 0 or gegen["p"] >= 0.05:
            out.append(f"{bew.gewaehlt} liegt über der Hürde ({z['unterschied']:+.2f}), ist aber von ihr nicht sicher zu "
                       f"unterscheiden: 95 % [{z['lo']:+.2f}, {z['hi']:+.2f}], p = {gegen['p']:.2f}")
    for e in bew.ergebnisse:
        if not e.baseline and np.all(e.vorhersage == bew.wahr):
            n = np.bincount(bew.wahr.astype(int))
            n = n[n > 0]
            out.append(f"{e.name}: kein Fenster verfehlt; das Intervall ohne Breite ist keine Sicherheit. Bei der kleinsten "
                       f"Klasse ({n.min()} Fenster) ist mit 95 % nur ein Recall ab {anteil_intervall(int(n.min()), int(n.min()))[0]:.2f} belegt")
    return out


def ohne_stuetzdruck(merkmale: list[str], referenz_bauen, lerner: dict, *, bootstrap: int, seed: int) -> dict | None:
    """Dieselbe Bewertung ohne die Spalten des Stuetzdrucks. Der Fahrer stellt ihn nach dem Laengsschnitt ein, und der
    ist mit allen Bohrungen gezeichnet, auch mit der herausgenommenen: ein Teil des Ergebnisses kann daher kommen."""
    rest = [m for m in merkmale if not m.startswith(STUETZDRUCK)]
    if len(rest) == len(merkmale) or not rest:
        return None
    ref = referenz_bauen(rest)
    b = bw.bewerten(ref.tabelle, lerner, bohrungen=ref.bohrungen, bootstrap=bootstrap, seed=seed)
    return {"merkmale": rest, "bewertung": b.tabelle(), "gewaehlt": b.gewaehlt,
            "gegen_huerde": gegen_huerde(b, bootstrap=bootstrap, seed=seed),
            "grund": "der Stützdruck folgt dem Soll, das nach dem Längsschnitt mit allen Bohrungen gewählt ist"}


def huerde_naechste_bohrung(ref, bew: bw.Bewertung) -> dict | None:
    """Die Huerde 'Laengsschnitt ohne diese Bohrung', wenn die wirklich naechste Bohrung zaehlt, auch mit einer Einheit,
    die keine Klasse der Referenz ist (dann falsch). Die Bewertung ueberspringt solche Nachbarn."""
    tab = ref.tabelle
    if ref.bohrungen is None or "station" not in tab.domain:
        return None
    vorh, namen = bw.ohne_bohrung_streng(tab, ref.bohrungen, bew.klassen)
    return {"balanced_accuracy": _ba(bew.wahr.astype(int), (vorh == bew.wahr).astype(float)),
            "fremde_einheit": int(np.sum(vorh < 0)), "vorhersagen": namen}


def band_zufall(ringe_ref, band: dict, groesse: str, ringe_mit_band: int, k: int) -> dict | None:
    """Wie viele Laeufe ab k Ringen das Band ohne jede Abweichung erwarten laesst: Anteil und Beharrung der Ringe
    ausserhalb in den Referenzfenstern, wo die Klasse beobachtet ist, auf die Laenge des Vortriebs gerechnet (Markov)."""
    if ringe_ref.empty or groesse not in ringe_ref:
        return None
    aussen = bleibt = paare = n = 0
    for (_b, klasse), g in ringe_ref.groupby(["_bohrung", "_klasse"]):
        b = band.get(klasse) or {}
        if not b.get("band"):
            continue
        g = g.sort_values("ring")
        y = g[groesse].to_numpy(dtype=float)
        f = np.isfinite(y) & ((y < b["lo"]) | (y > b["hi"]))
        n, aussen = n + int(np.isfinite(y).sum()), aussen + int(f.sum())
        folgt = np.diff(g["ring"].to_numpy()) == 1
        paare += int((f[:-1] & folgt).sum())
        bleibt += int((f[:-1] & f[1:] & folgt).sum())
    if not n or paare < MIN_PAARE:
        return None
    p, r = aussen / n, bleibt / paare
    starts = ringe_mit_band * p * (1 - r)
    return {"anteil_ausserhalb": p, "beharrung": r, "ringe": n, "laeufe_ab_k": float(starts * r ** (k - 1)),
            "regel": "Ringe der Referenzfenster (Klasse beobachtet), Markov erster Ordnung; Läufe mit Beleg sind nicht abgezogen"}


def lauf(lerner: dict, *, seed: int, bootstrap: int, alpha: float, ohne_ungepruefte: bool, version: str) -> dict:
    """Womit gerechnet ist: Einstellungen, Bibliotheken und ein Hash des Codes. So ist ein Lauf aus seinem Paket allein
    wiederholbar, auch wenn zwei Staende dieselbe Versionsnummer tragen."""
    h = hashlib.sha256()
    for f in sorted(Path(__file__).parent.glob("*.py")):
        h.update(f.name.encode() + f.read_bytes().replace(b"\r\n", b"\n"))
    versionen = {}
    for b in BIBLIOTHEKEN:
        try:
            versionen[b] = metadata.version(b)
        except metadata.PackageNotFoundError:
            versionen[b] = None
    return {"version": version, "code": h.hexdigest()[:12], "seed": seed, "bootstrap": bootstrap, "alpha": alpha,
            "ohne_ungepruefte": ohne_ungepruefte, "python": platform.python_version(), "bibliotheken": versionen,
            "lerner": {n: {k: str(v) for k, v in (getattr(x, "params", None) or {}).items() if k not in ("self", "__class__")}
                       for n, x in lerner.items()}}
