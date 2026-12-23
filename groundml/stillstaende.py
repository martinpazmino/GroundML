"""Nebenanalyse Z5: Stillstaende je Ring nahe den Uebergaengen des Laengsschnitts (H05, H07; ML24).

Die Ringtabelle von GroundTunnel (GT40, Woerterbuch 0.7/0.8) traegt je Ring die Minuten je Taetigkeit aus den
Schichtberichten (``taetigkeit_dauer[...]``), je Ereignisklasse (``ereignis_dauer[...]``) und die Stillstandszeit aus
dem Advance Report der Maschine (``maschinenbericht_stillstand``, GT42), dazu, ob der Ring in einem Schichtbericht
(``schichtbericht_deckung``) oder einem Advance Report (``maschinenbericht_deckung``) steht und ob ein Berichtszeitraum
der Ereignisse ihn deckt (``ereignis_deckung``, GT46, Woerterbuch 0.10). GroundML vergleicht je Art
die Ringe nahe einem Uebergang der Einheit des Laengsschnitts (``ortsbrust_einheit``) mit den Ringen in homogenen Zonen.

Regeln, die vor dem Ergebnis feststehen (Vault, Procedure Plan Phase 9):
- Gedeckt ist ein Ring mit Schichtbericht oder Advance Report. Ein Ring ohne Deckung ist fuer die Taetigkeiten und den
  Stillstand aus dem Advance Report «nicht berichtet», nie 0; ein Ring ohne Wert einer Art ebenso. Nicht berichtete
  Ringe zaehlen weder nahe noch homogen. Ereignisse sind berichtet, wo ``ereignis_deckung`` ja ist (ML28): ein Ring
  ausserhalb jedes Alarmprotokolls ist nicht «0 min», sondern unbekannt.
- Ist kein Ring nahe einem Uebergang fuer eine Art berichtet, ist diese Art «nicht prüfbar» (ML28): kein Test, kein p,
  keine Werte nahe (leer statt 0); der Grund nennt die fehlende Deckung nahe den Grenzen.
- Uebergang: die Einheit des Laengsschnitts wechselt zwischen zwei aufeinanderfolgenden Ringen (auch nach und von
  «gemischt»). Abstand in Ringen: 0 fuer die beiden Ringe an der Grenze.
- Nahe heisst: Abstand < 5 Ringe (D9.3 A, Vorlauf von 5 Ringen); 10 Ringe als Empfindlichkeit (D9.3 B).
- Beschreibend (D9.2 C) immer: Ringe mit Stillstand, Rate je 100 berichteten Ringen und Minuten nahe und homogen, die
  Faelle einzeln. Ein Permutationstest mit zyklischer Verschiebung entlang der Trasse (D9.2 A) nur ab
  ``datenlage.MIN_EREIGNISSE_TEST`` Ringen mit Stillstand einer Art; alle n − 1 Verschiebungen, kein Zufall.
- Geplant und ungeplant trennt die Ringtabelle nicht (D9.1): jede Art steht fuer sich, Wartung ist meist geplant.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import datenlage as dl
from . import tabellen as tb

PROFIL = "groundml-stillstaende/0.1"
FENSTER = 5                                     # D9.3 A
FENSTER_EMPFINDLICHKEIT = 10                    # D9.3 B
MAX_FAELLE = 200
EINHEIT = "ortsbrust_einheit"
NICHT_PRUEFBAR = "nicht prüfbar"


def _text(v) -> str | None:
    return None if v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() == "" else str(v)


def arten(ringtab: pd.DataFrame) -> list[str]:
    """Die Spalten mit Dauer je Ring (taetigkeit_dauer[...], ereignis_dauer[...]) in der Reihenfolge der Tabelle."""
    return [c for c in ringtab.columns if c.split("[")[0] in dl.STILLSTAND]


def berichtet(ringtab: pd.DataFrame, spalte: str) -> np.ndarray:
    """Je Ring: ist die Dauer dieser Art berichtet? Taetigkeiten und Stillstand aus dem Advance Report nur mit Deckung
    durch einen Bericht (Schichtbericht oder Advance Report); Ereignisse mit Deckung durch einen Berichtszeitraum der
    Ereignisse (ereignis_deckung, ML28). Immer nur, wenn ein Wert da ist."""
    ok = pd.to_numeric(ringtab[spalte], errors="coerce").notna().to_numpy().copy()
    if spalte.startswith("ereignis_dauer"):
        ok = ok & dl.ereignis_deckung(ringtab).to_numpy()
    else:
        ok = ok & dl.bericht_deckung(ringtab).to_numpy()
    return ok


def grund_nicht_pruefbar(spalte: str) -> str:
    return ("keine Ereignisdeckung nahe Grenzen" if spalte.startswith("ereignis_dauer")
            else "keine Berichtsdeckung nahe Grenzen")


def pruefbarkeit(ringtab: pd.DataFrame, *, fenster: int = FENSTER) -> dict:
    """Ohne zu rechnen: je Art berichtete Ringe, davon nahe einem Uebergang, und ob Z5 sie pruefen kann; dazu die
    Anteile der gedeckten Ringe insgesamt und nahe den Uebergaengen (fuer analyse, ML28)."""
    if EINHEIT not in ringtab.columns or not arten(ringtab):
        return {"arten": {}}
    r = _reihenfolge(ringtab)
    abstand, wechsel = uebergaenge(r[EINHEIT])
    mit_einheit = np.isfinite(abstand)
    nahe = mit_einheit & (np.nan_to_num(abstand, nan=np.inf) < fenster)
    out: dict = {"uebergaenge": len(wechsel), "ringe_nahe": int(nahe.sum()), "arten": {}, "deckung": {}}
    for name, d in (("bericht", dl.bericht_deckung(r)), ("ereignis", dl.ereignis_deckung(r))):
        spalte = "bericht_deckung" if name == "bericht" else dl.EREIGNIS_DECKUNG
        if spalte == "bericht_deckung" and not any(c in r.columns for c in dl.DECKUNG):
            continue
        if spalte == dl.EREIGNIS_DECKUNG and spalte not in r.columns:
            continue
        d = d.to_numpy()
        out["deckung"][name] = {"ringe": float(d.mean()) if len(d) else None,
                                "nahe": float(d[nahe].mean()) if nahe.any() else None}
    for spalte in arten(r):
        ok = berichtet(r, spalte) & mit_einheit
        n_nahe = int((ok & nahe).sum())
        out["arten"][spalte] = {"berichtet": int(ok.sum()), "nahe_berichtet": n_nahe,
                                "pruefbar": not wechsel or n_nahe > 0,          # ohne Uebergang: anderer Grund
                                "grund": None if not wechsel or n_nahe else grund_nicht_pruefbar(spalte)}
    return out


def uebergaenge(einheit) -> tuple[np.ndarray, list[dict]]:
    """Abstand jedes Rings (in Reihenfolge der Trasse) zum naechsten Wechsel der Einheit in Ringen und die Wechsel.
    Ringe ohne Einheit: Abstand NaN; ein Wechsel ueber eine Luecke ohne Einheit zaehlt nicht."""
    e = [_text(x) for x in einheit]
    n = len(e)
    grenzen = [i for i in range(1, n) if e[i] is not None and e[i - 1] is not None and e[i] != e[i - 1]]
    abstand = np.full(n, np.nan)
    if grenzen:
        g = np.array(grenzen)
        i = np.arange(n)
        # Grenze zwischen g-1 und g: Ring j >= g hat Abstand j - g, Ring j < g hat g - 1 - j
        d = np.where(i[:, None] >= g[None, :], i[:, None] - g[None, :], g[None, :] - 1 - i[:, None])
        abstand = d.min(axis=1).astype(float)
    abstand[[x is None for x in e]] = np.nan
    wechsel = [{"position": int(i), "von": e[i - 1], "nach": e[i]} for i in grenzen]
    return abstand, wechsel


def _vergleich(minuten: np.ndarray, ok: np.ndarray, nahe: np.ndarray) -> dict:
    """Ringe mit Stillstand, Rate je 100 berichteten Ringen und Minuten nahe und in homogenen Zonen."""
    out = {}
    for name, maske in (("nahe", ok & nahe), ("homogen", ok & ~nahe)):
        m = minuten[maske]
        mit = int((m > 0).sum())
        leer = not maske.sum()                        # kein berichteter Ring: unbekannt, nicht 0 (ML28)
        out[name] = {"ringe": int(maske.sum()), "ringe_mit": None if leer else mit,
                     "je_100_ringe": None if leer else float(100 * mit / maske.sum()),
                     "minuten": None if leer else float(m.sum()), "minuten_je_ring": None if leer else float(m.mean())}
    a, b = out["nahe"]["je_100_ringe"], out["homogen"]["je_100_ringe"]
    out["verhaeltnis"] = float(a / b) if a is not None and b else None
    return out


def _statistik(mit: np.ndarray, ok: np.ndarray, nahe: np.ndarray) -> float:
    """Unterschied der Rate (je 100 berichteten Ringe) nahe minus homogen."""
    a, b = ok & nahe, ok & ~nahe
    if not a.any() or not b.any():
        return np.nan
    return 100 * (mit[a].sum() / a.sum() - mit[b].sum() / b.sum())


def permutationstest(minuten: np.ndarray, ok: np.ndarray, nahe: np.ndarray) -> dict:
    """D9.2 A: die Stillstaende (mit ihrer Berichtslage) zyklisch entlang der Trasse verschieben, die Lage der
    Uebergaenge bleibt; alle n − 1 Verschiebungen. p einseitig (haeufiger nahe als durch Zufall)."""
    mit = minuten > 0
    beob = _statistik(mit, ok, nahe)
    n = len(mit)
    null = np.array([_statistik(np.roll(mit, k), np.roll(ok, k), nahe) for k in range(1, n)])
    null = null[np.isfinite(null)]
    if not np.isfinite(beob) or not len(null):
        return {"test": "zyklische Verschiebung", "unterschied": None, "p": None, "verschiebungen": int(len(null))}
    return {"test": "zyklische Verschiebung", "unterschied": float(beob),
            "p": float((1 + (null >= beob - 1e-12).sum()) / (1 + len(null))), "verschiebungen": int(len(null))}


def _reihenfolge(ringtab: pd.DataFrame) -> pd.DataFrame:
    for c in ("station_schneidrad", "ring"):
        if c in ringtab.columns and pd.to_numeric(ringtab[c], errors="coerce").notna().all():
            return ringtab.assign(_pos=pd.to_numeric(ringtab[c])).sort_values("_pos", kind="stable").drop(
                columns="_pos")
    return ringtab


def auswerten(ringtab: pd.DataFrame, *, fenster: int = FENSTER,
              empfindlichkeit: int = FENSTER_EMPFINDLICHKEIT) -> tuple[dict, dict]:
    """Z5 fuer die Ringtabelle. Gibt den Bericht und Spalten je Ring (in der Reihenfolge der Eingabe) zurueck."""
    spalten_arten = arten(ringtab)
    regeln = {"nahe": f"Abstand < {fenster} Ringe zum Wechsel der Einheit des Längsschnitts (D9.3 A), "
                      f"Empfindlichkeit < {empfindlichkeit} Ringe (D9.3 B)",
              "test": f"zyklische Verschiebung entlang der Trasse ab {dl.MIN_EREIGNISSE_TEST} Ringen mit Stillstand "
                      "einer Art (D9.2 A), sonst Fälle beschreiben (D9.2 C)",
              "nicht_berichtet": ("Ringe ohne Schichtbericht und ohne Advance Report (Tätigkeiten, "
                                  "Stillstand der Maschine), Ringe außerhalb jedes Berichtszeitraums der Ereignisse "
                                  "(ereignis_deckung) oder ohne Wert zählen nicht, nie als 0"),
              "nicht_pruefbar": ("kein berichteter Ring nahe einem Übergang: nicht prüfbar, kein Test und keine "
                                 "Werte nahe (ML28)")}
    if not spalten_arten:
        return {"profil": PROFIL, "arten": {}, "regeln": regeln,
                "hinweis": "keine Stillstände je Ring in der Ringtabelle (GroundTunnel GT40)"}, {}
    if EINHEIT not in ringtab.columns:
        return {"profil": PROFIL, "arten": {}, "regeln": regeln,
                "hinweis": "die Ringtabelle hat keine Einheit des Längsschnitts (ortsbrust_einheit)"}, {}
    r = _reihenfolge(ringtab)
    abstand, wechsel = uebergaenge(r[EINHEIT])
    mit_einheit = np.isfinite(abstand)
    nahe = {k: mit_einheit & (np.nan_to_num(abstand, nan=np.inf) < k) for k in (fenster, empfindlichkeit)}
    grenze = (pd.to_numeric(r["abstand_grenze"], errors="coerce").to_numpy()
              if "abstand_grenze" in r.columns else None)
    bericht: dict = {"profil": PROFIL, "regeln": regeln, "ringe": int(len(r)), "uebergaenge": len(wechsel),
                     "ringe_nahe": int(nahe[fenster].sum()), "ringe_ohne_einheit": int((~mit_einheit).sum()),
                     "fenster": fenster, "empfindlichkeit": empfindlichkeit, "arten": {}, "hinweise": []}
    for c in dl.DECKUNG:
        if c in r.columns:
            bericht[c] = float((r[c].map(_text) == "ja").mean())
    if any(c in r.columns for c in dl.DECKUNG):
        bericht["bericht_deckung"] = float(dl.bericht_deckung(r).mean())
    if dl.EREIGNIS_DECKUNG in r.columns:
        bericht[dl.EREIGNIS_DECKUNG] = float(dl.ereignis_deckung(r).mean())
    deckung = pruefbarkeit(ringtab, fenster=fenster).get("deckung", {})
    bericht["deckung_nahe"] = {k: v["nahe"] for k, v in deckung.items()}
    if not wechsel:
        bericht["hinweise"].append("keine Übergänge im Längsschnitt: nichts nahe einer Grenze zu vergleichen")
    faelle: list[dict] = []
    ring = r["ring"].to_numpy() if "ring" in r.columns else np.arange(1, len(r) + 1)
    station = (pd.to_numeric(r["station_schneidrad"], errors="coerce").to_numpy()
               if "station_schneidrad" in r.columns else np.full(len(r), np.nan))
    einheit = [_text(x) for x in r[EINHEIT]]
    for spalte in spalten_arten:
        ok = berichtet(r, spalte) & mit_einheit
        minuten = np.nan_to_num(pd.to_numeric(r[spalte], errors="coerce").to_numpy(), nan=0.0)
        minuten = np.where(ok, minuten, 0.0)
        mit = int((minuten > 0).sum())
        a = {"berichtet": int(ok.sum()), "nicht_berichtet": int(len(r) - ok.sum()), "ringe_mit": mit,
             "minuten": float(minuten.sum()), "vergleich": _vergleich(minuten, ok, nahe[fenster]),
             "empfindlichkeit": _vergleich(minuten, ok, nahe[empfindlichkeit])}
        if grenze is not None and mit:
            g = grenze[minuten > 0]
            a["abstand_grenze_median_m"] = float(np.nanmedian(g)) if np.isfinite(g).any() else None
            a["abstand_grenze_median_alle_m"] = (float(np.nanmedian(grenze[ok])) if np.isfinite(grenze[ok]).any()
                                                 else None)
        if wechsel and not (ok & nahe[fenster]).any():
            a["auswertung"] = NICHT_PRUEFBAR             # ML28: nichts nahe einer Grenze berichtet, kein p
            a["grund"] = grund_nicht_pruefbar(spalte)
        elif mit >= dl.MIN_EREIGNISSE_TEST and wechsel:
            a["auswertung"] = "Test"
            a["test"] = permutationstest(minuten, ok, nahe[fenster])
            a["test_empfindlichkeit"] = permutationstest(minuten, ok, nahe[empfindlichkeit])
        else:
            a["auswertung"] = "beschreibend"
            a["grund"] = (f"{mit} Ringe mit Stillstand (Test ab {dl.MIN_EREIGNISSE_TEST}, D9.2 C)" if wechsel
                          else "keine Übergänge")
        bericht["arten"][spalte] = a
        for i in np.flatnonzero(minuten > 0):
            faelle.append({"ring": ring[i], "station": station[i], "art": spalte, "minuten": float(minuten[i]),
                           "einheit": einheit[i], "abstand_uebergang_ringe": abstand[i],
                           "abstand_grenze_m": None if grenze is None else grenze[i],
                           "nahe": bool(nahe[fenster][i]), "nahe_empfindlichkeit": bool(nahe[empfindlichkeit][i]),
                           "uebergang": _naechster(i, wechsel)})
    tests = sum(a["auswertung"] == "Test" for a in bericht["arten"].values())
    if tests > 1:
        bericht["hinweise"].append(f"{2 * tests} Tests ({tests} Arten, zwei Fenster), p nicht für die Anzahl korrigiert: ohne "
                                   "eine vorher festgelegte Hauptart erkundend")
    ereignis_arten = [s for s in bericht["arten"] if s.startswith("ereignis_dauer")]
    if ereignis_arten and all(bericht["arten"][s]["auswertung"] == NICHT_PRUEFBAR for s in ereignis_arten):
        bericht["hinweise"].append("Z5 Ereignisse: nicht prüfbar (keine Ereignisdeckung nahe Grenzen)")
    andere = [s for s in bericht["arten"] if s not in ereignis_arten]
    if andere and all(bericht["arten"][s]["auswertung"] == NICHT_PRUEFBAR for s in andere):
        bericht["hinweise"].append("Z5 Tätigkeiten und Stillstand der Maschine: nicht prüfbar (keine Berichtsdeckung "
                                   "nahe Grenzen)")
    faelle.sort(key=lambda f: (f["station"] if np.isfinite(f["station"]) else np.inf, f["art"]))
    bericht["faelle_gesamt"] = len(faelle)
    bericht["faelle"] = faelle[:MAX_FAELLE]
    if len(faelle) > MAX_FAELLE:
        bericht["hinweise"].append(f"{len(faelle)} Fälle, die ersten {MAX_FAELLE} im Bericht")
    bericht["vorbehalt"] = ("geplant und ungeplant trennt die Ringtabelle nicht (D9.1): jede Art für sich lesen, "
                            "Wartung ist meist geplant; ein Bericht über mehrere Ringe zählt in jedem dieser Ringe")
    # Spalten je Ring zurueck in der Reihenfolge der Eingabe
    zurueck = pd.Series(abstand, index=r.index).reindex(ringtab.index).to_numpy()
    return bericht, {"uebergang_abstand_ringe": zurueck}


def _naechster(i: int, wechsel: list[dict]) -> str | None:
    if not wechsel:
        return None
    w = min(wechsel, key=lambda x: min(abs(i - x["position"]), abs(i - (x["position"] - 1))))
    return f"{w['von']} → {w['nach']}"


def text(bericht: dict) -> list[str]:
    """Kurzfassung je Art fuer die Kommandozeile."""
    if not bericht.get("arten"):
        return [f"Z5 Stillstände: {bericht.get('hinweis', 'keine')}"]
    z = [f"Z5 Stillstände: {bericht['uebergaenge']} Übergänge, {bericht['ringe_nahe']} Ringe nahe "
         f"(< {bericht['fenster']} Ringe), {bericht['faelle_gesamt']} Fälle"]
    for spalte, a in bericht["arten"].items():
        v = a["vergleich"]

        def rate(x):
            return "–" if x["je_100_ringe"] is None else f"{x['je_100_ringe']:.1f}"
        teil = (f"    {spalte}: {a['ringe_mit']} Ringe mit, {a['nicht_berichtet']} nicht berichtet; je 100 Ringe "
                f"nahe {rate(v['nahe'])} / homogen {rate(v['homogen'])}")
        if a["auswertung"] == NICHT_PRUEFBAR:
            teil = f"    {spalte}: {NICHT_PRUEFBAR} ({a['grund']}); {a['berichtet']} Ringe berichtet"
        elif a["auswertung"] == "Test" and a["test"]["p"] is not None:
            teil += f"; zyklische Verschiebung p = {a['test']['p']:.3f}"
        else:
            teil += " (beschreibend)"
        z.append(teil)
    return z
