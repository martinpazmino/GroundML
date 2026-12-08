"""Widgets von GroundML fuer Orange Data Mining (Kategorie "GroundML" im Canvas, docs/03 §3).

Der Adapter fuer die Oberflaeche (Vault L02): die Widgets rufen nur den Kern (groundml.paket, tabellen, bewertung,
lernen) und geben Orange-Tabellen und Evaluation Results weiter, so dass jedes Widget von Orange anschliesst
(Confusion Matrix, Scatter Plot, Data Table, Feature Statistics …).
"""
NAME = "GroundML"
DESCRIPTION = "Ground Family: Baugrund aus Maschinendaten der TBM, geprüft an den Bohrungen."
BACKGROUND = "#c5dc72"
ICON = "icons/GroundML.svg"
PRIORITY = 9000
