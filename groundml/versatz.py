"""Versatzstudie (ML29): wie weit darf eine Bohrung neben der Trasse liegen, um noch als Referenz zu gelten?

Die Grenze von 25 m (GroundTunnel max_versatz) steht in einer Quelle als Kriterium, ohne Herleitung (El-Kelesh et al.,
Kairo, Metro-Linie 3). Die Betreuer der Zwischenpraesentation (16.12.2026) wollten sie mit den Daten pruefen statt
uebernehmen. Die Studie zeigt, was eine andere Grenze aendert; sie waehlt keine. Die Regeln stehen hier fest, bevor
ein Ergebnis da ist:

a) **Referenz erweitert**: je Grenze L die Referenz neu (Ausschluesse ohne Versatz aus GroundTunnel GT47 plus
   |Versatz| > L), dieselbe Bewertung wie ``lernen`` (LOBO, beide Huerden). Mehr Bohrungen, aber auch eine andere
   Testmenge: die balanced accuracy ist zwischen den Grenzen nicht direkt vergleichbar.
b) **weiter lernen, gleich pruefen**: Testmenge fest = die Fenster mit |Versatz| ≤ 25 m (die Grenze der Bewertung);
   gelernt wird je Fold auf den Fenstern mit |Versatz| ≤ L ohne die herausgenommene Bohrung. Nur hier sind die Grenzen
   vergleichbar: hilft eine ferne Bohrung beim Lernen, steigt die Leistung auf derselben Testmenge.
c) **Treffer je Versatzband** (bei L = ohne Grenze): ob Fenster ferner Bohrungen schlechter vorhergesagt werden.
d) **Geologie allein**: wie oft zwei Bohrungen dieselbe Einheit an der Ortsbrust haben, nach ihrem Abstand
   √(Δs² + Δv²), gesamt und je Klasse, Bootstrap ueber Bohrungen. Ohne Maschinendaten: begruendet eine Grenze aus der
   Homogenitaet der Schichten (Hinweis der Betreuer: manche Schichten sind homogener als andere).

Die Grenze fuer die Bewertung wird nie nach der Testleistung gewaehlt (sonst ist die Bewertung nicht mehr unabhaengig);
sie wird vor dem letzten Lauf festgelegt und dann nicht mehr geaendert (Hinweis der Betreuer, Decision Log).
"""
from __future__ import annotations

import re
from collections.abc import Callable

import numpy as np
import pandas as pd
from Orange.classification import MajorityLearner
from Orange.classification.base_classification import Model

from . import bewertung as bw
from . import tabellen as tb
from .tabellen import LeckageFehler
from .woerterbuch import Woerterbuch, standard

PROFIL = "groundml-versatz/0.1"
VERSATZ_GITTER = (10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 75.0, 100.0, None)     # None = ohne Grenze
PRUEF_VERSATZ = 25.0                     # Testmenge von b): die Grenze der Bewertung (GroundTunnel max_versatz)
BAENDER_FENSTER = ((0, 10), (10, 25), (25, 50), (50, 100), (100, None))
BAENDER_PAARE = ((0, 10), (10, 25), (25, 50), (50, 100), (100, 200), (200, None))
SPALTE = "ausschluss_ohne_versatz"
VERSATZ_GRUND = re.compile(r"^Versatz [0-9.]+ m > [0-9.]+ m$")


def _text(v) -> str:
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip()


def _name(grenze: float | None) -> str:
    return "ohne Grenze" if grenze is None else f"≤ {grenze:g} m"


def moeglich(fenster: pd.DataFrame) -> str | None:
    """None, wenn die Studie geht, sonst der Grund."""
    if SPALTE not in fenster.columns:
        return (f"das Paket hat keine Spalte {SPALTE} (ältere Version von GroundTunnel, nötig ist Data Dictionary 0.11): ohne sie ist "
                "unbekannt, ob ein Fenster ausser dem Versatz einen Grund hatte")
    if "versatz" not in fenster.columns:
        return "das Paket hat keinen Versatz der Bohrungen"
    return None


ORTSBRUST_GRUENDE = r"kein Boden an der Ortsbrust|erfasst nur"   # Ausschlussgruende von GroundTunnel (Geologie)
NICHT_BODEN = {"unter Endteufe"}


def mit_grenze(fenster: pd.DataFrame, grenze: float | None) -> pd.DataFrame:
    """Fenster mit dem Ausschluss fuer die Grenze L: die Gruende ohne Versatz plus |Versatz| > L (unbekannter Versatz
    schliesst nicht aus, wie in GroundTunnel)."""
    grund = moeglich(fenster)
    if grund:
        raise ValueError(grund)
    f = fenster.copy()
    v = pd.to_numeric(f["versatz"], errors="coerce").abs()
    zu_weit = (v > grenze).fillna(False) if grenze is not None else pd.Series(False, index=f.index)
    neu = []
    for ohne, weit, vv in zip(f[SPALTE].map(_text), zu_weit, v):
        teile = ([f"Versatz {vv:.1f} m > {grenze:g} m"] if weit else []) + ([ohne] if ohne else [])
        neu.append("; ".join(teile))
    f["ausschluss"] = neu
    return f


def _band(wert: float, baender) -> str:
    if wert is None or not np.isfinite(wert):
        return "unbekannt"
    for lo, hi in baender:
        if wert >= lo and (hi is None or wert < hi):
            return f"{lo}–{hi} m" if hi is not None else f"> {lo} m"
    return "unbekannt"


def _klassen(tab) -> dict:
    y = tab.Y.astype(int)
    werte = tab.domain.class_var.values
    gruppen = tab.get_column(tb.GRUPPE)
    out = {}
    for i, c in enumerate(werte):
        out[c] = {"fenster": int((y == i).sum()), "bohrungen": int(len(np.unique(gruppen[y == i])))}
    return out


def _zeile(e: bw.Ergebnis) -> dict:
    return {"modell": e.name, "baseline": e.baseline, "huerde": e.baseline and e.unabhaengig,
            "balanced_accuracy": e.metriken["balanced_accuracy"],
            "lo": e.intervalle["balanced_accuracy"][0], "hi": e.intervalle["balanced_accuracy"][1]}


def referenz_erweitert(fenster, w, *, halbbreite, merkmale, lerner, gitter, bootstrap, seed, melden) -> list[dict]:
    """a) je Grenze dieselbe Bewertung wie lernen."""
    out = []
    for grenze in gitter:
        melden(f"a {_name(grenze)}")
        z = {"grenze_m": grenze, "name": _name(grenze)}
        try:
            ref = tb.referenz(mit_grenze(fenster, grenze), w, halbbreite=halbbreite, merkmale=merkmale)
        except LeckageFehler as e:
            out.append({**z, "fehler": str(e)})
            continue
        tab = ref.tabelle
        einzel = {} if ref.einzelfaelle is None else {
            k: {"fenster": len(g), "bohrungen": int(g[tb.GRUPPE].nunique())} for k, g in ref.einzelfaelle.groupby(tb.KLASSE)}
        z.update({"fenster": len(tab) + sum(k["fenster"] for k in einzel.values()), "fenster_bewertet": len(tab),
                  "bohrungen": int(len(np.unique(tab.get_column(tb.GRUPPE)))),        # der bewerteten Fenster
                  "klassen": {**_klassen(tab), **einzel}})
        z["lernbare_klassen"] = [c for c, k in z["klassen"].items() if k["bohrungen"] >= 2]
        if len(z["lernbare_klassen"]) < 2 or z["bohrungen"] < 3:
            # eine Klasse an nur einer Bohrung ist im leave-one-borehole-out nie lernbar: mit weniger als zwei
            # lernbaren Klassen misst die Bewertung nichts
            out.append({**z, "fehler": "weniger als zwei lernbare Klassen (an ≥ 2 Bohrungen) oder drei Bohrungen"})
            continue
        bew = bw.bewerten(tab, lerner, bohrungen=ref.bohrungen, bootstrap=bootstrap, seed=seed)
        z["bewertung"] = [_zeile(e) for e in bew.ergebnisse]
        z["huerde"] = max((e.metriken["balanced_accuracy"] for e in bew.ergebnisse if e.baseline and e.unabhaengig),
                          default=None)
        z["gewaehlt"] = bew.gewaehlt
        z["hinweise"] = list(bew.hinweise)
        z["_bew"], z["_tab"] = bew, tab
        out.append(z)
    return out


def _vorhersagen(lerner, train, test):
    modell = lerner(train)
    werte, proba = modell(test, ret=Model.ValueProbs)
    return np.asarray(werte, dtype=int), np.asarray(proba, dtype=float)


def lernen_weiter(fenster, w, *, halbbreite, merkmale, lerner, gitter, bootstrap, seed, melden) -> dict:
    """b) Testmenge fest (|Versatz| ≤ PRUEF_VERSATZ), gelernt auf |Versatz| ≤ L ohne die herausgenommene Bohrung."""
    ref = tb.referenz(mit_grenze(fenster, None), w, halbbreite=halbbreite, merkmale=merkmale)
    tab = ref.tabelle
    klassen = list(tab.domain.class_var.values)
    k = len(klassen)
    v = np.abs(pd.to_numeric(pd.Series(tab.get_column("versatz")), errors="coerce").to_numpy(float))
    gvar = tab.domain[tb.GRUPPE]
    gruppen = np.array([gvar.values[int(g)] for g in tab.get_column(tb.GRUPPE)])
    wahr = tab.Y.astype(int)
    test = np.isnan(v) | (v <= PRUEF_VERSATZ)
    test_bohrungen = sorted(set(gruppen[test]))
    out = {"testmenge": {"grenze_m": PRUEF_VERSATZ, "fenster": int(test.sum()), "bohrungen": len(test_bohrungen),
                         "klassen": {c: int((wahr[test] == i).sum()) for i, c in enumerate(klassen)}},
           "grenzen": []}
    if len(test_bohrungen) < 3 or len(np.unique(wahr[test])) < 2:
        out["fehler"] = "die Testmenge hat weniger als drei Bohrungen oder zwei Klassen"
        return out
    alle = {bw.MEHRHEIT: MajorityLearner(), **lerner}
    # Nur Bohrungen, die jede vergleichbare Grenze vorhersagen kann: sonst zaehlte jede Grenze andere Fenster (ML30).
    # Eine Grenze, die fuer keine oder zu wenige Testbohrungen Lerndaten hat, steht mit Grund da.
    def lernbar(grenze) -> set:
        l = np.isnan(v) | (v <= (np.inf if grenze is None else grenze))
        return {g for g in test_bohrungen if (l & (gruppen != g)).sum() >= 3 and len(np.unique(wahr[l & (gruppen != g)])) >= 2}
    je_grenze = {g: lernbar(g) for g in gitter}
    genug = [s for s in je_grenze.values() if len(s) >= max(3, 0.8 * len(test_bohrungen))]
    gemeinsam = sorted(set.intersection(*genug)) if genug else []
    out["testmenge"]["bohrungen_verglichen"] = len(gemeinsam)
    if len(gemeinsam) < 3 or len(np.unique(wahr[test & np.isin(gruppen, gemeinsam)])) < 2:
        out["fehler"] = "keine Grenze hat genug Lerndaten für drei gemeinsame Testbohrungen"
        return out
    test = test & np.isin(gruppen, gemeinsam)
    for grenze in gitter:
        melden(f"b {_name(grenze)}")
        if not set(gemeinsam) <= je_grenze[grenze]:
            out["grenzen"].append({"grenze_m": grenze, "name": _name(grenze), "bewertung": [],
                                   "fehler": f"Lerndaten nur für {len(je_grenze[grenze])} von {len(test_bohrungen)} "
                                             "Testbohrungen: nicht vergleichbar"})
            continue
        lern = np.isnan(v) | (v <= (np.inf if grenze is None else grenze))
        z = {"grenze_m": grenze, "name": _name(grenze), "lernfenster_max": int(lern.sum()),
             "lernbohrungen_max": int(len(set(gruppen[lern])))}
        vorh = {n: np.full(len(tab), -1) for n in alle}
        proba = {n: np.zeros((len(tab), k)) for n in alle}
        uebersprungen, fehler = 0, {}
        for g in gemeinsam:
            ti = np.flatnonzero(test & (gruppen == g))
            li = np.flatnonzero(lern & (gruppen != g))
            if len(li) < 3 or len(np.unique(wahr[li])) < 2:
                uebersprungen += 1
                continue
            for n, lr in alle.items():
                if n in fehler:
                    continue
                try:
                    werte, p = _vorhersagen(lr, tab[li], tab[ti])
                except Exception as e:          # ein Lerner, der in einem Fold nicht lernt, wird nicht bewertet
                    fehler[n] = f"{type(e).__name__}: {str(e)[:120]}"
                    continue
                vorh[n][ti], proba[n][ti] = werte, p
        maske = test & (vorh[bw.MEHRHEIT] >= 0)
        z["folds_ohne_lerndaten"] = uebersprungen
        z["fenster_bewertet"] = int(maske.sum())
        z["bewertung"] = []
        if fehler:
            z["nicht_bewertet"] = fehler
        for n in alle:
            if n in fehler:
                continue
            m = bw._metriken(wahr[maske], vorh[n][maske], proba[n][maske], k)
            iv, _ = bw._bootstrap(wahr[maske], vorh[n][maske], proba[n][maske], gruppen[maske], k, bootstrap, seed)
            z["bewertung"].append({"modell": n, "baseline": n == bw.MEHRHEIT,
                                   "balanced_accuracy": m["balanced_accuracy"], "lo": iv["balanced_accuracy"][0],
                                   "hi": iv["balanced_accuracy"][1]})
        out["grenzen"].append(z)
    # die Huerden haengen nicht vom Lernteil ab: einmal auf der Testmenge
    huerden = []
    ti = np.flatnonzero(test)
    if ref.bohrungen is not None and "station" in tab.domain:
        vb = bw._ohne_bohrung(tab, ti, ref.bohrungen, klassen, tb.GRUPPE)
        huerden.append((bw.LAENGSSCHNITT, vb))
    if bw.INTERPOLATION_SPALTE in tab.domain:
        huerden.append((bw.INTERPOLATION, bw._interpolation(tab, ti, klassen)))
    out["huerden"] = []
    for n, vb in huerden:
        p = np.zeros((len(ti), k))
        p[vb >= 0, vb[vb >= 0]] = 1.0
        m = bw._metriken(wahr[ti], vb, p, k)
        iv, _ = bw._bootstrap(wahr[ti], vb, p, gruppen[ti], k, bootstrap, seed)
        out["huerden"].append({"modell": n, "balanced_accuracy": m["balanced_accuracy"],
                               "lo": iv["balanced_accuracy"][0], "hi": iv["balanced_accuracy"][1]})
    return out


def treffer_je_band(lauf: dict) -> list[dict]:
    """c) Anteil richtig je Versatzband fuer jedes Modell und jede Baseline (Lauf ohne Grenze aus a)."""
    bew, tab = lauf.get("_bew"), lauf.get("_tab")
    if bew is None:
        return []
    v = np.abs(pd.to_numeric(pd.Series(tab.get_column("versatz")), errors="coerce").to_numpy(float))
    baender = np.array([_band(x, BAENDER_FENSTER) for x in v])
    out = []
    for b in list(dict.fromkeys([_band(lo, BAENDER_FENSTER) for lo, _ in BAENDER_FENSTER] + ["unbekannt"])):
        m = baender == b
        if not m.any():
            continue
        z = {"band": b, "fenster": int(m.sum()), "bohrungen": int(len(np.unique(bew.gruppen[m])))}
        z["richtig"] = {e.name: float(np.mean(e.vorhersage[m] == bew.wahr[m])) for e in bew.ergebnisse}
        out.append(z)
    return out


def paare(fenster: pd.DataFrame, *, halbbreite: float, bootstrap: int, seed: int) -> dict:
    """d) Uebereinstimmung der beobachteten Einheit zweier Bohrungen nach ihrem Abstand (ohne Maschinendaten)."""
    f = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)]
    f = f.drop_duplicates(tb.GRUPPE)
    f = f[f[tb.KLASSE].map(_text) != ""]
    # nur Bohrungen, die die Ortsbrust beschreiben: dieselben Gruende wie in GroundTunnel (kein Boden an der
    # Ortsbrust, Bohrung erfasst zu wenig der Ortsbrust); "unter Endteufe" ist keine Einheit
    ohne_ortsbrust = f[tb.KLASSE].map(_text).isin(NICHT_BODEN)
    if SPALTE in f:
        ohne_ortsbrust |= f[SPALTE].map(_text).str.contains(ORTSBRUST_GRUENDE, regex=True)
    weggelassen = int(ohne_ortsbrust.sum())
    f = f[~ohne_ortsbrust]
    s = pd.to_numeric(f["station"], errors="coerce").to_numpy(float)
    v = pd.to_numeric(f["versatz"], errors="coerce").to_numpy(float) if "versatz" in f else np.full(len(f), np.nan)
    e = f[tb.KLASSE].map(_text).to_numpy()
    ok = np.isfinite(s)
    s, v, e = s[ok], v[ok], e[ok]
    n = len(s)
    if n < 3:
        return {"bohrungen": n, "fehler": "weniger als drei Bohrungen mit Station und Einheit"}
    i, j = np.triu_indices(n, 1)
    dv = v[i] - v[j]
    nur_station = ~np.isfinite(dv)
    d = np.sqrt((s[i] - s[j]) ** 2 + np.where(nur_station, 0.0, dv) ** 2)
    gleich = e[i] == e[j]
    band = np.array([_band(x, BAENDER_PAARE) for x in d])
    namen = list(dict.fromkeys(_band(lo, BAENDER_PAARE) for lo, _ in BAENDER_PAARE))
    klassen = sorted(set(e))
    rng = np.random.default_rng(seed)

    def anteil(maske, auswahl=None):
        if auswahl is not None:
            maske = maske & auswahl
        return float(gleich[maske].mean()) if maske.any() else np.nan

    def zuege(fn):
        werte = []
        for _ in range(bootstrap):
            gezogen = np.bincount(rng.integers(0, n, n), minlength=n)
            gewicht = gezogen[i] * gezogen[j]                 # ein Paar zaehlt so oft, wie beide gezogen sind
            werte.append(fn(gewicht))
        werte = np.array([x for x in werte if np.isfinite(x)])
        return (float(np.percentile(werte, 2.5)), float(np.percentile(werte, 97.5))) if len(werte) else (None, None)

    out = {"bohrungen": n, "ohne_ortsbrust": weggelassen, "paare": int(len(d)),
           "paare_nur_station": int(nur_station.sum()),
           "regel": "Abstand √(Δs² + Δv²); ohne bekannten Versatz nur Δs; nur Bohrungen, die die Ortsbrust "
                    "beschreiben; Bootstrap über Bohrungen", "baender": []}
    for b in namen:
        m = band == b
        if not m.any():
            continue
        z = {"band": b, "paare": int(m.sum()), "gleich": anteil(m)}
        z["lo"], z["hi"] = zuege(lambda g, m=m: float((g * gleich * m).sum() / (g * m).sum()) if (g * m).sum() else np.nan)
        z["je_klasse"] = {}
        for c in klassen:
            mc = m & ((e[i] == c) | (e[j] == c))
            if mc.sum() >= 3:
                z["je_klasse"][c] = {"paare": int(mc.sum()), "gleich": anteil(mc)}
        out["baender"].append(z)
    return out


def studie(fenster: pd.DataFrame, w: Woerterbuch | None = None, *, halbbreite: float = tb.HALBBREITE,
           merkmale=None, lerner: dict | None = None, gitter=VERSATZ_GITTER, bootstrap: int = 500, seed: int = 0,
           fortschritt: Callable[[str], None] | None = None) -> dict:
    """Die ganze Studie (a–d) auf den Bohrungsfenstern eines Pakets von GroundTunnel."""
    w = w or standard()
    melden = fortschritt or (lambda _x: None)
    grund = moeglich(fenster)
    if grund:
        return {"profil": PROFIL, "moeglich": False, "grund": grund}
    lerner = lerner if lerner is not None else bw.standard_lerner(seed)
    gitter = tuple(gitter)
    a = referenz_erweitert(fenster, w, halbbreite=halbbreite, merkmale=merkmale, lerner=lerner, gitter=gitter,
                           bootstrap=bootstrap, seed=seed, melden=melden)
    ohne = next((z for z in a if z["grenze_m"] is None), None)
    c = treffer_je_band(ohne) if ohne else []
    for z in a:
        z.pop("_bew", None)
        z.pop("_tab", None)
    try:
        b = lernen_weiter(fenster, w, halbbreite=halbbreite, merkmale=merkmale, lerner=lerner, gitter=gitter,
                          bootstrap=bootstrap, seed=seed, melden=melden)
    except LeckageFehler as e:
        b = {"fehler": str(e)}
    melden("d")
    d = paare(fenster, halbbreite=halbbreite, bootstrap=bootstrap, seed=seed)
    return {"profil": PROFIL, "moeglich": True, "halbbreite_m": halbbreite, "pruef_versatz_m": PRUEF_VERSATZ,
            "regeln": {"wahl": "die Grenze der Bewertung wird nie nach der Testleistung gewählt; sie wird vor dem "
                               "letzten Lauf festgelegt (Decision Log)",
                       "a": "Referenz je Grenze neu, dieselbe Bewertung (Testmenge ändert sich mit)",
                       "b": f"Testmenge fest |Versatz| ≤ {PRUEF_VERSATZ:g} m, gelernt auf |Versatz| ≤ L ohne die "
                            "herausgenommene Bohrung",
                       "c": "Anteil richtig je Versatzband, Lauf ohne Grenze",
                       "d": "gleiche Einheit zweier Bohrungen nach Abstand, ohne Maschinendaten"},
            "a_referenz_erweitert": a, "b_lernen_weiter": b, "c_treffer_je_band": c, "d_paare": d}


def _zahl(x) -> str:
    return f"{x:.2f}" if x is not None and np.isfinite(x) else "–"


def text(bericht: dict) -> list[str]:
    """Kurzfassung fuer die Kommandozeile."""
    if not bericht.get("moeglich"):
        return [f"Versatzstudie nicht möglich: {bericht.get('grund')}"]
    regel = "Die Grenze wird nie nach diesen Zahlen gewählt; sie wird vor dem letzten Lauf festgelegt."
    zeilen = ["a) Referenz je Grenze (Testmenge ändert sich mit, die Zeilen sind keine Rangliste):"]
    for z in bericht["a_referenz_erweitert"]:
        if "fehler" in z:
            zeilen.append(f"   {z['name']:>12}: {z['fehler']}")
            continue
        beste = max((r for r in z["bewertung"] if not r["baseline"]), key=lambda r: r["balanced_accuracy"],
                    default=None)
        modell = (f"bestes Modell {beste['balanced_accuracy']:.2f} [{_zahl(beste['lo'])}, {_zahl(beste['hi'])}]"
                  if beste else "kein Modell bewertbar")
        zeilen.append(f"   {z['name']:>12}: {z['fenster']} Fenster, {z['fenster_bewertet']} bewertet an "
                      f"{z['bohrungen']} Bohrungen, "
                      f"{len(z['lernbare_klassen'])} lernbare Klassen; {modell}, Hürde {z['huerde']:.2f}")
    b = bericht["b_lernen_weiter"]
    if "fehler" in b:
        zeilen.append(f"b) {b['fehler']}")
    else:
        t = b["testmenge"]
        zeilen.append(f"b) Testmenge fest (|Versatz| ≤ {t['grenze_m']:g} m: {t['fenster']} Fenster, "
                      f"{t['bohrungen']} Bohrungen); Hürden: "
                      + ", ".join(f"{h['modell']} {h['balanced_accuracy']:.2f}" for h in b["huerden"]))
        for z in b["grenzen"]:
            if "fehler" in z:
                zeilen.append(f"   lernen {z['name']:>12}: {z['fehler']}")
                continue
            zeilen.append(f"   lernen {z['name']:>12}: " + ", ".join(
                f"{r['modell'].split(' (')[0]} {r['balanced_accuracy']:.2f}" for r in z["bewertung"])
                + (f"; nicht bewertet: {', '.join(z['nicht_bewertet'])}" if z.get("nicht_bewertet") else ""))
    d = bericht["d_paare"]
    if "fehler" not in d:
        zeilen.append(f"d) gleiche Einheit zweier Bohrungen nach Abstand ({d['bohrungen']} Bohrungen, "
                      f"{d.get('ohne_ortsbrust', 0)} ohne Ortsbrust weggelassen):")
        for z in d["baender"]:
            iv = f" [{z['lo']:.2f}, {z['hi']:.2f}]" if z["lo"] is not None else ""
            zeilen.append(f"   {z['band']:>10}: {z['gleich']:.2f}{iv} aus {z['paare']} Paaren")
    zeilen.append(regel)
    return zeilen
