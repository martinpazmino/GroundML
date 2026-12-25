"""Seite von GroundML (docs/06): FastAPI und eine Seite im Stil von Orange Data Mining (Werkzeugkasten, Canvas aus
Knoten und Verbindungen, ein Fenster je Widget). python -m groundml server [--port 8700 --arbeit <ordner>].

Der Server geht nie ins Netz (ML8): ein Paket kommt als ZIP, als P00 oder als Dateien, die die Seite mit ?pkg= bei
GroundTunnel holt (wie GroundTunnel bei GroundModel, dort GT10). Gerechnet wird mit dem Kern im Arbeitsplatz.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, DATEN, PAKETORDNER
from . import paket as pk
from . import tabellen as tb
from .arbeitsplatz import BEISPIEL, ArbeitsplatzFehler, Arbeitsplatz, standard_wurzel
from .woerterbuch import Woerterbuch, standard

WEB = PAKETORDNER / "web"
QUELLCODE = "https://github.com/martinpazmino/GroundML"


class Einstellungen(BaseModel):
    halbbreite: float = 5.0
    merkmale: list[str] | None = None
    lerner: list[str] | None = None
    alpha: float = 0.2
    bootstrap: int = 500
    ohne_ungepruefte: bool = False


def _fehler(e: object, code: int = 400) -> HTTPException:
    return HTTPException(code, detail=str(e))


def seite_mit_versionen(web: Path) -> str:
    """index.html mit ?v=<Hash des Inhalts> an jeder Datei aus /static/: nach einem Update holt der Browser genau die
    geaenderten Dateien neu, nie eine Mischung aus alten und neuen Skripten (sonst z. B. ein Widget ohne Funktion)."""
    def version(m: re.Match) -> str:
        datei = web / m.group(2)
        if not datei.is_file():
            return m.group(0)
        return f'{m.group(1)}/static/{m.group(2)}?v={hashlib.sha256(datei.read_bytes()).hexdigest()[:10]}"'
    html = (web / "index.html").read_text(encoding="utf-8")
    return re.sub(r'((?:src|href)=")/static/([^"?]+)"', version, html)


def app_bauen(arbeit: Path | str | None = None, w: Woerterbuch | None = None) -> FastAPI:
    w = w or standard()
    ap = Arbeitsplatz(arbeit or standard_wurzel(), w)
    app = FastAPI(title="GroundML", version=__version__, docs_url=None, redoc_url=None)
    passwort = os.environ.get("GROUNDML_PASSWORT")
    benutzer = os.environ.get("GROUNDML_BENUTZER", "groundml")

    @app.middleware("http")
    async def anmeldung(request: Request, call_next):
        if passwort and request.url.path != "/gesund":
            kopf = request.headers.get("authorization", "")
            erwartet = "Basic " + base64.b64encode(f"{benutzer}:{passwort}".encode()).decode()
            if not hmac.compare_digest(kopf.encode(), erwartet.encode()):
                return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="GroundML"'})
        # Schreiben nur von der eigenen Seite: der Browser nennt die Herkunft; curl und Skripte senden den Kopf nicht
        if (request.method not in ("GET", "HEAD", "OPTIONS")
                and request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none")):
            return JSONResponse({"detail": "Schreiben ist nur von der Seite von GroundML erlaubt"}, status_code=403)
        antwort = await call_next(request)
        # Seite und Skripte jedes Mal pruefen (ETag): nach einem Update zeigt der Browser sonst die alte Seite
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            antwort.headers.setdefault("Cache-Control", "no-cache")
        return antwort

    def paket_oder_404(id: str):
        try:
            return ap.paket_uebersicht(id)
        except ArbeitsplatzFehler as e:
            raise _fehler(e) from e
        except FileNotFoundError as e:
            raise _fehler(f"kein Paket {id}", 404) from e

    @app.get("/gesund")
    def gesund() -> dict:
        return {"ok": True}

    @app.get("/", response_class=HTMLResponse)
    def seite() -> HTMLResponse:
        return HTMLResponse(seite_mit_versionen(WEB))

    app.mount("/static", StaticFiles(directory=WEB), name="static")

    @app.get("/api/info")
    def info() -> dict:
        return {"app": "ground-ml", "version": __version__, "woerterbuch": w.kennung, "quellcode": QUELLCODE,
                "groundmodel": os.environ.get("GROUNDML_GROUNDMODEL", "http://localhost:8500"),
                "groundtunnel": os.environ.get("GROUNDML_GROUNDTUNNEL", "http://localhost:8600"),
                "standard_merkmale": list(tb.STANDARD_MERKMALE),
                "beispiel": {"kennung": BEISPIEL, "name": "Beispielvortrieb"}}

    @app.get("/api/karten")
    def karten() -> FileResponse:
        """Erklaerungen und Glossar mit Quelle und Stand: die Kopie aus GroundTunnel, unveraendert (ML34)."""
        return FileResponse(DATEN / "ground-cards.json", media_type="application/json")

    @app.get("/api/workflow.ows")
    def workflow() -> FileResponse:
        return FileResponse(PAKETORDNER / "workflows" / "100-ground-ml-referenz.ows",
                            media_type="application/xml", filename="ground-ml-referenz.ows")

    # --- Pakete ---------------------------------------------------------------------------------------------------
    @app.get("/api/pakete")
    def pakete() -> list[dict]:
        return ap.pakete()

    @app.post("/api/paket")
    async def paket_hochladen(datei: UploadFile = File(...)) -> dict:
        try:
            return ap.paket_zip(datei.filename or "paket.zip", await datei.read())
        except (ArbeitsplatzFehler, pk.PaketFehler) as e:
            raise _fehler(e, 422) from e

    @app.post("/api/paket/dateien")
    async def paket_dateien(dateien: list[UploadFile] = File(...), pfade: str = Form(...),
                            quelle: str = Form("")) -> dict:
        try:
            liste = json.loads(pfade)
        except json.JSONDecodeError as e:
            raise _fehler(f"pfade ist kein JSON: {e}") from e
        if not isinstance(liste, list) or len(liste) != len(dateien) or not all(isinstance(p, str) for p in liste):
            raise _fehler("pfade: je Datei ein Pfad")
        inhalt = {p: await d.read() for p, d in zip(liste, dateien)}
        try:
            return ap.paket_dateien(inhalt, quelle)
        except (ArbeitsplatzFehler, pk.PaketFehler) as e:
            raise _fehler(e, 422) from e

    @app.post("/api/paket/beispiel")
    def paket_beispiel() -> dict:
        try:
            return ap.paket_beispiel()
        except ArbeitsplatzFehler as e:
            raise _fehler(e, 500) from e

    @app.get("/api/paket/{id}")
    def paket_ansicht(id: str, halbbreite: float = 5.0, ohne_ungepruefte: bool = False) -> dict:
        paket_oder_404(id)
        try:
            return ap.paket_ansicht(id, halbbreite=halbbreite, ohne_ungepruefte=ohne_ungepruefte)
        except (ArbeitsplatzFehler, pk.PaketFehler, tb.LeckageFehler) as e:
            raise _fehler(e, 422) from e

    @app.delete("/api/paket/{id}")
    def paket_entfernen(id: str, laeufe: bool = False) -> dict:
        paket_oder_404(id)
        try:
            return ap.paket_entfernen(id, mit_laeufen=laeufe)
        except ArbeitsplatzFehler as e:
            raise _fehler(e, 409) from e

    # --- Laeufe ---------------------------------------------------------------------------------------------------
    @app.post("/api/paket/{id}/lauf")
    def lauf_starten(id: str, e: Einstellungen) -> dict:
        paket_oder_404(id)
        try:
            lauf = ap.lauf_starten(id, e.model_dump())
        except (ArbeitsplatzFehler, pk.PaketFehler) as err:
            raise _fehler(err, 422) from err
        return ap.lauf_zustand(lauf)

    @app.get("/api/paket/{id}/laeufe")
    def laeufe(id: str) -> list[dict]:
        paket_oder_404(id)
        return ap.laeufe(id)

    def lauf_oder_404(id: str) -> dict:
        try:
            return ap.lauf_zustand(id)
        except ArbeitsplatzFehler as e:
            raise _fehler(e) from e
        except FileNotFoundError as e:
            raise _fehler(f"kein Lauf {id}", 404) from e

    @app.get("/api/lauf/{id}")
    def lauf(id: str) -> dict:
        lauf_oder_404(id)
        return ap.lauf_ergebnis(id)

    @app.get("/api/lauf/{id}/paket.zip")
    def lauf_zip(id: str) -> Response:
        lauf_oder_404(id)
        try:
            daten, name = ap.lauf_zip(id)
        except ArbeitsplatzFehler as e:
            raise _fehler(e, 409) from e
        return Response(daten, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.get("/api/lauf/{id}/vorhersage.csv")
    def lauf_csv(id: str) -> Response:
        lauf_oder_404(id)
        try:
            daten = ap.lauf_csv(id)
        except ArbeitsplatzFehler as e:
            raise _fehler(e, 409) from e
        return Response(daten, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="vorhersage_{id}.csv"'})

    @app.exception_handler(FileNotFoundError)
    async def nicht_gefunden(_request: Request, e: FileNotFoundError) -> JSONResponse:
        return JSONResponse({"detail": f"nicht gefunden: {e}"}, status_code=404)

    return app


def starten(port: int = 8700, host: str = "127.0.0.1", arbeit: str | None = None) -> None:
    import uvicorn
    if host not in ("127.0.0.1", "localhost", "::1") and not os.environ.get("GROUNDML_PASSWORT"):
        print("Achtung: im Netz erreichbar, aber ohne GROUNDML_PASSWORT - jeder kann die Daten sehen und aendern.")
    uvicorn.run(app_bauen(arbeit), host=host, port=port)
