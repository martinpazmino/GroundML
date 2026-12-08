"""GroundML: Baugrund aus den Maschinendaten der TBM erkennen und gegen den Laengsschnitt pruefen (Ground Family).

Kern ohne Oberflaeche (Woerterbuch, Paket, Tabellen, Bewertung, Vertrauen) auf der Bibliothek von Orange Data Mining;
die Widgets in groundml.widgets sind der Adapter fuer die Oberflaeche von Orange (docs/03).
"""
from pathlib import Path

__version__ = "0.2.0"
APP = "ground-ml"
PAKETORDNER = Path(__file__).resolve().parent
WURZEL = PAKETORDNER.parent
DATEN = PAKETORDNER / "daten"
