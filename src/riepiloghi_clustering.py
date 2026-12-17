"""Riconcilia risultati di clustering e PCA e ricostruisce tabelle di supporto.

Le elaborazioni operano sui profili aggregati senza adattare nuovi modelli.
"""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np

from genera_figure_clustering_privacy import FEATURES, GENRES, read_csv
from riepiloghi_coorti import write_csv

def cluster_payload(root):
    """Carica e confronta i risultati salvati in results/clustering. Restituisce (numerosità,
    zeri, flussi, heatmap, loadings 15×2, percentuali PCA, coordinate profili, indici cluster
    zero-based, pesi, centroidi proiettati, metriche, sensibilità). Le asserzioni riconciliano
    gli output con i vettori delle app e interrompono la grafica in caso di divergenza.

    La ricostruzione pubblica usa i profili binari della coorte A e le loro frequenze, non gli
    ID individuali. np.unique ordina le righe per valore e return_inverse collega i pesi
    originali al nuovo ordine. La media pesata riproduce la media sulle singole app; i centri
    e gli assi già salvati sono verificati senza un nuovo fit."""
    p=root/'results/clustering'
    profiles=read_csv(p/'cluster_profiles.csv')
    n=np.array([int(r['apps']) for r in profiles[1:]])
    z=np.array([int(r['zero']) for r in profiles[1:]])
    assert list(n)==[65889,27424,21201,16715,14841] and n.sum()==146070
    assert z.sum()==63230 and int(profiles[0]['dnc'])==44238
    genre_rows=read_csv(p/'cluster_genres.csv')
    # Le righe sono generi, le colonne cluster: le somme devono tornare a entrambe le popolazioni
    # marginali
    flow=np.array([[int(next(r['count'] for r in genre_rows if r['genre']==g and int(r['cluster'])==j))
                    for j in range(1,6)] for g in GENRES])
    assert np.array_equal(flow.sum(axis=0),n) and list(flow.sum(axis=1))==[55486,15199,42097,33288]
    cfg=json.loads((p/'configuration.json').read_text())
    features=cfg['feature_order']
    assert cfg['selected_A_K']==5 and cfg['centroid_cluster_ids']
    hr=read_csv(p/'cluster_heatmap.csv')
    heat=np.array([[float(next(r['pct'] for r in hr if r['feature']==f and int(r['cluster'])==j))
                    for f in features] for j in range(6)])
    loading_rows=read_csv(p/'pca_loadings.csv')
    assert [r['feature'] for r in loading_rows]==features
    loadings=np.array([[float(r['PC1']),float(r['PC2'])] for r in loading_rows])
    var=np.array([float(r['variance_explained'])*100 for r in read_csv(p/'pca_variance.csv')[:2]])
    coords=read_csv(p/'pca_coordinates.csv')
    xy=np.array([[float(r['pc1']),float(r['pc2'])] for r in coords])
    cid=np.array([int(r['cluster'])-1 for r in coords])
    counts=np.array([int(r['apps']) for r in coords])
    # L'istogramma dei profili A conserva la frequenza senza gli ID delle app
    aggregated=[row for row in read_csv(p/'binary_profiles.csv') if row['scope']=='A']
    profiles=np.array([[int(bit) for bit in row['bits_tracking_first']] for row in aggregated])
    weights=np.array([int(row['n']) for row in aggregated])
    patterns, inverse=np.unique(profiles,axis=0,return_inverse=True)
    assert len(patterns)==len(profiles) and weights.sum()==n.sum()
    freq=np.empty_like(weights)
    freq[inverse]=weights
    mean=np.average(patterns,axis=0,weights=freq)
    assert len(freq)==len(xy)==1939 and np.array_equal(freq,counts)
    # Verifica la proiezione (1939,15) per (15,2) con tolleranza assoluta, mantenendo l’ordine dei
    # profili
    assert np.allclose((patterns-mean)@loadings,xy,atol=2e-10,rtol=0)
    assert np.allclose(np.bincount(cid,weights=counts),n)
    assert np.allclose(100*mean,heat[0])
    centroids=np.array(cfg['centroids'])[np.argsort(cfg['centroid_cluster_ids'])]
    # I centri già stimati sono trattati come nuove righe da proiettare sulla base fissa di A
    projected=(centroids-mean)@loadings
    cluster_projected_mean=np.stack([np.average(xy[cid==j],axis=0,weights=counts[cid==j])
                                          for j in range(5)])
    assert np.max(np.abs(projected-cluster_projected_mean))<.001
    metrics=read_csv(p/'algorithm_comparison.csv')
    sens=json.loads((p/'sensitivity.json').read_text())
    return n,z,flow,heat,loadings,var,xy,cid,counts,projected,metrics,sens


def features_selection(heat):
    """Seleziona tracking più le sette feature linked con maggiore range percentuale tra i cinque
    cluster, escludendo la baseline dal range. Restituisce gli indici.

    Il range è massimo meno minimo di prevalenza in punti percentuali. L'indice della feature
    è lo spareggio a parità di range e rende ripetibile la scelta delle righe della heatmap."""
    # Il tracking è sempre in testa, seguito dai tipi linked con il maggiore intervallo di prevalenza
    amplitude=np.ptp(heat[1:],axis=0)
    return [0,*sorted(range(1,15),key=lambda j:(-amplitude[j],j))[:7]]


def receptor_order(flow):
    """Cerca un ordine dei cluster che riduca una misura di conflitto fra flussi, senza
    modificare il conteggio di alcuna banda."""
    # Fissato l'ordine dei generi, enumera 5! permutazioni dei cluster e valuta gli incroci pesati
    def cost(order):
        """Valuta la sovrapposizione di flussi per un dato ordine, usando le frequenze della
        matrice chiusa nella funzione esterna."""
        counts=flow[:,order]
        return sum(int(counts[g,c])*int(counts[h,d]) for g in range(4) for h in range(g+1,4)
                   for c in range(5) for d in range(c))
    return min(itertools.permutations(range(5)),key=cost)


def run(root,derived):
    """Ricostruisce flussi, quote condizionate, centri proiettati e feature scelte.
    root punta ai risultati di clustering; derived riceve solo CSV aggregati.
    Le colonne di pg normalizzano per genere, le righe trasposte di pc per cluster."""
    derived.mkdir(parents=True,exist_ok=True)
    n,_,flow,heat,_,_,_,_,_,centers,_,_=cluster_payload(root)
    selection=features_selection(heat)
    order=receptor_order(flow)
    pg=100*flow/flow.sum(axis=1)[:,None]
    within_cluster=np.vstack([flow.sum(axis=1),flow.T])
    pc=100*within_cluster/within_cluster.sum(axis=1)[:,None]
    write_csv(derived/'alluvial_flows.csv',('genre','cluster','apps','right_order'),
              ((g,j+1,flow[i,j],order.index(j)+1) for i,g in enumerate(GENRES) for j in range(5)))
    write_csv(derived/'genre_conditionals.csv',('genre','cluster','apps','p_cluster_given_genre_pct','p_genre_given_cluster_pct'),
              ((g,j+1,flow[i,j],pg[i,j],pc[j+1,i]) for i,g in enumerate(GENRES) for j in range(5)))
    write_csv(derived/'projected_centroids.csv',('cluster','pc1','pc2','apps'),
              ((j+1,*centers[j],n[j]) for j in range(5)))
    write_csv(derived/'heatmap_selected_features.csv',('rank','feature','range_pp'),
              ((i+1,FEATURES[j],np.ptp(heat[1:,j])) for i,j in enumerate(selection)))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    settings=parser.parse_args()
    run(settings.root,settings.output)
