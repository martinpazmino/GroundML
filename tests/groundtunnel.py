"""Wo GroundTunnel liegt, wenn es fuer die Tests da ist: GROUNDML_GROUNDTUNNEL oder ein Ordner neben GroundML."""
from __future__ import annotations

import os
from pathlib import Path

from groundml import WURZEL


def groundtunnel_ordner() -> Path | None:
    kandidaten = [os.environ.get("GROUNDML_GROUNDTUNNEL", "")] + [str(WURZEL.parent / n) for n in ("groundtunnel",
                                                                                                    "GroundTunnel")]
    for k in kandidaten:
        if k and (Path(k) / "groundtunnel" / "paket_ml.py").is_file():
            return Path(k)
    return None
