"""Erwartungsband je Klasse und Abweichungspruefung (M5, docs/02 §6; Vault: Procedure Plan Phase 8 Schritte 3–4,
D8.1–D8.3, H10, F09 §9.4, F10, F13 §13.4, F14; Attribution of Deviations; Decision Log 2026-11-06).

- **Band** (D8.1 A): P10–P90 einer Antwort je Klasse aus den Ringen der gueltigen Referenzfenster (der sichere Teil);
  Ringe, nicht Fenstermediane, weil gegen Ringe geprueft wird. **Konformer Ausgleich** (D8.1 C): die Abdeckung wird je
  Bohrung gemessen (Band aus den anderen Bohrungen) und das Band um das konforme Quantil der Abweichungen erweitert
  oder verengt, damit 80 % gilt (Vault L01 Teil C: ein nominales 80-%-Band deckte spaeter viel weniger).
- **Unter dem vorhergesagten Boden**: ein Ring wird gegen das Band der Klasse geprueft, die der Laengsschnitt dort
  vorhersagt (RQ3: vorhergesagt gegen angetroffen). Hat diese Klasse kein Band, ist der Ring nicht pruefbar.
- **Normalisiert** (F09 §9.4, D5.1 C): dieselbe Antwort nach Abzug der Sollwerte (Antwort ~ Klasse + Sollwerte auf den
  Fensterringen); berichtet neben dem rohen Band, nie statt seiner (Bediener reagieren auf den Boden, F09 Vorbehalt).
- **Pruefung** (D8.2, D8.3, vier Klassen nach dem Decision Log 2026-11-06): zusammenhaengende Ringe ausserhalb des
  Bands bilden einen Lauf; Belege im Fenster ±2 Ringe um einen Ring des Laufs (D8.2 B), in der Reihenfolge Maschine
  (Wartung, Werkzeugwechsel) → Betrieb (Anlaufphase, Stufe in einem Sollwert, Stillstand mit Wiederanlauf) → ohne Beleg:
  nicht pruefbar, wenn Berichte fehlen, sonst ab k Ringen "unerklaert – vereinbar mit einer moeglichen geologischen
  Abweichung" (D8.3 A, k = 3, Empfindlichkeit 2/3/5). Eine unerklaerte Abweichung beweist keine geologische Ursache.
- Eine Stufe im Sollwert erklaert einen Lauf nur, wenn der geschaetzte Beitrag der Sollwerte (Steigung aus F09 mal
  Abstand vom ueblichen Sollwert der Klasse in den Fenstern) in die Richtung der Ueberschreitung zeigt und mindestens
  die Haelfte von ihr deckt: der Bediener stellt den Stuetzdruck nach dem Laengsschnitt ein, eine Stufe an einer Grenze
  des Laengsschnitts darf eine geologische Abweichung nicht wegerklaeren (Procedure Plan §2.4 Punkt 5, L01 Teil B).
- Aus den Schichtberichten nur Ring, Zeit und Taetigkeit; Schicht, Namen und Freitext nie (DSGVO, § 87 BetrVG).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from . import tabellen as tb

QUANTILE = (0.1, 0.9)
SOLL = 0.8                                      # Abdeckung des Bands (P10–P90)
K = 3                                           # D8.3 A, auf P00 gewaehlt
K_EMPFINDLICHKEIT = (2, 3, 5)
FENSTER_RINGE = 2                               # D8.2 B: derselbe Ring ±2 Ringe
STUFE_SIGMA = 4.0                               # Stufe eines Sollwerts: |Δ| > 4 robuste σ der Ring-zu-Ring-Differenzen
STUFE_ANTEIL = 0.05                             # sonst konstanter Sollwert (robuste σ = 0): Stufe ab 5 % Änderung (ML32)
ERWARTET = round(1 - SOLL, 10)                  # so viele Ringe lässt das Band ohne jede Abweichung außerhalb
MIN_RINGE, MIN_BOHRUNGEN = 5, 2                 # kleinstes Band einer Klasse
SOLLWERTE = ("stuetzdruck_median", "schneidraddrehzahl_median")
ANTWORT = "se_rot_median"                       # Standard: spezifische Energie (D5, H02)
MASCHINE = {"wartung": "Wartung", "werkzeugwechsel": "Werkzeugwechsel"}
EREIGNIS_BETRIEB = ("logistik", "betrieb", "sicherheit")      # Meldungen, nach denen der Wiederanlauf den Wert treibt
EREIGNIS_SPALTEN = ("ring_von", "ring_bis", "ereignis_klasse", "ereignis_code", "dauer", "zeit_von")
BETRIEB = {"stillstand": "Stillstand (Wiederanlauf)"}
BERICHT_SPALTEN = ("ring_von", "ring_bis", "taetigkeit", "dauer", "datum", "zeit_von", "zeit_bis",
                   "werkzeugwechsel_anzahl")
KLASSEN = {
    "maschine": "erklärt: Maschine",
    "betrieb": "erklärt: Betrieb",
    "geologie_moeglich": "unerklärt – vereinbar mit einer möglichen geologischen Abweichung",
    "unerklaert_kurz": "unerklärt, kürzer als k Ringe (nicht gedeutet)",
    "nicht_pruefbar": "nicht prüfbar (Datenlücke)",
}


def ringe_in_fenstern(ringtab: pd.DataFrame, fenster: pd.DataFrame, gueltige: set[str],
                      halbbreite: float) -> pd.DataFrame:
    """Die Ringe der gueltigen Referenzfenster mit der beobachteten Klasse und der Bohrung ihres Fensters, ohne
    Anlaufphase (der sichere Teil, Ring fuer Ring)."""
    f = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)
                & fenster[tb.GRUPPE].astype(str).isin(gueltige)]
    teile = []
    for _, z in f.iterrows():
        nummern = {int(x) for x in str(z.get("ringe") or "").replace(";", ",").split(",") if x.strip().isdigit()}
        teil = ringtab[ringtab["ring"].isin(nummern)].copy()
        if "anlaufphase" in teil.columns:
            teil = teil[teil["anlaufphase"].astype(str) != "ja"]
        teil["_klasse"] = str(z[tb.KLASSE])
        teil["_bohrung"] = str(z[tb.GRUPPE])
        teile.append(teil)
    return pd.concat(teile, ignore_index=True) if teile else pd.DataFrame()


def _quantile(werte: np.ndarray) -> tuple[float, float]:
    return float(np.quantile(werte, QUANTILE[0])), float(np.quantile(werte, QUANTILE[1]))


def _konformes_q(scores: np.ndarray, soll: float = SOLL) -> float:
    """Konformes Quantil der Abweichungen vom Band (CQR, Romano et al. 2019): Rang ceil((n+1)·soll)."""
    n = len(scores)
    if n == 0:
        return math.nan
    rang = math.ceil((n + 1) * soll)
    return float(np.sort(scores)[rang - 1]) if rang <= n else math.inf


def baender(ref: pd.DataFrame, groesse: str) -> dict:
    """Band je Klasse (P10–P90) und sein konformer Ausgleich; Abdeckung je Bohrung gemessen (D8.1 A + C)."""
    out = {}
    if ref.empty or groesse not in ref.columns:
        return out
    for klasse, teil in ref.groupby("_klasse"):
        y = pd.to_numeric(teil[groesse], errors="coerce").to_numpy()
        ok = np.isfinite(y)
        y, bohr = y[ok], teil["_bohrung"].to_numpy()[ok]
        if len(y) < MIN_RINGE or len(np.unique(bohr)) < MIN_BOHRUNGEN:
            out[klasse] = {"band": False, "ringe": int(len(y)), "bohrungen": int(len(np.unique(bohr))),
                           "grund": f"zu wenig Referenz (≥ {MIN_RINGE} Ringe an ≥ {MIN_BOHRUNGEN} Bohrungen)"}
            continue
        lo, hi = _quantile(y)
        # Abdeckung je Bohrung: Band aus den anderen Bohrungen derselben Klasse
        scores, getroffen, je_bohrung = [], [], {}
        for b in np.unique(bohr):
            rest, eigen = y[bohr != b], y[bohr == b]
            if len(rest) < MIN_RINGE or len(np.unique(bohr[bohr != b])) < 1:
                continue
            l, h = _quantile(rest)
            s = np.maximum(l - eigen, eigen - h)
            scores.append((b, s))
            je_bohrung[str(b)] = float(np.mean(s <= 0))
            getroffen.extend(list(s <= 0))
        alle_scores = np.concatenate([s for _, s in scores]) if scores else np.array([])
        q = _konformes_q(alle_scores)
        # Abdeckung des konformen Bands je Bohrung: q ohne die eigene Bohrung
        konf = []
        for b, s in scores:
            q_ohne = _konformes_q(np.concatenate([x for c, x in scores if c != b])) if len(scores) > 1 else q
            konf.extend(list(s <= q_ohne))
        out[klasse] = {"band": True, "ringe": int(len(y)), "bohrungen": int(len(np.unique(bohr))),
                       "p10": lo, "p90": hi, "median": float(np.median(y)),
                       "q_konform": q if np.isfinite(q) else None,
                       "lo": lo - q if np.isfinite(q) else lo, "hi": hi + q if np.isfinite(q) else hi,
                       "abdeckung_nominal": float(np.mean(getroffen)) if getroffen else None,
                       "abdeckung_konform": float(np.mean(konf)) if konf else None,
                       "abdeckung_je_bohrung": je_bohrung}
    return out


def normalisieren(ref: pd.DataFrame, ringe: pd.DataFrame, groesse: str, klassen_ring: pd.Series,
                  sollwerte=SOLLWERTE) -> dict | None:
    """F09 §9.4: Antwort ~ Klasse (feste Effekte) + Sollwerte auf den Fensterringen; Residuen-Band je Klasse und das
    Residuum jedes Rings unter der Klasse des Laengsschnitts. None ohne Sollwert in den Daten."""
    soll = [s for s in sollwerte if s in ref.columns and s in ringe.columns
            and pd.to_numeric(ref[s], errors="coerce").notna().sum() >= 5
            and float(pd.to_numeric(ref[s], errors="coerce").std()) > 0]
    if not soll or ref.empty:
        return None
    d = ref[[groesse, "_klasse", "_bohrung", *soll]].copy()
    for c in (groesse, *soll):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna()
    klassen = sorted(d["_klasse"].unique())
    mittel = {s: float(d[s].mean()) for s in soll}
    def matrix(df, kl):
        X = [np.asarray(kl == k, dtype=float) for k in klassen]
        X += [pd.to_numeric(df[s], errors="coerce").to_numpy() - mittel[s] for s in soll]
        return np.column_stack(X)
    X = matrix(d, d["_klasse"].to_numpy())
    beta, *_ = np.linalg.lstsq(X, d[groesse].to_numpy(), rcond=None)
    ueblich = {k: {s: float(d.loc[d["_klasse"] == k, s].median()) for s in soll} for k in klassen}
    rest = d[groesse].to_numpy() - X @ beta
    band = {}
    for k in klassen:
        r = rest[d["_klasse"].to_numpy() == k]
        if len(r) >= MIN_RINGE and d.loc[d["_klasse"] == k, "_bohrung"].nunique() >= MIN_BOHRUNGEN:   # wie das rohe Band
            band[k] = _quantile(r)
    kl = klassen_ring.astype(str).to_numpy()
    Xr = matrix(ringe, kl)
    yr = pd.to_numeric(ringe[groesse], errors="coerce").to_numpy()
    res_ring = np.where(np.isin(kl, klassen), yr - Xr @ beta, np.nan)   # ohne Klasse in der Referenz kein Erwartungswert
    innen = np.array([(band[k][0] <= e <= band[k][1]) if k in band and np.isfinite(e) else np.nan
                      for k, e in zip(kl, res_ring)], dtype=float)
    steigung = dict(zip(soll, beta[len(klassen):]))
    beitrag = np.array([sum(steigung[s] * (float(x) - ueblich[k][s]) for s, x in zip(soll, werte))
                        if k in ueblich else np.nan
                        for k, werte in zip(kl, zip(*[pd.to_numeric(ringe[s], errors="coerce").to_numpy()
                                                       for s in soll]))])
    return {"sollwerte": soll, "steigung": {s: float(b) for s, b in steigung.items()},
            "ueblich": ueblich, "band": {k: {"lo": float(v[0]), "hi": float(v[1])} for k, v in band.items()},
            "residuum": res_ring, "innen": innen, "beitrag": beitrag}


def sollwert_spalten(df: pd.DataFrame, w=None) -> list[str]:
    """Kovariaten des normierten Bands (F09, H06): SOLLWERTE und jede weitere Ringspalte `<id>_median` einer Groesse mit
    der Rolle sollwert (Istwerte der Steuergroessen und die Vorgaben `*_soll`), soweit in der Tabelle."""
    from .woerterbuch import standard
    w = w or standard()
    out = [s for s in SOLLWERTE if s in df.columns]
    for c in df.columns:
        g, zusatz, _ = w.spalte(c)
        if c not in out and g is not None and g.rolle == "sollwert" and zusatz == "median" \
                and pd.api.types.is_numeric_dtype(df[c]):
            out.append(c)
    return out


def ereignisse(df: pd.DataFrame | None) -> pd.DataFrame | None:
    """Ereignisse der Maschine aus dem Paket (GT34 von GroundTunnel): Ring, Klasse, Code; nie Text."""
    if df is None or df.empty or not {"ring_von", "ereignis_klasse"} <= set(df.columns):
        return None
    d = df[[c for c in EREIGNIS_SPALTEN if c in df.columns]].copy()
    d["ring_von"] = pd.to_numeric(d["ring_von"], errors="coerce")
    d["ring_bis"] = pd.to_numeric(d.get("ring_bis", d["ring_von"]), errors="coerce").fillna(d["ring_von"])
    d["ereignis_klasse"] = d["ereignis_klasse"].astype(str).str.strip().str.lower()
    return d.dropna(subset=["ring_von"])


def _ereignis_beleg(ev, a: int, b: int, klassen: tuple[str, ...]) -> str | None:
    if ev is None:
        return None
    z = ev[(ev["ring_bis"] >= a) & (ev["ring_von"] <= b) & ev["ereignis_klasse"].isin(klassen)]
    if not len(z):
        return None
    e = z.iloc[0]
    code = f" {e['ereignis_code']}" if "ereignis_code" in z and pd.notna(e.get("ereignis_code")) else ""
    r0, r1 = int(e["ring_von"]), int(e["ring_bis"])
    mehr = f" und {len(z) - 1} weitere" if len(z) > 1 else ""
    return (f"Meldung{code} ({e['ereignis_klasse']}) an Ring {r0}" + (f"–{r1}" if r1 != r0 else "") + mehr
            + " (±2 Ringe)")


def stufen(ringe: pd.DataFrame, sollwerte=SOLLWERTE, sigma: float = STUFE_SIGMA) -> list[dict]:
    """Stufen in einem Sollwert von Ring zu Ring: Belege fuer den Betrieb. Regel: |Δ| > sigma robuste σ der Differenzen.
    Steht ein Sollwert in den meisten Ringen still, ist die robuste σ null und sagt nichts: dann
    zaehlt eine Aenderung von mehr als 5 % des vorigen Werts (ML32). Vorher fand die Regel dort nie eine Stufe."""
    out = []
    r = ringe.sort_values("ring")
    for s in sollwerte:
        if s not in r.columns:
            continue
        x = pd.to_numeric(r[s], errors="coerce").to_numpy()
        d = np.diff(x)
        ok = np.isfinite(d)
        if ok.sum() < 10:
            continue
        mad = float(np.median(np.abs(d[ok] - np.median(d[ok])))) * 1.4826
        with np.errstate(invalid="ignore"):
            konstant = mad <= 1e-9 * float(np.nanmedian(np.abs(x)))              # auch Rundungsreste der Mediane
            stufe = np.abs(d) > (STUFE_ANTEIL * np.abs(x[:-1]) if konstant else sigma * mad)
        for i in np.flatnonzero(ok & stufe):
            out.append({"ring": int(r["ring"].iloc[i + 1]), "sollwert": s, "vorher": float(x[i]),
                        "nachher": float(x[i + 1])})
    return out


def berichte(df: pd.DataFrame | None) -> pd.DataFrame | None:
    """Schichtberichte, reduziert auf Ring, Zeit und Taetigkeit (nie Schicht, Namen oder Freitext)."""
    if df is None or df.empty or not {"ring_von", "taetigkeit"} <= set(df.columns):
        return None
    d = df[[c for c in BERICHT_SPALTEN if c in df.columns]].copy()
    d["ring_von"] = pd.to_numeric(d["ring_von"], errors="coerce")
    d["ring_bis"] = pd.to_numeric(d.get("ring_bis", d["ring_von"]), errors="coerce").fillna(d["ring_von"])
    d["taetigkeit"] = d["taetigkeit"].astype(str).str.strip().str.lower()
    return d.dropna(subset=["ring_von"])


def laeufe(ringnummern: np.ndarray, flag: np.ndarray) -> list[tuple[int, int]]:
    """Zusammenhaengende Ringe ausserhalb des Bands: (erster, letzter) Ring."""
    out, start, vorher = [], None, None
    for r, f in sorted(zip(ringnummern.tolist(), flag.tolist())):
        if f and start is not None and r == vorher + 1:
            vorher = r
            continue
        if start is not None:
            out.append((start, vorher))
            start = None
        if f:
            start = vorher = r
    if start is not None:
        out.append((start, vorher))
    return out


def nach_klasse(nummern: np.ndarray, klassen: np.ndarray, hat_band: np.ndarray, aussen: np.ndarray, band: dict,
                anlauf: np.ndarray) -> dict:
    """Erste Frage vor jeder Ursache (ML32, Decision Log 2026-12-22): Liegt in einer Klasse mehr ausserhalb, als das Band
    ohne jede Abweichung ausserhalb laesst (20 %)? Je Klasse, weil der Anteil ueber alle Klassen eine auffaellige
    verdeckt. ``ueber`` ist nur dieser Vergleich, kein Test: Nachbarringe haengen zusammen, darum stehen die Laeufe
    dabei, und die Zahl der Bohrungen, auf denen das Band ruht. Die Anlaufphase zaehlt getrennt: Das Band entsteht ohne
    sie, die 20 % gelten dort nicht. Klassen ohne Band werden genannt, nicht verglichen."""
    zeilen, gilt = [], hat_band & ~anlauf
    for c in sorted(set(klassen[gilt].tolist())):
        m = gilt & (klassen == c)
        n, a = int(m.sum()), int((aussen & m).sum())
        zeilen.append({"klasse": c, "ringe": n, "ausserhalb": a, "anteil": a / n, "ueber": bool(a / n > ERWARTET),
                       "laeufe": len(laeufe(nummern[m], aussen[m])), "bohrungen": band[c].get("bohrungen")})
    ohne = {c: int(((klassen == c) & ~hat_band).sum()) for c in sorted(set(klassen[~hat_band].tolist()))}
    return {"erwartet": ERWARTET, "klassen": zeilen, "ueber": [z["klasse"] for z in zeilen if z["ueber"]],
            "anlaufphase": {"ringe": int((hat_band & anlauf).sum()), "ausserhalb": int((aussen & anlauf).sum())},
            "ohne_band": ohne}


def markov(flag: np.ndarray) -> dict:
    """F14: Beharrung P_ii des Zustands 'ausserhalb' und mittlere Lauflaenge 1/(1 − P_ii)."""
    f = np.asarray(flag, dtype=bool)
    if len(f) < 2 or not f[:-1].any():
        return {"p_ausserhalb_bleibt": None, "mittlere_lauflaenge": None}
    p = float(np.mean(f[1:][f[:-1]]))
    return {"p_ausserhalb_bleibt": p, "mittlere_lauflaenge": (1.0 / (1.0 - p)) if p < 1 else None}


def _beleg(von: int, bis: int, berichte_df, stufen_liste, anlauf: set[int], erklaert_soll: dict[int, float],
           grenzen: tuple[int, int], ereignisse_df=None) -> tuple[str | None, str]:
    """Erster Beleg in der Pruefreihenfolge im Fenster ±2 Ringe um den Lauf: (klasse, begruendung). Reihenfolge:
    Maschine (Schichtberichte, dann Meldungen der Klasse maschine), Anlaufphase, Stufe eines Sollwerts, Betrieb
    (Schichtberichte, dann Meldungen der Klassen logistik, betrieb, sicherheit)."""
    a, b = max(von - FENSTER_RINGE, grenzen[0]), min(bis + FENSTER_RINGE, grenzen[1])
    if berichte_df is not None:
        treffer = berichte_df[(berichte_df["ring_bis"] >= a) & (berichte_df["ring_von"] <= b)]
        for t, text in MASCHINE.items():
            z = treffer[treffer["taetigkeit"] == t]
            if len(z):
                r0, r1 = int(z["ring_von"].iloc[0]), int(z["ring_bis"].iloc[0])
                return "maschine", f"{text} an Ring {r0}" + (f"–{r1}" if r1 != r0 else "") + " (±2 Ringe)"
    text = _ereignis_beleg(ereignisse_df, a, b, ("maschine",))
    if text:
        return "maschine", text
    lauf = set(range(von, bis + 1))
    if lauf & anlauf:
        return "betrieb", "Anlaufphase des Vortriebs (H08)"
    for s in stufen_liste:
        if a <= s["ring"] <= b:
            name = s["sollwert"].replace("_median", "").replace("stuetzdruck", "Stützdruck").replace(
                "schneidraddrehzahl", "Schneidraddrehzahl")
            deckt = [erklaert_soll[n] for n in range(von, bis + 1) if np.isfinite(erklaert_soll.get(n, np.nan))]
            if erklaert_soll and (not deckt or np.mean(deckt) < 0.5):
                continue                    # der Sollwert erklaert die Ueberschreitung nicht (F09)
            zusatz = ("; der Sollwert deckt die Überschreitung (F09)" if erklaert_soll
                      else "; ohne Schätzung des Sollwert-Beitrags")
            return "betrieb", f"Stufe im {name} an Ring {s['ring']}: {s['vorher']:.2f} → {s['nachher']:.2f}{zusatz}"
    if berichte_df is not None:
        treffer = berichte_df[(berichte_df["ring_bis"] >= a) & (berichte_df["ring_von"] <= b)]
        for t, text in BETRIEB.items():
            z = treffer[treffer["taetigkeit"] == t]
            if len(z):
                return "betrieb", f"{text} an Ring {int(z['ring_von'].iloc[0])} (±2 Ringe)"
    text = _ereignis_beleg(ereignisse_df, a, b, EREIGNIS_BETRIEB)
    if text:
        return "betrieb", text
    return None, ""


def _abgedeckt(von: int, bis: int, berichte_df, grenzen: tuple[int, int]) -> tuple[bool, list[int]]:
    """Sind alle Ringe des Fensters von Berichten abgedeckt? (sonst: 'nicht erklaert' kann 'nicht aufgezeichnet' sein)"""
    if berichte_df is None:
        return False, list(range(von, bis + 1))
    fehlt = [r for r in range(max(von - FENSTER_RINGE, grenzen[0]), min(bis + FENSTER_RINGE, grenzen[1]) + 1)
             if not ((berichte_df["ring_von"] <= r) & (berichte_df["ring_bis"] >= r)).any()]
    return not fehlt, fehlt


def pruefen(ringe: pd.DataFrame, band: dict, groesse: str, klasse_ring: pd.Series, *, berichte_df=None,
            k: int = K, sollwert_beitrag: np.ndarray | None = None, ereignisse_df=None,
            sollwerte=SOLLWERTE) -> dict:
    """Jeden Ring gegen das (konforme) Band der Klasse des Laengsschnitts pruefen, Laeufe bilden und jeden Lauf nach
    der Pruefreihenfolge einordnen. Gibt Spalten je Ring und die Zusammenfassung (H10) zurueck."""
    r = ringe.reset_index(drop=True)
    nummern = r["ring"].to_numpy().astype(int)
    y = pd.to_numeric(r[groesse], errors="coerce").to_numpy()
    kl = klasse_ring.astype(str).to_numpy()
    lo = np.array([band[c]["lo"] if c in band and band[c].get("band") else np.nan for c in kl])
    hi = np.array([band[c]["hi"] if c in band and band[c].get("band") else np.nan for c in kl])
    hat_band = np.isfinite(lo) & np.isfinite(y)
    aussen = hat_band & ((y < lo) | (y > hi))
    richtung = np.where(~aussen, "", np.where(y > hi, "über", "unter"))
    anlauf = set(nummern[r["anlaufphase"].astype(str).to_numpy() == "ja"]) if "anlaufphase" in r.columns else set()
    st = stufen(r, sollwerte)
    grenzen = (int(nummern.min()), int(nummern.max())) if len(nummern) else (0, 0)
    # deckt der Beitrag der Sollwerte die Ueberschreitung (Richtung und mindestens die Haelfte)?
    ueber = np.where(y > hi, y - hi, np.where(y < lo, y - lo, 0.0))
    erklaert_soll = {}
    if sollwert_beitrag is not None:
        for n, u, c in zip(nummern, ueber, sollwert_beitrag):
            if u != 0 and np.isfinite(c):
                erklaert_soll[int(n)] = float(np.sign(c) == np.sign(u) and abs(c) >= 0.5 * abs(u))
    klasse = np.array([""] * len(r), dtype=object)
    grund = np.array([""] * len(r), dtype=object)
    lauf_id = np.full(len(r), -1)
    lauf_liste = []
    index = {n: i for i, n in enumerate(nummern)}
    for j, (von, bis) in enumerate(laeufe(nummern, aussen)):
        c, text = _beleg(von, bis, berichte_df, st, anlauf, erklaert_soll, grenzen, ereignisse_df)
        abgedeckt, fehlt = _abgedeckt(von, bis, berichte_df, grenzen)
        if c is None:
            if not abgedeckt:
                c = "nicht_pruefbar"
                text = ("keine Schichtberichte im Paket: Maschine und Betrieb nicht prüfbar" if berichte_df is None
                        else f"keine Schichtberichte für Ring {fehlt[0]}–{fehlt[-1]}")
            elif bis - von + 1 >= k:
                c = "geologie_moeglich"
                text = f"{bis - von + 1} Ringe in Folge ohne Beleg in Maschinen- und Betriebsberichten"
            else:
                c = "unerklaert_kurz"
                text = f"{bis - von + 1} Ring(e) ohne Beleg, kürzer als k = {k}"
        elif not abgedeckt and c == "betrieb":
            text += "; Maschinenberichte fehlen für einen Teil des Fensters"
        lauf_liste.append({"lauf": j, "von": von, "bis": bis, "ringe": bis - von + 1, "klasse": c, "grund": text,
                           "richtung": str(richtung[index[von]])})
        for n in range(von, bis + 1):
            if n in index:
                klasse[index[n]], grund[index[n]], lauf_id[index[n]] = c, text, j
    zaehl = {c: int(sum(l["ringe"] for l in lauf_liste if l["klasse"] == c)) for c in KLASSEN}
    gesamt = int(aussen.sum())
    erklaert = zaehl["maschine"] + zaehl["betrieb"]
    # Empfindlichkeit von k: nur die Grenze geologie_moeglich / unerklaert_kurz verschiebt sich
    empf = {}
    for kk in K_EMPFINDLICHKEIT:
        empf[str(kk)] = int(sum(l["ringe"] for l in lauf_liste
                                if l["klasse"] in ("geologie_moeglich", "unerklaert_kurz") and l["ringe"] >= kk))
    abdeckung = None
    if berichte_df is not None:
        abdeckung = float(np.mean([((berichte_df["ring_von"] <= n) & (berichte_df["ring_bis"] >= n)).any()
                                   for n in nummern]))
    return {
        "spalten": {"band_wert": y, "band_lo": lo, "band_hi": hi,
                    "band_flag": np.where(~hat_band, "kein Band", np.where(aussen, "ja", "nein")),
                    "band_richtung": richtung, "abweichung": klasse, "abweichung_grund": grund, "lauf": lauf_id},
        "zusammenfassung": {
            "groesse": groesse, "k": k, "fenster_ringe": FENSTER_RINGE, "ringe": int(len(r)),
            "ringe_mit_band": int(hat_band.sum()), "ausserhalb": gesamt,
            "anteil_ausserhalb": float(gesamt / hat_band.sum()) if hat_band.sum() else None,
            "nach_klasse": nach_klasse(nummern, kl, hat_band, aussen, band, np.isin(nummern, list(anlauf))),
            "je_klasse": zaehl,
            "h10_anteil_erklaert": float(erklaert / gesamt) if gesamt else None,
            "geologie_moeglich_je_k": empf,
            "berichte": berichte_df is not None, "abdeckung_berichte": abdeckung,
            "stufen": st, "markov": markov(aussen[np.argsort(nummern)]),
        },
        "laeufe": lauf_liste,
    }
