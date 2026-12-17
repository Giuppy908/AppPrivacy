"""Test di regressione per final 4f. Le asserzioni esistenti verificano le proprietà descritte
nei singoli metodi."""
import csv
import hashlib
from html import unescape
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if any(find_spec(name) is None for name in ('numpy','matplotlib')):
    raise unittest.SkipTest('Install the AppPrivacy plotting dependencies.')
import numpy as np

HERE=Path(__file__).resolve().parents[1]
ROOT=Path(os.environ.get('APPPRIVACY_TEST_ROOT',HERE))
ART=Path(os.environ.get('APPPRIVACY_FINAL_ROOT',HERE))
FIG=ART/'figures'
sys.path.insert(0,str(HERE/'src'))
from riepiloghi_clustering import cluster_payload, features_selection
from riepiloghi_coorti import source_data
from genera_figure_clustering_privacy import FEATURES

SVG='{http://www.w3.org/2000/svg}'
DRAW='{http://schemas.openxmlformats.org/drawingml/2006/main}'

def load_svg(name):
    """Carica una figura pubblicata e restituisce la radice XML, usata per individuare gruppi grafici e
    riferimenti ai marker."""
    return ET.parse(FIG/(name+'.svg')).getroot()

def positions(root,gid):
    """Cerca il gruppo con identificatore gid e restituisce coordinate x/y testuali degli
    elementi SVG use che le possiedono. Il confronto esatto controlla che i marker riusino la
    stessa posizione tra varianti."""
    group=root.find(f".//*[@id='{gid}']")
    return [(e.get('x'),e.get('y')) for e in group.iter(SVG+'use') if e.get('x')]

def rows(relative):
    """Legge il CSV relativo alla radice degli input del test, separata dalla radice degli
    artefatti quando sono configurati ambienti di replay."""
    with (ROOT/relative).open(newline='',encoding='utf-8') as stream:
        return list(csv.DictReader(stream))

class FigureTest(unittest.TestCase):
    """Verifica i valori rappresentati nelle figure, la geometria dei marker e
    la provenienza dell’artefatto approvato."""
    @classmethod
    def setUpClass(cls):
        """Legge la ricevuta numerica e ricostruisce il payload da confrontare con gli input
        scientifici. Condivide queste due fixture fra i metodi."""
        cls.values=json.loads((FIG/'figure_values.json').read_text())
        cls.cluster=cluster_payload(ROOT)

    def test_population_overlap_waterfall_and_digits(self):
        """Verifica dati della popolazione e trasformazioni mostrate nel deck, inclusi
        conteggi e termini ponderati."""
        pop,_,pairs,(start,end,terms),_=source_data(ROOT)
        self.assertEqual(self.values['population'],list(pop))
        self.assertEqual(sum(int(r['total']) for r in pairs),66673)
        self.assertEqual(start+sum(term[3] for term in terms),end)
        self.assertEqual(self.values['waterfall']['contributions_pp'],[float(term[3]) for term in terms])
        self.assertEqual([self.values['waterfall'][x] for x in ('start_pct','end_pct')],[float(start),float(end)])
        for file,checks in [('population',[f'{e:,}' for e in (pop[0],pop[1],pop[2],pop[4])]),
                            ('overlap',[f'{int(r["total"]):,}' for r in pairs]),
                            ('waterfall',['26.0%','39.9%','+13.93','+0.02','−0.03']),
                            ('weighted_contributions',['61.3%','+13.92 pp'])]:
            svg=unescape((FIG/(file+'.svg')).read_text())
            for value in checks:
                self.assertIn(f'<!-- {value}',svg)

    def test_pca_positions_and_frequency(self):
        """Verifica centri, profili e dischi ponderati dell’SVG approvato."""
        n,z,flow,heat,load,var,xy,ids,freq,centroids,*_=self.cluster
        self.assertEqual(self.values['pca_profiles'],len(xy))
        self.assertEqual(freq.sum(),146070)
        self.assertEqual(round(var.sum(),1),60.4)
        np.testing.assert_array_equal(self.values['explained_pct'],var)
        np.testing.assert_allclose(self.values['projected_centroids'],centroids,rtol=0,atol=2e-10)
        dual=load_svg('pca_dual')
        for c in range(1,6):
            with self.subTest(cluster=c):
                points=positions(dual,f'distinct_profiles_C{c}')
                self.assertEqual(len(points),int((ids==c-1).sum()))
                self.assertTrue(all(np.isfinite(float(x)) and np.isfinite(float(y)) for x,y in points))
                self.assertTrue(positions(dual,f'centroid_C{c}'))
        self.assertIsNotNone(dual.find(".//*[@id='frequency_discs']"))
        self.assertEqual(self.values['pca_marker_scale_pt2_per_app'],.019)

    def test_heatmaps_flow_and_palette(self):
        """Confronta frequenze, flussi e codifiche visive con le fonti tabulari e con le
        configurazioni salvate."""
        n,z,flow,heat,*_=self.cluster
        self.assertEqual(flow.sum(),146070)
        np.testing.assert_array_equal(flow,self.values['flow'])
        np.testing.assert_array_equal(n,self.values['cluster_count'])
        np.testing.assert_array_equal(z,self.values['cluster_zero'])
        np.testing.assert_array_equal(heat,self.values['cluster_percent'])
        self.assertEqual(self.values['cluster_selection'],[FEATURES[i] for i in features_selection(heat)])
        linked=rows('results/phase2/linked_data.csv')
        type_ids=[r['data_type'] for r in linked if r['rule']=='exclusive' and r['genre']=='Games']
        genres=['Games','Social Networking','Health & Fitness','Entertainment']
        actual=[[next(float(r['linked_pct']) for r in linked if r['rule']=='exclusive' and
                      r['genre']==g and r['data_type']==k) for g in genres] for k in type_ids]
        np.testing.assert_array_equal(actual,self.values['linked_percent'])
        expected={c.lower() for c in self.values['palettes'][self.values['selected_palette']]}
        for name in ('pca_dual','cluster_heatmap','alluvial'):
            svg=(FIG/(name+'.svg')).read_text().lower()
            self.assertTrue(all(c in svg for c in expected),name)

    def test_deck_has_editable_schematics(self):
        """Controlla struttura PPTX pubblica, forme native e ordine del file approvato."""
        mapping=json.loads((ART/'presentation/slide_map.json').read_text())
        self.assertEqual(sum(p['part']=='Main' for p in mapping),20)
        self.assertEqual(len(mapping),26)
        with ZipFile(ART/'presentation/AppPrivacy.pptx') as pkg:
            self.assertIsNone(pkg.testzip())
            def content(page):
                """Restituisce il testo nativo della slide indicata leggendo i nodi DrawingML a:t
                nell'archivio PPTX. Non dipende dall'estrazione del PDF."""
                e=ET.fromstring(pkg.read(f'ppt/slides/slide{page}.xml'))
                return ' '.join(t.text or '' for t in e.iter(DRAW+'t'))
            cover=content(1)
            for name in ('Giuseppe Corasaniti','Giuseppe Favata','Matteo Toso'):
                self.assertIn(name,cover)
            for name in ('Prime Video','Disney+','Usage Data','No tracking entry'):
                self.assertIn(name,content(13))
            slide_20 = ET.fromstring(pkg.read('ppt/slides/slide20.xml'))
            paragraphs = [''.join(t.text or '' for t in p.iter(DRAW+'t'))
                          for p in slide_20.iter(DRAW+'p')]
            self.assertIn('Your privacy starts with informed choices', paragraphs)
    def test_scientific_manifest(self):
        """Verifica le impronte delle tabelle e delle figure conservate nella repository."""
        protected=json.loads((ART/'manifests/scientific_sha256.json').read_text())
        self.assertTrue(protected)
        for rel,expected in protected.items():
            with (ART/rel).open('rb') as f:
                self.assertEqual(hashlib.file_digest(f,'sha256').hexdigest(),expected,rel)

if __name__=='__main__':
    unittest.main()
