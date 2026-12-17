"""Compone le tavole aggiunte alla presentazione a partire dai risultati aggregati."""
from fractions import Fraction

from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import PercentFormatter

from genera_grafici import BLUE, CHART, ELECTRIC, GENRES, INK, SIZE, SLATE, label


def ecdf(rows):
    """Disegna le cumulative empiriche sui rapporti esatti cumulati/A. Una linea
    orizzontale fra due interi mantiene F(k), con salto alla soglia successiva.
    Confronta le curve sui soli interi e indica la prima soglia del massimo divario."""
    colors = (ELECTRIC, '#A35A23')
    styles = ('-', (0, (4, 2.4)))
    fig = plt.figure(figsize=SIZE, facecolor='white')
    fig.legend([Line2D([], [], color=c, linestyle=s, lw=2.2)
                for c, s in zip(colors, styles, strict=True)],
               ['Exclusive', 'Inclusive'], loc='upper right', bbox_to_anchor=(.98, 1),
               ncol=2, frameon=False, handlelength=2.9, fontsize=14)
    for i, genre in enumerate(GENRES):
        x, y = .042 + .51*(i % 2), .57 - .425*(i//2)
        ax = fig.add_axes((x, y, .43, .235))
        series, sizes = [], []
        for rule, color, style in zip(('exclusive', 'inclusive'), colors, styles, strict=True):
            group = sorted((r for r in rows if r['genre']==genre and r['rule']==rule),
                           key=lambda r: int(r['linked_type_count']))
            assert [int(r['linked_type_count']) for r in group] == list(range(15))
            size = int(group[0]['analyzable'])
            values = [Fraction(int(r['cumulative_apps']), size)*100 for r in group]
            series.append(values)
            sizes.append(size)
            ax.step([0, *range(15)], [0, *map(float, values)], where='post',
                    lw=2.15, color=color, linestyle=style, clip_on=False, zorder=4)
        gaps = [abs(a-b) for a,b in zip(*series, strict=True)]
        k = gaps.index(max(gaps))
        label(fig,x,y+.31,genre,fontsize=15,weight='bold',color=INK)
        label(fig,x+.43,y+.31,f'n {sizes[0]:,} / {sizes[1]:,}',fontsize=11.5,ha='right')
        label(fig,x,y+.257,f'Max gap {float(gaps[k]):.2f} pp at k = {k}',
              fontsize=11.5,color=BLUE if i==3 else SLATE,weight='bold' if i==3 else 'normal')
        ax.set(xlim=(0,14),ylim=(0,100),xticks=range(0,15,2),yticks=(0,50,100))
        ax.yaxis.set_major_formatter(PercentFormatter(100))
        ax.tick_params(length=0,pad=4,labelsize=10)
        ax.grid(axis='y',color='#DCE4EF',lw=.8)
        ax.spines[['left','bottom']].set_color('#C5D0E0')
    label(fig,.015,.013,'Max gap = largest absolute difference between the two cumulative shares at the same k.',
          fontsize=13.5)
    return fig


def weighted_contributions(rows):
    """Riproduce la griglia delle quattro componenti con barre T/A sullo stesso asse.
    Il contributo è W × (T/A − tasso base), in punti percentuali; Fraction mantiene
    esatti pesi e differenze e l’arrotondamento riguarda soltanto le etichette."""
    fig = plt.figure(figsize=SIZE, facecolor='white')
    denominator = sum(int(r['analyzable']) for r in rows)
    base = Fraction(int(rows[0]['tracking']),int(rows[0]['analyzable']))
    total = sum(int(r['tracking']) for r in rows)
    names = ('Entertainment only','Games overlap','Social overlap','Health overlap')
    label(fig,.281,.93,'Declared tracking rate',fontsize=13,weight='bold')
    label(fig,.767,.895,'Share of inclusive\nanalyzable labels (W)',fontsize=13,weight='bold',ha='right')
    label(fig,.994,.93,'Contribution',fontsize=13,weight='bold',ha='right')
    # La lunghezza orizzontale massima 0.258 è pari a 100% nel riquadro di 12 pollici.
    origin, scale = .281, .258
    axis = Line2D([origin, origin],[.257,.828],transform=fig.transFigure,color='#9DACC1',lw=.8)
    fig.add_artist(axis)
    for i,(name,row) in enumerate(zip(names,rows,strict=True)):
        y = .772-i*.144
        t,a = int(row['tracking']),int(row['analyzable'])
        rate,weight = Fraction(t,a),Fraction(a,denominator)
        contribution = float(100*weight*(rate-base))
        assert abs(float(row['contribution_vs_exclusive_pp'])-contribution)<1e-7
        bold = 'bold' if i==1 else 'normal'
        if i==1:
            fig.add_artist(Rectangle((0,y-.048),.996,.115,transform=fig.transFigure,
                                     color='#E6EDFC',zorder=-1))
        label(fig,.008,y+.032,name,fontsize=14.5,color=INK,weight=bold)
        label(fig,.008,y-.020,f'{t:,} of {a:,} labels',fontsize=11,weight=bold)
        width = float(rate)*scale
        fig.add_artist(Rectangle((origin,y-.006),width,.043,transform=fig.transFigure,
                                 color=ELECTRIC if i==1 else CHART,lw=0))
        label(fig,origin+width+.009,y,f'{float(rate):.1%}',fontsize=14,weight=bold)
        label(fig,.767,y,f'{float(weight):.1%}',fontsize=14,weight=bold,ha='right')
        pp = ('0.00' if not contribution else f'{contribution:+.2f}').replace('-','−')
        label(fig,.994,y,f'{pp} pp',fontsize=15,weight=bold,ha='right')
    for percent in (0,50,100):
        label(fig,origin+scale*percent/100,.201,f'{percent}%',fontsize=10.5,ha='center')
    label(fig,.0,.13,'Weight × (subgroup rate − Entertainment-only rate)',fontsize=16,weight='bold',color=INK)
    net = 100*(Fraction(total,denominator)-base)
    label(fig,.994,.13,f'{float(net):+.2f} pp net',fontsize=20,ha='right',weight='bold',color=BLUE)
    label(fig,.0,.025,f'Weight = subgroup analyzable labels / all {denominator:,} inclusive Entertainment analyzable labels.',
          fontsize=13.5)
    return fig


def revised_diagnostics(fig, clusters, zero):
    """Sposta le chiavi A e B sopra i pannelli esistenti. Recupera i colori dalle
    serie effettive e mantiene numeri, scala logaritmica e offset del Mean Shift."""
    for text in list(fig.texts):
        text.remove()
    for ax in fig.axes:
        if legend := ax.get_legend():
            legend.remove()
        for text in list(ax.texts):
            if text.get_text() == 'A circles · B squares':
                text.remove()
        ax.title.set_fontsize(14.5)
        ax.tick_params(labelsize=11)
        ax.xaxis.label.set_size(12)
        ax.yaxis.label.set_size(12)
    total, nonzero = int(clusters.sum()), int(clusters.sum()-zero.sum())
    # I campioni riprendono i colori effettivi e i marker del Mean Shift:
    # cerchio per A e quadrato per B. Forma e colore identificano entrambe
    # le popolazioni anche senza la spiegazione testuale sopra la legenda.
    handles = [Line2D([],[],color=line.get_color(),lw=2,marker=marker)
               for line,marker in zip(fig.axes[0].lines,('o','s'),strict=True)]
    fig.set_size_inches(*SIZE)
    fig.subplots_adjust(left=.085,right=.96,top=.81,bottom=.15,wspace=.31,hspace=.61)
    # Il centro deriva dai bordi esterni dei pannelli, non dal centro della
    # pagina. L'ancora verticale lascia un margine sopra la singola riga e
    # separa la legenda dai titoli mantenendo ferme le posizioni degli assi.
    panels_center = (fig.subplotpars.left + fig.subplotpars.right) / 2
    fig.legend(handles,[f'A) All analyzable apps ({total:,})',f'B) Nonzero profiles ({nonzero:,})'],
               loc='upper center',bbox_to_anchor=(panels_center,.976),ncol=2,frameon=False,fontsize=13)
    return fig
