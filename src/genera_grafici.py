"""Costruisce le figure AppPrivacy dai risultati già validati e conserva una ricevuta con dati e scelte
grafiche. NumPy allinea matrici e controlla proiezioni, Matplotlib Agg costruisce gli oggetti
grafici e usa il tema Inter condiviso. I valori provengono dai risultati scientifici chiusi;
il programma non adatta nuovi modelli."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import numpy as np

@dataclass(frozen=True)
class Settings:
    """Contiene radice di input e directory di output della generazione delle figure. frozen impedisce di
    riassegnare questi due percorsi durante l'esecuzione."""
    root: Path
    out: Path

def settings():
    """Legge due argomenti posizionali, radice del progetto e destinazione, normalizzandoli a
    percorsi assoluti. argparse segnala un parametro mancante prima di iniziare la
    generazione."""
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('out', type=Path)
    args = cli.parse_args()
    return Settings(args.root.resolve(), args.out.resolve())

def main(config):
    """Rende importabili gli helper di src dalla radice indicata nella configurazione, quindi
    chiama build. Il primo elemento di sys.path viene usato per risolvere questi moduli in
    base alla copia scelta."""
    sys.path.insert(0, str(config.root/'src'))
    build(config)

# Il primo stadio raccoglie tabelle già congelate e controlla i centri e gli assi prima del disegno
def build(config):
    """Legge input della fase 2, distribuzioni e payload multidimensionale già verificato,
    applica il tema Inter e scrive vettori, PDF, raster e ricevuta. I modelli non sono
    riadattati qui."""
    import riepiloghi_clustering as advanced
    from genera_figure_clustering_privacy import theme, read_csv, diagnostic_figure, exports
    from riepiloghi_coorti import source_data
    root, out = config.root, config.out
    theme(root)
    plt.rcParams.update({'svg.hashsalt':'appprivacy-4f','axes.labelsize':16,
                         'xtick.labelsize':15,'ytick.labelsize':16})
    out.mkdir(parents=True, exist_ok=True)
    population, exclusive, pairs, effect, delta = source_data(root)
    cohorts = read_csv(root/'results/phase2/cohorts.csv')
    groups = [[next(r for r in cohorts if r['genre']==g and r['rule']==rule)
               for rule in ('exclusive','inclusive')] for g in GENRES]
    hist = read_csv(root/'results/linked_distribution/distribution.csv')
    stats = read_csv(root/'results/linked_distribution/summary.csv')
    linked = read_csv(root/'results/phase2/linked_data.csv')
    n,z,flow,heat,loadings,var,xy,ids,freq,centers,metrics,sens = advanced.cluster_payload(root)
    previous = read_csv(root/'results/figure_inputs/projected_centroids.csv')
    assert np.allclose(centers, [[float(r['pc1']),float(r['pc2'])] for r in previous], atol=2e-10, rtol=0)
    assert round(var.sum(),1)==60.4 and np.all(xy.min(axis=0)>=PCA_LIMITS[:,0]) and np.all(xy.max(axis=0)<=PCA_LIMITS[:,1])
    selection = advanced.features_selection(heat)
    base_rows = [r for r in linked if r['rule']=='exclusive' and r['genre']==GENRES[0]]
    linked_values = np.array([[next(float(v['linked_pct']) for v in linked
        if v['rule']=='exclusive' and v['genre']==g and v['data_type']==r['data_type'])
        for g in GENRES] for r in base_rows])
    base_labels = [r['data_type_name'] for r in base_rows]
    linked_head = list(zip(GENRES, [int(r[0]['analyzable']) for r in groups], strict=True))
    cluster_head = list(zip(['All apps',*[f'C{i}' for i in range(1,6)]],[n.sum(),*n],strict=True))
    cluster_colors = PALETTES['Deep accents']
    def write(name, fig):
        """Esporta una figura costruita in SVG, PDF e PNG nella destinazione già creata e chiude
        l'oggetto Matplotlib. Usa nome e percorso dal contesto locale di build."""
        exports(fig,out,name)
        plt.close(fig)
    from grafici_complementari import ecdf, weighted_contributions, revised_diagnostics

    # Le tavole usano i risultati già convalidati. Gli export corrispondono alle
    # figure della presentazione approvata, con una tavola a supporto della sensibilità linked.
    write('population', population_plot(population, revised=True))
    write('coverage', cohort_plot(groups, 'coverage', revised=True))
    write('tracking', cohort_plot(groups, 'tracking', revised=True))
    write('bounds', cohort_plot(groups, 'bounds', revised=True))
    write('sensitivity', cohort_plot(groups, 'sensitivity'))
    write('waterfall', waterfall(effect, revised=True))
    write('overlap', upset(pairs))
    write('distributions', distributions(hist, stats))
    write('linked_heatmap', matrix(linked_values[:5], base_labels[:5], linked_head, header_y=-.38))
    write('linked_heatmap_full', matrix(linked_values, base_labels, linked_head))
    write('cluster_heatmap', matrix(heat[:, selection].T, [FEATURES[i] for i in selection],
                                   cluster_head, cluster=True, highlight=False))
    write('cluster_heatmap_full', matrix(heat.T, FEATURES, cluster_head, cluster=True))
    write('pca_dual', pca(xy,ids,freq,n,var,centers,'dual',cluster_colors))
    write('alluvial', alluvial(flow,advanced.receptor_order(flow),cluster_colors))
    with plt.rc_context({'savefig.facecolor':'white'}):
        write('ecdf', ecdf(hist))
        write('weighted_contributions', weighted_contributions(
            read_csv(root/'results/phase2/entertainment_breakdown.csv')))
    write('model_diagnostics', revised_diagnostics(
        diagnostic_figure(json.loads((root/'results/clustering/validation_metrics.json').read_text())), n, z))
    write('linked_sensitivity', linked_delta(delta))
    receipt={'population':list(population), 'flow':flow.tolist(), 'pca_profiles':len(xy),
             'explained_pct':var.tolist(), 'cluster_count':n.tolist(), 'cluster_zero':z.tolist(),
             'projected_centroids':centers.tolist(), 'pca_limits':PCA_LIMITS.tolist(),
             'pca_marker_scale_pt2_per_app':AREA,'palettes':PALETTES,
             'selected_palette':'Deep accents','selected_pca':'dual',
             'waterfall':{'start_pct':float(effect[0]),'end_pct':float(effect[1]),
                          'contributions_pp':[float(t[3]) for t in effect[2]]},
             'linked_percent':linked_values.tolist(),'cluster_percent':heat.tolist(),
             'cluster_selection':[FEATURES[i] for i in selection]}
    (out/'figure_values.json').write_text(json.dumps(receipt,indent=2)+'\n')

# La palette categoriale distingue i cluster senza ordinarli
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, to_rgb
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as PlotPath
from matplotlib.ticker import PercentFormatter
from matplotlib.transforms import blended_transform_factory

SIZE=(12,4.84)
GENRES=('Games','Social Networking','Health & Fitness','Entertainment')
FEATURES=('Declared tracking','Identifiers','Diagnostics','Usage Data','Contact Info',
          'Location','User Content','Purchases','Financial Info','Other','Search History',
          'Contacts','Health & Fitness','Sensitive','Browsing History')
INK='#151922'
CLOUD='#F5F6F8'
SILVER='#E3E7ED'
SLATE='#435064'
BLUE='#2345B5'
ELECTRIC='#315BE8'
TEAL='#087F8C'
CHART='#33445D'
WATER_NEG='#A8531D'
PALETTES={
    'Initial proposal':('#64748B','#3678E5','#D98A24','#079A85','#A45BC7'),
    'Deep accents':('#586778','#225EC9','#AA5104','#007D69','#8936A3'),
    'Cool and warm':('#49566B','#1B65B2','#9A5429','#006B79','#AD3E75'),
}
SYMBOLS=('o','s','^','D','P')
SEQ=LinearSegmentedColormap.from_list('indigo',['#F1F4FA','#9BB9E4','#537AC4','#192654'])
ALT_SEQ=LinearSegmentedColormap.from_list('teal',['#F4F7F1','#A6CBB6','#4A9388','#103D50'])
PCA_LIMITS=np.array([[-.95,2.58],[-1.53,1.26]])
# Fattore da app per profilo a parametro s in punti tipografici quadrati; il raggio cresce con la
# radice della frequenza
AREA=.019

# Il rettangolo è in frazioni della figura a partire dall’angolo inferiore sinistro, indipendente dalle coordinate dei dati
def frame(rect=(.20,.16,.72,.75)):
    """Restituisce la figura e i suoi assi. Il rettangolo è (sinistra, basso, larghezza, altezza)
    in frazioni della pagina fisica, distinto dai limiti nelle unità del dato."""
    fig=plt.figure(figsize=SIZE)
    return fig,fig.add_axes(rect)

# Le griglie sui tick costituiscono riferimenti comuni senza rappresentare nuove osservazioni
def rule(ax, axis='x'):
    """Configura una griglia discreta per gli assi richiesti. Le spine sinistra e inferiore
    ricevono una tinta comune, con la griglia dietro ai segni."""
    ax.grid(axis=axis,color=SILVER,linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[['left','bottom']].set_color('#97A6BA')
    ax.tick_params(length=0,pad=7)

def label(fig,x,y,s,**kwargs):
    """Scrive un testo in coordinate relative alla figura. I parametri grafici passati via kwargs
    controllano la resa dell'etichetta senza cambiare il contenuto o le scale."""
    fig.text(x,y,s,fontsize=kwargs.pop('fontsize',15),color=kwargs.pop('color',SLATE),**kwargs)

# Ogni barra usa una scala di conteggi comune e descrive un gradino della selezione degli ID
def population_plot(values, *, revised=False):
    """Costruisce le barre orizzontali della popolazione a partire dalla sequenza di totali dello
    store, dei generi selezionati e delle coorti. Titoli e annotazioni distinguono
    sottoinsiemi e appartenenze condivise. revised omette il richiamo al conteggio
    condiviso e assegna lo spazio alle barre."""
    all_ids, selected, excl, shared, analyzable = values
    fig,ax=frame((.29,.21,.677,.73) if revised else (.29,.275,.677,.655))
    lengths=[all_ids,selected,excl,analyzable]
    ax.barh(range(4),lengths,color=['#B7C7DA','#819DCB',ELECTRIC,TEAL],height=.62)
    ax.set(yticks=range(4),yticklabels=['U.S. iOS snapshot','Any selected genre',
            'Exactly one selected genre','Exclusive + analyzable'], xlim=(0,1520000),
            xticks=[0,250000,500000,750000,1000000,1250000],
            xticklabels=['0','250k','500k','750k','1m','1.25m'])
    ax.invert_yaxis()
    rule(ax)
    for i,v in enumerate(lengths):
        ax.text(v+20_000,i,f'{v:,}',va='center',fontsize=20,weight='bold')
    ax.set_xlabel('Distinct App Store IDs',labelpad=7)
    if not revised:
        label(fig,.29,.085,f'{shared:,} shared IDs belong to exactly two selected genres.',fontsize=15,weight='bold')
    label(fig,.29,.05 if revised else .012,'Games   /   Social Networking   /   Health & Fitness   /   Entertainment',fontsize=14)
    return fig

def rate(row,key='tracking',den='analyzable'):
    """Restituisce un rapporto su scala 0–100 dalle chiavi intere di una riga CSV. Per
    impostazione iniziale calcola T/A. Il chiamante seleziona N quando disegna copertura o
    limiti."""
    return 100*int(row[key])/int(row[den])

# Il flag kind sceglie fra copertura su N, tracking su A e confronti con due stime o estremi di identificazione
def cohort_plot(groups,kind,*,revised=False):
    """Riceve coppie di righe esclusiva/inclusiva in ordine di genere e sceglie copertura,
    tracking, sensibilità o bounds tramite kind. Mantiene separate la scala percentuale e le
    coordinate di impaginazione; gli stili distinguono solo gli stati o le regole indicati
    nella legenda. revised aggiunge DNC/N al coverage e riporta il conteggio T/N
    accanto ai limiti senza cambiare il dominio.
    Nel tracking, revised distanzia i conteggi dall'asse e li centra sull'ordinata
    della barra, mantenendo la geometria quantitativa del grafico."""
    compact = revised and kind in ('coverage', 'bounds')
    coverage_columns = (.651, .770, .916)
    bounds_columns = (.755, .870, .951)
    plot_width = .48 if kind in ('coverage','sensitivity','bounds') else .61
    if compact:
        # Le colonne usano centri comuni per valori e titoli. Con tre colonne
        # nei bounds il range plot può essere più largo, sempre su scala 0–100%.
        plot_width = .380 if kind=='coverage' else .446
    fig,ax=frame((.216,.223,plot_width,.68))
    revised_tracking = revised and kind=='tracking'
    tracking_column = .843
    if revised_tracking or (compact and kind=='bounds'):
        # L'ascissa delle colonne è in frazione della figura, l'ordinata è
        # nelle unità dell'asse Y. I valori seguono quindi il centro della
        # barra o del range, anche quando si impostano i limiti dell'asse.
        row_positions = blended_transform_factory(fig.transFigure,ax.transData)
    y=np.arange(4)
    for i,(a,b) in enumerate(groups):
        if kind=='coverage':
            assert int(a['analyzable'])+int(a['unobserved'])==int(a['total'])
            good=rate(a,'analyzable','total')
            dnc=rate(a,'data_not_collected','total')
            ax.barh(i,good-dnc,height=.55,color=CHART)
            ax.barh(i,dnc,left=good-dnc,height=.55,color=TEAL,edgecolor='#A4CED2',hatch='///',lw=.5)
            ax.barh(i,100-good,left=good,height=.55,color='#D3DCE9')
            counts = f'{int(a["analyzable"]):,} / {int(a["total"]):,}'
            if compact:
                label(fig,coverage_columns[0],.822-i*.170,f'{good:.1f}%',fontsize=19,
                      weight='bold',color=BLUE,ha='center')
                label(fig,coverage_columns[1],.824-i*.170,counts,fontsize=13.5,ha='center')
                label(fig,coverage_columns[2],.822-i*.170,f'{dnc:.1f}%',fontsize=18,
                      weight='bold',color='#086771',ha='center')
            else:
                label(fig,.717,.822-i*.170,f'{good:.1f}%',fontsize=19,weight='bold',color=BLUE)
                label(fig,.82,.824-i*.170,counts,fontsize=15)
        elif kind=='tracking':
            good=rate(a)
            ax.barh(i,good,height=.55,color=ELECTRIC if i==0 else CHART)
            ax.text(good+1.1,i,f'{good:.1f}%',fontsize=19,weight='bold',va='center')
            counts = f'{int(a["tracking"]):,} / {int(a["analyzable"]):,}'
            if revised_tracking:
                label(fig,tracking_column,i,counts,fontsize=15,va='center',
                      transform=row_positions)
            else:
                label(fig,.826,.822-i*.170,counts,fontsize=15)
        elif kind=='sensitivity':
            lo,hi=rate(a),rate(b)
            offset=.105 if abs(lo-hi)<2 else 0
            c=ELECTRIC if i==3 else CHART
            ax.plot([lo,hi],[i-offset,i+offset],color=c,lw=2.7,zorder=3)
            ax.scatter([lo],[i-offset],s=100,color=c,zorder=4)
            ax.scatter([hi],[i+offset],s=101,facecolor=CLOUD,edgecolor=c,marker='D',lw=2,zorder=4)
            label(fig,.705,.822-i*.17,f'{lo:.1f}%  /  {hi:.1f}%',fontsize=17,weight='bold' if i==3 else 'normal')
            label(fig,.904,.822-i*.17,f'{hi-lo:+.1f} pp'.replace('-','−'),fontsize=18,weight='bold',color=c)
        else:
            # T conta le dichiarazioni positive, N tutti gli ID distinti
            # del genere esclusivo e U quelli con esito ignoto. Gli estremi
            # sono T/N e (T+U)/N, entrambi espressi in percentuale.
            lo=rate(a,'tracking','total')
            hi=lo+rate(a,'unknown_tracking','total')
            c=ELECTRIC if i==3 else CHART
            ax.hlines(i,lo,hi,lw=4,color=c)
            ax.scatter([lo],[i],s=125,color=c,zorder=3)
            ax.scatter([hi],[i],s=125,facecolor=CLOUD,edgecolor=c,lw=2.4,zorder=3)
            if compact:
                # Espone T e N come conteggi per rendere leggibile la base
                # dell'estremo inferiore. L'estremo superiore aggiunge U allo
                # stesso numeratore, mantenendo lo stesso denominatore N.
                count_ratio = f'{int(a["tracking"]):,} / {int(a["total"]):,}'
                values = (count_ratio, f'{lo:.1f}%', f'{hi:.1f}%')
                for center, value in zip(bounds_columns,values,strict=True):
                    label(fig,center,i,value,fontsize=13,weight='bold',ha='center',
                          va='center',transform=row_positions)
            else:
                label(fig,.726,.822-i*.17,f'{lo:.1f}%',fontsize=18,weight='bold')
                label(fig,.862,.822-i*.17,f'{hi:.1f}%',fontsize=18,weight='bold')
    ax.set(yticks=y,yticklabels=GENRES,ylim=(3.5,-.5))
    cap=75 if kind=='tracking' else 100
    ax.set(xlim=(0,cap),xticks=np.arange(0,cap+1,25))
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    rule(ax)
    if kind=='coverage':
        if compact:
            headings = ('Analyzable', 'Analyzable / All IDs', 'Data Not Collected')
            for center, title in zip(coverage_columns,headings,strict=True):
                label(fig,center,.943,title,fontsize=12,weight='bold',ha='center')
        else:
            label(fig,.716,.943,'Analyzable',fontsize=14,weight='bold')
            label(fig,.82,.943,'Analyzable / all IDs',fontsize=13,weight='bold')
        for x,c,l,h in [(.22,CHART,'Other analyzable',''),(.42,TEAL,'Data Not Collected','///'),(.655,'#D3DCE9','Unobserved','')]:
            fig.add_artist(Rectangle((x,.065),.018,.038,transform=fig.transFigure,facecolor=c,
                                     edgecolor='#A4CED2' if h else c,hatch=h,lw=.6))
            label(fig,x+.025,.065,l,fontsize=14)
    elif kind=='tracking':
        # Il titolo è più largo dei rapporti numerici: il suo rientro minore
        # lo centra sulla colonna e lascia margine al bordo destro della figura.
        label(fig,.830 if revised_tracking else .821,.943,'Declared / analyzable',
              fontsize=13,weight='bold')
        # labelpad è in punti tipografici e agisce solo sul titolo dell'asse.
        ax.set_xlabel('Share declaring tracking',labelpad=9 if revised_tracking else None)
    elif kind=='sensitivity':
        label(fig,.706,.943,'Exclusive / inclusive',fontsize=12.5,weight='bold')
        label(fig,.902,.943,'Change',fontsize=12.5,weight='bold')
        label(fig,.216,.063,'●  Exclusive      ◇  Inclusive',fontsize=15,weight='bold')
        label(fig,.54,.063,'Nearby markers offset vertically for legibility.',fontsize=12)
    else:
        if compact:
            headings = ('Declaring tracking\n/ All IDs', 'Lower\nbound', 'Upper\nbound')
            for center, title in zip(bounds_columns,headings,strict=True):
                label(fig,center,.915,title,fontsize=12,weight='bold',ha='center')
        else:
            label(fig,.719,.943,'Minimum',fontsize=14,weight='bold')
            label(fig,.855,.943,'Upper bound',fontsize=14,weight='bold')
        label(fig,.216,.063,'●  All unknowns omit tracking       ○  All unknowns declare tracking',fontsize=14)
    return fig

# Le frequenze sono per app nel genere analizzabile e le statistiche sovrapposte mantengono le unità in tipi distinti
def distributions(hist,stats):
    """Visualizza la distribuzione esclusiva di k tipi linked distinti per app e le sintesi per
    genere. I pannelli piccoli condividono supporto intero e scala percentuale. La massa a
    zero comprende DNC e altre label senza tipi linked."""
    fig,axs=plt.subplots(2,2,figsize=SIZE,sharex=True,sharey=True)
    fig.subplots_adjust(left=.083,right=.985,bottom=.139,top=.856,wspace=.11,hspace=.49)
    for ax,g in zip(axs.flat,GENRES,strict=True):
        records=[r for r in hist if r['genre']==g and r['rule']=='exclusive']
        s=next(r for r in stats if r['genre']==g and r['rule']=='exclusive')
        values=[rate(r,'apps') for r in records]
        assert len(values)==15 and abs(sum(values)-100)<1e-8
        ax.bar(range(15),values,color=CHART,width=.8)
        ax.bar([0],[rate(records[0],'zero_data_not_collected')],color=TEAL,edgecolor='#ACDADE',hatch='///',width=.8)
        ax.set(title=g,ylim=(0,80),yticks=(0,40,80),xticks=range(0,15,2),xlim=(-.55,14.55))
        ax.title.set(fontsize=16,weight='bold',ha='left',x=0)
        ax.tick_params(axis='both',labelsize=11)
        ax.tick_params(axis='x',labelbottom=True,pad=3)
        ax.yaxis.set_major_formatter(PercentFormatter(100))
        ax.grid(axis='y',color=SILVER,lw=.8)
        ax.set_axisbelow(True)
        ax.text(.98,.82,f'Zero {float(s["zero_pct"]):.1f}%',transform=ax.transAxes,
                ha='right',fontsize=15,weight='bold',color=BLUE)
        ax.text(.98,.57,f'Median {s["median"]}     Q3 {s["q3"]}',transform=ax.transAxes,
                ha='right',fontsize=14,weight='bold')
    label(fig,.083,.012,'Type count per app (0–14)',fontsize=13)
    fig.add_artist(Rectangle((.496,.014),.018,.035,transform=fig.transFigure,facecolor=TEAL,
                            edgecolor='#ACDADE',hatch='///'))
    label(fig,.520,.012,'Hatched portion of zero: explicit Data Not Collected',fontsize=12)
    return fig

# I punti e il segmento selezionano una combinazione esatta e la barra sovrastante ne misura la cardinalità
def upset(pairs):
    """Ordina le coppie esatte per numerosità e visualizza ogni cardinalità sopra la
    combinazione. Il punto pieno indica un genere presente e la linea collega solo gli estremi
    della stessa combinazione."""
    fig,ax=frame((.217,.404,.765,.543))
    sub=fig.add_axes((.217,.073,.765,.31),sharex=ax)
    entries=sorted(pairs,key=lambda r:-int(r['total']))
    ax.bar(range(len(entries)),[int(r['total']) for r in entries],
           color=[ELECTRIC,*([CHART]*(len(entries)-1))],width=.69)
    for i,r in enumerate(entries):
        c=ELECTRIC if i==0 else CHART
        v=int(r['total'])
        ax.text(i,v+2200,f'{v:,}',ha='center',fontsize=19 if i==0 else 17,weight='bold',color=c)
        member=[j for j,g in enumerate(GENRES) if g in r['combination'].split(' + ')]
        sub.scatter([i]*4,range(4),color='#CDD8E5',s=56,zorder=2)
        sub.plot([i,i],[min(member),max(member)],color=c,linewidth=3,zorder=3)
        sub.scatter([i]*len(member),member,color=c,s=130,zorder=4)
    ax.set(ylim=(0,72000),yticks=[0,20000,40000,60000],yticklabels=['0','20k','40k','60k'],ylabel='App Store IDs')
    ax.tick_params(axis='x',bottom=False,labelbottom=False)
    rule(ax,'y')
    sub.set(yticks=range(4),yticklabels=GENRES,ylim=(3.6,-.6),xticks=[],xlim=(-.56,5.56))
    sub.tick_params(length=0,pad=9)
    sub.spines[['left','bottom']].set_visible(False)
    return fig

# Le barre intermedie sono variazioni firmate in punti percentuali; la posizione parte dal totale cumulativo
def waterfall(effect,*,revised=False):
    """Prende tasso esclusivo, inclusivo e termini con contributi firmati. Ogni rettangolo
    intermedio va dalla somma cumulata precedente alla successiva; pesi e tassi dei
    sottogruppi provengono dalla decomposizione di fase 2. revised estende
    l’asse orizzontale, mantenendo scala e contributi non arrotondati. Per i
    due scarti più piccoli sovrappone un segno orizzontale alla quota della
    barra, con spessore tipografico indipendente dai punti percentuali."""
    start,end,terms=effect
    fig,ax=frame((.102,.23,.855,.68) if revised else (.102,.23,.577,.68))
    ax.set(ylim=(0,48),xlim=(-.55,4.55),ylabel='Share declaring tracking',xticks=range(5),
           xticklabels=['Exclusive','Games\noverlap','Social\noverlap','Health\noverlap','Inclusive'])
    ax.tick_params(axis='x',labelsize=13)
    ax.yaxis.set_major_formatter(PercentFormatter(100,decimals=0))
    rule(ax,'y')
    cumul=float(start)
    labels=[]
    connector_color = '#718196' if revised else '#8899AE'
    for i,term in enumerate(terms,1):
        dv=float(term[3])
        color=ELECTRIC if dv>0 else WATER_NEG
        ax.hlines(cumul,i-1+.35,i-.35,color=connector_color,lw=1.45)
        ax.bar(i,abs(dv),bottom=min(cumul,cumul+dv),width=.70,color=color,zorder=3)
        if revised and i in (2,3):
            # I contributi Social e Health occupano meno di un pixel in altezza
            # alla risoluzione di proiezione. La barra mantiene altezza e base
            # originali. Il segmento identifica il passaggio al centro del
            # suo intervallo, con spessore costante in punti tipografici.
            # Le estremità piatte arrivano ai raccordi senza coprirli.
            midpoint=cumul+dv/2
            ax.plot((i-.35,i+.35),(midpoint,midpoint),color=color,lw=2.2,
                    solid_capstyle='butt',zorder=4)
        cumul+=dv
        labels.append((i,cumul,dv))
    ax.hlines(cumul,3.35,3.65,color=connector_color,lw=1.45)
    for j,value in ((0,float(start)),(4,float(end))):
        ax.bar(j,value,width=.70,color=CHART)
        ax.text(j,value+1.15,f'{value:.1f}%',ha='center',fontsize=19,weight='bold')
    for i,at,v in labels:
        color=(BLUE if v>0 else WATER_NEG) if revised else (BLUE if i==1 else SLATE)
        ax.text(i,at+1.15,f'{v:+.2f}'.replace('-','−'),ha='center',fontsize=15,weight='bold',
                color=color)
    if not revised:
        name,w,r,contribution,t,n=terms[0]
        label(fig,.728,.78,f'+{float(end-start):.2f} pp net',fontsize=24,weight='bold',color=BLUE)
        label(fig,.728,.62,'Games–Entertainment',fontsize=16,weight='bold')
        label(fig,.728,.52,f'{float(r):.1f}% declare tracking',fontsize=19,weight='bold')
        label(fig,.728,.427,f'{t:,} / {n:,} shared labels',fontsize=13)
        label(fig,.728,.288,f'{float(w):.1%} of the inclusive cohort',fontsize=16,weight='bold')
        label(fig,.728,.202,f'{n:,} / {int(n/w):,} analyzable labels',fontsize=13)
    # Centra la nota sotto l’asse delle categorie senza spostare il riquadro del grafico.
    bounds=ax.get_position()
    note_x=(bounds.x0+bounds.x1)/2 if revised else .075
    label(fig,note_x,.039,'Contribution labels are percentage points. Bar heights use unrounded values.',
          fontsize=14,ha='center' if revised else 'left')
    return fig

# I rettangoli sono nelle coordinate discrete delle celle e il colore usa una scala percentuale fissa
def matrix(data,labels,head,*,cluster=False,palette=SEQ,highlight=True,header_y=-.50):
    """Rappresenta la percentuale di ciascuna feature nella relativa base, con contrasto delle
    etichette e palette comune. La modalità cluster include il riferimento di popolazione.
    highlight controlla soltanto i contorni aggiuntivi della heatmap sintetica.
    header_y è la coordinata del bordo inferiore del blocco a due righe,
    in unità di cella. Con l’asse Y invertito, passare da −0,50 a −0,38
    avvicina il blocco alla riga zero del 24% senza cambiare la griglia."""
    cols=len(head)
    dense=len(labels)>8
    gap=.17 if cluster else 0
    size=12 if dense else 18
    fig,ax=frame((.188,.07,.724 if cluster else .746,.76 if not dense else .81))
    ax.set(xlim=(0,cols+gap),ylim=(len(labels),0),yticks=np.arange(len(labels))+.5,
           yticklabels=labels,xticks=[])
    ax.tick_params(length=0,pad=8,axis='y',labelsize=11.8 if dense else 16)
    for j,(name,n) in enumerate(head):
        left=j+(gap if j>0 else 0)
        if cluster:
            color=INK if j==0 else PALETTES['Deep accents'][j-1]
        else:
            color=INK
        # Il blocco mantiene allineamento e interlinea mentre si sposta verso la griglia.
        ax.text(left+.49,header_y,f'{name}\n{n:,}',ha='center',va='bottom',
                fontsize=13.5 if cluster else 14.4,weight='bold',color=color,linespacing=1.05)
        for i,v in enumerate(data[:,j]):
            color=palette(v/100)
            ax.add_patch(Rectangle((left,i),.982,.965,fc=color,ec='none'))
            minimal=.1 if dense else 1
            val=f'<{minimal:g}%' if 0<v<minimal else f'{v:.{1 if dense else 0}f}%'
            ink='white' if contrast('white',color)>=contrast(INK,color) else INK
            ax.text(left+.491,i+.48,val,ha='center',va='center',color=ink,fontsize=size,
                    weight='bold' if not dense else 'normal')
    if cluster and not dense and highlight:
        for j in (2,4):
            row=labels.index('Identifiers')
            edge='white' if data[row,j]>=65 else INK
            ax.add_patch(Rectangle((j+gap+.042,row+.065),.898,.835,fill=False,
                                   edgecolor=edge,linewidth=1.7,zorder=5))
    cax=fig.add_axes((.931 if cluster else .950,.136,.013,.62))
    fig.colorbar(matplotlib.cm.ScalarMappable(norm=matplotlib.colors.Normalize(0,100),cmap=palette),cax=cax,
                 ticks=[0,50,100],format=PercentFormatter(100))
    cax.tick_params(labelsize=11,length=2,pad=2)
    ax.spines[['left','bottom']].set_visible(False)
    return fig

# La luminanza lineare ricavata da sRGB permette di scegliere fra due colori di testo per contrasto
def contrast(first,second):
    """Calcola il rapporto tra luminanze relative per due colori sRGB. matrix usa il risultato
    per scegliere fra testo scuro e bianco sullo sfondo di ciascuna cella."""
    def luminance(rgb):
        """Linearizza i tre canali sRGB con due rami e calcola il prodotto scalare con i pesi di
        luminanza. Il valore esprime la luminosità relativa e non una media aritmetica dei
        colori."""
        srgb=np.array(to_rgb(rgb))
        lin=np.where(srgb<=.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)
        return lin@np.array([.2126,.7152,.0722])
    lo,hi=sorted([luminance(first),luminance(second)])
    return (hi+.05)/(lo+.05)

# Il parametro s di scatter controlla l’area nominale in punti quadrati; il livello a dimensione fissa segnala la presenza del profilo
def pca(xy,ids,freq,n,var,centers,mode,palette):
    """Riceve coordinate e indici di profilo, frequenze, numerosità e varianza, oltre a
    centroidi proiettati e palette. Restituisce i layer PCA con coordinate originali, scala
    uguale sugli assi, dischi di frequenza e simboli dei centroidi."""
    fig,ax=frame((.093,.131,.66,.852))
    ax.set(xlim=PCA_LIMITS[0],ylim=PCA_LIMITS[1],xticks=np.arange(-.5,2.6,.5),
           yticks=np.arange(-1.5,1.1,.5),xlabel=f'PC1 ({var[0]:.1f}% variance)',
           ylabel=f'PC2 ({var[1]:.1f}% variance)')
    ax.set_aspect('equal',adjustable='box',anchor='W')
    ax.set_facecolor('white')
    rule(ax,'both')
    colors=np.array(palette)[ids]
    order=np.argsort(freq,kind='stable')
    # Le coordinate dei dischi e dei punti restano quelle della proiezione salvata
    # Disegna prima i dischi grandi per mantenere visibili quelli piccoli senza introdurre jitter
    ordered=order[::-1]
    if mode!='uniform':
        ax.scatter(*xy[ordered].T,s=AREA*freq[ordered],c=colors[ordered],alpha=.62,edgecolors='none',zorder=2).set_gid('frequency_discs')
    if mode!='proportional':
        for j,c in enumerate(palette):
            mask=ids==j
            # Il livello di profili ha area uniforme e rimane sulla stessa coordinata del disco
            # ponderato
            ax.scatter(*xy[mask].T,s=12 if mode=='uniform' else 6.6,color=c,alpha=.88 if mode=='uniform' else .76,
                       edgecolors='none',zorder=3).set_gid(f'distinct_profiles_C{j+1}')
    for j,c in enumerate(palette):
        # I simboli identificano i centroidi proiettati, che possono cadere fra vari profili
        ax.scatter(*centers[j],s=132,marker=SYMBOLS[j],facecolor='white',edgecolor=c,linewidth=2.3,zorder=5).set_gid(f'centroid_C{j+1}')
        ax.annotate(f'C{j+1}',centers[j],xytext=(9,8),textcoords='offset points',color=c,
                    fontsize=14,weight='bold',zorder=6)
    leg=fig.add_axes((.583,.126,.385,.825))
    leg.set(xlim=(0,1),ylim=(0,1))
    leg.set_axis_off()
    leg.text(.03,.94,'Projected centroids',fontsize=16,weight='bold')
    for j,c in enumerate(palette):
        y=.848-j*.096
        leg.scatter(.067,y,s=106,marker=SYMBOLS[j],facecolor='white',edgecolor=c,linewidth=2)
        leg.text(.132,y,f'C{j+1}',color=c,fontsize=15,weight='bold',va='center')
        leg.text(.42,y,f'{n[j]:,} apps',fontsize=15,va='center')
    if mode in ('uniform','dual'):
        leg.scatter(.067,.330 if mode=='dual' else .277,s=12,color=SLATE)
        leg.text(.132,.330 if mode=='dual' else .277,'One distinct binary profile',fontsize=13.5,va='center')
    if mode!='uniform':
        leg.text(.03,.247 if mode=='dual' else .309,'Disc area = apps per profile',fontsize=14,weight='bold')
        for xx,value in zip((.15,.42,.71),(1000,10000,60000),strict=True):
            leg.scatter(xx,.135,s=AREA*value,color=SLATE,alpha=.62,edgecolors='none')
            leg.text(xx,.028,f'{value:,}',ha='center',fontsize=12.5)
    else:
        leg.text(.03,.165,'Largest profile: 63,230 apps',fontsize=14,weight='bold')
        leg.text(.03,.080,'All five cluster totals are shown above.',fontsize=12.5)
    return fig

# Un solo coefficiente converte i conteggi in larghezze e conserva i margini da entrambi i lati
def alluvial(flow,order,palette):
    """Disegna bande tra generi e cluster, con larghezze ricavate dalla matrice di conteggi.
    L’ordine delle ricezioni cambia il disegno ma non i dati."""
    fig,ax=frame((.205,.071,.62,.88))
    gap=.03
    scale=(1-4*gap)/flow.sum()
    left=np.r_[0,np.cumsum(flow.sum(axis=1)*scale+gap)[:-1]]
    right=np.r_[0,np.cumsum(flow.sum(axis=0)[list(order)]*scale+gap)[:-1]]
    ys=left.copy()
    yt=dict(zip(order,right,strict=True))
    for i,row in enumerate(flow):
        for j in order:
            h=row[j]*scale
            a,b=ys[i],yt[j]
            verts=[(.021,a),(.40,a),(.60,b),(.979,b),(.979,b+h),(.60,b+h),(.40,a+h),(.021,a+h),(.021,a)]
            commands=[PlotPath.MOVETO,*[PlotPath.CURVE4]*3,PlotPath.LINETO,*[PlotPath.CURVE4]*3,PlotPath.CLOSEPOLY]
            ax.add_patch(PathPatch(PlotPath(verts,commands),facecolor=palette[j],edgecolor='none',alpha=.68))
            ys[i]+=h
            yt[j]+=h
    for i,g in enumerate(GENRES):
        h=flow[i].sum()*scale
        ax.add_patch(Rectangle((0,left[i]),.021,h,fc=CHART))
        ax.text(-.018,left[i]+h/2,f'{g}\n{flow[i].sum():,}',ha='right',va='center',fontsize=14.5,weight='bold')
    for i,j in enumerate(order):
        h=flow[:,j].sum()*scale
        ax.add_patch(Rectangle((.979,right[i]),.021,h,fc=palette[j]))
        ax.text(1.025,right[i]+h/2,f'C{j+1}\n{flow[:,j].sum():,}',va='center',fontsize=15.5,weight='bold',color=palette[j])
    ax.set(xlim=(0,1),ylim=(1.01,-.015))
    ax.set_axis_off()
    return fig

# Lo zero separa aumenti e diminuzioni in punti percentuali e consente di leggere natura e segno con la stessa scala
def linked_delta(delta):
    """Ordina gli scarti linked di Entertainment e li disegna in punti percentuali intorno allo
    zero. Le etichette riportano inclusivo meno esclusivo con segno e due decimali, mantenendo
    distinti aumenti e diminuzioni."""
    from riepiloghi_coorti import NAMES
    vals=sorted(delta,key=lambda p:-p[1])
    fig,ax=frame((.214,.16,.72,.80))
    for i,(_,dv) in enumerate(vals):
        ax.barh(i,dv,color=ELECTRIC if dv>=0 else WATER_NEG,height=.72)
        ax.text(dv+(.13 if dv>=0 else -.13),i,f'{dv:+.2f}'.replace('-','−'),va='center',
                ha='left' if dv>=0 else 'right',fontsize=13)
    ax.set(yticks=range(len(vals)),yticklabels=[NAMES[k] for k,v in vals],xlim=(-7.4,7.4),
           xlabel='Inclusive minus exclusive (percentage points)')
    ax.tick_params(axis='y',labelsize=12)
    ax.invert_yaxis()
    ax.axvline(0,color=SLATE,lw=1)
    rule(ax)
    return fig

if __name__=='__main__':
    main(settings())
