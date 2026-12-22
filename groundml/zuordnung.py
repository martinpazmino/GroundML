"""Zuordnung der Einheiten des Laengsschnitts zu den Klassen der Bohrungen (ML30, docs/02 §6; Vault: Decision Log
2026-12-22).

Laengsschnitt und Bohrungen benennen denselben Boden oft verschieden ("Mittelsand, kiesig" gegen "Sand"). Ohne
Zuordnung findet kein Ring unter so einer Einheit ein Band: geprueft werden dann still nur die gemischten Ringe. Die
Zuordnung ist Projektwissen: sie steht in einer CSV-Datei des Projekts (Spalten ``laengsschnitt;bohrungen``), nie im
Code und nie im Repository (ML7).

Uebersetzt wird vor dem Vergleich mit den Bohrungen: die Anteile der Einheiten einer Klasse an der Ortsbrust werden
addiert, dann gilt die 75-%-Regel neu (zwei Sande mit je 50 % sind danach Sand, nicht "gemischt"). Was nicht in der
Datei steht, behaelt seinen Namen; Einheiten ohne gleichnamige Klasse an den Bohrungen werden genannt. Auswertungen,
die nur die gezeichneten Uebergaenge brauchen (Wechselpunkte, Stillstaende, Haltung des Stuetzdrucks), bleiben bei den
Einheiten des Laengsschnitts.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import pandas as pd

from . import tabellen as tb
from . import zusammensetzung as zs

SPALTEN = ("laengsschnitt", "bohrungen")
GEMISCHT = "gemischt"


class ZuordnungFehler(ValueError):
    """Die Datei der Zuordnung ist nicht eindeutig oder nicht lesbar."""


def pruefen(zuordnung: dict) -> dict[str, str]:
    z = {str(k).strip(): str(v).strip() for k, v in zuordnung.items()}
    if any(not k or not v for k, v in z.items()):
        raise ZuordnungFehler("Zuordnung: leerer Name einer Einheit oder Klasse")
    if len(z) != len(zuordnung):
        raise ZuordnungFehler("Zuordnung: eine Einheit steht mehrfach darin")
    if GEMISCHT in z or GEMISCHT in z.values():
        raise ZuordnungFehler(f"Zuordnung: '{GEMISCHT}' ist keine Einheit, es folgt aus den Anteilen")
    return z


def lesen(pfad: Path | str) -> dict[str, str]:
    """CSV (UTF-8, Trennzeichen ; oder ,) mit den Spalten laengsschnitt und bohrungen; jede Einheit genau einmal."""
    text = Path(pfad).read_text(encoding="utf-8-sig")
    zeilen = [z for z in text.splitlines() if z.strip()]
    if not zeilen:
        raise ZuordnungFehler(f"Zuordnung {Path(pfad).name}: leer")
    leser = csv.DictReader(zeilen, delimiter=";" if ";" in zeilen[0] else ",")
    if not set(SPALTEN) <= set(leser.fieldnames or []):
        raise ZuordnungFehler(f"Zuordnung {Path(pfad).name}: braucht die Spalten {' und '.join(SPALTEN)}, "
                              f"hat {', '.join(leser.fieldnames or [])}")
    paare = [(str(z[SPALTEN[0]] or "").strip(), str(z[SPALTEN[1]] or "").strip()) for z in leser]
    doppelt = sorted({k for k, _ in paare if sum(k == x for x, _ in paare) > 1})
    if doppelt:
        raise ZuordnungFehler(f"Zuordnung {Path(pfad).name}: mehrfach: {', '.join(doppelt)}")
    return pruefen(dict(paare))


def _klassen(A: np.ndarray, namen: list[str]) -> np.ndarray:
    """75-%-Regel je Ring; None ohne jeden Anteil."""
    out = np.full(len(A), None, dtype=object)
    for i, a in enumerate(A):
        if np.isfinite(a).all():
            j = int(np.argmax(a))
            out[i] = namen[j] if a[j] >= zs.DOMINANZ - 1e-9 else GEMISCHT
    return out


def ringe(ringtab: pd.DataFrame, zuordnung: dict[str, str]) -> pd.DataFrame:
    """Ringtabelle mit den Klassen der Bohrungen: Anteile je Klasse addiert, Einheit nach der 75-%-Regel neu."""
    spalten = zs.anteil_spalten(ringtab)
    out = ringtab.copy()
    alt = [tb._text(e) for e in out[tb.KLASSE]] if tb.KLASSE in out.columns else None
    if spalten:
        zahl = {e: pd.to_numeric(ringtab[c], errors="coerce") for e, c in spalten.items()}
        ziel: dict[str, list[pd.Series]] = {}
        for e, s in zahl.items():
            ziel.setdefault(zuordnung.get(e, e), []).append(s)
        neu = {f"ortsbrust_anteil[{k}]": pd.concat(s, axis=1).sum(axis=1, min_count=1) for k, s in ziel.items()}
        out = out.drop(columns=list(spalten.values())).assign(**neu)
    if alt is not None:
        klasse = np.array([None if e is None else zuordnung.get(e, e) for e in alt], dtype=object)
        if spalten:
            namen = list(ziel)
            aus_anteilen = _klassen(zs._anteile(out, [f"ortsbrust_anteil[{k}]" for k in namen]), namen)
            # nur "gemischt" kann sich durch das Addieren aendern; ein eindeutiger Ring bleibt eindeutig
            klasse = np.where((klasse == GEMISCHT) & (aus_anteilen != None), aus_anteilen, klasse)  # noqa: E711
        out[tb.KLASSE] = klasse
    return out


def fenster(fenstertab: pd.DataFrame, ringtab: pd.DataFrame, zuordnung: dict[str, str]) -> pd.DataFrame:
    """Bohrungsfenster: nur die Einheit des Laengsschnitts an der Bohrung wird uebersetzt (die beobachtete Klasse und
    die Interpolation kommen aus den Bohrungen). War sie "gemischt", entscheidet der Ring, der der Bohrung am
    naechsten liegt, nach dem Addieren der Anteile."""
    if tb.BASELINE not in fenstertab.columns:
        return fenstertab
    out = fenstertab.copy()
    uebersetzt = ringe(ringtab, zuordnung)
    station = next((c for c in ("station_schneidrad", "station_ring") if c in ringtab.columns), None)
    st = pd.to_numeric(ringtab[station], errors="coerce").to_numpy(float) if station else np.full(len(ringtab), np.nan)
    neu = []
    for e, s in zip(out[tb.BASELINE].map(tb._text), pd.to_numeric(out["station"], errors="coerce")):
        if e == GEMISCHT and np.isfinite(s) and np.isfinite(st).any() and tb.KLASSE in uebersetzt.columns:
            e = tb._text(uebersetzt[tb.KLASSE].iloc[int(np.nanargmin(np.abs(st - s)))]) or e
        neu.append(None if e is None else zuordnung.get(e, e))
    out[tb.BASELINE] = neu
    return out


def ohne_klasse(ringtab: pd.DataFrame, fenstertab: pd.DataFrame) -> dict[str, int]:
    """Einheiten des Laengsschnitts, die an keiner Bohrung unter diesem Namen vorkommen, mit der Zahl der Ringe, an
    denen sie vorherrschen: diese Ringe kann das Band nicht pruefen."""
    if tb.KLASSE not in ringtab.columns:
        return {}
    bekannt = {tb._text(k) for k in fenstertab[tb.KLASSE]} | {GEMISCHT, None}
    for e, c in zs.anteil_spalten(fenstertab).items():
        if (pd.to_numeric(fenstertab[c], errors="coerce").fillna(0) > 0).any():
            bekannt.add(e)
    zahl = ringtab[tb.KLASSE].map(tb._text).value_counts()
    return {str(k): int(v) for k, v in zahl.items() if k not in bekannt}


def unbenutzt(ringtab: pd.DataFrame, zuordnung: dict[str, str]) -> list[str]:
    """Eintraege der Zuordnung, die der Laengsschnitt des Pakets nicht kennt (Tippfehler sollen auffallen)."""
    kennt = set(zs.anteil_spalten(ringtab))
    if tb.KLASSE in ringtab.columns:
        kennt |= {tb._text(k) for k in ringtab[tb.KLASSE]}
    return sorted(set(zuordnung) - kennt)
