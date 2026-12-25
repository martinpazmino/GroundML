"""Datenlage und empfohlene Ablaeufe (ML23): der erste Schritt von GroundML.

Bevor GroundML lernt, liest es das Paket von GroundTunnel und sagt, was darin ist (Ringe, Boden je Ring, Bohrungsfenster
je Halbbreite und Klasse, Merkmale, Sollwerte, Belege fuer die Abweichungspruefung, Stillstaende) und welche Ablaeufe des
Vorgehensplans (Vault: BA – Procedure Plan, Phasen 6–9) damit gehen: ``moeglich``, ``eingeschraenkt`` (geht, aber mit
der genannten Einschraenkung) oder ``nicht_moeglich`` (mit dem, was fehlt). Jeder Ablauf nennt seine Forschungsfrage und
Hypothesen, die Entscheidung im Vorgehensplan und wo GroundML ihn rechnet.

Die Schwellen kommen aus dem Vault oder aus GroundML selbst und stehen hier fest, bevor ein Ergebnis da ist:
- Effektstaerken (Cliff's delta) brauchen je Klasse mindestens 2 Fenster (kennwerte); belastbar ab 3 (D6.1 A).
- Leave-one-borehole-out braucht jede Klasse an mindestens 2 Bohrungen, sonst sagt die Bohrung allein die Klasse
  (D7.3 A); "einige Dutzend Fenster" sind das Ziel (Procedure Plan §2.4), unter 10 gueltigen Fenstern eingeschraenkt.
- Das Erwartungsband einer Klasse braucht ≥ 5 Ringe an ≥ 2 Bohrungen (band.MIN_RINGE, band.MIN_BOHRUNGEN).
- Wechselpunkte (PELT) brauchen ≥ 4 Abschnitte zu je 5 Ringen (kennwerte).
- Ein Test der Haeufung von Ereignissen braucht etwa 10 Ereignisse einer Art, sonst beschreibend (D9.2).
- Die Datenstufe 0–3 (ML35) folgt der Datenanforderung der Arbeit (Vault: BA – Data Requirements, §7). Dort sind es
  Vorschlaege, noch nicht bestaetigt; die Stufe aendert keinen Ablauf und kein Ergebnis.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import band as bd
from . import stuetzkraft as sk
from . import tabellen as tb
from .woerterbuch import Woerterbuch, standard

PROFIL = "groundml-datenlage/0.1"
MOEGLICH, EINGESCHRAENKT, NICHT = "moeglich", "eingeschraenkt", "nicht_moeglich"
MIN_FENSTER_KLASSE, GUT_FENSTER_KLASSE = 2, 3
MIN_BOHRUNGEN_KLASSE, MIN_BOHRUNGEN = 2, 3
GUT_FENSTER = 10
MIN_RINGE_PELT = 20
MIN_EREIGNISSE_TEST = 10
STILLSTAND = ("taetigkeit_dauer", "ereignis_dauer", "maschinenbericht_stillstand")
KERNKANAELE = (("schneidraddrehmoment",), ("vorschubkraft",), ("vortriebsgeschwindigkeit",),
               ("schneidraddrehzahl", "penetration"), ("stuetzdruck",))      # je Gruppe reicht einer
MIN_ANTEIL_KANAL, MAX_ABTASTUNG_S = 0.9, 10.0
MIN_BOHRUNGEN_STUFE, MAX_VERSATZ_M = 10, 25.0
DECKUNG = ("schichtbericht_deckung", "maschinenbericht_deckung")   # Schichtbericht oder Advance Report (GT42)
EREIGNIS_DECKUNG = "ereignis_deckung"           # Berichtszeitraum der Ereignisse (GT46, ML28)


def _text(v) -> str | None:
    return None if v is None or (isinstance(v, float) and np.isnan(v)) or str(v).strip() == "" else str(v)


def _fenster_lage(fenster: pd.DataFrame | None) -> dict:
    """Je Halbbreite: Fenster, gueltige Fenster, Bohrungen, je Klasse Fenster und Bohrungen, Gruende der Ausschluesse."""
    if fenster is None or fenster.empty or "halbbreite" not in fenster:
        return {}
    out = {}
    hb = pd.to_numeric(fenster["halbbreite"], errors="coerce")
    for h in sorted(hb.dropna().unique()):
        d = fenster[np.isclose(hb, h)]
        grund = d["ausschluss"].map(_text) if "ausschluss" in d else pd.Series([None] * len(d), index=d.index)
        g = d[grund.isna()]
        klassen = {}
        if tb.KLASSE in g:
            for k, t in g.groupby(g[tb.KLASSE].map(_text)):
                if k is not None:
                    klassen[k] = {"fenster": int(len(t)), "bohrungen": int(t[tb.GRUPPE].nunique())}
        gruende: dict[str, int] = {}
        for x in grund.dropna():
            for teil in (t.strip() for t in str(x).split(";")):
                art = ("zu wenige Ringe" if "Ringe" in teil else "Versatz" if teil.startswith("Versatz") else teil)
                gruende[art] = gruende.get(art, 0) + 1
        out[f"{h:g}"] = {"halbbreite": float(h), "fenster": int(len(d)), "gueltig": int(len(g)),
                         "bohrungen": int(g[tb.GRUPPE].nunique()) if tb.GRUPPE in g else 0,
                         "klassen": klassen, "ausschluesse": gruende}
    return out


def analysieren(paket, w: Woerterbuch | None = None) -> dict:
    """Was im Paket ist, ohne zu lernen (nur Zaehlen und Rollen aus dem Woerterbuch)."""
    w = w or standard()
    fenster, ringe, stuetzkraft = sk.tabellen(paket)
    berichte, ereignisse = paket.tabelle("schichtberichte"), paket.tabelle("ereignisse")
    tabellen = {f.get("thema"): f.get("rows") for f in paket.manifest.get("files", []) if f.get("thema")}
    lage: dict = {"profil": PROFIL, "projekt": paket.manifest.get("project"), "kette": paket.kette(),
                  "woerterbuch": paket.manifest.get("dictionary"), "tabellen": tabellen}
    r: dict = {"anzahl": 0}
    if ringe is not None:
        mit = (pd.to_numeric(ringe["datensaetze_vortrieb"], errors="coerce").fillna(0) > 0
               if "datensaetze_vortrieb" in ringe else pd.Series(True, index=ringe.index))
        boden = ringe[tb.KLASSE].map(_text).dropna() if tb.KLASSE in ringe else pd.Series(dtype=object)
        r = {"anzahl": int(len(ringe)), "mit_maschinendaten": int(mit.sum()),
             "anlaufphase": int((ringe.get("anlaufphase") == "ja").sum()) if "anlaufphase" in ringe else None,
             "station": bool("station_schneidrad" in ringe or "station_ring" in ringe),
             "boden_je_ring": {k: int(v) for k, v in boden.value_counts().items()},
             "abstand_bohrung": bool("abstand_bohrung" in ringe and ringe["abstand_bohrung"].notna().any()),
             "abstand_grenze": bool("abstand_grenze" in ringe and ringe["abstand_grenze"].notna().any()),
             "in_fenstern": int((ringe["fenster_id"].map(_text).notna()).sum()) if "fenster_id" in ringe else 0}
    lage["ringe"] = r
    lage["fenster"] = _fenster_lage(fenster)
    merkmale, sollwerte, anteile = [], [], []
    if fenster is not None:
        rollen = tb.spalten_rollen(fenster, "bohrungsfenster", w)
        merkmale = [z["spalte"] for z in rollen if z["merkmal"]]
        anteile = [c for c in fenster.columns if c.startswith("ortsbrust_anteil[")]
    if ringe is not None:
        sollwerte = bd.sollwert_spalten(ringe, w)
    lage["merkmale"] = {"zulaessig": merkmale, "standard": tb.standard_merkmale(merkmale),
                        "sollwerte": sollwerte, "ortsbrust_anteile": anteile, "stuetzkraft": stuetzkraft}
    still = [c for c in (ringe.columns if ringe is not None else []) if c.split("[")[0] in STILLSTAND]
    deckung = None
    if ringe is not None and any(c in ringe for c in DECKUNG):
        deckung = round(float(bericht_deckung(ringe).mean()), 3)
    ev_klassen = {}
    if ereignisse is not None and "ereignis_klasse" in ereignisse:
        ev_klassen = {str(k): int(v) for k, v in ereignisse["ereignis_klasse"].fillna("unklassifiziert")
                      .value_counts().items()}
    stillstand_ringe = 0
    if ringe is not None and still:                 # nur berichtete Ringe: Taetigkeiten und Advance Report mit Deckung
        werte = ringe[still].apply(pd.to_numeric, errors="coerce").fillna(0) > 0
        gedeckt, ev_gedeckt = bericht_deckung(ringe), ereignis_deckung(ringe)
        for c in still:
            werte[c] = werte[c] & (ev_gedeckt if c.startswith("ereignis_dauer") else gedeckt)
        stillstand_ringe = int(werte.any(axis=1).sum())
    z5 = {"arten": {}}
    if ringe is not None and still:
        from .stillstaende import pruefbarkeit           # hier, stillstaende liest datenlage
        z5 = pruefbarkeit(ringe)
    lage["belege"] = {"schichtberichte": 0 if berichte is None else int(len(berichte)),
                      "ereignisse": 0 if ereignisse is None else int(len(ereignisse)), "ereignis_klassen": ev_klassen,
                      "stillstand_spalten": still, "ringe_mit_stillstand": stillstand_ringe,
                      "schichtbericht_deckung": (round(float((ringe["schichtbericht_deckung"] == "ja").mean()), 3)
                                                 if ringe is not None and "schichtbericht_deckung" in ringe else None),
                      "bericht_deckung": deckung,
                      "ereignis_deckung": (round(float(ereignis_deckung(ringe).mean()), 3)
                                           if ringe is not None and EREIGNIS_DECKUNG in ringe else None),
                      "deckung_nahe": {k: (None if v["nahe"] is None else round(v["nahe"], 3))
                                       for k, v in z5.get("deckung", {}).items()},
                      "z5_arten": z5["arten"],
                      "stuetzdruck_band": bool(ringe is not None and "stuetzdruck_band_ausserhalb" in ringe)}
    lage["stufe"] = datenstufe(lage, ringe, fenster)
    return lage


def _prozent(x: float) -> str:
    """Ganze Prozent, abgerundet: 89,6 % darf nicht als 90 % neben „nein“ stehen."""
    return f"{int(x * 100 + 1e-9)} %"


def _abtastung(ringe: pd.DataFrame) -> float | None:
    """Sekunden zwischen zwei Datensaetzen, geschaetzt aus Beginn, Ende und Zahl der Datensaetze je Ring. Eine Pause im
    Ring macht den Wert groesser, nie kleiner: deshalb das untere Zehntel der Ringe."""
    if not {"vortrieb_beginn", "vortrieb_ende", "datensaetze_vortrieb"} <= set(ringe.columns):
        return None
    n = pd.to_numeric(ringe["datensaetze_vortrieb"], errors="coerce")
    dauer = (pd.to_datetime(ringe["vortrieb_ende"]) - pd.to_datetime(ringe["vortrieb_beginn"])).dt.total_seconds()
    s = (dauer / (n - 1))[(n > 1) & (dauer > 0)].dropna()
    return None if s.empty else round(float(s.quantile(0.1)), 1)


def datenstufe(lage: dict, ringe: pd.DataFrame | None, fenster: pd.DataFrame | None) -> dict:
    """Welche Datenstufe das Paket erreicht und was fuer die naechste fehlt (ML35). ``erfuellt`` ist None, wo das Paket
    nichts darueber sagt: Stufe 3 bestaetigt GroundML deshalb nie."""
    r, z = lage["ringe"], []

    def zeile(stufe, was, noetig, hier, erfuellt):
        z.append({"stufe": stufe, "was": was, "noetig": noetig, "hier": hier,
                  "erfuellt": None if erfuellt is None else bool(erfuellt)})

    boden, bohr = bool(r.get("boden_je_ring")), any(f["bohrungen"] for f in lage["fenster"].values())
    zeile(1, "Station je Ring", "alle Ringe", "vorhanden" if r.get("station") else "fehlt", r.get("station"))
    zeile(1, "Baugrundmodell", "Längsschnitt oder Bohrungen",
          " und ".join(t for t, da in (("Längsschnitt", boden), ("Bohrungen", bohr)) if da) or "fehlt", boden or bohr)

    anteile = {}
    for gruppe in KERNKANAELE:
        da = [pd.to_numeric(ringe[f"{k}_median"], errors="coerce").notna().mean() for k in gruppe
              if ringe is not None and len(ringe) and f"{k}_median" in ringe]
        anteile[gruppe[0]] = float(max(da, default=0.0))
    wenig = min(anteile.values())
    zeile(2, "Drehmoment, Vorschubkraft, Vortriebsgeschwindigkeit, Drehzahl oder Penetration, Stützdruck",
          f"je in ≥ {_prozent(MIN_ANTEIL_KANAL)} der Ringe",
          f"kleinster Anteil {_prozent(wenig)}" if wenig else "mindestens ein Kanal fehlt", wenig >= MIN_ANTEIL_KANAL)
    s = _abtastung(ringe) if ringe is not None else None
    zeile(2, "Abtastung der Maschinendaten", f"≤ {MAX_ABTASTUNG_S:g} s",
          "nicht zu bestimmen" if s is None else f"etwa {s:.0f} s", None if s is None else s <= MAX_ABTASTUNG_S * 1.05)
    nahe = 0
    if fenster is not None and {"versatz", tb.GRUPPE} <= set(fenster.columns):
        v = pd.to_numeric(fenster["versatz"], errors="coerce")
        bekannt = fenster["versatz_bekannt"].eq("ja") if "versatz_bekannt" in fenster else v.notna()
        nahe = int(fenster.loc[bekannt & (v.abs() <= MAX_VERSATZ_M), tb.GRUPPE].nunique())
    zeile(2, "Bohrungen mit bekanntem Versatz", f"mindestens {MIN_BOHRUNGEN_STUFE}, höchstens {MAX_VERSATZ_M:g} m neben der Achse",
          str(nahe), nahe >= MIN_BOHRUNGEN_STUFE)
    zeile(2, "Längsschnitt mit Schichtgrenzen", "ganzer Vortrieb",
          f"Boden an {sum(r.get('boden_je_ring', {}).values())} von {r['anzahl']} Ringen",
          r["anzahl"] and sum(r.get("boden_je_ring", {}).values()) == r["anzahl"])
    d = lage["belege"]["bericht_deckung"]
    zeile(2, "Protokoll der Tätigkeiten und Stillstände", f"≥ {_prozent(MIN_ANTEIL_KANAL)} des Vortriebs",
          "keine Berichte" if d is None else f"{_prozent(d)} der Ringe", d is not None and d >= MIN_ANTEIL_KANAL)

    zeile(3, "Rohdaten der Maschine", "1 s", "nicht zu bestimmen" if s is None else f"etwa {s:.0f} s",
          None if s is None or s <= 1.05 else False)
    zeile(3, "Dichte und Durchfluss im Suspensionskreislauf (Flüssigkeitsschild)", "≥ 80 % der Ringe",
          "steht nicht im Paket", None)
    zeile(3, "Berichte über Einstiege, Werkzeuge und die Ortsbrust", "ganzer Vortrieb", "stehen nicht im Paket", None)
    stufe = 0
    while stufe < 3 and all(x["erfuellt"] for x in z if x["stufe"] == stufe + 1):
        stufe += 1
    return {"stufe": stufe, "bedeutung": STUFEN[stufe], "kriterien": z}


STUFEN = {0: "nicht brauchbar: ohne Station oder ohne Baugrundmodell",
          1: "beschreibender Vergleich je Zone; für mehr reichen Auflösung, Umfang oder Berichte nicht",
          2: "Vergleich, Vorhersage und Abweichungsprüfung vollständig; Stillstände beschreibend",
          3: "alle Auswertungen"}


def bericht_deckung(ringe: pd.DataFrame) -> pd.Series:
    """Je Ring: steht er in einem Bericht (Schichtbericht oder Advance Report der Maschine)? Ohne eine Spalte der
    Deckung: alle Ringe gedeckt (aeltere Pakete; dann entscheidet allein, ob ein Wert da ist)."""
    da = [c for c in DECKUNG if c in ringe]
    if not da:
        return pd.Series(True, index=ringe.index)
    return pd.concat([ringe[c].astype(str).str.strip().str.lower() == "ja" for c in da], axis=1).any(axis=1)


def ereignis_deckung(ringe: pd.DataFrame) -> pd.Series:
    """Je Ring: liegt er in einem Berichtszeitraum der Ereignisse (GT46)? Ohne die Spalte: alle Ringe gedeckt (dann
    entscheidet allein, ob ein Wert da ist)."""
    if EREIGNIS_DECKUNG not in ringe:
        return pd.Series(True, index=ringe.index)
    return ringe[EREIGNIS_DECKUNG].astype(str).str.strip().str.lower() == "ja"


def _ablauf(id_, name, frage, vorgehen, schritt, status, gruende, fehlt=()) -> dict:
    return {"id": id_, "name": name, "frage": frage, "vorgehensplan": vorgehen, "schritt": schritt, "status": status,
            "gruende": list(gruende), "fehlt": list(fehlt)}


def empfehlen(lage: dict, halbbreite: float = tb.HALBBREITE) -> dict:
    """Die Ablaeufe des Vorgehensplans mit ihrem Stand fuer diese Datenlage und die Halbbreite der Referenz."""
    f = lage["fenster"].get(f"{halbbreite:g}")
    hinweise: list[str] = []
    if f is None:
        hinweise.append(f"keine Bohrungsfenster mit ±{halbbreite:g} m im Paket")
        f = {"gueltig": 0, "bohrungen": 0, "klassen": {}}
    # Vorschlag: die primaere Halbbreite (D4.1 ±5 m), sonst die erste, mit der RQ2 geht (als Abweichung genannt)
    def rq2_geht(x):
        k = [v for v in x["klassen"].values() if v["bohrungen"] >= MIN_BOHRUNGEN_KLASSE]
        return len(k) >= 2 and x["bohrungen"] >= MIN_BOHRUNGEN
    vorschlag = halbbreite
    if not rq2_geht(f):
        andere = [x for x in lage["fenster"].values() if rq2_geht(x)]
        if andere:
            besser = max(andere, key=lambda x: x["gueltig"])
            vorschlag = besser["halbbreite"]
            hinweise.append(f"mit ±{halbbreite:g} m geht keine Klassifikation; mit ±{vorschlag:g} m schon "
                            f"({besser['gueltig']} gültige Fenster)" + (
                                "" if vorschlag == tb.HALBBREITE else
                                f" – Abweichung vom Hauptfenster (±{tb.HALBBREITE:g} m), im Bericht nennen"))
    r, m, b = lage["ringe"], lage["merkmale"], lage["belege"]
    klassen = f["klassen"]
    ablaeufe = []

    # RQ1 auf den Fenstern (Phase 6, D6.1 A, D6.2 A)
    genug = [k for k, v in klassen.items() if v["fenster"] >= MIN_FENSTER_KLASSE]
    gut = [k for k, v in klassen.items() if v["fenster"] >= GUT_FENSTER_KLASSE]
    if len(genug) < 2 or not m["zulaessig"]:
        st, gr = NICHT, [f"{len(genug)} Klassen mit ≥ {MIN_FENSTER_KLASSE} gültigen Fenstern (nötig: 2)"]
        fehlt = ["Bohrungen in mindestens zwei Bodenklassen nahe der Achse"] + (
            [] if m["zulaessig"] else ["Merkmale (Kennzahlen der Maschine) in den Bohrungsfenstern"])
    elif len(gut) < len(genug) or len(genug) < len(klassen):
        gr, fehlt = [], []
        if set(genug) - set(gut):
            gr.append(f"Klassen mit nur {MIN_FENSTER_KLASSE} Fenstern: {', '.join(sorted(set(genug) - set(gut)))} – "
                      "breite Intervalle")
        if set(klassen) - set(genug):
            gr.append(f"ohne Effektstärke (< {MIN_FENSTER_KLASSE} Fenster): {', '.join(sorted(set(klassen) - set(genug)))}")
        st = EINGESCHRAENKT
    else:
        st, gr, fehlt = MOEGLICH, [f"{len(gut)} Klassen mit ≥ {GUT_FENSTER_KLASSE} Fenstern"], []
    if st != NICHT:
        gr.extend(sk.hinweise(m["stuetzkraft"], m["standard"]))
    ablaeufe.append(_ablauf("rq1_fenster", "Effektstärken je Kennzahl auf den Bohrungsfenstern", "RQ1 · H01, H02, H11",
                            "Phase 6 · D6.1 A, D6.2 A", "lernen: kennwerte (Cliff's delta, Bootstrap über Fenster)",
                            st, gr, fehlt))

    # RQ1 entlang der Trasse: Zonen und Wechselpunkte (D6.1 B, D6.3 A)
    zonen = len(r.get("boden_je_ring", {}))
    if r.get("mit_maschinendaten", 0) < MIN_RINGE_PELT or zonen < 2:
        st, gr = NICHT, [f"{r.get('mit_maschinendaten', 0)} Ringe mit Maschinendaten, {zonen} Einheiten des "
                         "Längsschnitts je Ring"]
        fehlt = ["Ringtabelle mit Boden je Ring (Längsschnitt) und ≥ 20 Ringen mit Maschinendaten"]
    elif not r.get("abstand_grenze"):
        st, gr, fehlt = EINGESCHRAENKT, ["ohne Abstand zur Schichtgrenze: Wechselpunkte nicht mit den "
                                         "prognostizierten Grenzen vergleichbar"], ["abstand_grenze in der Ringtabelle"]
    else:
        st, gr, fehlt = MOEGLICH, [f"{r['mit_maschinendaten']} Ringe, {zonen} Einheiten"], []
    ablaeufe.append(_ablauf("rq1_zonen", "Beschreibung je Zone und Wechselpunkte entlang der Trasse",
                            "RQ1 · H04, H08", "Phase 6 · D6.1 B, D6.3 A", "lernen: kennwerte (PELT)", st, gr, fehlt))

    # RQ2: Klassifikation mit leave-one-borehole-out (Phase 7)
    an_zwei = [k for k, v in klassen.items() if v["bohrungen"] >= MIN_BOHRUNGEN_KLASSE]
    nur_eine = sorted(k for k, v in klassen.items() if v["bohrungen"] < MIN_BOHRUNGEN_KLASSE)
    if len(an_zwei) < 2 or f["bohrungen"] < MIN_BOHRUNGEN or not m["zulaessig"]:
        st = NICHT
        gr = [f"{f['bohrungen']} Bohrungen mit gültigem Fenster (nötig: {MIN_BOHRUNGEN}); {len(an_zwei)} Klassen an "
              f"≥ {MIN_BOHRUNGEN_KLASSE} Bohrungen (nötig: 2)"]
        fehlt = ["weitere Bohrungen nahe der Achse in jeder Bodenklasse", "oder eine andere Halbbreite"]
    else:
        gr, fehlt = [f"{f['gueltig']} gültige Fenster an {f['bohrungen']} Bohrungen, {len(an_zwei)} Klassen"], []
        if nur_eine:
            gr.append(f"an nur einer Bohrung: {', '.join(nur_eine)} – im leave-one-borehole-out nie richtig vorhersagbar")
        if f["gueltig"] < GUT_FENSTER:
            gr.append(f"unter {GUT_FENSTER} Fenstern: nur einfache Modelle (LDA, logistische Regression) deuten")
        st = EINGESCHRAENKT if (nur_eine or f["gueltig"] < GUT_FENSTER) else MOEGLICH
    if not m["standard"] and m["zulaessig"]:
        gr.append("keine der normierten Kennzahlen (TPI, FPI, SE, Penetration) im Paket")
    ablaeufe.append(_ablauf("rq2_lobo", "Boden aus der Maschine: Klassifikation mit leave-one-borehole-out",
                            "RQ2 · H09, H11", "Phase 7 · D7.1 A, D7.3 A, D7.5", "lernen: bewertung, robustheit, h09",
                            st, gr, fehlt))
    rq2 = ablaeufe[-1]["status"]

    # Unsicherer Teil: Vorhersage je Ring und Uebereinstimmung nach Abstand (Phase 8, Schritte 1–2)
    if rq2 == NICHT:
        st, gr, fehlt = NICHT, ["braucht ein Modell aus der Klassifikation"], ["siehe Klassifikation"]
    elif not r.get("abstand_bohrung") or not r.get("boden_je_ring"):
        st, gr = EINGESCHRAENKT, ["Vorhersage je Ring geht; ohne Abstand zur Bohrung oder Boden je Ring keine "
                                  "Kurve der Übereinstimmung"]
        fehlt = ["abstand_bohrung und ortsbrust_einheit in der Ringtabelle"]
    else:
        st, gr, fehlt = rq2, [f"{r['anzahl'] - r.get('in_fenstern', 0)} Ringe außerhalb der Fenster"], []
    ablaeufe.append(_ablauf("unsicherer_teil", "Vorhersage je Ring mit konformer Menge, Anwendbarkeit und "
                            "Übereinstimmung nach Abstand zur Bohrung", "RQ2 · H12", "Phase 8 · Schritte 1–2, D7.6, D7.7",
                            "lernen: vorhersage", st, gr, fehlt))

    # RQ3: Erwartungsband und Abweichungspruefung (Phase 8, Schritt 3)
    band_klassen = [k for k, v in klassen.items() if v["bohrungen"] >= bd.MIN_BOHRUNGEN]
    belege = b["schichtberichte"] > 0 or b["ereignisse"] > 0
    if rq2 == NICHT:
        st, gr, fehlt = NICHT, ["GroundML rechnet das Band nur in einem Lauf mit Klassifikation"], ["siehe Klassifikation"]
    elif not band_klassen:
        st, gr = NICHT, [f"keine Klasse an ≥ {bd.MIN_BOHRUNGEN} Bohrungen: kein Band"]
        fehlt = ["Bohrungsfenster derselben Klasse an mindestens zwei Bohrungen"]
    else:
        gr, fehlt = [f"Band für {', '.join(sorted(band_klassen))}"], []
        if not belege:
            gr.append("ohne Schichtberichte und Ereignisse ist jede Abweichung «nicht prüfbar»")
            fehlt.append("Schichtberichte (Thema schichtberichte) oder Ereignisse (Thema ereignisse, z. B. Alarmberichte)")
        elif b["ereignis_klassen"].get("unklassifiziert"):
            gr.append(f"{b['ereignis_klassen']['unklassifiziert']} Ereignisse ohne Klasse zählen nicht als Beleg")
        if len(band_klassen) < len(klassen):
            gr.append(f"ohne Band: {', '.join(sorted(set(klassen) - set(band_klassen)))}")
        st = MOEGLICH if belege and len(band_klassen) == len(klassen) else EINGESCHRAENKT
    ablaeufe.append(_ablauf("rq3_band", "Erwartungsband und Abweichungsprüfung Maschine → Betrieb → Geologie",
                            "RQ3 · H10", "Phase 8 · D8.1, D8.2 B, D8.3 A", "lernen: band", st, gr, fehlt))

    # H06: Sollwerte als Kovariaten des Bands
    if m["sollwerte"]:
        st, gr, fehlt = (MOEGLICH if ablaeufe[-1]["status"] != NICHT else NICHT,
                         [f"Kovariaten: {', '.join(m['sollwerte'])}"], [])
    else:
        st, gr, fehlt = NICHT, ["keine Sollwerte in der Ringtabelle: Band ohne Kovariaten"], [
            "Sollwerte der Steuerung (Drehzahl, Stützdruck, Vortrieb-Soll) im Export"]
    ablaeufe.append(_ablauf("h06_sollwerte", "Normiertes Band: Unterschiede nach Abzug der Sollwerte",
                            "RQ1, RQ3 · H06", "Phase 8 · D8.1 B; F09", "lernen: band (Kovariaten)", st, gr, fehlt))

    # Zusammensetzung der Ortsbrust (D7.1 B)
    if len(m["ortsbrust_anteile"]) >= 2 and rq2 != NICHT:
        st, gr, fehlt = MOEGLICH, [f"{len(m['ortsbrust_anteile'])} Schichten mit Anteil an der Ortsbrust"], []
    else:
        st, gr = NICHT, ["braucht Anteile je Schicht in den Fenstern und ein Modell aus der Klassifikation"]
        fehlt = ["ortsbrust_anteil[...] im Bohrungsfenster"] if len(m["ortsbrust_anteile"]) < 2 else ["siehe Klassifikation"]
    ablaeufe.append(_ablauf("zusammensetzung", "Anteile der Schichten an der Ortsbrust (gemischte Ortsbrust)",
                            "RQ2", "Phase 7 · D7.1 B", "lernen: zusammensetzung", st, gr, fehlt))

    # Z5: Stillstaende an Uebergaengen (Phase 9) – gerechnet in lernen: stillstaende (ML24)
    if not b["stillstand_spalten"]:
        st, gr = NICHT, ["keine Stillstände je Ring in der Ringtabelle"]
        fehlt = ["Advance Reports der Maschine, Schichtberichte oder klassifizierte Ereignisse in GroundTunnel"]
    else:
        n = b["ringe_mit_stillstand"]
        gr = [f"{n} Ringe mit Stillstand"]
        if b.get("bericht_deckung") == 0:
            gr.append("kein Ring in einem Schichtbericht oder Advance Report: Tätigkeiten und Stillstand der Maschine "
                      "nicht berichtet")
        nahe = b.get("deckung_nahe") or {}
        if b.get("bericht_deckung") is not None and b["bericht_deckung"] < 1:
            gr.append(f"Berichte (Advance Report oder Schichtbericht) decken {b['bericht_deckung']:.0%} der Ringe"
                      + (f", {nahe['bericht']:.0%} nahe Grenzen" if nahe.get("bericht") is not None else ""))
        if b.get("ereignis_deckung") is not None and b["ereignis_deckung"] < 1:
            gr.append(f"Ereignisberichte decken {b['ereignis_deckung']:.0%} der Ringe"
                      + (f", {nahe['ereignis']:.0%} nahe Grenzen" if nahe.get("ereignis") is not None else ""))
        arten = b.get("z5_arten") or {}
        ev = [a for s, a in arten.items() if s.startswith("ereignis_dauer")]
        if ev and not any(a["pruefbar"] for a in ev):
            gr.append("Ereignisse: nicht prüfbar (keine Ereignisdeckung nahe Grenzen)")
        andere = [a for s, a in arten.items() if not s.startswith("ereignis_dauer")]
        if andere and not any(a["pruefbar"] for a in andere):
            gr.append("Tätigkeiten und Stillstand der Maschine: nicht prüfbar (keine Berichtsdeckung nahe Grenzen)")
        gr.append("Permutationstest möglich" if n >= MIN_EREIGNISSE_TEST else
                  f"unter {MIN_EREIGNISSE_TEST} Ringen mit Stillstand: Fälle beschreiben")
        st = MOEGLICH if n >= MIN_EREIGNISSE_TEST else EINGESCHRAENKT
        if arten and not any(a["pruefbar"] for a in arten.values()):
            st = NICHT                                   # ML28: nichts nahe einer Grenze berichtet
        fehlt = [] if st != NICHT else ["Berichte (Alarmprotokoll, Advance Report, Schichtbericht) für Ringe nahe "
                                        "den Übergängen"]
    ablaeufe.append(_ablauf("z5_stillstaende", "Stillstände je Ring nahe den Übergängen", "Z5 · H05, H07",
                            "Phase 9 · D9.1–D9.3", "lernen: stillstaende (D9.2 C, D9.3 A)",
                            st, gr, fehlt))
    return {"halbbreite": halbbreite, "halbbreite_vorschlag": vorschlag, "ablaeufe": ablaeufe, "hinweise": hinweise,
            "lernen_moeglich": rq2 != NICHT}


def pruefen(paket, w: Woerterbuch | None = None, *, halbbreite: float = tb.HALBBREITE) -> dict:
    """Der erste Schritt: Datenlage und Empfehlung in einem Bericht."""
    lage = analysieren(paket, w)
    return {**lage, "empfehlung": empfehlen(lage, halbbreite)}


ZEICHEN = {MOEGLICH: "✓", EINGESCHRAENKT: "~", NICHT: "✗"}


def text(bericht: dict) -> str:
    """Kurzfassung fuer die Kommandozeile."""
    r, e = bericht["ringe"], bericht["empfehlung"]
    z = [f"{bericht['projekt']} ({' ← '.join(bericht['kette'])}, {bericht['woerterbuch']}): {r['anzahl']} Ringe, "
         f"{r.get('mit_maschinendaten', 0)} mit Maschinendaten"]
    for h, f in bericht["fenster"].items():
        kl = ", ".join(f"{k} {v['fenster']}/{v['bohrungen']}" for k, v in f["klassen"].items())
        z.append(f"  Fenster ±{h} m: {f['gueltig']} von {f['fenster']} gültig an {f['bohrungen']} Bohrungen"
                 + (f" (Klasse Fenster/Bohrungen: {kl})" if kl else ""))
    b = bericht["belege"]
    z.append(f"  Belege: {b['schichtberichte']} Schichtberichte, {b['ereignisse']} Ereignisse; Sollwerte: "
             f"{', '.join(bericht['merkmale']['sollwerte']) or 'keine'}")
    st = bericht["stufe"]
    offen = [x["was"] for x in st["kriterien"] if x["stufe"] == st["stufe"] + 1 and not x["erfuellt"]]
    z.append(f"  Datenstufe {st['stufe']} von 3 ({st['bedeutung']})" + (f"; für Stufe {st['stufe'] + 1} fehlt oder ist "
             f"offen: {'; '.join(offen)}" if offen else ""))
    z.append(f"Empfohlene Abläufe (Referenz ±{e['halbbreite']:g} m):")
    for a in e["ablaeufe"]:
        z.append(f"  {ZEICHEN[a['status']]} {a['name']} [{a['frage']}] – {'; '.join(a['gruende'])}")
        if a["fehlt"]:
            z.append(f"      fehlt: {'; '.join(a['fehlt'])}")
    for h in e["hinweise"]:
        z.append(f"  ⚑ {h}")
    return "\n".join(z)
