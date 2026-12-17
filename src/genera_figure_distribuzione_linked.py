"""Produce le figure storiche F12 e F13 a partire da distribution.csv e summary.csv. ReportLab
disegna i PDF con i font statici Inter, Poppler li rasterizza in PNG. F12 mostra la massa
discreta esclusiva e F13 confronta le cumulate. Non stima statistiche nuove. Gli output
vengono scritti nella directory del chiamante e possono sostituire file esistenti."""
import argparse
import csv
from pathlib import Path
import subprocess

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

INK = "#151922"
MUTED = "#435064"
GRID = "#D6DFEC"
GRAPH = "#33445D"
TEAL = "#087F8C"
BLUE = "#2345B5"
W, H = 960, 600


def rows(file):
    """Legge il CSV indicato da Path. Restituisce tutti i record come dizionari di stringhe
    nell’ordine del file. I valori sono convertiti in numeri dove ne viene calcolata la
    geometria. Errori di lettura propagano."""
    with file.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def text(c, x, y, value, size=15, color=INK, bold=False, align="left"):
    """Scrive una stringa sul Canvas con coordinate di pagina, dimensione, colore,
    allineamento e peso. ReportLab usa un’origine in basso a sinistra. H−y riflette la coordinata verticale dell’ancora, mentre x resta immutata. Aggiorna
    lo stato grafico e restituisce None. Un allineamento diverso dai tre ammessi non trova
    una chiave valida."""
    c.setFillColor(HexColor(color))
    c.setFont("InterBold" if bold else "Inter", size)
    draw = {"left": c.drawString, "center": c.drawCentredString,
            "right": c.drawRightString}[align]
    draw(x, H-y, value)


def rect(c, x, y, width, height, color):
    """Disegna un rettangolo pieno usando H−y−height per convertire l’angolo superiore nella coordinata inferiore di ReportLab.
    Riceve posizione, larghezza e altezza in punti PDF. Restituisce None."""
    c.setFillColor(HexColor(color))
    c.rect(x, H-y-height, width, height, stroke=0, fill=1)


def line(c, x1, y1, x2, y2, color, width=1, dash=()):
    """Disegna un segmento tra due coppie di coordinate, con colore, spessore e eventuale
    sequenza di trattini. Ripristina la linea continua per i tratti successivi e
    restituisce None."""
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(width)
    c.setDash(list(dash))
    c.line(x1, H-y1, x2, H-y2)
    c.setDash([])


def hatch(c, x, y, width, height, step=4.8):
    """Traccia diagonali equidistanti limitate al rettangolo dato. Usa un passo positivo e
    salta i segmenti quasi nulli. Il tratteggio distingue il sottoinsieme DNC anche senza
    affidarsi al colore. Restituisce None."""
    offset = -height + step / 2
    while offset < width:
        start, end = max(0, -offset), min(height, width-offset)
        if end - start > .3:
            line(c, x+offset+start, y+height-start, x+offset+end, y+height-end, "#A4CED2", .4)
        offset += step


# La mappa in coordinate PDF usa punti tipografici con l’origine in basso a sinistra e traduce le frazioni su assi comuni
def chart(c, x, y, mode, genre, points, stats):
    """Disegna un pannello alle coordinate x,y. Riceve la modalità, il nome del genere, una o due
    liste di righe ordinate per k e le sintesi corrispondenti. In modalità mass scala quote
    esatte, in cumulativa traccia due ECDF. Presume A positivo e una griglia da 0 a 14.
    Aggiorna il Canvas senza salvarlo.

    In modalità cumulativa l'asse orizzontale è il numero intero di tipi fino a 14. Il tratto
    orizzontale dopo ciascun salto mantiene F(k) costante fino alla soglia successiva; il
    tratteggio distingue la regola inclusiva senza sostituire le etichette delle due curve."""
    # width e height sono la larghezza e altezza dell’area dati in punti PDF, separate da titoli e margini
    width, height = 383, 111
    # L’angolo del pannello include margini per le etichette; base è il riferimento verticale dello zero
    left, top = x+44, y+37
    base = top+height
    # La massa con scala comune 0–80% mette a confronto le barre, mentre l’ECDF richiede 0–100%
    max_pct = 80 if mode == "mass" else 100
    # Quindici spazi di pari ampiezza per la massa; le soglie ECDF sono quattordici intervalli fra 0 e 14
    spacing = width / 15
    text(c, x, y+14, genre, 18, bold=True)
    titles = (f"n = {int(stats[0]['analyzable']):,}  |  Median {stats[0]['median']}"
              if mode == "mass" else
              f"Exclusive n = {int(stats[0]['analyzable']):,}  |  Inclusive n = {int(stats[1]['analyzable']):,}")
    text(c, left+width, y+13, titles, 11, MUTED, align="right")
    for value in (0, max_pct/2, max_pct):
        pos = base-height*value/max_pct
        line(c, left, pos, left+width, pos, GRID)
        text(c, left-7, pos+4, f"{value:g}%", 11, MUTED, align="right")
    for k in range(0, 15, 2):
        # Le etichette della massa sono centrate sulle barre, nella cumulata indicano la soglia
        # esatta del salto
        at = left+(k+.5)*spacing if mode == "mass" else left+k*width/14
        text(c, at, base+18, str(k), 11, MUTED, align="center")
    if mode == "mass":
        for point in points[0]:
            count = int(point["linked_type_count"])
            # La quota scala linearmente l’altezza entro il dominio comune; la larghezza fissa evita una seconda codifica
            height_at = height*float(point["pct"])/max_pct
            # L’altezza DNC è una quota di A, quindi è direttamente leggibile come parte della
            # barra zero
            dnc = height*(100*int(point["zero_data_not_collected"])/int(point["analyzable"]))/max_pct
            at = left+(count+.5)*spacing
            rect(c, at-.3*spacing, base-height_at, .6*spacing, height_at, GRAPH)
            if dnc:
                rect(c, at-.3*spacing, base-dnc, .6*spacing, dnc, TEAL)
                hatch(c, at-.3*spacing, base-dnc, .6*spacing, dnc)
        text(c, left+width-2, top+19, f"Zero types: {float(stats[0]['zero_pct']):.1f}%", 13,
             bold=True, align="right")
    else:
        for i, series in enumerate(points):
            # Colore e tratteggio distinguono le regole anche quando le curve si sovrappongono
            color, dash = ((GRAPH, ()), (TEAL, (4, 3)))[i]
            previous = base
            for point in series:
                k = int(point["linked_type_count"])
                at = left+k*width/14
                now = base-height*float(point["cumulative_pct"])/100
                # Tra due interi il valore resta costante; la quota cambia verticalmente
                # all’intero successivo
                if k:
                    line(c, at-width/14, previous, at, previous, color, 1.7, dash)
                line(c, at, previous, at, now, color, 1.7, dash)
                previous = now
            # Cerchio e quadrato marcano la quota iniziale di ciascuna regola a k=0
            zero = float(stats[i]["zero_pct"])
            c.setFillColor(HexColor(color))
            if i:
                rect(c, left-2, base-height*zero/100-2, 4, 4, color)
            else:
                c.circle(left, H-(base-height*zero/100), 2.4, stroke=0, fill=1)


# Il PDF storico usa coordinate di pagina e font registrati; l’ECDF della presentazione è generata separatamente con Matplotlib
def figure(root, output, mode):
    """Carica i due CSV sotto root, raggruppa per genere e regola e salva una pagina PDF e il
    corrispondente PNG nella directory output. Sceglie modalità e nomi dei file tramite
    mode. Restituisce None. Se Poppler fallisce solleva un errore lasciando il PDF già
    creato."""
    result = root / "results/linked_distribution"
    table = rows(result / "distribution.csv")
    stats = rows(result / "summary.csv")
    # dict.fromkeys elimina la duplicazione delle due regole senza perdere l’ordine dei generi del
    # CSV
    genres = list(dict.fromkeys(r["genre"] for r in stats))
    filename = ("12_linked_type_distribution" if mode == "mass"
                else "13_linked_type_distribution_sensitivity")
    pdf = output / f"{filename}.pdf"
    # L’opzione invariant rende stabili elementi di metadati come la data per confronti ripetibili
    c = Canvas(str(pdf), pagesize=(W, H), invariant=1, pageCompression=1)
    if mode == "mass":
        title = "The number of linked data types varies within genres"
        subtitle = "Exclusive groups  |  Share of apps with an analyzable label"
        rect(c, 612, 112, 11, 11, TEAL)
        hatch(c, 612, 112, 11, 11)
        text(c, 630, 122, "Explicit Data Not Collected within zero", 13)
    else:
        title = "Shared apps change the distribution most in Entertainment"
        subtitle = "Cumulative share of apps with an analyzable label at each number of linked types"
        line(c, 600, 118, 626, 118, GRAPH, 1.8)
        text(c, 635, 122, "Exclusive", 13)
        line(c, 732, 118, 758, 118, TEAL, 1.8, (4, 3))
        text(c, 767, 122, "Inclusive", 13)
    c.setTitle(title)
    text(c, 37, 57, title, 26, bold=True)
    text(c, 38, 84, subtitle, 15, MUTED)
    for i, genre in enumerate(genres):
        x, y = 38 + (i % 2)*456, 136 + (i // 2)*193
        rules = ("exclusive",) if mode == "mass" else ("exclusive", "inclusive")
        points = [sorted((r for r in table if r["genre"] == genre and r["rule"] == rule),
                         key=lambda r: int(r["linked_type_count"])) for rule in rules]
        grouped = [next(r for r in stats if r["genre"] == genre and r["rule"] == rule)
                   for rule in rules]
        chart(c, x, y, mode, genre, points, grouped)
    text(c, W/2, 527, "Distinct data types declared as linked per app", 14,
         color=MUTED, bold=True, align="center")
    line(c, 38, 544, 920, 544, GRID, .75)
    if mode == "mass":
        note = "Zero counts an analyzable label with no linked types. Missing or ambiguous labels are excluded."
    else:
        note = "A step gives the share of apps with at most k types. The two rules use the same snapshot."
    text(c, 38, 566, note, 12, MUTED)
    text(c, 38, 586, "U.S. iOS App Store, January 2024  |  Ali et al., public release 8d07b6a", 11, MUTED)
    c.save()
    # La rasterizzazione è una fase separata dal PDF vettoriale e dipende dal binario Poppler
    # disponibile
    subprocess.run(["pdftoppm", "-singlefile", "-scale-to", "1920", "-png",
                    pdf, output / filename], check=True)


def main():
    """Legge radice, destinazione e directory dei font. Registra Inter Regular e Bold, crea la
    destinazione e genera le due modalità. Restituisce None e propaga gli errori di font,
    file e processo esterno."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--font-dir", type=Path)
    args = parser.parse_args()
    fonts = args.font_dir or args.root / "presentation/fonts"
    pdfmetrics.registerFont(TTFont("Inter", fonts / "Inter-Regular.ttf"))
    pdfmetrics.registerFont(TTFont("InterBold", fonts / "Inter-Bold.ttf"))
    out = args.output_dir or args.root / "figures/final"
    out.mkdir(parents=True, exist_ok=True)
    for mode in ("mass", "cumulative"):
        figure(args.root, out, mode)


if __name__ == "__main__":
    main()
