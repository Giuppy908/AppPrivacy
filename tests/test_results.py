"""Verifica le partizioni della fase 2 e la struttura dei 18 set di export pubblici. unittest esegue
le fixture, ElementTree legge il contenuto SVG e struct interpreta larghezza e altezza PNG in
ordine big-endian."""
import csv
import json
from pathlib import Path
import struct
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
PHASE2 = ROOT / "results/phase2"


def read(name):
    """Legge un CSV dai risultati Phase 2 e restituisce righe dizionario con valori testuali. Le
    asserzioni eseguono esplicitamente le conversioni necessarie."""
    with (PHASE2 / f"{name}.csv").open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


class ResultsTest(unittest.TestCase):
    """Riunisce le regressioni sui risultati Phase 2 e sulle esportazioni grafiche pubblicate. Usa le
    tabelle nella radice di riferimento e non ha bisogno del database."""
    def setUp(self):
        """Ricrea l'indice (genere, regola) per ogni metodo del test, evitando dipendenze su
        ordine e modifica di fixture condivise."""
        self.cohorts = {(row["genre"], row["rule"]): row for row in read("cohorts")}

    def test_population_and_label_denominators(self):
        """Per ciascun gruppo verifica N, copertura, partizione A/ambiguo/non osservato e bounds
        del tracking. I rapporti usano assertAlmostEqual perché la tabella conserva una
        precisione decimale finita. Per inclusive verifica N = exclusive + added."""
        self.assertEqual(len(self.cohorts), 12)
        for (genre, rule), row in self.cohorts.items():
            with self.subTest(genre=genre, rule=rule):
                total, available, valid, ambiguous, absent, none, positive = (
                    int(row[k]) for k in ("total", "available", "analyzable", "ambiguous",
                                          "unobserved", "data_not_collected", "tracking")
                )
                self.assertEqual(total, available + absent)
                self.assertEqual(available, valid + ambiguous)
                self.assertLessEqual(none + positive, valid)
                self.assertAlmostEqual(float(row["tracking_conditional_pct"]), 100*positive/valid)
                self.assertAlmostEqual(float(row["tracking_documented_min_pct"]), 100*positive/total)
                self.assertAlmostEqual(float(row["tracking_compatible_max_pct"]), 100*(positive + total - valid)/total)
                if rule == "inclusive":
                    self.assertEqual(total, sum(int(self.cohorts[genre,r]["total"]) for r in ("exclusive","added")))

    def test_linked_denominators(self):
        """Verifica che ogni genere e regola abbiano 14 tipi e che ciascuna prevalenza linked usi
        A della stessa coorte. Confronta la percentuale esportata con 100 × dichiarate / A."""
        rows = read("linked_data")
        self.assertEqual(len(rows), len(self.cohorts)*14)
        for row in rows:
            expected = int(self.cohorts[row["genre"],row["rule"]]["analyzable"])
            self.assertEqual(int(row["analyzable"]), expected)
            self.assertAlmostEqual(float(row["linked_pct"]), 100*int(row["declared"])/expected)

    def test_shared_subgroups_add_up(self):
        """Confronta ID unici e appartenenze inclusive con la tabella delle combinazioni.
        Riconcilia lo scarto di Entertainment con la somma dei contributi, ammettendo la
        precisione del CSV."""
        audit = json.loads((PHASE2 / "audit.json").read_text())
        combos = read("exact_combinations")
        self.assertEqual(sum(int(row["total"]) for row in combos), audit["unique_target_apps"])
        self.assertEqual(sum(int(row["total"])*int(row["membership_count"]) for row in combos),
                         audit["inclusive_memberships"])
        changes = {row["genre"]:row for row in read("tracking_sensitivity")}
        self.assertAlmostEqual(sum(float(row["contribution_vs_exclusive_pp"])
                                   for row in read("entertainment_breakdown")),
                               float(changes["Entertainment"]["tracking_delta_pp"]), places=6)

    def test_exports(self):
        """Verifica la presenza e struttura dei formati SVG, PDF e PNG delle 18 figure. Accetta
        una piccola immagine raster per la scala cromatica delle heatmap, controllando che il
        resto abbia tracciati vettoriali."""
        figures = list((ROOT / "figures").glob("*.svg"))
        self.assertEqual(len(figures), 18)
        for vector in figures:
            with self.subTest(file=vector.name):
                root = ElementTree.parse(vector).getroot()
                tags = {node.tag.rsplit("}",1)[-1] for node in root.iter()}
                self.assertIn("path", tags)
                raster = root.findall(".//{http://www.w3.org/2000/svg}image")
                self.assertEqual(len(raster), int("heatmap" in vector.stem))
                for scale in raster:
                    self.assertTrue(scale.attrib["{http://www.w3.org/1999/xlink}href"].startswith("data:image/png;base64,"))
                    self.assertLess(float(scale.attrib["width"]), 15)  # Solo la scala cromatica è raster

                with vector.with_suffix(".pdf").open("rb") as file:
                    self.assertEqual(file.read(4), b"%PDF")
                with vector.with_suffix(".png").open("rb") as file:
                    self.assertEqual(file.read(8), b"\x89PNG\r\n\x1a\n")
                    file.read(8)
                    width, height = struct.unpack(">2I", file.read(8))
                    self.assertGreaterEqual(width, 2400)
                    self.assertGreaterEqual(height, 1000)


if __name__ == "__main__":
    unittest.main()
