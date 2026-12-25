"""Der Ablauf von GroundML in einem Aufruf (docs/02 §5): Paket von GroundTunnel → Referenz → Kennzahlen je Klasse
(Effektstaerken, RQ1) → Bewertung → Robustheit (NNDM, verschachtelte Kreuzvalidierung, Permutationswichtigkeit, M4) →
Vorhersage je Ring mit konformer Menge und Bereich der Anwendbarkeit → Erwartungsband und Abweichungspruefung (M5) →
Zusammensetzung der Ortsbrust (M6) → Uebereinstimmung mit dem Laengsschnitt nach Abstand → eigenes Paket (from
ground-ml, next ground-twin), das das gelesene erbt. Daneben die Nebenanalyse Z5: Stillstaende je Ring nahe den
Uebergaengen des Laengsschnitts (ML24).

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
from . import band as bd
from . import bewertung as bw
from . import datenlage as dl
from . import gegenprobe as gp
from . import kennwerte as kw
from . import robust as rb
from . import stillstaende as st
from . import stuetzkraft as sk
from . import tabellen as tb
from . import vertrauen as vt
from . import zuordnung as zo
from . import zusammensetzung as zs
from . import haltung as ht
from . import pruefungen as pf
from .woerterbuch import Woerterbuch, standard

ALPHA = 0.2
SCHRITTE = ("paket", "datenlage", "referenz", "kennwerte", "bewertung", "robustheit", "vorhersage", "band", "stillstaende",
            "zusammensetzung", "h09", "ausgabe")                                                   # fuer den Fortschritt (Seite)


def _json_wert(v):
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


def _json_tief(v):
    """Den Bericht JSON-fest machen: numpy-Werte als Zahlen, NaN und ±inf als null, Tupel als Listen."""
    if isinstance(v, dict):
        return {str(k): _json_tief(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_json_tief(x) for x in v]
    if isinstance(v, np.ndarray):
        return [_json_tief(x) for x in v.tolist()]
    if isinstance(v, (np.str_,)):
        return str(v)
    return _json_wert(v)


def je_ring(ref, ring_tab, lern, *, alpha: float = ALPHA, gruppe: str = tb.GRUPPE, lobo_proba=None,
            lobo_wahr=None, gewichte: np.ndarray | None = None) -> dict:
    """Vorhersage je Ring mit konformer Menge und Anwendbarkeit fuer einen Lerner; die Schwelle der Mengen kommt aus
    seinen leave-one-borehole-out-Wahrscheinlichkeiten auf der Referenz (gerechnet, wenn nicht uebergeben). gewichte:
    je Merkmal (Permutationswichtigkeit, D7.7) fuer den Abstand der Anwendbarkeit."""
    gvar = ref.domain[gruppe]
    gruppen = np.array([gvar.values[int(g)] for g in ref.get_column(gruppe)])
    if lobo_proba is None:
        res = bw.lobo(ref, [lern], gruppe)
        lobo_proba = bw._rueck(res.probabilities[0], res.row_indices)
        lobo_wahr = bw._rueck(res.actual.astype(int), res.row_indices)
    klassen = list(ref.domain.class_var.values)
    proba = lern(ref)(ring_tab, Model.Probs)
    q = vt.schwelle(vt.nichtkonformitaet(lobo_proba, lobo_wahr), alpha)
    anw = vt.anwendbarkeit(ref.X, gruppen, ring_tab.X, gewichte=gewichte)
    # Fehlende Merkmale ersetzt der Lerner durch Mittelwerte: ein Ring ohne Messung saehe wie ein typischer aus (ML30).
    # Fehlt eines, ist der Ring nicht im Bereich der Anwendbarkeit; fehlen alle, gibt es keine Vorhersage.
    fehlend = np.isnan(ring_tab.X).sum(axis=1)
    leer = fehlend == ring_tab.X.shape[1]
    anw["innen"] = anw["innen"] & (fehlend == 0)
    proba = np.where(leer[:, None], np.nan, proba)
    vorhersage = [None if x else klassen[int(i)] for x, i in zip(leer, np.argmax(np.nan_to_num(proba), axis=1))]
    return {"klassen": klassen, "proba": proba, "vorhersage": vorhersage, "fehlend": fehlend,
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
            "vorhersagen": {e.name: [bew.klassen[int(i)] if i >= 0 else (e.genannt[j] if e.genannt else None)
                                     for j, i in enumerate(e.vorhersage)] for e in bew.ergebnisse}}


def einzelfaelle(ref: tb.Referenz, lerner: dict, w: Woerterbuch) -> list[dict]:
    """Jedes Fenster einer Klasse an nur einer Bohrung: beobachtete Einheit, was die Baselines und die auf allen
    bewerteten Fenstern gelernten Modelle dort sagen, und ob es im Bereich der Anwendbarkeit liegt. Die Modelle kennen
    die Klasse nicht; gefragt ist nur, ob sie das Fenster als fremd erkennen."""
    t = tb.einzel_tabelle(ref, w)
    if t is None:
        return []
    klassen = list(ref.tabelle.domain.class_var.values)
    zeilen = [{"fenster_id": str(z["fenster_id"]), "bohrung_id": str(z[tb.GRUPPE]),
               "station": _json_wert(z.get("station")), "beobachtet": str(z[tb.KLASSE]),
               "interpolation": None if pd.isna(z.get(tb.INTERPOLATION)) else str(z.get(tb.INTERPOLATION)) or None,
               "laengsschnitt": None if pd.isna(z.get(tb.BASELINE)) else str(z.get(tb.BASELINE)) or None,
               "modelle": {}} for _, z in ref.einzelfaelle.iterrows()]
    for name, lr in lerner.items():
        try:
            proba = lr(ref.tabelle)(t, Model.Probs)
        except Exception as e:                     # ein Lerner, der auf der Referenz nicht lernt, wird genannt
            for z in zeilen:
                z["modelle"][name] = {"vorhersage": None, "p": None, "fehler": f"{type(e).__name__}: {str(e)[:120]}"}
            continue
        for z, p in zip(zeilen, proba):
            z["modelle"][name] = {"vorhersage": klassen[int(np.argmax(p))], "p": float(np.max(p))}
    anw = vt.anwendbarkeit(ref.tabelle.X, _gruppen(ref.tabelle), t.X)
    for z, di, innen in zip(zeilen, anw["di"], anw["innen"]):
        z["di"], z["anwendbar"] = _json_wert(float(di)), bool(innen)
    return zeilen


def ausfuehren(quelle: Path | str, ziel: Path | str | None = None, *, halbbreite: float = tb.HALBBREITE,
               merkmale: list[str] | str | None = None, lerner: dict | None = None, alpha: float = ALPHA,
               ohne_ungepruefte: bool = False, bootstrap: int = 1000, seed: int = 0,
               fortschritt: Callable[[str], None] | None = None,
               w: Woerterbuch | None = None, zuordnung: dict[str, str] | None = None) -> dict:
    """Alles rechnen; mit ziel auch das Paket schreiben. Gibt den Bericht zurueck. fortschritt(schritt) meldet den
    Beginn jedes Schritts aus SCHRITTE (die Seite faerbt danach die Knoten). zuordnung: Einheit des Laengsschnitts →
    Klasse der Bohrungen (ML33); sie gilt ueberall, wo beide verglichen werden."""
    melden = fortschritt or (lambda _schritt: None)
    w = w or standard()
    melden("paket")
    paket = pk.lesen(quelle, w)
    if not paket.gueltig:
        raise pk.PaketFehler("Paket ungültig: " + "; ".join(paket.befunde))
    fenster, ringtab, stuetzkraft = sk.tabellen(paket)
    if fenster is None or ringtab is None:
        raise pk.PaketFehler("das Paket braucht die Themen bohrungsfenster und ringtabelle (Paket von GroundTunnel)")
    melden("datenlage")                         # erster Schritt (ML23): was im Paket ist und welche Ablaeufe gehen
    lage = dl.pruefen(paket, w, halbbreite=halbbreite)
    if not lage["empfehlung"]["lernen_moeglich"]:
        rq2 = next(a for a in lage["empfehlung"]["ablaeufe"] if a["id"] == "rq2_lobo")
        raise pk.PaketFehler("mit diesen Daten keine Klassifikation: " + "; ".join(rq2["gruende"])
                             + ". Fehlt: " + "; ".join(rq2["fehlt"]) + ". Datenlage: python -m groundml analyse")
    # Laengsschnitt in den Klassen der Bohrungen (ML33): nur fuer den Vergleich; ringtab behaelt die gezeichneten Einheiten
    zuordnung = zo.pruefen(zuordnung) if zuordnung else {}
    fremd = zo.unbenutzt(ringtab, zuordnung)
    if fremd:
        raise zo.ZuordnungFehler("Zuordnung: der Längsschnitt des Pakets kennt nicht: " + ", ".join(fremd))
    ringtab_k = zo.ringe(ringtab, zuordnung) if zuordnung else ringtab
    fenster = zo.fenster(fenster, ringtab, zuordnung) if zuordnung else fenster
    ohne_klasse = zo.ohne_klasse(ringtab_k, fenster)
    melden("referenz")
    ref = tb.referenz(fenster, w, halbbreite=halbbreite, merkmale=merkmale, herkunft=paket.herkunft("ground-model"),
                      ohne_ungepruefte=ohne_ungepruefte)
    lerner = lerner if lerner is not None else bw.standard_lerner(seed)
    merkmal_namen = [a.name for a in ref.tabelle.domain.attributes]
    fenster_ref = _gueltige_fenster(fenster, ref.tabelle, halbbreite)
    melden("kennwerte")
    kennwerte = {"effektstaerken": kw.effektstaerken(fenster_ref, merkmal_namen, tb.KLASSE,
                                                     bootstrap=min(bootstrap, 500), seed=seed)}
    if stuetzkraft["moeglich"]:                 # Kraft und FPI roh neben ohne Stuetzkraft (ML36): was nur der Druck ist
        stuetzkraft["vergleich"] = sk.vergleich(ringtab, fenster_ref, tb.KLASSE, kw.effektstaerken,
                                                bootstrap=min(bootstrap, 500), seed=seed)
    kennwerte["stuetzkraft"] = stuetzkraft
    melden("bewertung")
    bew = bw.bewerten(ref.tabelle, lerner, bohrungen=ref.bohrungen, bootstrap=bootstrap, seed=seed)
    bericht: dict = {
        "app": "ground-ml", "version": __version__, "woerterbuch": w.kennung, "projekt": paket.manifest["project"],
        "kette": paket.kette(), "halbbreite_m": halbbreite, "merkmale": merkmal_namen,
        "klassen": bew.klassen, "fenster": len(ref.tabelle), "bohrungen": int(len(np.unique(bew.gruppen))),
        "ausgeschlossen": ref.ausgeschlossen, "ungeprueft": ref.ungeprueft, "hinweise": ref.hinweise + bew.hinweise + sk.hinweise(stuetzkraft, merkmal_namen),
        "bewertung": [{k: _json_wert(v) for k, v in z.items()} for z in bew.tabelle()], "gewaehlt": bew.gewaehlt,
        "regeln": {"validierung": "leave-one-borehole-out",
                   "huerde": [e.name for e in bew.ergebnisse if e.baseline and e.unabhaengig],
                   "wahl": "Ein-Standardfehler-Regel (balanced accuracy)", "alpha": alpha,
                   "anwendbarkeit": "DI ≤ 95-%-Quantil der Fenster, Merkmale nach Permutationswichtigkeit gewichtet",
                   "band": f"P{round(bd.QUANTILE[0] * 100)}–P{round(bd.QUANTILE[1] * 100)} je Klasse, konform "
                           f"ausgeglichen; Lauf ab k = {bd.K} Ringen, Belege ±{bd.FENSTER_RINGE} Ringe",
                   "gegenprobe": f"Anteil außerhalb gegen {1 - bd.SOLL:.0%} (Bootstrap über Blöcke von {gp.BLOCK} Ringen); "
                                 f"erklärter Anteil gegen im Kreis verschobene Belege, p < {gp.P_GRENZE:g} je Regel; "
                                 f"Regel am Rand: Beleg ab {gp.LANG_MIN:g} min oder Stufe an Beginn oder Ende",
                   "stuetzkraft": "Aussagen über den Boden mit Vorschubkraft und FPI ohne Stützkraft (Stützdruck × Fläche der "
                                  "Ortsbrust), wo das Paket beides hergibt; die rohen Werte stehen daneben",
                   "kennwerte": "Cliff's delta mit Bootstrap über Fenster; PELT, kleinster Abschnitt "
                                f"{kw.MIN_ABSCHNITT} Ringe, Strafe {kw.STRAFE:g}·σ²·ln n",
                   "stillstaende": f"nahe = < {st.FENSTER} Ringe zum Übergang (Empfindlichkeit {st.FENSTER_EMPFINDLICHKEIT}); "
                                   f"Test ab {dl.MIN_EREIGNISSE_TEST} Ringen einer Art, sonst beschreibend"},
        "kennwerte": kennwerte,
        "datenlage": lage,
        "zuordnung": {"einheiten": zuordnung, "ohne_klasse": ohne_klasse},
    }
    if ohne_klasse:
        bericht["hinweise"].append(
            f"{sum(ohne_klasse.values())} von {len(ringtab)} Ringen liegen in Einheiten des Längsschnitts, die an keiner "
            f"Bohrung so heißen ({', '.join(f'{k}: {v}' for k, v in ohne_klasse.items())}): das Band prüft sie nicht; "
            "heißt derselbe Boden an den Bohrungen anders, --zuordnung angeben")
    bericht["baseline_ohne_klasse"] = {e.name: e.ohne_klasse for e in bew.ergebnisse if e.ohne_klasse}
    bericht["lobo"] = lobo_je_fenster(ref.tabelle, bew)
    # Angaben neben dem Ergebnis (ML30); sie aendern weder die Wahl noch die Huerde
    bericht["lauf"] = pf.lauf(lerner, seed=seed, bootstrap=bootstrap, alpha=alpha, ohne_ungepruefte=ohne_ungepruefte,
                              version=__version__)
    bericht["gegen_huerde"] = pf.gegen_huerde(bew, bootstrap=bootstrap, seed=seed)
    bericht["huerde_naechste_bohrung"] = pf.huerde_naechste_bohrung(ref, bew)
    bericht["ohne_stuetzdruck"] = pf.ohne_stuetzdruck(
        merkmal_namen, lambda m: tb.referenz(fenster, w, halbbreite=halbbreite, merkmale=m,
                                             herkunft=paket.herkunft("ground-model"), ohne_ungepruefte=ohne_ungepruefte),
        lerner, bootstrap=min(bootstrap, 500), seed=seed)
    bericht["einordnung"] = pf.einordnung(bew, bericht["gegen_huerde"])       # wie sicher das Ergebnis ist, kein Mangel der Daten
    bericht["hinweise"].extend(f"geerbtes Paket {g.von}: {x}" for g in paket.geerbt for x in g.alle_befunde())
    bericht["einzelfaelle"] = einzelfaelle(ref, lerner, w)          # ML29: Klassen an nur einer Bohrung
    melden("robustheit")
    robust, gewichte = _robustheit(ref.tabelle, ringtab, lerner, bew, bootstrap=bootstrap, seed=seed)
    bericht["robustheit"] = robust
    bericht["hinweise"].extend(robust.pop("hinweise", []))
    melden("vorhersage")
    ring_tab = tb.ringe(ringtab_k, ref.tabelle, w)
    vorhersage = pd.DataFrame({"ring": ringtab["ring"].to_numpy()})
    for c in ("station_schneidrad", "naechste_bohrung", "abstand_bohrung", "fenster_id"):
        if c in ringtab.columns:
            vorhersage[c] = ringtab[c].to_numpy()
    vorhersage["laengsschnitt_einheit"] = ringtab_k[tb.KLASSE].to_numpy() if tb.KLASSE in ringtab_k.columns else None
    abstand = (pd.to_numeric(vorhersage["abstand_bohrung"], errors="coerce").to_numpy()
               if "abstand_bohrung" in vorhersage.columns else np.full(len(vorhersage), np.nan))
    if bew.gewaehlt is not None:
        g = bew.ergebnis(bew.gewaehlt)
        gew = np.array([gewichte.get(m, 0.0) for m in merkmal_namen]) if gewichte else None
        r = je_ring(ref.tabelle, ring_tab, lerner[bew.gewaehlt], alpha=alpha, lobo_proba=g.wahrscheinlichkeiten,
                    lobo_wahr=bew.wahr, gewichte=gew)
        anw = r["anwendbarkeit"]
        vorhersage["vorhersage"] = r["vorhersage"]
        for j, c in enumerate(r["klassen"]):
            vorhersage[f"p[{c}]"] = r["proba"][:, j]
        vorhersage["konforme_menge"] = [" | ".join(m) for m in r["mengen"]]
        vorhersage["di"] = anw["di"]
        vorhersage["anwendbar"] = np.where(anw["innen"], "ja", "nein")
        ab = r["abdeckung"]
        nicht_gelernt = sorted({z["beobachtet"] for z in bericht["einzelfaelle"]})
        im_schnitt = int(vorhersage["laengsschnitt_einheit"].isin(nicht_gelernt).sum())
        lo, hi = pf.anteil_intervall(round(ab["abdeckung"] * ab["n"]), ab["n"])
        bericht["konform"] = {**ab, "schwelle": _json_wert(r["schwelle"]), "abdeckung_lo": lo, "abdeckung_hi": hi,
                              "nicht_gelernt": nicht_gelernt, "ringe_nicht_gelernt": im_schnitt}
        if im_schnitt:
            bericht["hinweise"].append(f"{im_schnitt} Ringe liegen laut Längsschnitt in einer Einheit, die nicht gelernt "
                                       f"ist ({', '.join(nicht_gelernt)}): Klasse und konforme Menge können sie dort nie nennen")
        vorhersage["merkmale_fehlen"] = r["fehlend"]
        if (r["fehlend"] > 0).any():
            alle = int((r["fehlend"] == len(merkmal_namen)).sum())
            bericht["hinweise"].append(f"{int((r['fehlend'] > 0).sum())} Ringe mit fehlenden Merkmalen: nicht anwendbar"
                                       + (f", {alle} davon ohne jeden Messwert und ohne Vorhersage" if alle else ""))
        bericht["anwendbarkeit"] = {"schwelle_di": _json_wert(anw["schwelle"]),
                                    "ringe_innen": int(anw["innen"].sum()), "ringe": len(anw["innen"]),
                                    "gewichtet": gew is not None,
                                    "gewichte": dict(zip(merkmal_namen, gew.tolist())) if gew is not None else None}
        if gew is not None:
            ohne = vt.anwendbarkeit(ref.tabelle.X, _gruppen(ref.tabelle), ring_tab.X)
            bericht["anwendbarkeit"]["ringe_innen_ungewichtet"] = int(ohne["innen"].sum())
        abst = vt.nach_abstand(vorhersage["vorhersage"], vorhersage["laengsschnitt_einheit"], abstand,
                               innen=anw["innen"], seed=seed)
        bericht["uebereinstimmung_nach_abstand"] = [{k: _json_wert(v) for k, v in z.items()}
                                                    for z in abst.to_dict("records")]
    else:
        vorhersage["vorhersage"] = None
        bericht["hinweise"].append("keine Vorhersage je Ring: kein Modell schlägt die Hürde")
    melden("band")
    band, spalten = _band(ringtab_k, fenster, ref, paket, halbbreite=halbbreite)
    bericht["band"] = band
    for c, werte in spalten.items():
        vorhersage[c] = werte
    if band.get("groesse") and tb.KLASSE in ringtab.columns:
        bericht["kennwerte"]["wechselpunkte"] = kw.wechselpunkte(ringtab, band["groesse"], ringtab[tb.KLASSE])
    melden("stillstaende")                      # Z5 (ML24): beschreibend, Test erst ab 10 Ringen einer Art
    still, spalten = st.auswerten(ringtab)
    bericht["stillstaende"] = still
    bericht["hinweise"].extend(still.pop("hinweise", []))
    for c, werte in spalten.items():
        vorhersage[c] = werte
    bericht["stuetzdruck_haltung"] = ht.auswerten(ringtab)      # ML29: Haltung des Drucks nahe den Uebergaengen
    melden("zusammensetzung")
    # die Anteile sind stetig: hier zaehlen auch die Einzelfaelle (eine Klasse an nur einer Bohrung)
    ids = set(fenster_ref["fenster_id"].astype(str)) | ({z["fenster_id"] for z in bericht["einzelfaelle"]})
    fenster_alle = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)
                           & fenster["fenster_id"].astype(str).isin(ids)].reset_index(drop=True)
    zus = zs.bewerten(fenster_alle, merkmal_namen, _bohrungen_anteile(fenster, halbbreite),
                      bootstrap=min(bootstrap, 500), seed=seed)
    if zus is None:
        bericht["zusammensetzung"] = None
        bericht["hinweise"].append("keine Zusammensetzung: das Paket hat keine Anteile der Ortsbrust "
                                   "(ortsbrust_anteil[…]) in den Bohrungsfenstern")
    else:
        if zus["gewaehlt"] is not None:
            anteile = zs.je_ring(fenster_alle, ringtab, merkmal_namen, zus["gewaehlt"], seed=seed)
            ohne = ringtab[merkmal_namen].apply(pd.to_numeric, errors="coerce").isna().all(axis=1).to_numpy()
            anteile.loc[ohne] = np.nan                          # kein Messwert: keine Anteile (ML30)
            for c in anteile.columns:
                vorhersage[c] = anteile[c].to_numpy()
            vorhersage["zusammensetzung_klasse"] = [None if o else k for o, k in zip(
                ohne, zs.klasse_aus(np.nan_to_num(anteile.to_numpy()), zus["einheiten"]))]
            zus["nach_abstand"] = zs.mit_laengsschnitt(anteile, ringtab_k, abstand, vt.BAENDER)
        else:
            bericht["hinweise"].append("keine Zusammensetzung je Ring: kein Modell schlägt die Baseline")
        bericht["zusammensetzung"] = zus
    if bew.gewaehlt is not None:
        melden("h09")
        ringe_f = tb.ringe_in_fenstern(ringtab, fenster, ref.tabelle, w, halbbreite=halbbreite)
        if len(ringe_f) and len(np.unique(ringe_f.get_column(tb.GRUPPE))) >= 3:
            h09 = bw.zufall_gegen_block(ringe_f, lerner[bew.gewaehlt], seed=seed)
            bericht["zufall_gegen_bohrung"] = {k: ({m: _json_wert(x) for m, x in v.items()} if isinstance(v, dict)
                                                   else v) for k, v in h09.items()}
    bericht = _json_tief(bericht)
    if ziel is not None:
        melden("ausgabe")
        bericht["paket"] = str(schreiben(Path(ziel), paket, vorhersage, bericht, w))
    return bericht


def _gruppen(tab) -> np.ndarray:
    var = tab.domain[tb.GRUPPE]
    return np.array([var.values[int(x)] for x in tab.get_column(tb.GRUPPE)])


def _gueltige_fenster(fenster: pd.DataFrame, ref, halbbreite: float) -> pd.DataFrame:
    """Die Zeilen der Fenstertabelle, die als gueltige Referenzfenster in der Orange-Tabelle stehen."""
    ids = set(_meta_text(ref, "fenster_id"))
    f = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)]
    return f[f["fenster_id"].astype(str).isin(ids)].reset_index(drop=True)


def _bohrungen_anteile(fenster: pd.DataFrame, halbbreite: float) -> pd.DataFrame:
    """Je Bohrung Station und Anteile der Ortsbrust, auch ohne gueltiges Fenster (Baseline Laengsschnitt)."""
    f = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)]
    spalten = [tb.GRUPPE, "station", *zs.anteil_spalten(f).values()]
    return f[[c for c in spalten if c in f.columns]].drop_duplicates(tb.GRUPPE).reset_index(drop=True)


def _robustheit(ref, ringtab: pd.DataFrame, lerner: dict, bew: bw.Bewertung, *, bootstrap: int,
                seed: int) -> tuple[dict, dict]:
    """M4: NNDM statt leave-one-borehole-out, verschachtelte Kreuzvalidierung der LR, Permutationswichtigkeit des
    gewaehlten Modells (deren Gewichte gehen in den Bereich der Anwendbarkeit)."""
    out: dict = {"hinweise": []}
    gruppen = _gruppen(ref)
    stationen = pd.to_numeric(pd.Series(_meta_text(ref, "station")), errors="coerce").to_numpy()
    ring_st = (pd.to_numeric(ringtab["station_schneidrad"], errors="coerce").dropna().to_numpy()
               if "station_schneidrad" in ringtab.columns else np.array([]))
    if np.isfinite(stationen).all() and len(ring_st):
        n = rb.nndm(stationen, gruppen, ring_st)
        nndm = {"entfernt": n["entfernt"],
                "abstand_vorhersage_median": float(np.median(n["abstand_vorhersage"])),
                "abstand_cv_median": float(np.median(n["abstand_cv"])),
                "abstand_vorhersage_max": float(np.max(n["abstand_vorhersage"]))}
        if n["entfernt"] == 0:
            nndm["ergebnis"] = ("gleich leave-one-borehole-out: die Ringe liegen näher an einem Fenster als die "
                                "Fenster der Kreuzvalidierung aneinander, nichts zu entfernen")
        elif bew.gewaehlt is not None:          # fuer das Modell, das vorhersagt (der Random Forest kostet sonst viel)
            zeile = rb.mit_folds(ref, {bew.gewaehlt: lerner[bew.gewaehlt]}, n["lernen"],
                                 bootstrap=min(bootstrap, 500), seed=seed)[0]
            lobo_ba = bew.ergebnis(bew.gewaehlt).metriken["balanced_accuracy"]
            nndm["bewertung"] = {**zeile, "balanced_accuracy_lobo": lobo_ba,
                                 "unterschied": zeile["balanced_accuracy"] - lobo_ba}
        out["nndm"] = nndm
    else:
        out["hinweise"].append("NNDM nicht gerechnet: Station der Fenster oder der Ringe fehlt")
    if len(np.unique(gruppen)) >= 4:
        out["verschachtelt"] = rb.verschachtelt(ref)
    gewichte: dict = {}
    if bew.gewaehlt is not None:
        imp = rb.wichtigkeit(ref, lerner[bew.gewaehlt], seed=seed)
        out["wichtigkeit"] = imp
        gewichte = imp["gewichte"]
    return out, gewichte


def _band(ringtab: pd.DataFrame, fenster: pd.DataFrame, ref: tb.Referenz, paket: pk.Paket, *,
          halbbreite: float) -> tuple[dict, dict]:
    """M5: Band je Klasse aus den Ringen der gueltigen Fenster, jeder Ring unter der Klasse des Laengsschnitts
    geprueft, Laeufe mit Belegen aus den Schichtberichten eingeordnet; daneben das normalisierte Band (F09)."""
    if tb.KLASSE not in ringtab.columns:
        return {"groesse": None, "hinweis": "die Ringtabelle hat keine Einheit des Längsschnitts"}, {}
    merkmale = [a.name for a in ref.tabelle.domain.attributes]
    groesse = bd.ANTWORT if bd.ANTWORT in ringtab.columns else next(
        (m for m in merkmale if m in ringtab.columns), None)
    if groesse is None:
        return {"groesse": None, "hinweis": "keine Antwort für das Band in der Ringtabelle"}, {}
    ringe_ref = bd.ringe_in_fenstern(ringtab, fenster, ref.alle_gruppen, halbbreite)
    klasse_ring = ringtab[tb.KLASSE]
    baender = {m: bd.baender(ringe_ref, m) for m in dict.fromkeys([groesse, *merkmale]) if m in ringtab.columns}
    soll = bd.sollwert_spalten(ringtab)
    norm = bd.normalisieren(ringe_ref, ringtab, groesse, klasse_ring, sollwerte=soll)
    berichte = bd.berichte(paket.tabelle("schichtberichte"))
    ereignisse = bd.ereignisse(paket.tabelle("ereignisse"))
    erg = bd.pruefen(ringtab, baender[groesse], groesse, klasse_ring, berichte_df=berichte,
                     sollwert_beitrag=None if norm is None else norm["beitrag"], ereignisse_df=ereignisse,
                     sollwerte=soll)
    spalten = dict(erg["spalten"])
    erg["zusammenfassung"]["zufall"] = pf.band_zufall(ringe_ref, baender[groesse], groesse,
                                                      erg["zusammenfassung"]["ringe_mit_band"], bd.K)
    if norm is not None:
        spalten["band_residuum"] = norm["residuum"]
        spalten["band_normiert"] = np.where(np.isnan(norm["innen"]), "kein Band",
                                            np.where(norm["innen"] == 1, "innen", "außerhalb"))
    ausgabe = {"groesse": groesse, "baender": baender, "zusammenfassung": erg["zusammenfassung"],
               "laeufe": erg["laeufe"], "klassen_text": bd.KLASSEN,
               "normalisiert": None if norm is None else {
                   "sollwerte": norm["sollwerte"], "steigung": norm["steigung"], "ueblich": norm["ueblich"],
                   "band": norm["band"],
                   "ausserhalb": int(np.nansum(norm["innen"] == 0)),
                   "ringe_mit_band": int(np.sum(np.isfinite(norm["innen"]))),
                   "anteil_ausserhalb": (float(np.nansum(norm["innen"] == 0) / np.sum(np.isfinite(norm["innen"])))
                                         if np.isfinite(norm["innen"]).any() else None),
                   "vorbehalt": "Bediener stellen die Sollwerte nach dem Boden ein: das normalisierte Band "
                                "steht neben dem rohen, nie statt seiner"}}
    return ausgabe, spalten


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
