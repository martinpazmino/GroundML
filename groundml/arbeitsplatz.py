"""Arbeitsplatz der Seite (docs/06): Pakete und Laeufe in einem Ordner dieses Rechners (GROUNDML_ARBEIT).

    <arbeit>/pakete/<id>/inhalt/…            das Paket, wie es kam (ZIP entpackt, Dateien aus ?pkg=, P00)
    <arbeit>/pakete/<id>/meta.json           Name, Quelle, Zeitpunkt
    <arbeit>/laeufe/<id>/einstellungen.json  was gerechnet wurde
    <arbeit>/laeufe/<id>/zustand.json        wartet / laeuft (mit Schritt) / fertig / fehler
    <arbeit>/laeufe/<id>/paket/…             das Paket von GroundML (Vorhersage, Bewertung, Erbe)

Gerechnet wird mit dem Kern (lernen.ausfuehren); ein Lauf laeuft in einem eigenen Faden, einer nach dem anderen, und
meldet seine Schritte. Die Regeln der Methode stehen vor dem Ergebnis fest (docs/02 §5): die Seite waehlt nur aus,
was der Kern anbietet (Halbbreite, Merkmale aus dem Woerterbuch, Lerner, Irrtumsrate, Bootstrap).
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import re
import secrets
import shutil
import threading
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import WURZEL
from . import bewertung as bw
from . import datenlage as dl
from . import lernen
from . import paket as pk
from . import tabellen as tb
from .woerterbuch import Woerterbuch, standard

LOG = logging.getLogger(__name__)
ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
BEISPIEL = "beispielvortrieb"                      # Hauptbeispiel der Ground Family, in allen drei Apps (docs/07)
BEISPIEL_ORDNER = WURZEL / "beispiel" / "paket"
BEISPIEL_NAME = "Beispielvortrieb (Ground Family, synthetisch)"
LERNER = {"lda": "LDA (Schrumpfung)", "lr": "Logistische Regression (L2)", "rf": "Random Forest"}
HALBBREITEN = (2.0, 5.0, 10.0)
ALPHAS = (0.1, 0.2, 0.3)
BOOTSTRAPS = (200, 500, 1000)


def _projekt_im_zip(daten: bytes) -> str | None:
    """Projekt aus dem obersten Manifest eines ZIP, ohne zu entpacken; None, wenn es keines gibt oder es kein JSON ist."""
    try:
        with zipfile.ZipFile(io.BytesIO(daten)) as z:
            namen = sorted((n for n in z.namelist() if n.rsplit("/", 1)[-1] == pk.MANIFEST), key=lambda n: (n.count("/"), n))
            if not namen:
                return None
            m = json.loads(z.read(namen[0]))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    return m.get("project") if isinstance(m, dict) else None


class ArbeitsplatzFehler(ValueError):
    pass


def standard_wurzel() -> Path:
    return Path(os.environ.get("GROUNDML_ARBEIT", "arbeit"))


def max_bytes() -> int:
    return int(float(os.environ.get("GROUNDML_MAX_MB", "200")) * 1024 * 1024)


def _jetzt() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _json_schreiben(pfad: Path, daten) -> None:
    tmp = pfad.with_name(f".{pfad.name}.{secrets.token_hex(4)}")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=1, default=lernen._json_wert) + "\n", encoding="utf-8")
    os.replace(tmp, pfad)


def _zahl(v):
    if v is None:
        return None
    if isinstance(v, (float, np.floating)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, (np.integer,)):
        return int(v)
    return v


def _zeilen(df: pd.DataFrame) -> list[dict]:
    """DataFrame als JSON-taugliche Zeilen (NaN → None)."""
    out = []
    for z in df.to_dict("records"):
        out.append({k: (None if (isinstance(v, float) and not np.isfinite(v)) or v is pd.NA or v is pd.NaT
                        else _zahl(v)) for k, v in z.items()})
    return out


class Arbeitsplatz:
    def __init__(self, wurzel: Path | str, w: Woerterbuch | None = None):
        self.wurzel = Path(wurzel)
        self.w = w or standard()
        self._laeufe: dict[str, dict] = {}
        self._sperre = threading.Lock()                      # ein Lauf nach dem anderen (CPU)

    # --- Pakete -------------------------------------------------------------------------------------------------
    def _paketordner(self, id: str) -> Path:
        if not ID.match(id or ""):
            raise ArbeitsplatzFehler(f"ungültige Kennung: {id!r}")
        return self.wurzel / "pakete" / id

    def _ablegen(self, id: str, name: str, quelle: str, schreiben) -> dict:
        """Legt ein Paket unter pakete/<id> ab (erst neben dem Ziel, dann umbenannt) und gibt seine Uebersicht."""
        ziel = self._paketordner(id)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        bau = ziel.with_name(f".{id}-{secrets.token_hex(4)}")
        try:
            (bau / "inhalt").mkdir(parents=True)
            schreiben(bau / "inhalt")
            _json_schreiben(bau / "meta.json", {"id": id, "name": name, "quelle": quelle, "uebernommen": _jetzt()})
            if ziel.exists():
                shutil.rmtree(ziel)
            bau.rename(ziel)
        except BaseException:
            shutil.rmtree(bau, ignore_errors=True)
            raise
        return self.paket_uebersicht(id)

    def paket_zip(self, name: str, daten: bytes) -> dict:
        if len(daten) > max_bytes():
            raise ArbeitsplatzFehler(f"Datei größer als {max_bytes() // (1024 * 1024)} MB (GROUNDML_MAX_MB)")
        try:
            zipfile.ZipFile(io.BytesIO(daten)).close()
        except zipfile.BadZipFile as e:
            raise ArbeitsplatzFehler(f"kein gültiges ZIP: {e}") from e
        id = hashlib.sha256(daten).hexdigest()[:16]
        name = Path(name).name
        if _projekt_im_zip(daten) == BEISPIEL:          # ein Beispiel in der Familie (ML25): ersetzt die Kopie
            id, name = BEISPIEL, BEISPIEL_NAME + " · von GroundTunnel"

        def schreiben(inhalt: Path) -> None:
            z = inhalt.parent / "paket.zip"
            z.write_bytes(daten)
            try:
                pk._entpacken(z, inhalt)
            finally:
                z.unlink()
        return self._ablegen(id, name, "zip", schreiben)

    def paket_dateien(self, dateien: dict[str, bytes], quelle: str = "") -> dict:
        """Ein Paket als einzelne Dateien (die Seite hat sie mit ?pkg= geholt): Pfad relativ zum Manifest."""
        if pk.MANIFEST not in dateien:
            raise ArbeitsplatzFehler(f"{pk.MANIFEST} fehlt")
        if sum(len(d) for d in dateien.values()) > max_bytes():
            raise ArbeitsplatzFehler(f"Paket größer als {max_bytes() // (1024 * 1024)} MB (GROUNDML_MAX_MB)")
        for pfad in dateien:
            if pk.unsicherer_pfad(pfad):
                raise ArbeitsplatzFehler(f"unsicherer Pfad: {pfad!r}")
        h = hashlib.sha256()
        for pfad in sorted(dateien):
            h.update(pfad.encode("utf-8") + b"\0" + hashlib.sha256(dateien[pfad]).digest())
        id = h.hexdigest()[:16]

        def schreiben(inhalt: Path) -> None:
            for pfad, daten in dateien.items():
                p = inhalt / pfad
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(daten)
        try:
            m = json.loads(dateien[pk.MANIFEST])
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise ArbeitsplatzFehler(f"{pk.MANIFEST} ist kein JSON: {e}") from e
        name = f"{m.get('project', 'paket')} von {m.get('from', '?')}" if isinstance(m, dict) else "paket"
        if isinstance(m, dict) and m.get("project") == BEISPIEL:   # ein Beispiel in der Familie (ML25)
            id, name = BEISPIEL, BEISPIEL_NAME + " · von GroundTunnel"
        return self._ablegen(id, name, quelle, schreiben)

    def paket_demo(self, seed: int = 0) -> dict:
        """P00: synthetischer Vortrieb mit den Paketen von GroundTunnel und GroundModel (keine Projektdaten, ML7)."""
        from . import p00

        def schreiben(inhalt: Path) -> None:
            p00.paket(inhalt, seed=seed)
        return self._ablegen(f"p00-{seed}", "P00 (synthetisch)", "demo", schreiben)

    def paket_beispiel(self) -> dict:
        """Der Beispielvortrieb der Ground Family (docs/07): das Paket, das GroundTunnel fuer ihn schreibt, abgelegt in
        beispiel/paket (erfunden, ML7). Liegt dasselbe gueltige Paket schon im Arbeitsplatz, bleibt es mit seinen
        Laeufen; eine ungueltige oder aeltere Kopie wird ersetzt. Ist das Paket im Repository selbst ungueltig, sagt
        der Fehler, warum (meist Zeilenenden, die Git unter Windows umgewandelt hat)."""
        quelle = BEISPIEL_ORDNER / pk.MANIFEST
        if not quelle.is_file():
            raise ArbeitsplatzFehler(f"Beispiel fehlt: {BEISPIEL_ORDNER} (GroundTunnel werkzeuge/beispiel_kette.py)")
        im_repo = pk.lesen(BEISPIEL_ORDNER, self.w)
        if not im_repo.gueltig:
            crlf = any(b"\r\n" in f.read_bytes() for f in BEISPIEL_ORDNER.rglob("*.json"))
            raise ArbeitsplatzFehler("Beispiel im Repository ungültig: " + "; ".join(im_repo.befunde)
                                     + (" – die Zeilenenden der Dateien hat Git umgewandelt (core.autocrlf, Windows): "
                                        "den Ordner beispiel löschen und 'git checkout -- beispiel' ausführen "
                                        "(.gitattributes verhindert es danach)" if crlf else ""))
        if (self._paketordner(BEISPIEL) / "meta.json").is_file():
            try:
                meta = json.loads((self._paketordner(BEISPIEL) / "meta.json").read_text(encoding="utf-8"))
                gueltig = self.paket(BEISPIEL).gueltig
                # dieselbe Kopie wie im Repository, oder eine gueltige, die GroundTunnel weitergegeben hat (ML25)
                gleich = gueltig and (meta.get("quelle") != "beispiel"
                                      or self._manifest(BEISPIEL).read_bytes() == quelle.read_bytes())
            except (ArbeitsplatzFehler, FileNotFoundError, pk.PaketFehler) as e:
                LOG.info("Beispiel im Arbeitsplatz wird ersetzt: %s", e)
                gleich = False
            if gleich:
                return self.paket_uebersicht(BEISPIEL)

        def schreiben(inhalt: Path) -> None:
            shutil.copytree(BEISPIEL_ORDNER, inhalt, dirs_exist_ok=True)
        return self._ablegen(BEISPIEL, BEISPIEL_NAME, "beispiel", schreiben)

    def _manifest(self, id: str) -> Path:
        inhalt = self._paketordner(id) / "inhalt"
        if not inhalt.is_dir():
            raise FileNotFoundError(id)
        manifeste = sorted(inhalt.rglob(pk.MANIFEST), key=lambda p: (len(p.parts), str(p)))
        if not manifeste:
            raise ArbeitsplatzFehler(f"{pk.MANIFEST} fehlt im Paket")
        return manifeste[0]

    def paket(self, id: str) -> pk.Paket:
        return pk.lesen(self._manifest(id), self.w)

    def paket_entfernen(self, id: str, mit_laeufen: bool = False) -> dict:
        """Paket loeschen. Jeder Lauf traegt eine volle Kopie der Eingangsdaten: mit_laeufen loescht auch sie, sonst nennt
        die Antwort die Laeufe, in denen die Daten noch liegen (ML30)."""
        ordner = self._paketordner(id)
        if not ordner.is_dir():
            raise FileNotFoundError(id)
        laeufe = [z for z in self.laeufe(id)]
        if mit_laeufen and any(z["zustand"] in ("wartet", "laeuft") for z in laeufe):
            raise ArbeitsplatzFehler("ein Lauf mit diesem Paket rechnet noch")
        shutil.rmtree(ordner)
        if not mit_laeufen:
            return {"entfernt": id, "daten_noch_in_laeufen": [z["id"] for z in laeufe]}
        for z in laeufe:
            shutil.rmtree(self._laufordner(z["id"]), ignore_errors=True)
            self._laeufe.pop(z["id"], None)
        return {"entfernt": id, "daten_noch_in_laeufen": []}

    def pakete(self) -> list[dict]:
        ordner = self.wurzel / "pakete"
        out = []
        for m in sorted(ordner.glob("*/meta.json")) if ordner.is_dir() else []:
            if ID.match(m.parent.name):
                out.append(self.paket_uebersicht(m.parent.name))
        return sorted(out, key=lambda p: p["uebernommen"], reverse=True)

    def paket_uebersicht(self, id: str) -> dict:
        meta = json.loads((self._paketordner(id) / "meta.json").read_text(encoding="utf-8"))
        try:
            p = self.paket(id)
        except (pk.PaketFehler, ArbeitsplatzFehler) as e:
            return meta | {"gueltig": False, "befunde": [str(e)], "manifest": None}
        m = p.manifest
        herkunft = p.herkunft("ground-model")
        ungeprueft = sorted(k for k, v in (herkunft.get("bohrungen") or {}).items() if not v.get("geprueft"))
        return meta | {
            "gueltig": p.gueltig, "befunde": p.befunde, "befunde_geerbt": p.alle_befunde()[len(p.befunde):], "projekt": m.get("project"), "von": p.von,
            "kette": p.kette(), "woerterbuch": m.get("dictionary"), "crs": m.get("crs"), "erstellt": m.get("created"),
            "dateien": [{k: f.get(k) for k in ("path", "type", "thema", "rows")} for f in m.get("files", [])],
            "ungeprueft": ungeprueft, "herkunft_bekannt": bool(herkunft.get("bohrungen")),
            "themen": sorted({f["thema"] for f in m.get("files", []) if f.get("thema")}),
        }

    def paket_ansicht(self, id: str, *, halbbreite: float = tb.HALBBREITE, ohne_ungepruefte: bool = False) -> dict:
        """Was das Widget Ground-Paket zeigt: alle Bohrungsfenster der Halbbreite mit ihrem Stand (Referenz oder
        Ausschluss und Grund), die Spalten mit ihren Rollen und die Ringe in Kuerze."""
        p = self.paket(id)
        if not p.gueltig:                               # Zahlen aus einem ungueltigen Paket zeigen hiesse, sie zu glauben
            raise ArbeitsplatzFehler("Paket ungültig: " + "; ".join(p.befunde))
        uebersicht = self.paket_uebersicht(id)
        fenster, ringe = p.tabelle("bohrungsfenster"), p.tabelle("ringtabelle")
        if fenster is None or ringe is None:
            raise ArbeitsplatzFehler("kein Paket von GroundTunnel: es fehlen die Themen bohrungsfenster und ringtabelle")
        ref = tb.referenz(fenster, self.w, halbbreite=halbbreite, herkunft=p.herkunft("ground-model"),
                          ohne_ungepruefte=ohne_ungepruefte)
        aus = {a["fenster_id"]: a["grund"] for a in ref.ausgeschlossen}
        einzel = set() if ref.einzelfaelle is None else set(ref.einzelfaelle["fenster_id"].astype(str))
        status = {k: v.get("geprueft") for k, v in (p.herkunft("ground-model").get("bohrungen") or {}).items()}
        d = fenster[np.isclose(pd.to_numeric(fenster["halbbreite"], errors="coerce"), halbbreite)]
        zeilen = []
        for _, z in d.iterrows():
            fid = str(z["fenster_id"])
            zeilen.append({"fenster_id": fid, "bohrung_id": str(z[tb.GRUPPE]), "station": _zahl(z.get("station")),
                           "versatz": _zahl(z.get("versatz")), "ringe_gueltig": _zahl(z.get("ringe_gueltig")),
                           "beobachtet": None if pd.isna(z.get(tb.KLASSE)) else str(z.get(tb.KLASSE)),
                           "laengsschnitt": None if pd.isna(z.get(tb.BASELINE)) else str(z.get(tb.BASELINE)),
                           "referenz": fid not in aus, "grund": aus.get(fid), "einzelfall": fid in einzel,
                           "geprueft": status.get(str(z[tb.GRUPPE]))})
        st = pd.to_numeric(ringe.get("station_schneidrad", ringe.get("station_ring")), errors="coerce")
        return {
            "paket": uebersicht, "halbbreite": halbbreite, "ohne_ungepruefte": ohne_ungepruefte,
            "fenster": zeilen, "klassen": list(ref.tabelle.domain.class_var.values), "hinweise": ref.hinweise,
            "spalten": tb.spalten_rollen(fenster, "bohrungsfenster", self.w),
            "ringe": {"anzahl": int(len(ringe)), "station_von": _zahl(st.min()), "station_bis": _zahl(st.max())},
            "datenlage": dl.pruefen(p, self.w, halbbreite=halbbreite),
            "optionen": {"halbbreiten": HALBBREITEN, "alphas": ALPHAS, "bootstraps": BOOTSTRAPS,
                         "lerner": [{"id": k, "name": v} for k, v in LERNER.items()]},
        }

    # --- Laeufe -------------------------------------------------------------------------------------------------
    def _laufordner(self, id: str) -> Path:
        if not ID.match(id or ""):
            raise ArbeitsplatzFehler(f"ungültige Kennung: {id!r}")
        return self.wurzel / "laeufe" / id

    @staticmethod
    def einstellungen_pruefen(e: dict) -> dict:
        """Nur, was der Kern anbietet; alles andere wird abgewiesen, nie still ersetzt."""
        halb = float(e.get("halbbreite", tb.HALBBREITE))
        alpha = float(e.get("alpha", lernen.ALPHA))
        boot = int(e.get("bootstrap", 500))
        lerner = list(LERNER) if e.get("lerner") is None else list(e["lerner"])     # leer ist ein Fehler, kein "alle"
        if halb not in HALBBREITEN:
            raise ArbeitsplatzFehler(f"Halbbreite {halb:g} m nicht angeboten ({', '.join(f'{h:g}' for h in HALBBREITEN)})")
        if alpha not in ALPHAS:
            raise ArbeitsplatzFehler(f"Irrtumsrate {alpha:g} nicht angeboten")
        if boot not in BOOTSTRAPS:
            raise ArbeitsplatzFehler(f"Bootstrap {boot} nicht angeboten")
        if not lerner or any(l not in LERNER for l in lerner):
            raise ArbeitsplatzFehler(f"Lerner: mindestens einer aus {', '.join(LERNER)}")
        merkmale = e.get("merkmale")
        if merkmale is not None and (not isinstance(merkmale, list) or not merkmale
                                     or not all(isinstance(m, str) for m in merkmale)):
            raise ArbeitsplatzFehler("Merkmale: eine Liste von Spalten (oder leer für die Standardauswahl)")
        return {"halbbreite": halb, "alpha": alpha, "bootstrap": boot, "lerner": lerner, "merkmale": merkmale,
                "ohne_ungepruefte": bool(e.get("ohne_ungepruefte", False))}

    def lauf_starten(self, paket_id: str, einstellungen: dict, *, im_hintergrund: bool = True) -> str:
        e = self.einstellungen_pruefen(einstellungen)
        manifest = self._manifest(paket_id)
        id = secrets.token_hex(6)
        ordner = self._laufordner(id)
        ordner.mkdir(parents=True)
        _json_schreiben(ordner / "einstellungen.json", e | {"paket": paket_id})
        zustand = {"id": id, "paket": paket_id, "zustand": "wartet", "schritt": None, "schritte": list(lernen.SCHRITTE),
                   "gestartet": _jetzt(), "fertig": None, "fehler": None}
        self._laeufe[id] = zustand
        _json_schreiben(ordner / "zustand.json", zustand)
        if im_hintergrund:
            threading.Thread(target=self._rechnen, args=(id, manifest, e), daemon=True, name=f"lauf-{id}").start()
        else:
            self._rechnen(id, manifest, e)
        return id

    def _rechnen(self, id: str, manifest: Path, e: dict) -> None:
        ordner = self._laufordner(id)
        zustand = self._laeufe[id]

        def melden(schritt: str) -> None:
            zustand.update(zustand="laeuft", schritt=schritt)

        with self._sperre:
            try:
                alle = bw.standard_lerner()
                lerner = {LERNER[k]: alle[LERNER[k]] for k in e["lerner"]}
                bericht = lernen.ausfuehren(manifest, ordner / "paket", halbbreite=e["halbbreite"],
                                            merkmale=e["merkmale"], lerner=lerner, alpha=e["alpha"],
                                            ohne_ungepruefte=e["ohne_ungepruefte"], bootstrap=e["bootstrap"],
                                            fortschritt=melden)
                _json_schreiben(ordner / "bericht.json", bericht)
                zustand.update(zustand="fertig", schritt=None, fertig=_jetzt())
            except (pk.PaketFehler, tb.LeckageFehler, ArbeitsplatzFehler, ValueError, KeyError) as err:
                zustand.update(zustand="fehler", fehler=str(err), fertig=_jetzt())
            except Exception as err:                         # ein Fehler im Kern: gemeldet und protokolliert
                LOG.exception("Lauf %s", id)
                zustand.update(zustand="fehler", fehler=f"{type(err).__name__}: {err}", fertig=_jetzt())
            _json_schreiben(ordner / "zustand.json", zustand)

    def lauf_zustand(self, id: str) -> dict:
        if id in self._laeufe:
            return dict(self._laeufe[id])
        p = self._laufordner(id) / "zustand.json"
        if not p.is_file():
            raise FileNotFoundError(id)
        z = json.loads(p.read_text(encoding="utf-8"))
        if z["zustand"] in ("wartet", "laeuft"):              # der Server wurde waehrend des Laufs beendet
            z.update(zustand="fehler", fehler="abgebrochen (Server neu gestartet)")
        return z

    def laeufe(self, paket_id: str | None = None) -> list[dict]:
        ordner = self.wurzel / "laeufe"
        out = []
        for p in ordner.glob("*/zustand.json") if ordner.is_dir() else []:
            if ID.match(p.parent.name):
                z = self.lauf_zustand(p.parent.name)
                if paket_id is None or z.get("paket") == paket_id:
                    out.append(z)
        return sorted(out, key=lambda z: z["gestartet"], reverse=True)

    def lauf_ergebnis(self, id: str) -> dict:
        """Bericht des Laufs und die Vorhersage je Ring (fuer Ringe ueber Station, Datentabelle)."""
        z = self.lauf_zustand(id)
        if z["zustand"] != "fertig":
            return {"zustand": z}
        ordner = self._laufordner(id)
        bericht = json.loads((ordner / "bericht.json").read_text(encoding="utf-8"))
        einstellungen = json.loads((ordner / "einstellungen.json").read_text(encoding="utf-8"))
        vorhersage = pd.read_parquet(ordner / "paket" / "vorhersage.parquet")
        return {"zustand": z, "einstellungen": einstellungen, "bericht": bericht, "ringe": _zeilen(vorhersage)}

    def lauf_zip(self, id: str) -> tuple[bytes, str]:
        z = self.lauf_zustand(id)
        if z["zustand"] != "fertig":
            raise ArbeitsplatzFehler("der Lauf ist nicht fertig")
        ordner = self._laufordner(id) / "paket"
        m = json.loads((ordner / pk.MANIFEST).read_text(encoding="utf-8"))
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(ordner.rglob("*")):
                if f.is_file():
                    zf.write(f, f.relative_to(ordner).as_posix())
        return puffer.getvalue(), f"{m['project']}_ground-ml_{id}.zip"

    def lauf_csv(self, id: str) -> bytes:
        z = self.lauf_zustand(id)
        if z["zustand"] != "fertig":
            raise ArbeitsplatzFehler("der Lauf ist nicht fertig")
        df = pd.read_parquet(self._laufordner(id) / "paket" / "vorhersage.parquet")
        return df.to_csv(index=False).encode("utf-8")
