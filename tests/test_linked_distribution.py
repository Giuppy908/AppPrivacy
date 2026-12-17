"""Verifica con app sintetiche gli stati mancanti, gli zeri e il metodo dei quartili. Usa
inoltre i risultati CSV della coorte per controllare i denominatori su dati verificati. Le
asserzioni esistenti sono conservate."""
import csv
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from analizza_distribuzione_linked import count_distribution, summary_and_bins


class LinkedDistributionTests(unittest.TestCase):
    """Verifica calcoli su piccoli casi sintetici e raccordo della distribuzione pubblicata con
    le basi della Phase 2."""
    def test_mask_is_counted_once_per_genre_and_unobserved_is_not_zero(self):
        """Usa quattro app sintetiche, con DNC, altro zero, label ignota e app condivisa con
        tre tipi. Controlla coorti, frequenze, classi dello zero e ultima cumulata.
        Fallisce se un ignoto entra come zero o se una membership altera i conteggi."""
        apps = {
            1: ((6016,), {"label_status": "analyzable", "data_not_collected": 1}),
            2: ((6016,), {"label_status": "analyzable", "data_not_collected": 0}),
            3: ((6016,), {"label_status": "unobserved", "data_not_collected": None}),
            4: ((6014, 6016), {"label_status": "analyzable", "data_not_collected": 0}),
        }
        # La maschera ha tre bit attivi e appartiene a un’app presente in due generi target
        buckets, states = count_distribution(apps, {4: 0b1101}, 14)
        excl = "Entertainment", "exclusive"
        incl = "Entertainment", "inclusive"
        self.assertEqual(buckets[excl], {0: 2})
        self.assertEqual(buckets[incl], {0: 2, 3: 1})
        self.assertEqual(buckets["Games", "inclusive"], {3: 1})
        stats, bins = summary_and_bins(*incl, buckets[incl], states[incl], 14)
        self.assertEqual((stats["analyzable"], stats["unknown"]), (3, 1))
        self.assertEqual((stats["zero_data_not_collected"], stats["zero_other"]), (1, 1))
        self.assertEqual(bins[-1]["cumulative_pct"], 100)

    def test_weighted_quartiles_are_observable_values(self):
        """Usa quattro osservazioni rappresentate da un Counter. Verifica i quantili empirici
        senza interpolazione e i conteggi ai due lati del salto in 8. Fallisce se cambiano
        convenzione o accumulo.

        Il caso di prova esercita un quantile discreto ponderato: il risultato deve essere una
        soglia k del supporto, non un valore interpolato fra due tipi."""
        stats, bins = summary_and_bins("Games", "exclusive", Counter({0: 2, 3: 1, 8: 1}),
                                       Counter(total=4, data_not_collected=1), 14)
        # Il secondo valore ordinato è 0, quindi con la convenzione adottata il centro non è la
        # media tra 0 e 3
        self.assertEqual((stats["q1"], stats["median"], stats["q3"]), (0, 0, 3))
        self.assertEqual((bins[7]["cumulative_apps"], bins[8]["cumulative_apps"]), (3, 4))

    def test_results_reconcile_with_validated_cohorts(self):
        """Confronta le basi A ufficiali della fase 2 con la somma dei bin per ciascun genere
        e regola e controlla 120 righe. Fallisce per perdita di massa, duplicazione o
        griglia incompleta."""
        with (ROOT / "results/phase2/cohorts.csv").open(newline="") as file:
            expected = {(r["genre"], r["rule"]): int(r["analyzable"])
                        for r in csv.DictReader(file) if r["rule"] in {"exclusive", "inclusive"}}
        with (ROOT / "results/linked_distribution/distribution.csv").open(newline="") as file:
            rows = list(csv.DictReader(file))
        totals = Counter()
        for row in rows:
            totals[row["genre"], row["rule"]] += int(row["apps"])
        self.assertEqual(totals, expected)
        self.assertEqual(len(rows), 8 * 15)
