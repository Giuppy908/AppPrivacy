"""Test di regressione per la presentazione approvata. Le asserzioni esistenti verificano le proprietà
descritte nei singoli metodi."""
from collections import Counter
import csv
from hashlib import file_digest
import json
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
PRESENTATION=ROOT/'presentation'
ARCHIVE=PRESENTATION/'archive'
CLUSTER=ROOT/'results/clustering'
DRAW='{http://schemas.openxmlformats.org/drawingml/2006/main}'
PML='{http://schemas.openxmlformats.org/presentationml/2006/main}'

def csv_rows(file):
    """Legge un CSV di risultati o tracciabilità e restituisce i record in ordine di file come
    dizionari con celle testuali."""
    with file.open(newline='',encoding='utf-8') as f:
        return list(csv.DictReader(f))

def sha256(file):
    """Calcola l'impronta esadecimale dei byte dell'artefatto per confrontarli con il manifest
    pubblico."""
    with file.open('rb') as f:
        return file_digest(f,'sha256').hexdigest()

class FinalReleaseTests(unittest.TestCase):
    """Verifica contratti della candidata, fra cui navigazione, fonti, conservazione
    dell’SVG PCA e registro scientifico."""
    def test_feature_vectors_and_c1_reconcile_from_original_assignments(self):
        """Verifica frequenze pubbliche aggregate, 1.939 profili distinti, conteggi DNC e non DNC
        in C1 e corrispondenza delle molteplicità PCA. L'assegnazione per ID è verificata
        separatamente nella suite con input esterni."""
        bins=[r for r in csv_rows(CLUSTER/'binary_profiles.csv') if r['scope']=='A']
        self.assertEqual(len({r['mask'] for r in bins}),1939)
        self.assertEqual(sum(int(r['n']) for r in bins),146070)
        self.assertEqual(next(int(r['n']) for r in bins if r['mask']=='0'),63230)
        c1=next(r for r in csv_rows(CLUSTER/'cluster_profiles.csv') if r['cluster']=='1')
        self.assertEqual(tuple(int(c1[k]) for k in ('zero','dnc','other_zero')),(63230,44238,18992))
        profiles=csv_rows(CLUSTER/'pca_coordinates.csv')
        self.assertEqual(sorted(int(r['apps']) for r in profiles),sorted(int(r['n']) for r in bins))
        self.assertIn(63230,[int(r['apps']) for r in profiles if r['cluster']=='1'])

    def test_recorded_model_rule_with_existing_diagnostics(self):
        """Ricalcola la regola di ammissibilità e selezione da CSV e confronta K e varianza PCA
        con la configurazione ufficiale."""
        rows=csv_rows(CLUSTER/'algorithm_comparison.csv')
        cfg=json.loads((CLUSTER/'configuration.json').read_text())
        for scope in ('A','B'):
            eligible=[r for r in rows if r['scope']==scope and r['method']=='K-Means'
                      and float(r['min_share'])>=.04]
            peak=max(float(r['sil_euclidean']) for r in eligible)
            candidates=[r for r in eligible if float(r['sil_euclidean'])>=peak-.025]
            stable=max(float(r['median_resample_ari']) for r in candidates)
            selected=min(int(r['setting']) for r in candidates if float(r['median_resample_ari'])>=stable-.025)
            self.assertEqual(selected,cfg[f'selected_{scope}_K'])
        self.assertEqual((cfg['selected_A_K'],cfg['selected_B_K']),(5,9))
        pca=csv_rows(CLUSTER/'pca_variance.csv')
        self.assertEqual([round(float(r['variance_explained'])*100,1) for r in pca[:2]], [41.2,19.2])
        self.assertEqual(round(float(pca[1]['cumulative'])*100,1),60.4)

    def test_canonical_text_sources_and_preserved_pca(self):
        """Verifica 26 slide visibili, testi e note finali, SVG esatto e link in entrambi i formati."""
        import sys
        sys.path.insert(0,str(ROOT/'src'))
        from verifica_presentazione import validate
        links=validate(PRESENTATION/'AppPrivacy.pptx',PRESENTATION/'AppPrivacy.pdf',
                       PRESENTATION/'slide_links.json')
        self.assertEqual(sum('url' in x for x in links),9)
        self.assertEqual({(x['page'],x['target']) for x in links if 'target' in x},
                         {(11,21),(14,22),(15,23),(16,24),(17,25),(20,26),
                          (21,11),(22,14),(23,15),(24,16),(25,17),(26,20)})
        mapping=json.loads((PRESENTATION/'slide_map.json').read_text())
        with ZipFile(PRESENTATION/'AppPrivacy.pptx') as deck:
            def slide(n):
                """Legge il testo visibile dal DrawingML."""
                e=ET.fromstring(deck.read(f'ppt/slides/slide{n}.xml'))
                return ' '.join(t.text or '' for t in e.iter(DRAW+'t'))
            self.assertIn('First five linked types in source order.',slide(14))
            self.assertIn('63,230 apps with an all-zero feature vector',slide(17))
            self.assertIn('76.1% of apps in C4 belong to Games.',slide(18))
            self.assertIn('What the data reveal',slide(19))
            slide_20 = ET.fromstring(deck.read('ppt/slides/slide20.xml'))
            paragraphs = [''.join(t.text or '' for t in p.iter(DRAW+'t'))
                          for p in slide_20.iter(DRAW+'p')]
            self.assertIn('Thank you', paragraphs)
            self.assertIn('8d07b6a42ad85939b6ae22e094c1b32058fdce55',slide(26))
            for record in mapping:
                number=record['page']
                figure=record['figure']
                rel=ET.fromstring(deck.read(f'ppt/slides/_rels/slide{number}.xml.rels'))
                media=[x.attrib['Target'].replace('../','ppt/',1) for x in rel
                       if x.attrib['Target'].endswith(('.svg','.emf'))]
                self.assertEqual(len(media),1 if figure else 0)
                if figure:
                    payload=deck.read(media[0])
                    expected=(ROOT/figure).read_bytes()
                    if media[0].endswith('.emf'):
                        # Office conserva il vettoriale PDF nel metafile. Il confronto
                        # ammette la sola terminazione di riga successiva al marcatore EOF.
                        payload=payload[payload.index(b'%PDF-'):payload.rindex(b'%%EOF')+5]
                        self.assertEqual(payload,expected.rstrip(b'\n'))
                    else:
                        self.assertEqual(payload,expected)
            # Il file approvato conserva placeholder delle note, senza testo
            # di un relatore. Si distinguono i numeri slide dalle note vere.
            for number in range(1,27):
                part=f'ppt/notesSlides/notesSlide{number}.xml'
                if part in deck.namelist():
                    note=ET.fromstring(deck.read(part))
                    for shape in note.findall('.//{*}sp'):
                        if any(x.get('type')=='body' for x in shape.findall('.//{*}ph')):
                            self.assertFalse(any((t.text or '').strip() for t in shape.iter(DRAW+'t')))

    def test_manifest_claim_and_digests(self):
        """Confronta le impronte e verifica basi distinte per DNC, tracking, bounds e flussi."""
        hashes=json.loads((ROOT/'manifests/presentation_sha256.json').read_text())
        self.assertTrue(hashes)
        for relative,expected in hashes.items():
            self.assertEqual(sha256(ROOT/relative),expected,relative)
        claims=csv_rows(ROOT/'docs/slide_claims_traceability.csv')
        self.assertEqual({int(row['slide']) for row in claims},set(range(1,27)))
        self.assertEqual(len([r for r in claims if r['slide']=='25']),90)
        bands=[r for r in claims if r['slide']=='18' and r['visual']=='Exact flow width']
        self.assertEqual(len(bands),20)
        self.assertEqual(sum(int(r['numerator']) for r in bands),146070)
        composition=next(r for r in claims if r['claim']=='Games fraction in C4')
        self.assertEqual(tuple(composition[k] for k in ('numerator','denominator','displayed_value')),
                         ('12725','16715','76.1%'))
        dnc=[r for r in claims if r['slide']=='8' and r['claim']=='Explicit Data Not Collected / All IDs']
        self.assertEqual(len(dnc),4)
        self.assertEqual({r['displayed_value'] for r in dnc},{'11.7%','10.4%','12.5%','15.6%'})
        for row in dnc:
            self.assertEqual(f"{int(row['numerator'])/int(row['denominator']):.1%}",row['displayed_value'])
        self.assertTrue(any(r['slide']=='13' and 'Usage Data' in r['displayed_value'] for r in claims))


if __name__=='__main__':
    unittest.main()
