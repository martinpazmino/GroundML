"""Kommandozeile: python -m groundml <befehl> (docs/03 §4)."""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

from . import __version__


def leise() -> None:
    """Warnungen der Bibliotheken, die nichts ueber die Daten sagen (geprueft): Abkuendigungen in scikit-learn, die
    Orange selbst ausloest; NaN der leeren Klasse der Ringe beim Abbilden (Orange setzt es danach wieder auf NaN);
    eine Bootstrap-Stichprobe ohne eine der Klassen."""
    warnings.filterwarnings("ignore", category=FutureWarning, module=r"sklearn\.")
    warnings.filterwarnings("ignore", message="invalid value encountered in cast", category=RuntimeWarning,
                            module=r"Orange\.data\.variable")
    warnings.filterwarnings("ignore", message="y_pred contains classes not in y_true", category=UserWarning)


def main(argv: list[str] | None = None) -> int:
    leise()
    ap = argparse.ArgumentParser(prog="groundml", description=f"GroundML {__version__} (Ground Family)")
    unter = ap.add_subparsers(dest="befehl", required=True)
    a = unter.add_parser("lernen", help="Paket von GroundTunnel lesen, bewerten, je Ring vorhersagen")
    a.add_argument("paket", help="Ordner, ground-package.json oder ZIP")
    a.add_argument("--ziel", help="Ordner fuer das Paket von GroundML")
    a.add_argument("--halbbreite", type=float, default=5.0)
    a.add_argument("--ohne-ungepruefte", action="store_true", help="Bohrungen, die GroundModel als ungeprueft fuehrt, "
                   "nicht als Referenz")
    a.add_argument("--bootstrap", type=int, default=1000)
    a.add_argument("--zuordnung", help="CSV mit den Spalten laengsschnitt;bohrungen: Einheit des Laengsschnitts → "
                   "Klasse der Bohrungen (ML33), Projektdaten, nie im Repository")
    n = unter.add_parser("analyse", help="erster Schritt: Datenlage des Pakets und empfohlene Abläufe (ohne zu lernen)")
    n.add_argument("paket", help="Ordner, ground-package.json oder ZIP")
    n.add_argument("--halbbreite", type=float, default=5.0)
    n.add_argument("--json", action="store_true", help="den ganzen Bericht als JSON ausgeben")
    v = unter.add_parser("versatz", help="Versatzstudie (ML29): was eine andere Grenze des seitlichen Versatzes ändert")
    v.add_argument("paket", help="Ordner, ground-package.json oder ZIP (GroundTunnel ab GT47)")
    v.add_argument("--halbbreite", type=float, default=5.0)
    v.add_argument("--bootstrap", type=int, default=500)
    v.add_argument("--json", help="den ganzen Bericht in diese Datei schreiben")
    p = unter.add_parser("paket-pruefen", help="Manifest und Dateien eines Pakets pruefen")
    p.add_argument("paket")
    d = unter.add_parser("demo", help="synthetisches Paket P00 schreiben und lernen")
    d.add_argument("--ordner", required=True)
    unter.add_parser("woerterbuch", help="Version des Data Dictionary und Rollen fuer Orange")
    s = unter.add_parser("server", help="Seite im Stil von Orange starten (http://127.0.0.1:8700)")
    s.add_argument("--port", type=int, default=8700)
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--arbeit", help="Arbeitsordner (Standard: GROUNDML_ARBEIT oder ./arbeit)")
    s.add_argument("--kein-browser", action="store_true", help="den Browser nicht selbst oeffnen")
    args = ap.parse_args(argv)

    if args.befehl == "lernen":
        from .lernen import ausfuehren
        from .zuordnung import ZuordnungFehler, lesen as zuordnung_lesen
        try:
            z = zuordnung_lesen(args.zuordnung) if args.zuordnung else None
            bericht = ausfuehren(args.paket, args.ziel, halbbreite=args.halbbreite, zuordnung=z,
                                 ohne_ungepruefte=args.ohne_ungepruefte, bootstrap=args.bootstrap)
        except ZuordnungFehler as e:
            print(f"✗ {e}")
            return 1
        _ausgabe(bericht)
        return 0
    if args.befehl == "analyse":
        from .datenlage import pruefen, text
        from .paket import lesen
        p = lesen(args.paket)
        if p.befunde:
            print("✗ " + "\n✗ ".join(p.befunde))
            return 1
        b = pruefen(p, halbbreite=args.halbbreite)
        print(json.dumps(b, ensure_ascii=False, indent=2) if args.json else text(b))
        return 0
    if args.befehl == "versatz":
        from .paket import lesen
        from .versatz import studie, text
        p = lesen(args.paket)
        if p.befunde:
            print("✗ " + "\n✗ ".join(p.befunde))
            return 1
        from .stuetzkraft import tabellen as mit_stuetzkraft
        fenster = mit_stuetzkraft(p)[0]
        if fenster is None:
            print("✗ das Paket hat keine Bohrungsfenster")
            return 1
        b = studie(fenster, halbbreite=args.halbbreite, bootstrap=args.bootstrap,
                   fortschritt=lambda x: print(f"  … {x}", file=sys.stderr))
        if args.json:
            from .lernen import _json_tief
            Path(args.json).write_text(json.dumps(_json_tief(b), ensure_ascii=False, indent=2), encoding="utf-8")
        print("\n".join(text(b)))
        return 0 if b.get("moeglich") else 1
    if args.befehl == "paket-pruefen":
        from .paket import lesen
        p = lesen(args.paket)
        if p.befunde:
            print("✗ " + "\n✗ ".join(p.befunde))
            return 1
        print(f"✓ {p.manifest['package']} von {p.von} für {p.manifest['next']}: {len(p.manifest['files'])} Dateien, "
              f"Kette {' ← '.join(p.kette())}")
        return 0
    if args.befehl == "demo":
        from .lernen import ausfuehren
        from .p00 import paket
        ordner = Path(args.ordner)
        manifest, _ = paket(ordner / "groundtunnel")
        _ausgabe(ausfuehren(manifest, ordner / "groundml", bootstrap=300))
        return 0
    if args.befehl == "server":
        from .server import starten
        if not args.kein_browser:                       # wie GroundModel: die Seite oeffnet sich selbst
            import threading
            import webbrowser
            adresse = f"http://{'127.0.0.1' if args.host in ('0.0.0.0', '::', '') else args.host}:{args.port}/"
            print(f"GroundML: {adresse}")
            threading.Timer(1.5, webbrowser.open, args=(adresse,)).start()
        starten(port=args.port, host=args.host, arbeit=args.arbeit)
        return 0
    if args.befehl == "woerterbuch":
        from .tabellen import MERKMAL_ROLLEN
        from .woerterbuch import standard
        w = standard()
        print(f"{w.kennung} ({w.version}): Merkmal = Rolle {', '.join(sorted(MERKMAL_ROLLEN))}; Klasse = label mit "
              "Klasse beobachtung im Thema; sonst Meta")
        return 0
    return 2


def gegenprobe_text(z: dict) -> list[str]:
    """Abweichungspruefung in drei Zeilen: gegen den Sollwert des Bands, gegen den Zufall, das Urteil (ML32)."""
    def pz(x):
        return "–" if x is None else f"{x:.0%}"
    zeilen = ["RQ3 außerhalb des Bands: " + "; ".join(
        f"{s['klasse'] or 'alle'} {pz(s['anteil'])} von {s['ringe']}" + (" ↑" if s["ueberschuss"] else "")
        for s in z["gegen_soll"]) + f" (ohne jede Ursache {pz(z['gegen_soll'][0]['soll'])})"]
    g = z["gegen_zufall"]
    if g["regeln"]:
        namen = {"geplant": "geplante Regel", "rand": "Regel am Rand"}
        zeilen.append(f"RQ3 erklärte Läufe ({g['laeufe']} von {g['laeufe_gesamt']}): " + "; ".join(
            f"{namen[k]} {pz(r['anteil'])}, zufällig {pz(r['zufall'])} (p {r['p']:.3f})" for k, r in g["regeln"].items()))
    else:
        zeilen.append(f"RQ3 erklärte Läufe: kein Vergleich mit dem Zufall, {g['grund']}")
    return [*zeilen, f"RQ3 {z['urteil']['text']}"]


def _ausgabe(b: dict) -> None:
    print(f"{b['projekt']}: {b['fenster']} Fenster an {b['bohrungen']} Bohrungen (±{b['halbbreite_m']:g} m), "
          f"Klassen {', '.join(b['klassen'])}")
    for z in b["bewertung"]:
        marke = "★" if z["gewaehlt"] else "·"
        print(f"  {marke} {z['modell']:48} balanced accuracy {z['balanced_accuracy']:.2f} "
              f"[{z['balanced_accuracy_lo']:.2f}–{z['balanced_accuracy_hi']:.2f}]  κ {z['kappa']:.2f}")
    g = b.get("gegen_huerde")
    if g and b["gewaehlt"]:
        z = g["modelle"][b["gewaehlt"]]
        print(f"  gegen {g['huerde']}: {z['unterschied']:+.2f} [{z['lo']:+.2f}, {z['hi']:+.2f}], p = {g['p']:.3f}")
    for x in b.get("einordnung", []):
        print(f"  ○ {x}")
    o = b.get("ohne_stuetzdruck")
    if o:
        print("  ohne Stützdruck: " + ", ".join(f"{z['modell'].split(' (')[0]} {z['balanced_accuracy']:.2f}"
                                               for z in o["bewertung"] if not z["baseline"])
              + f"; gewählt: {o['gewaehlt'] or 'keins'}")
    from .stuetzkraft import text as stuetzkraft_text
    for zeile in stuetzkraft_text(b["kennwerte"]["stuetzkraft"]):
        print(f"  {zeile}")
    if "konform" in b:
        k = b["konform"]
        print(f"  konforme Mengen: Soll {k['soll']:.0%}, LOBO-Abdeckung {k['abdeckung']:.0%}, "
              f"mittlere Größe {k['mittlere_groesse']:.1f}")
    if "zufall_gegen_bohrung" in b:
        h = b["zufall_gegen_bohrung"]
        print(f"  H09: zufällige Splits {h['zufaellig']['balanced_accuracy']:.2f} gegen Bohrung "
              f"{h['bohrung']['balanced_accuracy']:.2f} (geschönt um {h['schoenung']['balanced_accuracy']:+.2f})")
    if (b.get("band") or {}).get("zusammenfassung"):
        for zeile in gegenprobe_text(b["band"]["zusammenfassung"]):
            print(f"  {zeile}")
    if b.get("stillstaende"):
        from .stillstaende import text
        for zeile in text(b["stillstaende"]):
            print(f"  {zeile}")
    if (b.get("stuetzdruck_haltung") or {}).get("moeglich"):
        from .haltung import text as haltung_text
        for zeile in haltung_text(b["stuetzdruck_haltung"]):
            print(f"  {zeile}")
    for h in b["hinweise"]:
        print(f"  ⚑ {h}")
    if b.get("paket"):
        print(f"  Paket: {b['paket']}")
    json.dumps(b)                                       # muss als JSON gehen


if __name__ == "__main__":
    sys.exit(main())
