"""Verifica testo attivo, azioni, destinazioni e rettangoli PDF dei collegamenti del deck."""
import argparse
from collections import Counter
import json
from pathlib import Path
import posixpath
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pypdf import PdfReader

NS = {
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
}
RID = '{'+NS['r']+'}id'


def pptx_links(pptx):
    """Segue i riferimenti in ordine di presentazione. Ricava il numero di pagina dalla
    relazione al file effettivo, anziché presumere che il numero nel nome indichi la pagina."""
    with ZipFile(pptx) as pkg:
        assert pkg.testzip() is None

        def read(part):
            """Restituisce la radice XML del part obbligatorio."""
            return ET.fromstring(pkg.read(part))

        def relationships(part):
            """Indicizza le relazioni OPC sulla chiave usata dall’XML della slide."""
            folder, name = posixpath.split(part)
            return {rel.attrib['Id']:rel.attrib for rel in read(f'{folder}/_rels/{name}.rels')}

        order = read('ppt/presentation.xml').find('p:sldIdLst',NS)
        rel = relationships('ppt/presentation.xml')
        paths = ['ppt/'+rel[item.attrib[RID]]['Target'] for item in order]
        assert len(paths)==26 and len(set(paths))==len(paths)
        assert len([p for p in pkg.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',p)])==26
        positions = {path:i for i,path in enumerate(paths,1)}
        output = []
        for page,path in enumerate(paths,1):
            slide = read(path)
            assert slide.get('show','1') in ('true','1')
            rel = relationships(path)
            for run in slide.findall('.//a:r',NS):
                link = run.find('a:rPr/a:hlinkClick',NS)
                if link is None:
                    continue
                text = run.findtext('a:t',namespaces=NS)
                target = rel[link.attrib[RID]]
                if target.get('TargetMode')=='External':
                    assert target['Type'].endswith('/hyperlink')
                    output.append({'page':page,'label':text,'url':target['Target']})
                else:
                    assert target['Type'].endswith('/slide')
                    assert link.get('action')=='ppaction://hlinksldjump'
                    destination = posixpath.normpath(posixpath.join(posixpath.dirname(path),target['Target']))
                    output.append({'page':page,'label':text,'target':positions[destination]})
        return output


def pdf_links(pdf,expected):
    """Confronta le azioni interne e URI, verifica che i rettangoli siano visibili,
    disgiunti e associati alle destinazioni del PowerPoint approvato."""
    reader=PdfReader(pdf)
    assert len(reader.pages)==26
    indices={p.indirect_reference.idnum:i for i,p in enumerate(reader.pages,1)}
    output=[]
    for number,page in enumerate(reader.pages,1):
        height=float(page.mediabox.height)
        width=float(page.mediabox.width)
        rects=[]
        for ref in page.get('/Annots',[]):
            node=ref.get_object()
            assert node['/Subtype']=='/Link'
            action=node.get('/A',{})
            if action.get('/S')=='/URI':
                url=str(action['/URI'])
                parts=urlsplit(url)
                assert parts.scheme=='https' and parts.netloc and not any(c.isspace() for c in url)
                key,val='url',url
            else:
                dest=node.get('/Dest')
                if dest is None:
                    assert action.get('/S')=='/GoTo'
                    dest=action['/D']
                key,val='target',indices[dest[0].idnum]
            rect=tuple(float(v) for v in node['/Rect'])
            x0,y0,x1,y1=rect
            assert 0<=x0<x1<=width and 0<=y0<y1<=height
            assert all(x1<=a or b<=y0 or y1<=d or c<=x0 for a,b,c,d in rects)
            rects.append(rect)
            candidates=[e for e in expected if e['page']==number and e.get(key)==val]
            assert len(candidates)==1,(number,key,val)
            label=candidates[0]['label']
            output.append(dict(page=number,label=label,**{key:val},rect=[round(v,2) for v in rect]))
    return output


def validate(pptx,pdf,registry):
    """Richiede gli stessi link nel registro delle slide, nel PPTX e nel PDF."""
    expected=json.loads(registry.read_text())
    key=lambda row: (row['page'],row['label'],row.get('target'),row.get('url'))
    pptx_records=pptx_links(pptx)
    pdf_records=pdf_links(pdf,expected)
    assert Counter(map(key,pptx_records))==Counter(map(key,expected))
    assert Counter(map(key,pdf_records))==Counter(map(key,expected))
    assert len(expected)==21 and sum('target' in link for link in expected)==12
    return pdf_records


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('directory',type=Path,help='Directory containing the deck, PDF and link registry')
    args=cli.parse_args()
    folder=args.directory
    print(json.dumps(validate(folder/'AppPrivacy.pptx',folder/'AppPrivacy.pdf',folder/'slide_links.json'),
                     ensure_ascii=False,indent=2))
