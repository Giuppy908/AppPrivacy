"""Test di regressione per clustering privacy. Le asserzioni esistenti verificano le proprietà
descritte nei singoli metodi."""
import csv
import json
from importlib.util import find_spec
import os
import sqlite3
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

if any(find_spec(name) is None for name in ('numpy','scipy','sklearn','threadpoolctl')):
    raise unittest.SkipTest('Install requirements-clustering.txt for the optional clustering tests.')

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get('APPPRIVACY_TEST_ROOT', HERE))
REPLAY = Path(os.environ.get('APPPRIVACY_REPLAY_ROOT', HERE))
RESULTS = Path(os.environ.get('APPPRIVACY_CLUSTER_RESULTS', REPLAY/'results/clustering'))
sys.path.insert(0,str(HERE/'src'))
from analizza_clustering_privacy import (EXPECTED, EXPECTED_INCLUSIVE, GENRES,
    binaries, digest, fit_kmeans, jaccard, predict_kmeans)


def csv_rows(name):
    """Legge una tabella di clustering dalla radice RESULTS; le celle vengono restituite come
    stringhe, nell'ordine registrato nel CSV."""
    with (RESULTS/name).open(newline='',encoding='utf-8') as stream:
        return list(csv.DictReader(stream))


class ClusteringTest(unittest.TestCase):
    """Riunisce controlli autonomi dei manifest e del caso sintetico con verifiche per ID
    attivabili da un replay esterno."""
    @classmethod
    def setUpClass(cls):
        """Carica configurazione e popolazioni condivise una sola volta. Se il replay ha generato
        le assegnazioni, decodifica le maschere nei bit per app e prepara gli array di ID,
        cluster e DNC usati dai test esterni."""
        cls.cfg = json.loads((RESULTS/'configuration.json').read_text())
        cls.pop = json.loads((RESULTS/'population.json').read_text())['cohorts']
        cls.has_assignments = (RESULTS/'assignments.csv').is_file()
        if not cls.has_assignments:
            return
        cls.records = csv_rows('assignments.csv')
        cls.ids = [int(r['app_id']) for r in cls.records]
        cls.mask = np.array([int(r['feature_mask']) for r in cls.records],dtype=np.uint16)
        cls.x = binaries(cls.mask)
        cls.y = np.array([int(r['cluster']) for r in cls.records])
        cls.dnc = np.array([bool(int(r['data_not_collected'])) for r in cls.records])

    def test_population_and_unique_ids_match_database(self):
        """Riconcilia gli ID esclusivi, generi e conteggi con SQLite. Un errore indica coorte o
        deduplicazione incompatibile."""
        if not self.has_assignments:
            self.skipTest('Per-ID assertions require assignments generated from the pinned external dataset.')
        actual = Counter(r['genre'] for r in self.records)
        self.assertEqual(list(actual[g] for g in GENRES.values()),list(EXPECTED))
        db_file = REPLAY/'data/processed/base_privacy.sqlite'
        with sqlite3.connect(db_file.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
            rows = db.execute("""SELECT a.app_id,a.data_not_collected,a.tracking_declared,g.genre_code
                FROM apps a JOIN app_genres g ON a.app_id=g.app_id JOIN target_genres t USING(genre_code)
                WHERE a.target_genre_count=1 AND a.label_status='analyzable' ORDER BY a.app_id""").fetchall()
        self.assertEqual(len(set(self.ids)),len(self.ids))
        self.assertEqual(self.ids,[r[0] for r in rows])
        self.assertEqual(self.dnc.tolist(),[bool(r[1]) for r in rows])
        self.assertEqual(self.x[:,0].tolist(),[r[2] for r in rows])
        self.assertEqual([r['genre'] for r in self.records],[GENRES[r[3]] for r in rows])

    def test_binary_features_and_linked_marginals(self):
        """Decodifica le maschere, verifica le frequenze linked contro la fase 2 e controlla la
        natura binaria. Un errore indica disallineamento di ordine, conteggi o popolazione."""
        if not self.has_assignments:
            self.skipTest('Per-ID assertions require assignments generated from the pinned external dataset.')
        names = self.cfg['feature_order']
        self.assertEqual(names[0],'tracking_declared')
        self.assertEqual(len(names),15)
        self.assertTrue(all(n.startswith('data_category_') for n in names[1:]))
        self.assertTrue(set(np.unique(self.x))=={0,1})
        self.assertTrue(np.all(self.mask < (1<<15)))
        with (ROOT/'results/phase2/linked_data.csv').open(newline='') as stream:
            expected = {(r['genre'],r['data_type']):int(r['declared'])
                        for r in csv.DictReader(stream) if r['rule']=='exclusive'}
        for genre in GENRES.values():
            pick = np.array([r['genre']==genre for r in self.records])
            for j,name in enumerate(names[1:],1):
                self.assertEqual(int(self.x[pick,j].sum()),expected[genre,name.removeprefix('data_category_')])

    def test_zero_distinct_from_dnc_and_nonzero_subset(self):
        """Distingue vettori nulli da DNC e verifica il sottogruppo non nullo. Un errore indica
        confusione degli stati o perdita di app."""
        if not self.has_assignments:
            self.skipTest('Per-ID assertions require assignments generated from the pinned external dataset.')
        zero = self.mask==0
        self.assertFalse(np.any(self.dnc & ~zero))
        a,b,_ = self.pop
        self.assertEqual(a['zero'],int(zero.sum()))
        self.assertEqual(a['dnc'],int(self.dnc.sum()))
        self.assertEqual(a['other_zero'],int((zero & ~self.dnc).sum()))
        self.assertGreater(a['other_zero'],0)
        self.assertEqual(b['n'],int((~zero).sum()))
        self.assertEqual(b['zero'],0)

    def test_heatmap_reconciles_every_frequency_and_size(self):
        """Ricalcola frequenze e numerosità dalle assegnazioni. Una cella o un denominatore
        incoerente interrompe il test."""
        if not self.has_assignments:
            self.skipTest('Per-ID assertions require assignments generated from the pinned external dataset.')
        names = self.cfg['feature_order']
        summaries = {int(r['cluster']):int(r['apps']) for r in csv_rows('cluster_profiles.csv')}
        self.assertEqual(sum(v for k,v in summaries.items() if k),len(self.ids))
        for r in csv_rows('cluster_heatmap.csv'):
            c = int(r['cluster'])
            sample = self.x[self.y==c] if c else self.x
            positive = int(sample[:,names.index(r['feature'])].sum())
            self.assertEqual(positive,int(r['positive']))
            self.assertEqual(len(sample),int(r['denominator']))
            self.assertEqual(len(sample),summaries[c])
            self.assertAlmostEqual(float(r['pct']),100*positive/len(sample),places=10)

    def test_inclusive_uses_unique_ids_and_preserves_memberships(self):
        """Incrocia ID e appartenenze del database con le proiezioni inclusive. Verifica che le
        sovrapposizioni non diventino righe duplicate nella popolazione I."""
        rows = [r for r in csv_rows('inclusive_projection.csv') if r['subset']=='inclusive']
        genre_totals = defaultdict(int)
        unique_clusters = {}
        for r in rows:
            genre_totals[r['genre']]+=int(r['membership_rows'])
            unique_clusters[r['model_A_cluster']]=int(r['unique_cluster_apps'])
        db_file = REPLAY/'data/processed/base_privacy.sqlite'
        expected = 172296
        if db_file.is_file():
            with sqlite3.connect(db_file.resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as db:
                expected = db.execute("""SELECT COUNT(*) FROM apps
                        WHERE target_genre_count>0 AND label_status='analyzable'""").fetchone()[0]
        self.assertEqual(sum(unique_clusters.values()),expected)
        self.assertEqual(self.pop[2]['n'],expected)
        self.assertEqual(tuple(genre_totals[g] for g in GENRES.values()),EXPECTED_INCLUSIVE)
        self.assertGreater(sum(genre_totals.values()),expected)

    def test_determinism_and_metric_zero_convention(self):
        """Esegue due fit su una piccola matrice sintetica con seed identico e un thread,
        confrontando centri e predizioni esattamente. Verifica anche Jaccard per due insiemi
        vuoti e per un vuoto confrontato con un insieme non vuoto."""
        x = np.tile(np.array([[0,0,0],[1,1,0],[1,0,1],[0,1,1]]), (20,1))
        with threadpool_limits(limits=1):
            a = fit_kmeans(x,3,self.cfg['seed'])
            b = fit_kmeans(x,3,self.cfg['seed'])
        self.assertTrue(np.array_equal(a.cluster_centers_,b.cluster_centers_))
        self.assertTrue(np.array_equal(predict_kmeans(a,x),predict_kmeans(b,x)))
        self.assertTrue(np.array_equal(jaccard(np.array([[0,0],[0,1]]),
                                                np.array([[0,0],[0,1]])),[[0,1],[1,0]]))

    def test_reproducibility_manifest(self):
        """Verifica l'hash degli aggregati di clustering pubblicati. In presenza della radice
        esterna controlla inoltre gli hash degli input e degli output salvati nell'audit di
        quella specifica esecuzione."""
        manifest = json.loads((HERE/'manifests/scientific_sha256.json').read_text())
        cluster_files = {k:v for k,v in manifest.items() if k.startswith('results/clustering/')}
        self.assertTrue(cluster_files)
        for relative, expected in cluster_files.items():
            self.assertEqual(digest(HERE/relative),expected,relative)
        if REPLAY != HERE:
            audit = json.loads((RESULTS/'audit.json').read_text())
            for relative, expected in audit['input_sha256'].items():
                self.assertEqual(digest(REPLAY/relative),expected,relative)
            for filename, expected in audit['result_sha256'].items():
                self.assertEqual(digest(RESULTS/filename),expected,filename)
