"""Orange-Tabellen aus den Tabellen von GroundTunnel; die Rollen kommen aus dem Data Dictionary (docs/03 §2).

Zwei Tabellen, dieselben Merkmale:
- **Referenz** (Thema ``bohrungsfenster``, der sichere Teil): eine Zeile je gueltigem Bohrungsfenster, Klasse = Boden an
  der Ortsbrust der Bohrung (Beobachtung), Gruppe = Bohrung (fuer leave-one-borehole-out), Baseline = Einheit des
  Laengsschnitts an derselben Station (Prognose, nur als Meta).
- **Ringe** (Thema ``ringtabelle``, der unsichere Teil): eine Zeile je Ring, ohne Klasse; die Einheit des
  Laengsschnitts und der Abstand zur naechsten Bohrung bleiben Meta (fuer den Vergleich, H12).

Regeln (aus dem Vault, docs/02): Merkmal ist nur eine Zahl mit der Rolle ``antwort`` oder ``sollwert``, nie ein Sollwert
im engeren Sinn (``soll_ist = soll``, die Vorgabe des Fahrers; sie ist Kovariate im normierten Band, H06); ein Schluessel
(Ring, Station, Zeit) nie, sonst lernt das Modell die Lage statt des Bodens. Klasse ist nur ein ``label``, das im Thema
eine ``beobachtung`` ist; ein Label aus Prognose oder Interpretation waere zirkulaer. Was nicht im Woerterbuch steht,
wird Meta, nie still zum Merkmal.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from Orange.data import ContinuousVariable, DiscreteVariable, Domain, StringVariable, Table

from . import stuetzkraft as sk
from .woerterbuch import Woerterbuch, standard

MERKMAL_ROLLEN = {"antwort", "sollwert"}
KLASSE = "ortsbrust_einheit"
GRUPPE = "bohrung_id"
BASELINE = "laengsschnitt_einheit"                       # im Bohrungsfenster; im Ring heisst die Prognose KLASSE
EIGENE_METAS = {"bohrung_geprueft"}                      # von GroundML angefuegt (Pruefstand aus GroundModel)
INTERPOLATION = "interpolation_einheit"                  # GroundTunnel GT47: linear zwischen den Nachbarn ohne die Bohrung
DISKRETE_METAS = {GRUPPE, BASELINE, INTERPOLATION, "naechste_bohrung", "geo_quelle", "anlaufphase", "fenster_id",
                  "bohrung_geprueft"}
# Normierte Kennzahlen (Vault: Procedure Plan D5.1, D7.2: 3–5 Indizes) und der Stuetzdruck als Kovariate (D5.2)
STANDARD_MERKMALE = ("tpi_median", "fpi_median", "se_rot_median", "penetration_median", "stuetzdruck_median")
# Vorschubkraft und FPI ohne die Kraft des Stuetzdrucks treten an die Stelle der rohen, sobald es sie gibt (ML36)
HALBBREITE = 5.0                                        # primaeres Fenster ±5 m (D4.1)


class LeckageFehler(ValueError):
    """Eine Spalte wuerde als Merkmal oder Klasse Information hineinbringen, die sie nicht haben darf."""


def standard_merkmale(spalten) -> list[str]:
    """Die Standardmerkmale, die es gibt; statt des rohen FPI der ohne Stuetzkraft, wenn er da ist (docs/02 §15)."""
    da = set(spalten)
    return [c for m in STANDARD_MERKMALE if (c := sk.FPI_OHNE if m == sk.FPI and sk.FPI_OHNE in da else m) in da]


@dataclass
class Rollen:
    merkmale: list[str]
    klasse: str | None
    metas: list[str]
    hinweise: list[str] = field(default_factory=list)


def rollen(df: pd.DataFrame, thema: str, w: Woerterbuch | None = None, *, klasse: str | None = None,
           merkmale: list[str] | str | None = None) -> Rollen:
    """Rollen der Spalten. merkmale: Liste, ``"alle"`` (jede zulaessige) oder None (STANDARD_MERKMALE, soweit da)."""
    w = w or standard()
    hinweise: list[str] = []
    zulaessig = []
    for c in df.columns:
        g, _, _ = w.spalte(c)
        if (g is not None and thema in g.themen and g.rolle in MERKMAL_ROLLEN and g.soll_ist != "soll"
                and pd.api.types.is_numeric_dtype(df[c])):
            zulaessig.append(c)
    if merkmale is None:
        gewaehlt = standard_merkmale(zulaessig)
    elif merkmale == "alle":
        gewaehlt = zulaessig
    else:
        gewaehlt = list(merkmale)
        for c in gewaehlt:
            if c not in df.columns:
                raise LeckageFehler(f"Merkmal {c}: Spalte fehlt")
            if c not in zulaessig:
                g, _, _ = w.spalte(c)
                grund = ("nicht im Wörterbuch" if g is None else
                         f"Größe {g.id} gehört nicht zum Thema {thema}" if thema not in g.themen else
                         f"Sollwert {g.id} (Vorgabe des Fahrers, nicht der Boden): nur Kovariate im normierten Band, "
                         "nie Merkmal" if g.soll_ist == "soll" else
                         f"Rolle {g.rolle} (nur antwort oder sollwert sind Merkmale"
                         + ("; ein Schlüssel lässt das Modell die Lage statt des Bodens lernen" if g.rolle == "schluessel"
                            else "") + ")")
                raise LeckageFehler(f"Merkmal {c}: {grund}")
    if not gewaehlt:
        raise LeckageFehler("kein zulässiges Merkmal in der Tabelle")
    if klasse is not None:
        if klasse not in df.columns:
            raise LeckageFehler(f"Klasse {klasse}: Spalte fehlt")
        g, _, _ = w.spalte(klasse)
        if g is None or g.rolle != "label":
            raise LeckageFehler(f"Klasse {klasse}: keine Groesse mit der Rolle label")
        stufe = g.klasse_in(thema)
        if stufe != "beobachtung":
            raise LeckageFehler(f"Klasse {klasse} ist im Thema {thema} eine {stufe}, keine Beobachtung: ein Label "
                                "aus Prognose oder Interpretation wäre zirkulär")
    metas = [c for c in df.columns if c not in gewaehlt and c != klasse]
    fremd = [c for c in metas if w.spalte(c)[0] is None and c not in EIGENE_METAS]
    if fremd:
        hinweise.append(f"nicht im Wörterbuch, nur Meta: {', '.join(fremd)}")
    ausserhalb = [c for c in metas if (g := w.spalte(c)[0]) is not None and thema not in g.themen]
    if ausserhalb:
        hinweise.append(f"nicht im Thema {thema} des Wörterbuchs, nur Meta: {', '.join(ausserhalb)}")
    return Rollen(gewaehlt, klasse, metas, hinweise)


def spalten_rollen(df: pd.DataFrame, thema: str, w: Woerterbuch | None = None, *, klasse: str = KLASSE) -> list[dict]:
    """Jede Spalte mit ihrer Groesse und warum sie Merkmal sein darf oder nicht (fuer die Auswahl der Merkmale in der
    Seite; dieselben Regeln wie rollen)."""
    w = w or standard()
    zeilen, normal = [], standard_merkmale(df.columns)
    for c in df.columns:
        g, zusatz, instanz = w.spalte(c)
        zahl = pd.api.types.is_numeric_dtype(df[c])
        if c == klasse:
            grund = "Klasse (Beobachtung an der Bohrung)"
        elif c in EIGENE_METAS:
            grund = "von GroundML: Prüfstand aus GroundModel"
        elif g is None:
            grund = "nicht im Wörterbuch"
        elif thema not in g.themen:
            grund = f"gehört nicht zum Thema {thema}"
        elif g.rolle == "schluessel":
            grund = "Schlüssel: das Modell lernte die Lage statt des Bodens"
        elif g.rolle not in MERKMAL_ROLLEN:
            grund = f"Rolle {g.rolle}"
        elif g.soll_ist == "soll":
            grund = "Sollwert (Vorgabe des Fahrers): Kovariate im normierten Band, nie Merkmal"
        elif not zahl:
            grund = "keine Zahl"
        else:
            grund = None
        zeilen.append({"spalte": c, "groesse": g.id if g else None, "name": sk.NAMEN.get(c, g.name) if g else None,
                       "einheit": g.einheit if g else None, "rolle": g.rolle if g else None,
                       "klasse": g.klasse_in(thema) if g else None, "kennzahl": zusatz, "instanz": instanz,
                       "merkmal": grund is None, "standard": c in normal, "grund": grund})
    return zeilen


def _variable_attrs(w: Woerterbuch, name: str, thema: str) -> dict:
    g, zusatz, instanz = w.spalte(name)
    if g is None:
        return {}
    a = {"groesse": g.id, "klasse": g.klasse_in(thema), "rolle": g.rolle}
    if g.einheit:
        a["einheit"] = g.einheit
    if zusatz:
        a["kennzahl"] = zusatz
    if instanz:
        a["instanz"] = instanz
    return a


def _text(v) -> str | None:
    if v is None or (isinstance(v, float) and np.isnan(v)) or pd.isna(v):
        return None
    s = str(v).strip()
    return s or None


def zu_orange(df: pd.DataFrame, r: Rollen, thema: str, w: Woerterbuch | None = None, *,
              klassenwerte: list[str] | None = None, name: str = "") -> Table:
    """Orange-Tabelle; diskrete Metas (Bohrung, Baseline, Quelle) als DiscreteVariable, damit Orange nach ihnen
    gruppieren kann (Test and Score: cross validation by feature)."""
    w = w or standard()
    df = df.reset_index(drop=True)
    attrs = []
    for c in r.merkmale:
        v = ContinuousVariable(c)
        v.attributes.update(_variable_attrs(w, c, thema))
        attrs.append(v)
    klassenvar = None
    if r.klasse is not None or klassenwerte is not None:
        kname = r.klasse or KLASSE
        werte = klassenwerte or sorted({t for t in map(_text, df[kname]) if t})
        klassenvar = DiscreteVariable(kname, values=tuple(werte))
        klassenvar.attributes.update(_variable_attrs(w, kname, "bohrungsfenster"))
    metas, spalten = [], []
    for c in r.metas:
        if c in DISKRETE_METAS:
            werte = sorted({t for t in map(_text, df[c]) if t})
            if c in (BASELINE, INTERPOLATION) and klassenvar is not None:
                werte = list(klassenvar.values) + [x for x in werte if x not in klassenvar.values]
            v = DiscreteVariable(c, values=tuple(werte))
        elif pd.api.types.is_numeric_dtype(df[c]):
            v = ContinuousVariable(c)
        else:
            v = StringVariable(c)
        v.attributes.update(_variable_attrs(w, c, thema))
        metas.append(v)
        spalten.append(c)
    domain = Domain(attrs, klassenvar, metas)
    X = df[r.merkmale].apply(pd.to_numeric, errors="coerce").to_numpy(float) if r.merkmale else np.empty((len(df), 0))
    Y = None
    if klassenvar is not None:
        if r.klasse is not None:
            Y = np.array([klassenvar.values.index(t) if (t := _text(x)) in klassenvar.values else np.nan
                          for x in df[r.klasse]], dtype=float)
        else:
            Y = np.full(len(df), np.nan)
    M = np.empty((len(df), len(metas)), dtype=object)
    for j, (v, c) in enumerate(zip(metas, spalten)):
        if isinstance(v, DiscreteVariable):
            M[:, j] = [v.values.index(t) if (t := _text(x)) in v.values else np.nan for x in df[c]]
        elif isinstance(v, ContinuousVariable):
            M[:, j] = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
        else:
            M[:, j] = [_text(x) or "" for x in df[c]]
    t = Table.from_numpy(domain, X, Y, M)
    t.name = name
    return t


@dataclass
class Referenz:
    tabelle: Table
    ausgeschlossen: list[dict]                 # [{fenster_id, grund}]
    ungeprueft: list[str]                      # Bohrungen, die GroundModel als ungeprueft fuehrt
    hinweise: list[str]
    bohrungen: pd.DataFrame | None = None      # alle Bohrungen (Kennung, Station, beobachtete Einheit), auch ohne Fenster
    einzelfaelle: pd.DataFrame | None = None   # gueltige Fenster der Klassen an nur einer Bohrung (ML29), nicht bewertet

    @property
    def einzelklassen(self) -> list[str]:
        return [] if self.einzelfaelle is None else sorted({str(k) for k in self.einzelfaelle[KLASSE]})

    @property
    def alle_gruppen(self) -> set[str]:
        """Bohrungen aller gueltigen Fenster: bewertete Klassen und Einzelfaelle."""
        var = self.tabelle.domain[GRUPPE]
        eigene = {var.values[int(g)] for g in self.tabelle.get_column(GRUPPE) if not np.isnan(g)}
        return eigene | ({str(b) for b in self.einzelfaelle[GRUPPE]} if self.einzelfaelle is not None else set())


def lernbar(klassen: pd.Series, gruppen: pd.Series) -> list[str]:
    """Klassen mit Fenstern an mindestens zwei Bohrungen: nur sie kann ein Modell im leave-one-borehole-out je treffen
    (liegt eine Klasse an einer einzigen Bohrung, fehlt sie im Lernteil genau dann, wenn sie geprueft wird)."""
    k = klassen.map(_text)
    n = gruppen.astype(str).groupby(k).nunique()
    return sorted(str(x) for x in n.index[n >= 2])


def alle_bohrungen(fenster: pd.DataFrame) -> pd.DataFrame:
    """Jede Bohrung einmal mit Station und beobachteter Einheit an ihrer Ortsbrust, auch die ohne gueltiges Fenster:
    der Laengsschnitt ist aus allen gezeichnet."""
    spalten = [GRUPPE, "station", KLASSE]
    return fenster[spalten].drop_duplicates(GRUPPE).reset_index(drop=True)


def referenz(fenster: pd.DataFrame, w: Woerterbuch | None = None, *, halbbreite: float = HALBBREITE,
             merkmale: list[str] | str | None = None, herkunft: dict | None = None,
             ohne_ungepruefte: bool = False, nur_lernbare: bool = True) -> Referenz:
    """Referenztabelle aus den Bohrungsfenstern einer Halbbreite: nur Fenster ohne Ausschluss (Anlaufphase,
    Schichtgrenze, Versatz, zu wenige Ringe, so wie GroundTunnel sie begruendet). herkunft: herkunft.json von
    GroundModel (Pruefstand je Bohrung); ungepruefte Bohrungen bleiben drin und sind markiert, ausser ohne_ungepruefte.

    nur_lernbare: die Tabelle haelt nur Klassen an ≥ 2 Bohrungen; die Fenster der uebrigen Klassen stehen in
    ``einzelfaelle`` und werden einzeln berichtet, nicht gemittelt. Sonst bewegte ein einziges Fenster die balanced
    accuracy um 1/k, ohne dass ein Modell es treffen koennte. Gibt es keine zwei lernbaren Klassen, bleibt alles
    zusammen (es gaebe nichts zu bewerten) und der Hinweis nennt es."""
    w = w or standard()
    d = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)].copy()
    if d.empty:
        raise LeckageFehler(f"kein Bohrungsfenster mit der Halbbreite ±{halbbreite:g} m")
    grund = d["ausschluss"].map(_text) if "ausschluss" in d.columns else pd.Series([None] * len(d), index=d.index)
    ausgeschlossen = [{"fenster_id": str(f), "grund": g} for f, g in zip(d["fenster_id"], grund) if isinstance(g, str)]
    d = d[[not isinstance(g, str) for g in grund]].copy()
    ungeprueft: list[str] = []
    if herkunft and herkunft.get("bohrungen"):
        status = {k: bool(v.get("geprueft")) for k, v in herkunft["bohrungen"].items()}
        d["bohrung_geprueft"] = ["ja" if status.get(str(b)) else "nein" if str(b) in status else "unbekannt"
                                 for b in d[GRUPPE]]
        ungeprueft = sorted(str(b) for b in d[GRUPPE] if status.get(str(b)) is False)
        if ohne_ungepruefte:
            for b in ungeprueft:
                ausgeschlossen.append({"fenster_id": str(d.loc[d[GRUPPE] == b, "fenster_id"].iloc[0]),
                                       "grund": "Bohrung in GroundModel ungeprüft"})
            d = d[d["bohrung_geprueft"] != "nein"]
    if d.empty:
        raise LeckageFehler("kein gültiges Bohrungsfenster")
    einzelfaelle, einzel_hinweis = None, None
    if nur_lernbare:
        gut = lernbar(d[KLASSE], d[GRUPPE])
        einzeln = ~d[KLASSE].map(_text).isin(gut) & d[KLASSE].map(_text).notna()
        if einzeln.any():
            namen = ", ".join(sorted({str(k) for k in d.loc[einzeln, KLASSE]}))
            if len(gut) >= 2:
                einzelfaelle = d[einzeln].reset_index(drop=True)
                d = d[~einzeln]
                einzel_hinweis = (f"{int(einzeln.sum())} Fenster einer Klasse an nur einer Bohrung ({namen}): einzeln "
                                  "berichtet, nicht in der Bewertung")
            else:
                einzel_hinweis = (f"weniger als zwei Klassen an ≥ 2 Bohrungen ({namen} nur an einer): die Bewertung "
                                  "sagt nichts über den Boden aus")
    r = rollen(d, "bohrungsfenster", w, klasse=KLASSE, merkmale=merkmale)
    t = zu_orange(d, r, "bohrungsfenster", w, name=f"Referenz ±{halbbreite:g} m")
    hinweise = list(r.hinweise) + ([einzel_hinweis] if einzel_hinweis else [])
    if ungeprueft and not ohne_ungepruefte:
        hinweise.append(f"{len(ungeprueft)} Bohrungen in GroundModel ungeprüft (Meta bohrung_geprueft): "
                        + ", ".join(ungeprueft))
    alle = alle_bohrungen(fenster)
    # reist mit der Tabelle durch Orange (Table.attributes): die Bewertung braucht alle Bohrungen fuer die Baseline
    t.attributes["groundml_bohrungen"] = alle.to_dict("records")
    return Referenz(t, ausgeschlossen, ungeprueft, hinweise, alle, einzelfaelle)


def einzel_tabelle(ref: Referenz, w: Woerterbuch | None = None) -> Table | None:
    """Die Einzelfaelle mit den Merkmalen und Klassenwerten der Referenz, ohne Klasse (ihre ist dort keine)."""
    if ref.einzelfaelle is None:
        return None
    w = w or standard()
    d = ref.einzelfaelle.drop(columns=[KLASSE])
    r = rollen(d, "bohrungsfenster", w, merkmale=[a.name for a in ref.tabelle.domain.attributes])
    return zu_orange(d, r, "bohrungsfenster", w, klassenwerte=list(ref.tabelle.domain.class_var.values),
                     name="Einzelfälle")


def ringe(ringtabelle: pd.DataFrame, ref: Table, w: Woerterbuch | None = None) -> Table:
    """Ringe mit denselben Merkmalen und Klassenwerten wie die Referenz, ohne Klasse (der unsichere Teil). Die Einheit
    des Laengsschnitts (ortsbrust_einheit, im Ring eine Prognose) bleibt Meta und heisst dort laengsschnitt_einheit."""
    w = w or standard()
    merkmale = [a.name for a in ref.domain.attributes]
    fehlt = [m for m in merkmale if m not in ringtabelle.columns]
    if fehlt:
        raise LeckageFehler(f"Merkmale fehlen in der Ringtabelle: {', '.join(fehlt)}")
    d = ringtabelle.rename(columns={KLASSE: BASELINE}) if KLASSE in ringtabelle.columns else ringtabelle.copy()
    r = rollen(d, "ringtabelle", w, merkmale=merkmale)
    return zu_orange(d, r, "ringtabelle", w, klassenwerte=list(ref.domain.class_var.values), name="Ringe")


def ringe_in_fenstern(ringtabelle: pd.DataFrame, fenster: pd.DataFrame, ref: Table,
                      w: Woerterbuch | None = None, *, halbbreite: float = HALBBREITE) -> Table:
    """Die Ringe innerhalb der gueltigen Fenster, je mit der beobachteten Klasse ihres Fensters und der Bohrung als
    Gruppe: zeigt, wie zufaellige Ring-Splits das Ergebnis schoenen (H09), weil Nachbarringe in Lernen und Test landen."""
    w = w or standard()
    gruppe = ref.domain[GRUPPE]
    gueltige = {gruppe.values[int(g)] for g in ref.get_column(GRUPPE) if not np.isnan(g)}
    f = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)
                & fenster[GRUPPE].astype(str).isin(gueltige)]
    zeilen = []
    for _, z in f.iterrows():
        nummern = {int(x) for x in str(z.get("ringe") or "").replace(";", ",").split(",") if x.strip().isdigit()}
        teil = ringtabelle[ringtabelle["ring"].isin(nummern)]
        if "anlaufphase" in teil.columns:
            teil = teil[teil["anlaufphase"].astype(str) != "ja"]
        teil = teil[[a.name for a in ref.domain.attributes]].copy()
        teil[KLASSE] = z[KLASSE]
        teil[GRUPPE] = z[GRUPPE]
        zeilen.append(teil)
    d = pd.concat(zeilen, ignore_index=True) if zeilen else pd.DataFrame()
    r = Rollen([a.name for a in ref.domain.attributes], KLASSE, [GRUPPE])
    return zu_orange(d, r, "bohrungsfenster", w, klassenwerte=list(ref.domain.class_var.values),
                     name="Ringe in den Fenstern")
