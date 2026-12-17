"""Esporta e verifica il PDF vettoriale della presentazione AppPrivacy approvata."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import posixpath
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile

from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import ContentStream, FloatObject, TextStringObject

from verifica_presentazione import NS, RID, validate


ROOT = Path(__file__).resolve().parents[1]
PPTX = ROOT / 'presentation/AppPrivacy.pptx'
REFERENCE = ROOT / 'presentation/AppPrivacy.pdf'
APPROVED_PPTX = '08ff069cf2b867f2a5652c4ceed2561685a7bbbbac89a0716c35143d3f29af09'
EMBED = "{"+NS["r"]+"}embed"
EMF_PAGES = {8, 9, 11, 12, 14, 24}
SVG_PAGES = {5, 6, 10, 15, 16, 17, 18, 21, 22, 23, 25}
# Posizione relativa del bordo destro osservato nel riferimento PowerPoint.
# Le frazioni derivano dalle coordinate orizzontali sul raster a 600 px.
TITLE_EDGES = {21: 582 / 600, 24: 511 / 600}


class ExportError(Exception):
    """Errore che impedisce di consegnare un'esportazione validata."""


def run_tool(command, **kwargs):
    """Esegue un programma locale e conserva il suo messaggio in caso di errore."""
    result = subprocess.run(command, capture_output=True, text=True, timeout=180, **kwargs)
    if result.returncode:
        raise ExportError(result.stderr.strip() or result.stdout.strip() or command[0])
    return result.stdout.strip()


def convert_with_impress(soffice, work, source):
    """Isola il profilo e rende disponibili i due file Inter distribuiti nel progetto."""
    fonts = ROOT / 'presentation/fonts'
    if any(not (fonts / name).is_file() for name in ('Inter-Regular.ttf', 'Inter-Bold.ttf')):
        raise ExportError('Mancano i font Inter Regular o Bold in presentation/fonts.')
    config = work / 'fonts.conf'
    config.write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n'
        f'<fontconfig><dir>{escape(str(fonts))}</dir>'
        f'<cachedir>{escape(str(work / "font-cache"))}</cachedir></fontconfig>\n',
        encoding='utf-8',
    )
    env = dict(os.environ, FONTCONFIG_FILE=str(config))
    filters = json.dumps({
        'ExportNotesPages': {'type': 'boolean', 'value': 'false'},
        'ExportHiddenSlides': {'type': 'boolean', 'value': 'false'},
    }, separators=(',', ':'))
    run_tool([soffice, f'-env:UserInstallation={(work / "profile").as_uri()}',
              '--headless', '--convert-to', 'pdf:impress_pdf_Export:' + filters,
              '--outdir', str(work), str(source)], env=env)
    exported = work / 'AppPrivacy.pdf'
    if not exported.is_file():
        raise ExportError('LibreOffice non ha scritto il PDF. Verifica il percorso di soffice.')
    return exported


def relationships(package, part):
    """Restituisce le relazioni OPC del part, indicizzate dall'identificativo XML."""
    parent, name = posixpath.split(part)
    xml = ET.fromstring(package.read(f'{parent}/_rels/{name}.rels'))
    return {entry.attrib['Id']: entry.attrib['Target'] for entry in xml}


def restore_vectors(source, writer):
    """Recupera i PDF originali dai sei EMF e applica le coordinate OOXML ai vettori."""
    with ZipFile(source) as pkg:
        damaged = pkg.testzip()
        if damaged is not None:
            raise ExportError(f'Part corrotto nel PowerPoint: {damaged}')
        master = 'ppt/presentation.xml'
        deck = ET.fromstring(pkg.read(master))
        dimension = deck.find('p:sldSz', NS).attrib
        links = relationships(pkg, master)
        order = [posixpath.normpath(posixpath.join('ppt', links[slide.attrib[RID]]))
                 for slide in deck.find('p:sldIdLst', NS)]
        if len(order) != 26 or len(set(order)) != 26 or len(writer.pages) != 26:
            raise ExportError('Attese 26 slide distinte e 26 pagine esportate senza note.')
        emf_pages, svg_pages = set(), set()
        for number, (part, page) in enumerate(zip(order, writer.pages), 1):
            tree = ET.fromstring(pkg.read(part))
            routes = relationships(pkg, part)
            width, height = float(page.mediabox.width), float(page.mediabox.height)
            if abs(width / height - int(dimension['cx']) / int(dimension['cy'])) > 0.001:
                raise ExportError(f'Rapporto d’aspetto inatteso a pagina {number}.')
            # Gli SVG di Office sono relazioni in un'estensione del nodo
            # blip e possono appartenere a forme raggruppate.
            if any(target.endswith('.svg') for target in routes.values()):
                svg_pages.add(number)
            for picture in tree.findall('p:cSld/p:spTree/p:pic', NS):
                blip = picture.find('p:blipFill/a:blip', NS)
                target = routes.get(blip.get(EMBED), '')
                if not target.endswith('.emf'):
                    continue
                transform = picture.find('p:spPr/a:xfrm', NS)
                if (number in emf_pages or transform.attrib
                        or picture.find('p:blipFill/a:srcRect', NS) is not None):
                    raise ExportError(f'Geometria EMF non supportata a pagina {number}.')
                name = posixpath.normpath(posixpath.join(posixpath.dirname(part), target))
                emf = pkg.read(name)
                # Office include il flusso PDF del grafico nel contenitore EMF.
                # Si conserva quel contenuto originale, con testo e tracciati.
                start, end = emf.find(b'%PDF-'), emf.rfind(b'%%EOF')
                if start < 0 or end < start:
                    raise ExportError(f'Flusso PDF mancante in {name}.')
                embedded = PdfReader(BytesIO(emf[start:end + 5] + b'\n'))
                if len(embedded.pages) != 1 or embedded.pages[0].rotation:
                    raise ExportError(f'Formato PDF inatteso in {name}.')
                shape = embedded.pages[0]
                offset = transform.find('a:off', NS).attrib
                extent = transform.find('a:ext', NS).attrib
                x, w = (int(value) * width / int(dimension['cx'])
                        for value in (offset['x'], extent['cx']))
                y, h = (int(value) * height / int(dimension['cy'])
                        for value in (offset['y'], extent['cy']))
                if min(x, y, w, h) < 0 or x + w > width or y + h > height:
                    raise ExportError(f'Rettangolo EMF fuori pagina: {number}.')
                box = shape.mediabox
                placement = (Transformation().translate(-float(box.left), -float(box.bottom))
                             .scale(w / float(box.width), h / float(box.height))
                             .translate(x, height - y - h))
                page.merge_transformed_page(shape, placement, over=True, expand=False)
                emf_pages.add(number)
        if emf_pages != EMF_PAGES or svg_pages != SVG_PAGES:
            raise ExportError('L’inventario SVG/EMF non corrisponde al PowerPoint approvato.')
        for number in SVG_PAGES:
            operations = writer.pages[number - 1].get_contents().operations
            if sum(op in (b'm', b'l', b'c', b're') for _, op in operations) < 1000:
                raise ExportError(f'Grafico SVG assente o non vettoriale a pagina {number}.')


def fit_titles(writer):
    """Applica la correzione orizzontale ai soli due titoli del PPTX con SHA fissato."""
    for number, right in TITLE_EDGES.items():
        page = writer.pages[number - 1]
        stream = ContentStream(page.get_contents(), writer)
        ops = stream.operations
        positions = [i for i, (args, op) in enumerate(ops)
                     if op == b'Tf' and 39.9 < float(args[1]) < 40.1
                     and ops[i - 1][1] == b'Td' and 442 < float(ops[i - 1][0][1]) < 443]
        if len(positions) != 1:
            raise ExportError(f'Il titolo a pagina {number} non ha gli operatori PDF attesi.')
        i = positions[0]
        if ops[i + 1][1] != b'TJ' or ops[i + 2][1] != b'ET':
            raise ExportError(f'Sequenza di scrittura inattesa a pagina {number}.')
        font_id, size = ops[i][0]
        font = page['/Resources']['/Font'][font_id]
        if not font['/BaseFont'].endswith('+Inter-Bold'):
            raise ExportError(f'Inter Bold non disponibile a pagina {number}.')
        units = 0.0
        for item in ops[i + 1][0][0]:
            if isinstance(item, (bytes, TextStringObject)):
                glyphs = item if isinstance(item, bytes) else item.original_bytes
                units += sum(font['/Widths'][code - font['/FirstChar']] for code in glyphs)
            else:
                units -= float(item)
        width = units * float(size) / 1000
        x = float(ops[i - 1][0][0])
        scale = (right * float(page.mediabox.width) - x) / width
        if not 0.8 <= scale <= 0.97:
            raise ExportError(f'Larghezza del titolo fuori dai limiti a pagina {number}.')
        # Tz si applica al singolo TJ. Corpo, font, testo e linea di base
        # rimangono quelli dell'esportazione. Il reset protegge il resto della pagina.
        ops.insert(i + 2, ([FloatObject(100)], b'Tz'))
        ops.insert(i + 1, ([FloatObject(100 * scale)], b'Tz'))
        page.replace_contents(stream)


def validate_output(work, pdf, reference):
    """Verifica link, font e corrispondenza pixel per pixel delle 26 pagine."""
    validate(work / 'source/AppPrivacy.pptx', pdf, ROOT / 'presentation/slide_links.json')
    for number, page in enumerate(PdfReader(pdf).pages, 1):
        fonts = page['/Resources']['/Font']
        for ref in fonts.values():
            font = ref.get_object()
            if not str(font['/BaseFont']).endswith(('+Inter-Regular', '+Inter-Bold')):
                raise ExportError(f'Font sostituito a pagina {number}: {font["/BaseFont"]}.')
            descriptor = font.get('/FontDescriptor')
            if descriptor is None and '/DescendantFonts' in font:
                descriptor = font['/DescendantFonts'][0].get_object().get('/FontDescriptor')
            if descriptor is None or not any(k in descriptor.get_object()
                                             for k in ('/FontFile', '/FontFile2', '/FontFile3')):
                raise ExportError(f'Font non incorporato a pagina {number}.')
    for label, artifact in (('approved', reference), ('export', pdf)):
        run_tool(['pdftoppm', '-scale-to', '1000', str(artifact), str(work / label)])
    for number in range(1, 27):
        old = (work / f'approved-{number:02}.ppm').read_bytes()
        new = (work / f'export-{number:02}.ppm').read_bytes()
        if sha256(old).digest() != sha256(new).digest():
            raise ExportError(f'Pagina {number} visivamente diversa dal riferimento approvato.')


def main():
    """Controlla gli input e sostituisce la destinazione solo dopo esito positivo."""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--soffice', default='soffice', help='Executable or path to LibreOffice soffice')
    cli.add_argument('--output', type=Path, default=ROOT / 'build/AppPrivacy.pdf')
    args = cli.parse_args()
    output = args.output.resolve()
    try:
        if output.suffix.lower() != '.pdf' or output == REFERENCE.resolve():
            raise ExportError('Scegli una destinazione PDF diversa dall’artefatto approvato.')
        original = PPTX.read_bytes()
        if sha256(original).hexdigest() != APPROVED_PPTX:
            raise ExportError('SHA-256 del PPTX non supportato. Rivaluta la geometria e il riferimento.')
        manifest = json.loads((ROOT / 'manifests/presentation_sha256.json').read_text())
        reference = REFERENCE.read_bytes()
        if sha256(reference).hexdigest() != manifest['presentation/AppPrivacy.pdf']:
            raise ExportError('Il PDF di riferimento non coincide con il manifest di presentazione.')
        soffice = shutil.which(args.soffice)
        if soffice is None or shutil.which('pdftoppm') is None:
            raise ExportError('Sono necessari LibreOffice (--soffice) e Poppler (pdftoppm).')
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix='.appprivacy-pdf-', dir=output.parent) as scratch:
            work = Path(scratch)
            source = work / 'source/AppPrivacy.pptx'
            source.parent.mkdir()
            source.write_bytes(original)
            base = convert_with_impress(soffice, work, source)
            writer = PdfWriter(clone_from=base)
            restore_vectors(source, writer)
            fit_titles(writer)
            pdf = work / 'verified.pdf'
            writer.write(pdf)
            approved = work / 'reference.pdf'
            approved.write_bytes(reference)
            validate_output(work, pdf, approved)
            if PPTX.read_bytes() != original:
                raise ExportError('Il PowerPoint è cambiato durante l’esportazione.')
            pdf.replace(output)
    except AssertionError as error:
        cli.exit(1, f'Validazione PPTX/PDF o collegamenti non riuscita. {error}\n')
    except (ExportError, OSError, subprocess.SubprocessError, ValueError, KeyError) as error:
        cli.exit(1, f'Esportazione annullata. {error}\n')
    print(f'{output} (26 pagine, 17 grafici verificati e 21 collegamenti)')


if __name__ == '__main__':
    main()
