"""Gegenprobe der Abweichungspruefung (ML32, docs/02 §6; Vault: Decision Log 2026-12-22, Strategy Register S19–S23).

Zwei Fragen, bevor eine Abweichung "erklaert" heisst:

1. **Gibt es ueberhaupt mehr Abweichungen, als das Band zulaesst?** Ein Band mit 80 % Abdeckung laesst 20 % der Ringe
   draussen, auch wenn nichts abweicht. Je Klasse der Anteil ausserhalb gegen diesen Sollwert, mit einem
   95-%-Intervall ueber zusammenhaengende Bloecke von 50 Ringen (Nachbarringe sind nicht unabhaengig).
2. **Erklaert die Regel mehr als der Zufall?** Ein dichtes Protokoll hat in der Naehe fast jedes Rings einen Eintrag;
   dann ist fast jeder Lauf "erklaert", auch ein zufaelliger. Der Zufall ist derselbe Beleg, im Kreis entlang des
   Vortriebs verschoben, ueber alle Verschiebungen (Coincidence Rate gegen Surrogate, Donges et al. 2016).

Verglichen werden zwei Regeln: die **geplante** (Beleg im Lauf ±2 Ringe, D8.2 B) und **am Rand** (langer Beleg oder
Stufe eines Sollwerts genau dort, wo der Lauf beginnt oder endet; auf simulierten Abweichungen gewaehlt, weil sie echte
Ursachen findet und zufaellige selten "erklaert"). Die Einordnung je Ring bleibt die der geplanten Regel; ob sie
gestuetzt ist, sagt diese Gegenprobe. Laeufe in der Anlaufphase zaehlen nicht mit: ihr Beleg ist ein Ort, kein Ereignis.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BLOCK = 50                                      # Ringe je Block des Bootstraps
MIN_BLOECKE = 5                                 # darunter kein Intervall
MIN_LAEUFE = 10                                 # darunter nur beschreibend
LANG_MIN = 120.0                                # Minuten: ein langer Beleg der Regel "am Rand"
P_GRENZE = 0.025                                # zwei Regeln: 0,05 / 2


def gegen_soll(ringe: np.ndarray, klasse: np.ndarray, hat_band: np.ndarray, aussen: np.ndarray, soll: float, *,
               bootstrap: int = 2000, seed: int = 0) -> list[dict]:
    """Anteil ausserhalb je Klasse und insgesamt gegen den Anteil, den das Band ohne jede Ursache draussen laesst."""
    zeilen = []
    block = (ringe - ringe.min()) // BLOCK if len(ringe) else ringe
    for name in [None, *sorted(set(klasse[hat_band]))]:
        m = hat_band if name is None else hat_band & (klasse == name)
        n, a = np.bincount(block[m]), np.bincount(block[m], weights=aussen[m].astype(float))
        a = a[n > 0]
        n = n[n > 0]
        z = {"klasse": name, "ringe": int(m.sum()), "ausserhalb": int(aussen[m].sum()),
             "anteil": float(aussen[m].mean()) if m.any() else None, "soll": soll, "ki95": None, "ueberschuss": None}
        if len(n) >= MIN_BLOECKE:
            zug = np.random.default_rng(seed).integers(0, len(n), (bootstrap, len(n)))
            lo, hi = np.percentile(a[zug].sum(axis=1) / n[zug].sum(axis=1), [2.5, 97.5])
            z["ki95"], z["ueberschuss"] = [float(lo), float(hi)], bool(lo > soll)
        zeilen.append(z)
    return zeilen


def _je_ring(df: pd.DataFrame | None, r0: int, n: int) -> np.ndarray:
    """Eintraege mit ring_von/ring_bis als Wahrheitswert je Ring r0 … r0 + n − 1."""
    out = np.zeros(n, dtype=bool)
    if df is not None:
        for a, b in zip(df["ring_von"].to_numpy(float), df["ring_bis"].to_numpy(float)):
            out[max(int(a) - r0, 0):max(int(b) - r0 + 1, 0)] = True
    return out


def _treffer(beleg: np.ndarray, stellen: list[np.ndarray]) -> np.ndarray:
    """Zeile je Lauf, Spalte je Verschiebung s: liegt an einer Stelle des Laufs ein Beleg, wenn alle Belege um s
    verschoben sind? Spalte 0 ist die Beobachtung."""
    n = len(beleg)
    s = np.arange(n)
    return np.array([np.logical_or.reduce([beleg[(i - s) % n] for i in st]) for st in stellen])


def _regel(treffer: np.ndarray, ringe: np.ndarray, *, bootstrap: int, seed: int) -> dict:
    t = treffer[:, 0].astype(float)
    null = treffer.mean(axis=0)
    d = t - null.mean()
    ki = None                                   # alle Laeufe gleich (alle oder keiner erklaert): keine Streuung, nur p
    if t.min() < t.max():
        bs = d[np.random.default_rng(seed).integers(0, len(d), (bootstrap, len(d)))].mean(axis=1)
        ki = [float(x) for x in np.percentile(bs, [2.5, 97.5])]
    p, zufall = float(np.mean(null >= null[0] - 1e-12)), float(null.mean())
    g = ringe / ringe.sum()
    return {"laeufe": len(t), "anteil": float(t.mean()), "zufall": zufall, "gewinn": float(t.mean() - zufall),
            "ki95": ki, "p": p, "anteil_ringe": float(g @ t), "zufall_ringe": float((g @ treffer).mean()),
            "ueber_zufall": bool(d.mean() > 0 and (ki is None or ki[0] > 0) and p < P_GRENZE)}


def gegen_zufall(laeufe: list[dict], nummern: np.ndarray, pruefbar: np.ndarray, *, berichte_df, ereignisse_df, stufen: list[dict],
                 stufe_zaehlt: dict[int, bool], anlauf: set[int], fenster: int, maschine: tuple[str, ...],
                 betrieb: tuple[str, ...], ereignis_klassen: tuple[str, ...], bootstrap: int = 2000,
                 seed: int = 0) -> dict:
    """Beide Regeln gegen dieselben Belege, im Kreis verschoben. Bereich: die pruefbaren Ringe (mit Band, ohne
    Anlaufphase), mit Berichten nur die gedeckten; ohne Berichte zaehlen nur Stufen und Meldungen. Nur dort kann ein
    Lauf liegen: Belege auf anderen Ringen (Anlaufphase, Klassen ohne Band) wuerden den Zufall verzerren. Stellen
    eines Fensters ausserhalb des Bereichs zaehlen weder in der Beobachtung noch im Zufall."""
    aus = {"laeufe_gesamt": len(laeufe), "laeufe": 0, "regeln": {}, "bereich_ringe": 0, "grund": None}
    if not len(nummern) or not laeufe:
        return {**aus, "grund": "keine Ringe außerhalb des Bands"}
    if berichte_df is None and ereignisse_df is None and not stufen:
        return {**aus, "grund": "keine Belege im Paket (Schichtberichte, Meldungen, Stufen der Sollwerte)"}
    r0, n = int(nummern.min()), int(nummern.max() - nummern.min() + 1)
    da = np.zeros(n, dtype=bool)
    da[nummern[pruefbar] - r0] = True
    gedeckt = np.ones(n, dtype=bool) if berichte_df is None else _je_ring(berichte_df, r0, n)
    da &= gedeckt
    platz = np.where(da, np.cumsum(da) - 1, -1)                          # Ringe des Bereichs, lueckenlos gezaehlt
    aus["bereich_ringe"] = int(da.sum())

    ber = None if berichte_df is None else berichte_df[berichte_df["taetigkeit"].isin((*maschine, *betrieb))]
    ev = None if ereignisse_df is None else ereignisse_df[ereignisse_df["ereignis_klasse"].isin(ereignis_klassen)]
    b_alle = (_je_ring(ber, r0, n) | _je_ring(ev, r0, n))[da]
    def lang(df):
        if df is None or "dauer" not in df.columns:
            return None
        return df[pd.to_numeric(df["dauer"], errors="coerce") >= LANG_MIN]
    mit_dauer = [x for x in (lang(ber), lang(ev)) if x is not None]
    b_lang = np.logical_or.reduce([np.zeros(n, dtype=bool), *(_je_ring(x, r0, n) for x in mit_dauer)])[da]
    st = np.zeros(n, dtype=bool)
    st[[s["ring"] - r0 for s in stufen]] = True
    st = st[da]

    geplant, rand, ringe, zaehlt = [], [], [], []
    for lauf in laeufe:
        von, bis = lauf["von"] - r0, lauf["bis"] - r0
        a, b = max(von - fenster, 0), min(bis + fenster, n - 1)
        if not gedeckt[a:b + 1].all() or set(range(lauf["von"], lauf["bis"] + 1)) & anlauf:
            continue
        geplant.append(platz[[i for i in range(a, b + 1) if da[i]]])
        rand.append(platz[[i for i in sorted({von - 1, von, bis, bis + 1}) if 0 <= i < n and da[i]]])
        ringe.append(lauf["ringe"])
        zaehlt.append(stufe_zaehlt.get(lauf["lauf"], True))
    aus["laeufe"] = len(ringe)
    if not ringe:
        return {**aus, "grund": "kein Lauf liegt ganz im gedeckten Bereich"}
    z, g = np.array(zaehlt)[:, None], np.array(ringe, dtype=float)
    aus["regeln"]["geplant"] = _regel(_treffer(b_alle, geplant) | (z & _treffer(st, geplant)), g,
                                      bootstrap=bootstrap, seed=seed)
    if mit_dauer or stufen:
        aus["regeln"]["rand"] = _regel(_treffer(b_lang, rand) | (z & _treffer(st, rand)), g,
                                       bootstrap=bootstrap, seed=seed)
    return aus


def urteil(soll: list[dict], zufall: dict) -> dict:
    """Stuetzt die Gegenprobe die Einordnung je Ring? True nur mit einem Ueberschuss und einer Regel ueber dem Zufall;
    None, wenn zu wenig Laeufe oder Bloecke da sind, um es zu beurteilen. ``stand`` beantwortet nur die erste Frage:
    "mehr" (ein Intervall liegt ganz ueber dem Sollwert), "nicht_mehr" (alle liegen ganz darunter), sonst "offen"."""
    stand = ("mehr" if any(z["ueberschuss"] for z in soll)
             else "nicht_mehr" if all(z["ki95"] and z["ki95"][1] <= z["soll"] for z in soll) else "offen")
    if zufall["laeufe"] < MIN_LAEUFE or soll[0]["ueberschuss"] is None:
        return {"gestuetzt": None, "stand": stand, "text": f"nicht beurteilbar: {zufall['laeufe']} Läufe im gedeckten Bereich (nötig "
                                           f"{MIN_LAEUFE}), {soll[0]['ringe']} Ringe mit Band; Einordnung nur "
                                           "beschreibend"}
    mehr = [z["klasse"] or "insgesamt" for z in soll if z["ueberschuss"]]
    ueber = [k for k, r in zufall["regeln"].items() if r["ueber_zufall"]]
    namen = {"geplant": "geplante Regel", "rand": "Regel am Rand"}
    t1 = (f"mehr Ringe außerhalb, als das Band zulässt: {', '.join(mehr)}" if mehr
          else "nicht nachweisbar mehr Ringe außerhalb, als das Band ohne jede Ursache zulässt")
    t2 = (f"mehr erklärt als zufällig: {', '.join(namen[k] for k in ueber)}" if ueber
          else "Belege erklären nicht nachweisbar mehr als zufällig verschobene")
    ja = bool(mehr and ueber)
    return {"gestuetzt": ja, "stand": stand, "text": f"{t1}; {t2}. Einordnung je Ring " + ("gestützt" if ja else "nicht gestützt")}
