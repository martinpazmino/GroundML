"""Der Ablauf von GroundML in einem Aufruf (docs/02 §5): Paket von GroundTunnel → Referenz → Bewertung → Vorhersage je
Ring mit konformer Menge und Bereich der Anwendbarkeit → Uebereinstimmung mit dem Laengsschnitt nach Abstand → eigenes
Paket (from ground-ml, next ground-twin), das das gelesene erbt.

Regeln, die vor dem Ergebnis feststehen (Vault, Procedure Plan D0.4): Fenster ±5 m, nur Fenster ohne Ausschluss,
Merkmale aus dem Woerterbuch, leave-one-borehole-out, Huerde = haeufigste Klasse und Laengsschnitt ohne die Bohrung,
Ein-Standardfehler-Regel, Irrtumsrate der konformen Mengen 0,2, Anwendbarkeit 95-%-Quantil.
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd
from Orange.base import Model

from . import __version__, paket as pk
from . import bewertung as bw
from . import tabellen as tb
from . import vertrauen as vt
from .woerterbuch import Woerterbuch, standard

ALPHA = 0.2
SCHRITTE = ("paket", "referenz", "bewertung", "vorhersage", "h09", "ausgabe")   # fuer den Fortschritt (Seite)


def _json_wert(v):
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def je_ring(ref, ring_tab, lern, *, alpha: float = ALPHA, gruppe: str = tb.GRUPPE, lobo_proba=None,
            lobo_wahr=None) -> dict:
    """Vorhersage je Ring mit konformer Menge und Anwendbarkeit fuer einen Lerner; die Schwelle der Mengen kommt aus
    seinen leave-one-borehole-out-Wahrscheinlichkeiten auf der Referenz (gerechnet, wenn nicht uebergeben)."""
    gvar = ref.domain[gruppe]
    gruppen = np.array([gvar.values[int(g)] for g in ref.get_column(gruppe)])
    if lobo_proba is None:
        res = bw.lobo(ref, [lern], gruppe)
        lobo_proba = bw._rueck(res.probabilities[0], res.row_indices)
        lobo_wahr = bw._rueck(res.actual.astype(int), res.row_indices)
    klassen = list(ref.domain.class_var.values)
    proba = lern(ref)(ring_tab, Model.Probs)
    q = vt.schwelle(vt.nichtkonformitaet(lobo_proba, lobo_wahr), alpha)
    anw = vt.anwendbarkeit(ref.X, gruppen, ring_tab.X)
    return {"klassen": klassen, "proba": proba, "vorhersage": [klassen[int(i)] for i in np.argmax(proba, axis=1)],
            "mengen": vt.mengen(proba, klassen, q), "schwelle": q, "anwendbarkeit": anw,
            "abdeckung": vt.abdeckung_lobo(lobo_proba, lobo_wahr, gruppen, alpha)}


def _meta_text(tab, name: str) -> list:
    """Werte einer Spalte der Orange-Tabelle als Text oder Zahl (diskret: Name des Werts)."""
    if name not in tab.domain:
        return [None] * len(tab)
    var = tab.domain[name]
    werte = tab.get_column(name)
    if var.is_discrete:
        return [None if pd.isna(x) else var.values[int(x)] for x in werte]
    if var.is_continuous:
        return [_json_wert(float(x)) for x in werte]
    return [None if x in ("", None) else str(x) for x in werte]


def lobo_je_fenster(ref, bew: bw.Bewertung) -> dict:
    """Jedes Referenzfenster mit beobachteter Klasse und der leave-one-borehole-out-Vorhersage jedes Modells und jeder
    Baseline: macht die Bewertung nachpruefbar (Konfusionsmatrix, welche Bohrung verfehlt wird)."""
    fenster = [{"fenster_id": f, "bohrung_id": b, "station": s, "wahr": bew.klassen[int(k)]}
               for f, b, s, k in zip(_meta_text(ref, "fenster_id"), _meta_text(ref, tb.GRUPPE),
                                     _meta_text(ref, "station"), bew.wahr)]
    return {"fenster": fenster,
            "vorhersagen": {e.name: [bew.klassen[int(i)] for i in e.vorhersage] for e in bew.ergebnisse}}


def ausfuehren(quelle: Path | str, ziel: Path | str | None = None, *, halbbreite: float = tb.HALBBREITE,
               merkmale: list[str] | str | None = None, lerner: dict | None = None, alpha: float = ALPHA,
               ohne_ungepruefte: bool = False, bootstrap: int = 1000, seed: int = 0,
               fortschritt: Callable[[str], None] | None = None,
               w: Woerterbuch | None = None) -> dict:
    """Alles rechnen; mit ziel auch das Paket schreiben. Gibt den Bericht zurueck. fortschritt(schritt) meldet den
    Beginn jedes Schritts aus SCHRITTE (die Seite faerbt danach die Knoten)."""
    melden = fortschritt or (lambda _schritt: None)
    w = w or standard()
    melden("paket")
    paket = pk.lesen(quelle, w)
    if not paket.gueltig:
        raise pk.PaketFehler("Paket ungültig: " + "; ".join(paket.befunde))
    fenster, ringtab = paket.tabelle("bohrungsfenster"), paket.tabelle("ringtabelle")
    if fenster is None or ringtab is None:
        raise pk.PaketFehler("das Paket braucht die Themen bohrungsfenster und ringtabelle (Paket von GroundTunnel)")
    melden("referenz")
    ref = tb.referenz(fenster, w, halbbreite=halbbreite, merkmale=merkmale, herkunft=paket.herkunft("ground-model"),
                      ohne_ungepruefte=ohne_ungepruefte)
    lerner = lerner if lerner is not None else bw.standard_lerner(seed)
    melden("bewertung")
    bew = bw.bewerten(ref.tabelle, lerner, bohrungen=ref.bohrungen, bootstrap=bootstrap, seed=seed)
    bericht: dict = {
        "app": "ground-ml", "version": __version__, "woerterbuch": w.kennung, "projekt": paket.manifest["project"],
        "kette": paket.kette(), "halbbreite_m": halbbreite, "merkmale": [a.name for a in ref.tabelle.domain.attributes],
        "klassen": bew.klassen, "fenster": len(ref.tabelle), "bohrungen": int(len(np.unique(bew.gruppen))),
        "ausgeschlossen": ref.ausgeschlossen, "ungeprueft": ref.ungeprueft, "hinweise": ref.hinweise + bew.hinweise,
        "bewertung": [{k: _json_wert(v) for k, v in z.items()} for z in bew.tabelle()], "gewaehlt": bew.gewaehlt,
        "regeln": {"validierung": "leave-one-borehole-out", "huerde": [bw.MEHRHEIT, bw.LAENGSSCHNITT],
                   "wahl": "Ein-Standardfehler-Regel (balanced accuracy)", "alpha": alpha,
                   "anwendbarkeit": "DI ≤ 95-%-Quantil der Fenster"},
    }
    bericht["lobo"] = lobo_je_fenster(ref.tabelle, bew)
    melden("vorhersage")
    ring_tab = tb.ringe(ringtab, ref.tabelle, w)
    vorhersage = pd.DataFrame({"ring": ringtab["ring"].to_numpy()})
    for c in ("station_schneidrad", "naechste_bohrung", "abstand_bohrung", "fenster_id"):
        if c in ringtab.columns:
            vorhersage[c] = ringtab[c].to_numpy()
    vorhersage["laengsschnitt_einheit"] = ringtab[tb.KLASSE].to_numpy() if tb.KLASSE in ringtab.columns else None
    if bew.gewaehlt is not None:
        g = bew.ergebnis(bew.gewaehlt)
        r = je_ring(ref.tabelle, ring_tab, lerner[bew.gewaehlt], alpha=alpha, lobo_proba=g.wahrscheinlichkeiten,
                    lobo_wahr=bew.wahr)
        anw = r["anwendbarkeit"]
        vorhersage["vorhersage"] = r["vorhersage"]
        for j, c in enumerate(r["klassen"]):
            vorhersage[f"p[{c}]"] = r["proba"][:, j]
        vorhersage["konforme_menge"] = [" | ".join(m) for m in r["mengen"]]
        vorhersage["di"] = anw["di"]
        vorhersage["anwendbar"] = np.where(anw["innen"], "ja", "nein")
        bericht["konform"] = {**r["abdeckung"], "schwelle": _json_wert(r["schwelle"])}
        bericht["anwendbarkeit"] = {"schwelle_di": _json_wert(anw["schwelle"]),
                                    "ringe_innen": int(anw["innen"].sum()), "ringe": len(anw["innen"])}
        abst = vt.nach_abstand(vorhersage["vorhersage"], vorhersage["laengsschnitt_einheit"],
                               pd.to_numeric(vorhersage.get("abstand_bohrung"), errors="coerce").to_numpy(),
                               innen=anw["innen"], seed=seed)
        bericht["uebereinstimmung_nach_abstand"] = [{k: _json_wert(v) for k, v in z.items()}
                                                    for z in abst.to_dict("records")]
        melden("h09")
        ringe_f = tb.ringe_in_fenstern(ringtab, fenster, ref.tabelle, w, halbbreite=halbbreite)
        if len(ringe_f) and len(np.unique(ringe_f.get_column(tb.GRUPPE))) >= 3:
            h09 = bw.zufall_gegen_block(ringe_f, lerner[bew.gewaehlt], seed=seed)
            bericht["zufall_gegen_bohrung"] = {k: ({m: _json_wert(x) for m, x in v.items()} if isinstance(v, dict)
                                                   else v) for k, v in h09.items()}
    else:
        vorhersage["vorhersage"] = None
        bericht["hinweise"].append("keine Vorhersage je Ring: kein Modell schlägt die Hürde")
    if ziel is not None:
        melden("ausgabe")
        bericht["paket"] = str(schreiben(Path(ziel), paket, vorhersage, bericht, w))
    return bericht


def schreiben(ziel: Path, quelle: pk.Paket, vorhersage: pd.DataFrame, bericht: dict, w: Woerterbuch) -> Path:
    """Paket von GroundML: Vorhersage je Ring (Parquet), Bewertung (JSON), das gelesene Paket als Erbe."""
    ziel.mkdir(parents=True, exist_ok=True)
    erbe = Path("geerbt") / quelle.von / pk.MANIFEST
    pk.kopieren(quelle, ziel / erbe.parent)                 # das gelesene Paket mit Dateien und Erbe (Kette)
    vorhersage.to_parquet(ziel / "vorhersage.parquet", index=False)
    (ziel / "bewertung.json").write_text(json.dumps(bericht, ensure_ascii=False, indent=1, default=_json_wert) + "\n",
                                         encoding="utf-8")
    dateien = [pk.datei_eintrag(ziel, "vorhersage.parquet", "Vorhersage", zeilen=len(vorhersage)),
               pk.datei_eintrag(ziel, "bewertung.json", "Bewertung")]
    erbt = [{"manifest": erbe.as_posix(), "sha256": pk.sha256_datei(ziel / erbe), "from": quelle.von}]
    return pk.schreiben(ziel, quelle.manifest["project"], dateien, crs=quelle.manifest.get("crs"), erbt=erbt, w=w)
