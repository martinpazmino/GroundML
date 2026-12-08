"""Beispiel-Workflows von GroundML fuer den Canvas von Orange (Hilfe → Beispiele)."""
from pathlib import Path


def example_workflows():
    return sorted(Path(__file__).parent.glob("*.ows"))
