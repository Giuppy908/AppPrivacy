"""Tema Inter e diagnostica del clustering a partire dalle metriche già salvate.

Questo modulo fornisce anche lettura CSV ed esportazione vettoriale e raster.
"""
import csv

import matplotlib as mpl
import numpy as np

# Il backend non interattivo permette di rieseguire la produzione grafica in un processo senza
# finestre
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import fontManager

INK = '#151922'
CLOUD = '#F5F6F8'
MUTED = '#435064'
BLUE = '#2345B5'
TEAL = '#087F8C'
GENRES = ('Games','Social Networking','Health & Fitness','Entertainment')
FEATURES = ('Declared tracking','Identifiers','Diagnostics','Usage Data','Contact Info',
            'Location','User Content','Purchases','Financial Info','Other','Search History',
            'Contacts','Health & Fitness','Sensitive','Browsing History')
SOURCE = 'Ali et al. · U.S. iOS App Store, Jan 2024 · Release 8d07b6a · Exploratory clustering'


def read_csv(path):
    """Apre il CSV UTF-8 e restituisce record dizionario in ordine di file. I valori sono
    stringhe fino alla conversione del chiamante."""
    with path.open(newline='',encoding='utf-8') as file:
        return list(csv.DictReader(file))


# Il backend senza GUI limita le dipendenze del rendering e il font locale uniforma le metriche dei caratteri
def theme(root):
    """Registra i due font statici Inter e imposta tema, renderer vettoriale e sale SVG.
    Aggiorna i parametri globali Matplotlib del processo."""
    for name in ('Inter-Regular.ttf','Inter-Bold.ttf'):
        fontManager.addfont(root/'presentation/fonts'/name)
    mpl.rcParams.update({'font.family':'Inter','text.color':INK,'axes.labelcolor':MUTED,
                         'xtick.color':MUTED,'ytick.color':MUTED,'axes.spines.top':False,
                         'axes.spines.right':False,'axes.grid':False,'axes.axisbelow':True,
                         'pdf.fonttype':42,'svg.fonttype':'path','svg.hashsalt':'appprivacy-4e',
                         'figure.facecolor':CLOUD,'savefig.facecolor':CLOUD})


def title(fig, heading, subtitle, kind='APP PRIVACY / DISCLOSURE PROFILES'):
    """Aggiunge rubrica, titolo e sottotitolo in coordinate relative alla figura. Non modifica
    gli assi."""
    fig.text(.055,.949,kind,fontsize=10,color=BLUE,weight='bold',va='top')
    fig.text(.055,.892,heading,fontsize=24,weight='bold',va='top')
    fig.text(.056,.817,subtitle,fontsize=11.2,color=MUTED,va='top')


def footer(fig, value=SOURCE):
    """Inserisce il riferimento scientifico al margine, con il testo di origine come valore
    predefinito."""
    fig.text(.055,.023,value,fontsize=8,color=MUTED,va='bottom')


def diagnostic_figure(metrics):
    """Visualizza compromessi di qualità e ripetibilità dalla diagnostica K-Means. Le serie
    derivano dalle popolazioni A/B già analizzate.

    I pannelli distinguono loss per app, silhouette sul campione comune, mediana dell'ARI dei
    refit e numero di cluster Mean Shift. La scala logaritmica riguarda quest'ultimo pannello;
    non si comparano le ordinate fra metriche diverse."""
    fig,axes=plt.subplots(2,2,figsize=(13.33,7.5))
    fig.subplots_adjust(left=.095,right=.96,top=.75,bottom=.15,wspace=.31,hspace=.46)
    title(fig,'How much does the partition depend on the method?',
          'A includes all analyzable profiles. B keeps profiles with at least one positive feature.')
    for scope,color in [('A',BLUE),('B',TEAL)]:
        rows=[r for r in metrics if r['scope']==scope and r['method']=='K-Means']
        k=[int(r['setting']) for r in rows]
        axes[0,0].plot(k,[r['inertia']/r['n_apps'] for r in rows],marker='o',label=scope,color=color)
        axes[0,1].plot(k,[r['silhouette_euclidean'] for r in rows],marker='o',label=scope,color=color)
        axes[1,0].plot(k,[np.median(r['resample_ari']) for r in rows],marker='o',label=scope,color=color)
        for ax in (axes[0,0],axes[0,1],axes[1,0]):
            ax.set_xticks(k)
        rows=[r for r in metrics if r['scope']==scope and r['method']=='Mean Shift sample']
        for row in rows:
            x=float(row['setting'])+(-.014 if scope=='A' else .014)
            for m in set(row['cluster_counts_from_fit']):
                axes[1,1].scatter(x,m,color=color,s=32,marker='o' if scope=='A' else 's')
        axes[1,1].set_yscale('log')
    panels=(
        ('K-Means loss per app','K','Squared Euclidean loss'),
        ('Silhouette on 2,000 app IDs','K','Euclidean silhouette'),
        ('Agreement after 80% refits','K','Adjusted Rand index'),
        ('Mean Shift on 1,200 fit apps','Bandwidth','Clusters found (log scale)'),
    )
    for ax,(head,xl,yl) in zip(axes.flat,panels,strict=True):
        ax.set_title(head,fontsize=12,weight='bold',loc='left')
        ax.set_xlabel(xl,fontsize=9)
        ax.set_ylabel(yl,fontsize=9)
        ax.grid(axis='y',alpha=.25)
    axes[0,1].legend(title='Population',frameon=False,loc='best',fontsize=9)
    axes[1,1].text(.98,.96,'A circles · B squares',transform=axes[1,1].transAxes,ha='right',va='top',
                   fontsize=8,color=MUTED)
    footer(fig)
    return fig


# SVG conserva tracciati, PDF supporta stampa vettoriale e PNG campiona il raster; data e hash salt influiscono sui byte
def exports(fig, directory, name):
    """Scrive una figura in SVG, PDF e PNG, con impostazioni di metadati deterministiche dove
    previste. Presume directory già disponibile."""
    for ext in ('svg','pdf','png'):
        metadata={'Date':None} if ext=='svg' else {'CreationDate':None,'ModDate':None} if ext=='pdf' else None
        fig.savefig(directory/f'{name}.{ext}',dpi=240,metadata=metadata)
