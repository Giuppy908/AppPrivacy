"""Test di regressione per le visualizzazioni. Le asserzioni esistenti verificano le proprietà
descritte nei singoli metodi."""
import csv
from fractions import Fraction
import hashlib
from importlib.util import find_spec
import json
import os
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

if any(find_spec(n) is None for n in ('matplotlib','numpy')):
    raise unittest.SkipTest('Use requirements-clustering.txt for the visualization tests.')
import numpy as np

HERE=Path(__file__).resolve().parents[1]
ROOT=Path(os.environ.get('APPPRIVACY_TEST_ROOT',HERE))
sys.path.insert(0,str(HERE/'src'))
from riepiloghi_coorti import NAMES, source_data
from riepiloghi_clustering import cluster_payload, receptor_order
from genera_grafici import PALETTES
ART=Path(os.environ.get('APPPRIVACY_FIGURE_ROOT',HERE))
DER=ART/'results/figure_inputs'
BASE=ART/'figures'
VIS=BASE
REPLAY=Path(os.environ.get('APPPRIVACY_REPLAY_ROOT',ROOT))
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
P='{http://schemas.openxmlformats.org/presentationml/2006/main}'


def rows(p):
    """Legge una tabella di appoggio di supporto alle figure o dei risultati e restituisce record in ordine,
    con valori ancora testuali."""
    with p.open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))


def figure_contains(test, file, strings):
    """Cerca i testi attesi nei commenti leggibili di un SVG i cui glifi possono essere
    tracciati. È un controllo mirato dei riferimenti numerici e non una comparazione di tutti
    i pixel."""
    source=file.read_text().replace('&amp;', '&')
    for value in strings:
        # I testi SVG si conservano nei commenti anche quando i glifi Inter sono tracciati
        test.assertTrue(value in source, (file.name, value))


class VisualRedesignTest(unittest.TestCase):
    """Collega dati e prestazioni grafiche oggi pubblicati, conservando il controllo per righe
    sorgenti quando disponibili."""
    @classmethod
    def setUpClass(cls):
        """Calcola una volta il payload tabulare descrittivo e quello del clustering dai
        risultati verificati. Le asserzioni riutilizzano questi oggetti senza adattare nuovi
        modelli."""
        cls.base=source_data(ROOT)
        cls.clustering=cluster_payload(ROOT)

    def test_population_and_overlap_marks(self):
        """Controlla segni grafici e numerosità di coorti e overlap rispetto alle sorgenti
        validate."""
        pop,_,pairs,_,_=self.base
        self.assertEqual(list(pop),[1239593,412813,346140,66673,146070])
        self.assertEqual(pop[1],pop[2]+pop[3])
        self.assertEqual(sum(int(r['total']) for r in pairs),pop[3])
        self.assertEqual(sorted(int(r['total']) for r in pairs),[763,836,867,1039,4470,58698])
        figure_contains(self,BASE/'population.svg',[f'{p:,}' for p in (pop[0],pop[1],pop[2],pop[4])])
        figure_contains(self,BASE/'overlap.svg',[f'{int(r["total"]):,}' for r in pairs])

    def test_waterfall_reconstructs_rate(self):
        """Verifica che i termini ponderati ricostruiscano lo scarto osservato nella
        sensibilità Entertainment."""
        start,end,terms=self.base[3]
        self.assertEqual(start+sum(v[3] for v in terms),end)
        self.assertEqual(round(float(end-start),2),13.92)
        figure_contains(self,BASE/'waterfall.svg',
                        [f'{float(start):.1f}%',f'{float(end):.1f}%',*[f'{float(v[3]):+.2f}'.replace('-','−') for v in terms]])

    def test_signed_linked_changes(self):
        """Confronta scarti marginali linked e codifica del segno in figure di supporto alle figure."""
        values=dict(self.base[4])
        self.assertEqual(len(values),14)
        self.assertLess(values['contact_info'],0)
        self.assertEqual(round(values['usage_data'],2),6.09)
        figure_contains(self,BASE/'linked_sensitivity.svg',[*NAMES.values(),*[f'{v:+.2f}'.replace('-','−') for v in values.values()]])

    def test_streaming_against_original_rows(self):
        """Verifica che i due casi illustrativi siano coerenti con le righe originali e con i
        riepiloghi di fase 2."""
        reg={(r['app'],r['data_type']):[int(r['linked']),int(r['tracking_declared_for_type'])]
             for r in rows(DER/'streaming_fingerprint.csv')}
        key={'130813836':'Prime Video','130901045':'Disney+'}
        linked,tracking={k:set() for k in key},{k:set() for k in key}
        raw=REPLAY/'data/raw/app_store_labels.csv'
        if not raw.is_file():
            self.skipTest('Provide the pinned input via APPPRIVACY_REPLAY_ROOT to check original rows.')
        with raw.open(newline='',encoding='utf-8-sig') as file:
            table=csv.reader(file,strict=True)
            cols=next(table)
            positions=[cols.index('data_category_'+t) for t in NAMES]
            for row in table:
                k=row[0]
                if k not in key: continue
                present={n for n,i in zip(NAMES,positions,strict=True) if row[i]=='1'}
                if row[cols.index('privacy_type_linked')]=='1': linked[k]|=present
                if row[cols.index('privacy_type_track')]=='1': tracking[k]|=present
        for k,name in key.items():
            for n in NAMES:self.assertEqual(reg[name,n],[int(n in linked[k]),int(n in tracking[k])])
        with ZipFile(ART/'presentation/AppPrivacy.pptx') as deck:
            mapping=json.loads((ART/'presentation/slide_map.json').read_text())
            page=next(row['page'] for row in mapping if row['id']=='streaming')
            xml=deck.read(f'ppt/slides/slide{page}.xml').decode()
        for value in ('10','6','No tracking entry','Usage Data'):
            self.assertIn(value,xml)

    def test_cluster_sizes_and_heatmap_frequencies(self):
        """Verifica le numerosità chiuse dei cinque cluster, la base di ogni cella del CSV e i
        valori rappresentati nei grafici. La ricostruzione dei bit per singolo ID è un
        controllo separato della suite con assegnazioni locali."""
        n,z,_,heat,_,_,_,cid,freq,*_=self.clustering
        self.assertTrue(np.all(n==[65889,27424,21201,16715,14841]))
        self.assertEqual(z.sum(),63230)
        cfg=json.loads((ROOT/'results/clustering/configuration.json').read_text())
        source=rows(ROOT/'results/clustering/cluster_heatmap.csv')
        for row in source:
            cluster=int(row['cluster'])
            denominator=146070 if cluster==0 else n[cluster-1]
            self.assertEqual(int(row['denominator']),denominator)
            self.assertAlmostEqual(float(row['pct']),100*int(row['positive'])/denominator)
        self.assertEqual(len(source),90)
        self.assertEqual(set(cid),set(range(5)))
        self.assertEqual(len(set(PALETTES["Deep accents"])),5)
        figure_contains(self,VIS/'cluster_heatmap_full.svg',[f'{v:,}' for v in n])
        figure_contains(self,VIS/'pca_dual.svg',[f'{v:,}' for v in n])
        self.assertEqual(len(cfg['feature_order']),15)

    def test_alluvial_counts_and_both_denominators(self):
        """Verifica flussi e quote condizionate su entrambi i margini. Cambiare il denominatore
        altera la domanda scientifica."""
        n,_,flow,*_=self.clustering
        gen=flow.sum(axis=1)
        self.assertEqual(int(gen.sum()),146070)
        self.assertEqual(list(n),list(flow.sum(axis=0)))
        self.assertEqual(set(receptor_order(flow)),set(range(5)))
        g_order=['Games','Social Networking','Health & Fitness','Entertainment']
        flows=rows(DER/'alluvial_flows.csv')
        self.assertEqual(len(flows),20)
        pairs=rows(DER/'genre_conditionals.csv')
        self.assertEqual(len(pairs),20)
        for link,row in zip(flows,pairs,strict=True):
            i,j=g_order.index(row['genre']),int(row['cluster'])-1
            q=int(row['apps'])
            self.assertEqual(q,flow[i,j])
            self.assertEqual(q,int(link['apps']))
            self.assertAlmostEqual(float(row['p_cluster_given_genre_pct']),100*q/gen[i])
            self.assertAlmostEqual(float(row['p_genre_given_cluster_pct']),100*q/n[j])
        figure_contains(self,VIS/'alluvial.svg',[*(f'{count:,}' for count in gen),*(f'{count:,}' for count in n)])

    def test_pca_transform_centroids_and_sizes(self):
        """Ricostruisce coordinate e centroidi a partire dagli output e controlla la codifica
        delle frequenze nei grafici."""
        n,z,flow,heat,load,var,xy,cid,freq,projected,metrics,sens=self.clustering
        self.assertAlmostEqual(var.sum(),60.3725151521,places=7)
        self.assertEqual(int(freq.sum()),146070)
        self.assertEqual(len(xy),1939)
        derived=rows(DER/'projected_centroids.csv')
        for row,point,count in zip(derived,projected,n,strict=True):
            self.assertEqual(int(row['apps']),count)
            self.assertTrue(np.allclose([float(row['pc1']),float(row['pc2'])],point,atol=1e-12))
        figure_contains(self,VIS/'pca_dual.svg',['41.2%','19.2%'])

    def test_presentation_packages_and_native_text(self):
        """Verifica la struttura del pacchetto pubblico definitivo, il testo editabile e la presenza di
        17 figure incorporate come SVG o EMF con payload PDF."""
        placement=json.loads((ART/'presentation/slide_map.json').read_text())
        self.assertEqual(len(placement),26)
        with ZipFile(ART/'presentation/AppPrivacy.pptx') as z:
            self.assertIsNone(z.testzip())
            doc=ET.fromstring(z.read('ppt/presentation.xml'))
            self.assertEqual(len(doc.find(P+'sldIdLst')),26)
            for page in range(1,27):
                xml=ET.fromstring(z.read(f'ppt/slides/slide{page}.xml'))
                texts=[x.text for x in xml.iter(A+'t') if x.text]
                self.assertGreaterEqual(len(texts),3)
                if placement[page-1]["figure"]:
                    self.assertTrue(xml.findall('.//'+P+'pic'))
            self.assertEqual(len([f for f in z.namelist() if f.startswith('ppt/media/') and f.endswith(('.svg','.emf'))]),17)

    def test_preexisting_integrity(self):
        """Confronta i byte delle figure e dei risultati di supporto alle figure con il manifest scientifico
        pubblico. Controlla anche che nessun percorso manifestato includa metadati Finder."""
        manifest=json.loads((ART/'manifests/scientific_sha256.json').read_text())
        visuals={k:v for k,v in manifest.items() if k.startswith(('figures/','results/figure_inputs/'))}
        self.assertTrue(visuals)
        for relative,value in visuals.items():
            self.assertNotIn('.DS_Store',Path(relative).parts)
            with (ART/relative).open('rb') as f:
                self.assertEqual(hashlib.file_digest(f,'sha256').hexdigest(),value,relative)

