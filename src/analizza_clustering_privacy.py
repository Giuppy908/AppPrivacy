"""Costruisce e confronta raggruppamenti esplorativi delle dichiarazioni privacy binarie. Legge
SQLite in sola lettura per coorti e stati e riprende dai CSV verificati i 14 tipi linked.
Ogni app analizzabile contribuisce con il tracking e i tipi, mentre il genere serve per
interpretare le assegnazioni. Adatta K-Means ponderato, confronta varianti e proietta i
risultati con PCA. Scrive tabelle, configurazione e verifiche in una destinazione esplicita,
senza cambiare gli input protetti."""
import argparse
import csv
import hashlib
import json
import platform
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path

import numpy as np
import scipy
import sklearn
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from sklearn.cluster import KMeans, MeanShift
from sklearn.manifold import TSNE, trustworthiness
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score,
                             davies_bouldin_score, silhouette_score)
from threadpoolctl import threadpool_limits

# Riusa il raccordo convalidato, inclusi gli ID interni non rappresentativi
from analizza_privacy_fase2 import cohort_apps, snapshot_labels
from verifica_base_privacy import GENRES, REVISION, verify_inputs

# Seed di riferimento condiviso da fit, campionamenti e confronto dei profili
SEED = 42026
KS = tuple(range(2, 10))
SEEDS = (SEED, SEED + 1, SEED + 2, SEED + 3, SEED + 4)
EXPECTED = (55486, 15199, 42097, 33288)
EXPECTED_INCLUSIVE = (79172, 17679, 43467, 58204)
FIT_RESTARTS = 12
VAL_N = 2000
MEAN_SHIFT_N = 1200
BANDWIDTHS = (1.01, 1.42, 2.01)
# Trasformare per radice converte il parametro in peso della distanza euclidea quadratica
SCALE = {0.5: np.sqrt(0.5), 1.0: 1.0, 2.0: np.sqrt(2.0)}


def digest(path):
    """Legge il file binario indicato e restituisce la sua impronta SHA-256 esadecimale.
    Propaga gli errori di lettura."""
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    """Serializza l'oggetto nel percorso indicato con indentazione, codifica UTF-8 e riga finale.
    Sostituisce un eventuale file già esistente e restituisce None. Il flag allow_nan=False
    rifiuta NaN e infinito, così la serializzazione non produce valori numerici fuori
    standard."""
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def write_csv(path, header, rows):
    """Scrive intestazione ordinata e sequenza o generatore di righe con terminatore LF. Gli
    eventuali None diventano celle vuote. Restituisce None e propaga gli errori di I/O."""
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(header)
        writer.writerows(rows)


def load_inputs(root):
    """Dalla radice del progetto restituisce (ID int64, appartenenze uint8, flag DNC bool,
    maschere uint16, indicatore di esclusività bool, nomi delle feature, Counter degli
    stati). Gli array hanno una posizione per ID analizzabile. Valida impronte, tassonomia,
    monotonia degli ID e denominatori per genere. Apre SQLite in sola lettura e chiude la
    connessione."""
    raw = root / 'data/raw'
    db_path = root / 'data/processed/base_privacy.sqlite'
    verify_inputs(raw, download=False)
    with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        db.row_factory = sqlite3.Row
        apps = cohort_apps(db)
        fields, _, linked, _, _ = snapshot_labels(raw, apps)
    names = ['tracking_declared', *fields]
    if len(names) != 15:
        raise ValueError('The pinned taxonomy must have 14 linked types.')
    eligible = [(app, combo, row) for app, (combo, row) in apps.items()
                if row['label_status'] == 'analyzable']
    ids = np.array([app for app, _, _ in eligible], dtype=np.int64)
    gidx = {code: bit for bit, code in enumerate(GENRES)}
    # Ogni bit rappresenta un genere target: le app condivise restano righe singole con più bit
    membership = np.array([sum(1 << gidx[code] for code in combo)
                           for _, combo, _ in eligible], dtype=np.uint8)
    dnc = np.array([row['data_not_collected'] for _, _, row in eligible], dtype=bool)
    # Lo shift libera il bit 0 per il tracking, i quattordici bit linked occupano le posizioni
    # successive
    masks = np.array([(linked.get(app, 0) << 1) | row['tracking_declared']
                      for app, _, row in eligible], dtype=np.uint16)
    exclusive = np.array([len(combo) == 1 for _, combo, _ in eligible], dtype=bool)
    statuses = Counter(row['label_status'] for _, row in apps.values())
    if not np.all(ids[1:] > ids[:-1]) or np.any(masks[dnc]):
        raise ValueError('Duplicate IDs or inconsistent explicit Data Not Collected.')
    for j in range(len(GENRES)):
        if (int(np.sum(membership[exclusive] == 1 << j)),
                int(np.count_nonzero(membership & (1 << j)))) != (EXPECTED[j], EXPECTED_INCLUSIVE[j]):
            raise ValueError('Unexpected cohort denominator.')
    return ids, membership, dnc, masks, exclusive, names, statuses


def binaries(masks, features=15):
    """Decodifica n interi in una matrice uint8 (n, features), con bit meno significativo nella
    prima colonna. Il tracking è in colonna 0 nella tassonomia usata. Restituisce una
    matrice materializzata di valori 0 e 1."""
    # Il broadcasting confronta una colonna di n maschere con un vettore di 15 posizioni e isola
    # ciascun bit con AND
    return ((masks[:, None] >> np.arange(features, dtype=np.uint16)) & 1).astype(np.uint8)


def compact(x):
    """Restituisce valori o righe uniche e frequenze. Una riga di feature ripetuta conserva il
    suo contributo all’obiettivo tramite il peso associato."""
    return np.unique(x, return_counts=True, axis=0)


def tracking_scale(x, weight):
    """Restituisce una copia float della matrice applicando alla prima colonna la radice del
    peso richiesto. Così il peso agisce una volta nella distanza al quadrato. Gli altri tipi
    mantengono scala uno."""
    out = x.astype(float)
    out[:, 0] *= SCALE[weight]
    return out


def fit_kmeans(x, k, seed, restarts=FIT_RESTARTS, weight=1.0):
    """Adatta KMeans di scikit-learn a profili unici e pesi di frequenza. Riceve matrice, K,
    seed, numero di restart e peso quadratico del tracking. Restituisce lo stimatore
    adattato. I parametri Lloyd, tolleranza e massimo di iterazioni restano espliciti."""
    # La frequenza replica la somma dei quadrati per app senza materializzare i duplicati nel fit
    patterns, counts = compact(tracking_scale(x, weight))
    return KMeans(n_clusters=k, n_init=restarts, max_iter=300, tol=1e-4,
                  algorithm='lloyd', random_state=seed).fit(patterns, sample_weight=counts)


def predict_kmeans(model, x, weight=1.0):
    """Assegna ogni riga al centro più vicino dopo la stessa riscalatura usata nel fit.
    Restituisce gli indici interni dei cluster, prima dell’eventuale rinumerazione C1–C5."""
    return model.predict(tracking_scale(x, weight))


def jaccard(a, b):
    """Restituisce una matrice di distanze tra righe di a e b, trattate come insiemi di bit
    attivi. Due profili vuoti hanno distanza zero secondo SciPy."""
    # SciPy pone d(0,0) a zero e la distanza fra insieme vuoto e non vuoto a uno
    return cdist(a.astype(bool), b.astype(bool), metric='jaccard')


def fit_medoids(x, k, seed, restarts=3):
    """Cerca medoid osservati con distanza Jaccard e frequenze. Restituisce (costo ponderato,
    matrice dei medoid, iterazioni, arresto prima del limite) della migliore
    inizializzazione. L’aggiornamento valuta un insieme limitato di candidati, quindi la
    ricerca è approssimata."""
    patterns, counts = compact(x)
    rng = np.random.default_rng(seed)
    incumbent = None
    for _ in range(restarts):
        seeds = [int(rng.choice(len(patterns), p=counts/counts.sum()))]
        while len(seeds) < k:
            distances = jaccard(patterns, patterns[seeds]).min(axis=1)
            # Favorisce profili lontani dai medoid già scelti e frequenti nella popolazione
            weights = distances * counts
            seeds.append(int(rng.choice(len(patterns), p=weights/weights.sum())))
        for iteration in range(1, 41):
            distances = jaccard(patterns, patterns[seeds])
            assignment = distances.argmin(axis=1)
            updated = []
            for cid in range(k):
                members = np.flatnonzero(assignment == cid)
                if len(members) == 0:
                    updated.append(seeds[cid])
                    continue
                frequent = members[np.argsort(-counts[members], kind='stable')[:16]]
                random_candidates = rng.choice(members, min(32, len(members)), replace=False)
                # Il medoide attuale è il primo candidato: in caso di parità resta quello corrente
                candidate = np.array(list(dict.fromkeys([seeds[cid], *frequent, *random_candidates])))
                # Il vettore dei pesi lungo i membri moltiplica la matrice membro per candidato e
                # produce un costo per candidato
                costs = counts[members] @ jaccard(patterns[members], patterns[candidate])
                updated.append(int(candidate[costs.argmin()]))
            if updated == seeds:
                break
            seeds = updated
        cost = float(counts @ jaccard(patterns, patterns[seeds]).min(axis=1))
        if incumbent is None or cost < incumbent[0]:
            incumbent = cost, patterns[seeds], iteration, iteration < 40
    return incumbent


def sampled_indices(n, count, seed):
    """Produce indici distinti estratti uniformemente senza rimpiazzo, ordinati dopo
    l’estrazione. Usa min(n,count) per una popolazione più piccola del campione richiesto."""
    return np.sort(np.random.default_rng(seed).choice(n, min(n, count), replace=False))


def measures(x, labels, ix, distances):
    """Calcola numerosità e quote sulla popolazione etichettata, più silhouette, Davies–Bouldin
    e Calinski–Harabasz sul campione comune di indici ix. Le matrici di distanze
    precomputate sono quadrate sul campione. Una partizione degenere nel campione rende le
    metriche interne None."""
    sizes = np.unique(labels, return_counts=True)[1]
    sub = labels[ix]
    valid = 1 < len(np.unique(sub)) < len(sub)
    # Le metriche euclidee interne usano app campionate, incluse eventuali righe identiche
    evaluation = x[ix].astype(float)
    return {
        'clusters': len(sizes),
        'n_apps': len(labels),
        'minimum_share': float(sizes.min()/len(labels)),
        'largest_share': float(sizes.max()/len(labels)),
        'silhouette_euclidean': float(silhouette_score(distances['euclidean'], sub, metric='precomputed')) if valid else None,
        'silhouette_jaccard': float(silhouette_score(distances['jaccard'], sub, metric='precomputed')) if valid else None,
        'db_euclidean': float(davies_bouldin_score(evaluation, sub)) if valid else None,
        'ch_euclidean': float(calinski_harabasz_score(evaluation, sub)) if valid else None,
    }


def benchmark_kmeans(x, scope, ix, distances):
    """Per ogni K adatta il riferimento e misura l’accordo delle inizializzazioni singole e dei
    fit su sottoinsiemi 80%. Tutti gli ARI confrontano predizioni sugli stessi ID del
    riferimento. Restituisce righe di metriche e stimatori per K."""
    rows, models = [], {}
    for k in KS:
        fitted = fit_kmeans(x, k, SEED)
        models[k] = fitted
        y = predict_kmeans(fitted, x)
        initial = [adjusted_rand_score(y, predict_kmeans(fit_kmeans(x, k, s, 1), x)) for s in SEEDS]
        resampled = []
        for seed in SEEDS:
            # Ricampiona app e ricompatta ogni fit: il peso dei profili può cambiare anche senza
            # perdere un profilo
            subsample = x[sampled_indices(len(x), int(.8*len(x)), seed)]
            m = fit_kmeans(subsample, k, seed)
            resampled.append(adjusted_rand_score(y, predict_kmeans(m, x)))
        rows.append(dict(scope=scope, method='K-Means', setting=str(k),
                         inertia=float(fitted.inertia_), iterations=int(fitted.n_iter_),
                         iteration_limit_hit=bool(fitted.n_iter_==300),
                         initial_ari=initial, resample_ari=resampled,
                         **measures(x, y, ix, distances)))
    return rows, models


def benchmark_alternatives(x, scope, ix, distances, candidate_k):
    """Valuta medoid vicini al K selezionato e Mean Shift su campioni di app per tre bandwidth
    e tre seed. Restituisce righe di diagnostica e assegnazioni di riferimento per metodo e
    parametro. Le predizioni sono riportate all’intera popolazione corrente."""
    rows, predictions = [], {}
    for k in sorted({max(2, candidate_k - 1), candidate_k, min(max(KS), candidate_k + 1)}):
        cost, medoids, iterations, stopped = fit_medoids(x, k, SEED)
        y = jaccard(x, medoids).argmin(axis=1)
        repeated = [adjusted_rand_score(y, jaccard(x, fit_medoids(x,k,s)[1]).argmin(axis=1))
                    for s in SEEDS[1:]]
        predictions['medoids',k] = y
        rows.append(dict(scope=scope, method='Jaccard medoids', setting=str(k), cost_jaccard=cost,
                         iterations=iterations, iteration_limit_hit=not stopped, initial_ari=repeated,
                         **measures(x, y, ix, distances)))
    for bw in BANDWIDTHS:
        held = []
        counts = []
        result = None
        for seed in SEEDS[:3]:
            # Mean Shift lavora direttamente su app campionate, quindi i duplicati conservano peso
            # come righe ripetute
            training = x[sampled_indices(len(x), MEAN_SHIFT_N, seed)].astype(float)
            fitted = MeanShift(bandwidth=bw, bin_seeding=False, cluster_all=True,
                               max_iter=100, n_jobs=1).fit(training)
            y = fitted.predict(x.astype(float))
            counts.append(len(fitted.cluster_centers_))
            held.append(y)
            if result is None:
                result = fitted
        rows.append(dict(scope=scope, method='Mean Shift sample', setting=str(bw),
                         fit_n=MEAN_SHIFT_N, cluster_counts_from_fit=counts, iterations=int(result.n_iter_),
                         iteration_limit_hit=bool(result.n_iter_>=100),
                         resample_ari=[adjusted_rand_score(held[0], y) for y in held[1:]],
                         **measures(x, held[0], ix, distances)))
        predictions['mean_shift',bw] = held[0]
    return rows, predictions


def choose_exploratory(rows):
    """Applica filtri su quota minima, silhouette e mediana degli ARI di refit e restituisce la
    riga del K minimo rimasto. Presume almeno una configurazione ammissibile e confronta
    soltanto la griglia K-Means del gruppo."""
    # La regola registrata combina una soglia di numerosità e due tolleranze diagnostiche
    candidates = [r for r in rows if r['minimum_share'] >= .04 and r['silhouette_euclidean'] is not None]
    peak = max(r['silhouette_euclidean'] for r in candidates)
    # La silhouette è uno schermo di ammissibilità, poi la stabilità e la parsimonia guidano la
    # scelta finale
    competitive = [r for r in candidates if r['silhouette_euclidean'] >= peak-.025]
    stable = max(np.median(r['resample_ari']) for r in competitive)
    return min((r for r in competitive if np.median(r['resample_ari']) >= stable-.025),
               key=lambda r:int(r['setting']))


def main():
    """Legge radice e destinazione, crea la directory di output e avvia l’analisi limitando le
    librerie numeriche a un thread nel contesto. I file possono essere sovrascritti se la
    destinazione coincide con una run esistente."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    output = args.output or args.root / 'results/clustering'
    output.mkdir(parents=True, exist_ok=True)
    with threadpool_limits(limits=1):
        run(args.root, output)



def percentages(x):
    """Restituisce la media percentuale di ciascuna colonna sulle righe del gruppo. Per input
    binario è la prevalenza della feature."""
    return 100*x.mean(axis=0)


def profile_order(masks):
    """Restituisce coppie (maschera, frequenza) ordinate per frequenza decrescente e maschera
    crescente a parità. La maschera identifica l’insieme dei bit e non un rango ordinale."""
    values, counts = compact(masks)
    return sorted(zip(values.tolist(), counts.tolist()), key=lambda pair:(-pair[1], pair[0]))


def features_report(out, x, masks, gs, names, scopes, dnc, statuses):
    """Per ogni popolazione e genere esporta frequenze, profili e associazioni phi. Usa
    maschere booleane di selezione e conta gli ID inclusivi una volta nella popolazione I.
    Le correlazioni delle popolazioni A/B sono vuote quando una colonna è costante."""
    rows, profile_rows, pop_rows, correlation_rows = [], [], [], []
    for scope, keep in scopes.items():
        subset, groups, subset_masks = x[keep], gs[keep], masks[keep]
        m = subset_masks == 0
        counts = profile_order(subset_masks)
        pop_rows.append(dict(scope=scope, n=len(subset), zero=int(m.sum()),
                             dnc=int(dnc[keep].sum()), other_zero=int((m & ~dnc[keep]).sum()),
                             positive=int((~m).sum()), distinct=len(counts),
                             duplicate_excess=len(subset)-len(counts),
                             apps_in_repeated=sum(n for _, n in counts if n>1),
                             repeated_profiles=sum(n>1 for _, n in counts),
                             sparsity=float(1-subset.mean()),
                             top5_share=sum(n for _,n in counts[:5])/len(subset)))
        for mask, n in counts:
            profile_rows.append((scope, mask, ''.join(map(str,binaries(np.array([mask],dtype=np.uint16))[0])),
                                 n, len(subset), 100*n/len(subset)))
        all_groups = [('All', np.ones(len(subset), bool))] + [
            (g, (groups & (1<<j))!=0) for j,g in enumerate(GENRES.values())]
        for genre, selection in all_groups:
            t = subset[selection]
            for j,name in enumerate(names):
                positive = int(t[:,j].sum())
                rows.append((scope, genre, name, positive, len(t), 100*positive/len(t),
                             positive in (0,len(t)), min(positive,len(t)-positive)/len(t)<.01))
        if scope in ('A','B'):
            centered = subset.astype(float)-subset.mean(axis=0)
            # Da (n,15) si ottiene un prodotto centrato (15,15); il fattore n meno uno si
            # cancellerebbe nel rapporto phi
            covariance = centered.T @ centered
            # Il broadcasting combina le somme dei quadrati di ciascuna coppia di feature nel
            # denominatore
            denominator = np.sqrt(np.diag(covariance)[:,None]*np.diag(covariance)[None,:])
            phi = np.divide(covariance, denominator, where=denominator>0,
                            out=np.full(covariance.shape, np.nan))
            for i,a in enumerate(names):
                for j,b in enumerate(names):
                    correlation_rows.append((scope,a,b,phi[i,j] if np.isfinite(phi[i,j]) else ''))
    write_json(out/'population.json', {'cohorts':pop_rows,'database_target_label_status':dict(statuses),
                                       'genres':dict(zip(GENRES.values(),EXPECTED))})
    write_csv(out/'feature_statistics.csv',('scope','genre','feature','positive','n','percent','constant','rare_or_nearly_universal'),rows)
    write_csv(out/'binary_profiles.csv',('scope','mask','bits_tracking_first','n','denominator','percent'),profile_rows)
    write_csv(out/'feature_phi.csv',('scope','feature_a','feature_b','phi'),correlation_rows)


def describe_solution(out, ids, x, masks, gs, dnc, names, y):
    """Rinumera le etichette scelte per numerosità e scrive assegnazioni, prevalenze,
    composizione, distribuzione linked e profili frequenti. Riceve soli ID esclusivi, quindi
    la maschera di genere contiene un solo bit. Restituisce la mappa etichetta interna → C
    numerato."""
    clusters, sizes = np.unique(y, return_counts=True)
    # La rinumerazione per numerosità rende C1–C5 leggibili senza usare gli indici casuali
    # dell’algoritmo
    order = clusters[np.argsort(-sizes,kind='stable')]
    index = {raw: i+1 for i,raw in enumerate(order)}
    ids_out = np.array([index[v] for v in y])
    write_csv(out/'assignments.csv',('app_id','genre','cluster','feature_mask','data_not_collected'),
              ((int(app),list(GENRES.values())[int(g).bit_length()-1],int(c),int(mask),int(nc))
               for app,g,c,mask,nc in zip(ids,gs,ids_out,masks,dnc,strict=True)))
    feature_rows, genre_rows, summaries, distributions, top = [], [], [], [], []
    population = percentages(x)
    for cid in [0,*index.values()]:
        keep = ids_out==cid if cid else np.ones(len(y),bool)
        t = x[keep]
        n = len(t)
        zero = int((masks[keep]==0).sum())
        explicit = int(dnc[keep].sum())
        summaries.append((cid,n,100*n/len(y),zero,explicit,zero-explicit,100*explicit/n))
        for j,name in enumerate(names):
            p = int(t[:,j].sum())
            feature_rows.append((cid,name,p,n,100*p/n,population[j],100*p/n-population[j]))
        for j,genre in enumerate(GENRES.values()):
            a = int(np.count_nonzero(gs[keep] & (1<<j)))
            g = int(np.count_nonzero(gs & (1<<j)))
            # Il numeratore è lo stesso nelle due quote condizionate, cambia la base fra cluster e
            # genere
            genre_rows.append((cid,genre,a,n,g,100*a/n,100*a/g,100*g/len(y),(a/n)/(g/len(y))))
        # La somma delle colonne dopo il tracking dà il numero di tipi per riga; bincount mantiene
        # tutti i bin con minlength
        for j,n_bin in enumerate(np.bincount(t[:,1:].sum(axis=1).astype(int),minlength=15)):
            distributions.append((cid,j,int(n_bin),n,100*n_bin/n))
        for rank,(value,occurrences) in enumerate(profile_order(masks[keep])[:10],1):
            top.append((cid,rank,value,occurrences,n,100*occurrences/n))
    write_csv(out/'cluster_profiles.csv',('cluster','apps','population_pct','zero','dnc','other_zero','dnc_pct'),summaries)
    write_csv(out/'cluster_heatmap.csv',('cluster','feature','positive','denominator','pct','population_pct','delta_pp'),feature_rows)
    write_csv(out/'cluster_genres.csv',('cluster','genre','count','cluster_n','genre_n','pct_genre_in_cluster',
                                        'pct_cluster_in_genre','base_genre_pct','genre_lift'),genre_rows)
    write_csv(out/'cluster_linked_distribution.csv',('cluster','linked_count','apps','denominator','pct'),distributions)
    write_csv(out/'cluster_top_profiles.csv',('cluster','rank','mask','apps','denominator','pct'),top)
    return index


def evaluate_projections(out, x, y, names):
    """Calcola PCA sull’intera matrice A e proietta ogni profilo distinto, conservando peso e
    cluster. Esporta rapporti di varianza, loadings e coordinate. Esegue anche quattro prove
    t-SNE su un campione di profili e salva metriche locali, senza esportarne coordinate.

    La matrice di covarianza campionaria usa le feature centrate nella scala binaria
    originale. eigh restituisce valori e vettori propri di una matrice simmetrica;
    l'ordinamento e la convenzione di segno fissano gli assi prima di esportarli. Le
    coordinate e la varianza spiegata servono alla lettura grafica, mentre la partizione è già
    definita nello spazio a 15 feature."""
    # La covarianza conta ogni app di A; nella figura ogni punto rappresenta un profilo distinto
    mean = x.mean(axis=0)
    # Le colonne sono variabili: cov stima la covarianza campionaria sulla popolazione A completa,
    # con ripetizioni
    cov = np.cov(x, rowvar=False)
    # eigh usa la simmetria della 15×15 e restituisce autovalori crescenti con vettori per colonna
    variance, loadings = np.linalg.eigh(cov)
    variance, loadings = variance[::-1], loadings[:,::-1]
    for j in range(len(variance)):
        # Il coefficiente più grande in valore assoluto è reso positivo per fissare il segno delle
        # coordinate
        if loadings[np.argmax(abs(loadings[:,j])),j] < 0:
            loadings[:,j] *= -1
    patterns, representative, weights = np.unique(x,axis=0,return_index=True,return_counts=True)
    # La media di tutte le app è sottratta a ciascun profilo; la matrice (1939,15) per (15,2)
    # restituisce le coordinate
    xy = (patterns-mean) @ loadings[:,:2]
    write_csv(out/'pca_variance.csv',('component','variance_explained','cumulative'),
              ((j+1,v/variance.sum(),variance[:j+1].sum()/variance.sum()) for j,v in enumerate(variance)))
    write_csv(out/'pca_loadings.csv',('feature',*(f'PC{j+1}' for j in range(len(variance)))),
              ((name,*loadings[j]) for j,name in enumerate(names)))
    write_csv(out/'pca_coordinates.csv',('pc1','pc2','cluster','apps'),
              ((xx,yy,c,n) for (xx,yy),c,n in zip(xy,y[representative],weights)))
    # La diagnostica t-SNE usa lo stesso campione per tutti i parametri e i due seed
    rng = np.random.default_rng(SEED)
    # Il campione t-SNE privilegia profili frequenti senza duplicarli nel fit e resta comune alle
    # quattro configurazioni
    sample = np.sort(rng.choice(len(patterns),min(700,len(patterns)),replace=False,p=weights/weights.sum()))
    raw = patterns[sample].astype(float)
    perplexities = (15, 45)
    reports, neighbors = [], []
    for perplexity in perplexities:
        for seed in SEEDS[:2]:
            model = TSNE(n_components=2,perplexity=perplexity,init='pca',learning_rate='auto',
                         max_iter=650,random_state=seed,n_jobs=1)
            p = model.fit_transform(raw)
            d = cdist(p,p)
            # Esclude il punto da se stesso prima di scegliere i dieci vicini proiettati
            np.fill_diagonal(d,np.inf)
            nh = np.argpartition(d,10,axis=1)[:,:10]
            neighbors.append(nh)
            reports.append(dict(perplexity=perplexity,seed=seed,n=len(raw),kl=float(model.kl_divergence_),
                                trustworthiness_10=float(trustworthiness(raw,p,n_neighbors=10))))
    for row, nh in zip(reports,neighbors,strict=True):
        row['mean_neighbor_jaccard_vs_first'] = float(np.mean([
            len(set(a) & set(b))/len(set(a) | set(b)) for a,b in zip(neighbors[0],nh,strict=True)]))
    write_json(out/'tsne_diagnostics.json',reports)


def compare_scope(out, x, masks, gs, dnc, scopes, a_model, b_model, alternatives, k, kb, index):
    """Confronta il riferimento A con nuove popolazioni, pesi e obiettivi. Gli ARI usano gli
    stessi ID entro ogni confronto. Esporta risultati, match per sovrapposizione e
    proiezioni inclusive del modello fisso A. Il confronto dei centroidi usa la distanza
    minima, senza vincolo biunivoco."""
    primary = scopes['A']
    base = predict_kmeans(a_model,x[primary])
    a_fixed = predict_kmeans(a_model,x)
    comparators, comp, matches = [], [], []
    def add(name, fit_a, reference, labels, note):
        """Accumula un confronto con metadati sul fit e numerosità comune, calcola ARI e
        costruisce la contingenza fra assegnazioni. Abbina le classi con ottimizzazione
        ungherese e riporta intersezione, unione e Jaccard per coppia."""
        sizes = np.unique(labels,return_counts=True)[1]
        comp.append(dict(configuration=name,fit_apps=fit_a,comparison_apps=len(labels),
                         ari=float(adjusted_rand_score(reference,labels)),
                         cluster_sizes_on_comparison=sizes.tolist(),meaning=note))
        old, left = np.unique(reference,return_inverse=True)
        new, right = np.unique(labels,return_inverse=True)
        # Codifica coppie di assegnazioni in una cella di contingenza e ricostruisce la matrice
        # rettangolare
        table = np.bincount(left*len(new)+right,minlength=len(old)*len(new)).reshape(len(old),len(new))
        # Le coppie ottimizzano l’intersezione totale, ma l’ARI resta invariante alla numerazione e
        # precede l’abbinamento
        pairs = zip(*linear_sum_assignment(table,maximize=True),strict=True)
        for i,j in pairs:
            overlap = int(table[i,j])
            union = int(table[i,:].sum()+table[:,j].sum()-overlap)
            matches.append((name,index[int(old[i])],int(new[j]),overlap,union,overlap/union))
    add('nonzero_refit_same_k', int(scopes['B'].sum()), a_fixed[scopes['B']],
        predict_kmeans(fit_kmeans(x[scopes['B']],k,SEED),x[scopes['B']]),'Both evaluated on B')
    add('nonzero_refit_selected_k', int(scopes['B'].sum()), a_fixed[scopes['B']],
        predict_kmeans(b_model,x[scopes['B']]),f'Both evaluated on B; B chooses K={kb}')
    for weight in (.5,2.0):
        m = fit_kmeans(x[primary],k,SEED,weight=weight)
        add(f'tracking_squared_weight_{weight}',len(base),base,predict_kmeans(m,x[primary],weight),'Evaluated on A')
    no_dnc = primary & ~dnc
    add('exclude_explicit_dnc',int(no_dnc.sum()),a_fixed[no_dnc],
        predict_kmeans(fit_kmeans(x[no_dnc],k,SEED),x[no_dnc]),'DNC removed, other null profiles retained')
    add('jaccard_medoids',len(base),base,alternatives['medoids',k],'Evaluated on A, same K')
    # Incrocia tracking e almeno un linked in quattro stati osservabili, senza effettuare un fit
    coarse = 2*x[primary,0] + (x[primary,1:].sum(axis=1)>0)
    add('tracking_by_any_linked',len(base),base,coarse,'Descriptive four-state baseline, evaluated on A')
    fresh = fit_kmeans(x,k,SEED)
    fresh_predictions = predict_kmeans(fresh,x)
    add('inclusive_refit_same_k_on_overlap',len(x),base,fresh_predictions[primary],
        'Exclusive IDs only for ARI, inclusive fit includes every eligible ID once')
    add('inclusive_projection_vs_refit',len(x),a_fixed,fresh_predictions,
        'Both label the same inclusive IDs; only the second model is fitted on inclusive')
    for mask, label in ((primary,'exclusive'),(~primary,'added'),(scopes['I'],'inclusive')):
        for raw,mapped in index.items():
            in_group = mask & (a_fixed==raw)
            for j,genre in enumerate(GENRES.values()):
                genre_mask = mask & ((gs & (1<<j))!=0)
                hit = int(np.count_nonzero(in_group & genre_mask))
                group_n, genre_n = int(in_group.sum()), int(genre_mask.sum())
                comparators.append((label,mapped,genre,hit,group_n,genre_n,100*hit/group_n if group_n else '',
                                    100*hit/genre_n if genre_n else ''))
    write_json(out/'sensitivity.json',comp)
    write_csv(out/'sensitivity_profile_matches.csv',
              ('configuration','model_A_cluster','paired_cluster_raw_index','intersection_apps','union_apps',
               'overlap_jaccard'),matches)
    write_csv(out/'inclusive_projection.csv',('subset','model_A_cluster','genre','membership_rows',
                                               'unique_cluster_apps','genre_apps','pct_cluster_with_genre','pct_genre_assigned'),comparators)
    # Confronta i centroidi per distanza nello spazio delle feature, indipendentemente dagli ID dei cluster
    a_cent = a_model.cluster_centers_
    # Sceglie indipendentemente il centro inclusivo più vicino per ogni centro A, a differenza dei
    # match ungheresi
    match = cdist(a_cent,fresh.cluster_centers_).argmin(axis=1)
    write_csv(out/'inclusive_centroid_match.csv',('model_A_cluster','nearest_refit_cluster_index','l2_distance',
                                                 'refit_apps','projected_apps','same_fit_apps'),
              ((index[j],int(other),float(np.linalg.norm(a_cent[j]-fresh.cluster_centers_[other])),
                int(np.count_nonzero(fresh_predictions==other)),int(np.count_nonzero(a_fixed==j)),len(x))
               for j,other in enumerate(match)))


def run(root, out):
    """Orchestra input protetti, feature, benchmark, scelta dei modelli, interpretazione,
    sensibilità, PCA e audit. Calcola gli hash delle fonti prima e dopo e fallisce se
    cambiano. Scrive l’inventario dei risultati dopo la generazione."""
    protected = [root/'data/raw'/n for n in ('apps.csv','app_genre.csv','app_store_labels.csv','app-to-policy.csv')]
    protected += [root/'data/processed/base_privacy.sqlite',root/'presentation/AppPrivacy.pptx',root/'presentation/AppPrivacy.pdf']
    initial = {str(p.relative_to(root)):digest(p) for p in protected}
    ids, gs, dnc, masks, exclusive, names, statuses = load_inputs(root)
    x = binaries(masks)
    # A esclude le sovrapposizioni di genere, B rimuove anche i vettori nulli, I include ogni app
    # analizzabile una sola volta
    scopes = dict(A=exclusive,B=exclusive & (masks!=0),I=np.ones(len(x),bool))
    features_report(out,x,masks,gs,names,scopes,dnc,statuses)
    all_rows = []
    picked = {}
    alternatives_a = {}
    for scope in ('A','B'):
        subset = x[scopes[scope]]
        ix = sampled_indices(len(subset), VAL_N, SEED)
        # Le distanze campionarie sono calcolate una volta per popolazione e riusate nelle
        # valutazioni
        distances = {name:cdist(subset[ix],subset[ix],metric=key)
                     for name,key in [('euclidean','euclidean'),('jaccard','jaccard')]}
        rows, models = benchmark_kmeans(subset,scope,ix,distances)
        best = choose_exploratory(rows)
        k = int(best['setting'])
        picked[scope] = (k, models[k], ix)
        extra, alternatives = benchmark_alternatives(subset,scope,ix,distances,k)
        if scope=='A':
            alternatives_a = alternatives
        all_rows.extend(rows+extra)
        print(f'{scope}: {len(subset)} apps, exploratory K={k}',flush=True)
    write_json(out/'validation_metrics.json',all_rows)
    write_csv(out/'algorithm_comparison.csv',
              ('scope','method','setting','fit_apps','eval_population','clusters','inertia','jaccard_cost',
               'sil_euclidean','sil_jaccard','davies_bouldin_euclidean','calinski_harabasz_euclidean',
               'min_share','max_share','median_initial_ari','median_resample_ari','iterations','limit_hit'),
              ((r['scope'],r['method'],r['setting'],r.get('fit_n',r['n_apps']),r['n_apps'],r['clusters'],
                r.get('inertia'),r.get('cost_jaccard'),r['silhouette_euclidean'],r['silhouette_jaccard'],
                r['db_euclidean'],r['ch_euclidean'],r['minimum_share'],r['largest_share'],
                np.median(r['initial_ari']) if 'initial_ari' in r else '',
                np.median(r['resample_ari']) if 'resample_ari' in r else '',r['iterations'],
                r['iteration_limit_hit']) for r in all_rows))
    k, model, _ = picked['A']
    kb, b_model, _ = picked['B']
    primary = scopes['A']
    y = predict_kmeans(model,x[primary])
    mapping = describe_solution(out,ids[primary],x[primary],masks[primary],gs[primary],dnc[primary],names,y)
    compare_scope(out,x,masks,gs,dnc,scopes,model,b_model,alternatives_a,k,kb,mapping)
    evaluate_projections(out,x[primary],np.array([mapping[v] for v in y]),names)
    write_json(out/'configuration.json',dict(revision=REVISION,feature_order=names,
        excluded_metadata=['app_id','app_name','developer','genre','linked_type_count','data_not_collected'],
        seed=SEED, seeds=SEEDS, k_grid=KS, selected_A_K=k, selected_B_K=kb,
        selection_rule='min share 4%; silhouette within .025 of best; median refit ARI within .025 of best remaining; smallest K',
        selected_for='exploratory illustration, not evidence of natural clusters',
        kmeans=dict(n_init=FIT_RESTARTS,init='k-means++',max_iter=300,tol=.0001,lloyd=True,
                    tolerance_context='scikit-learn tolerance uses compact unweighted dispersion',
                    initial_diagnostics_n_init=1,refit_fraction=.8),
        weighting='unique profiles weighted by frequency in every K-Means and Jaccard medoid fit',
        tracking_squared_weight_sensitivity=[.5,2.0],mean_shift=dict(training_sample=MEAN_SHIFT_N,
            sample_method='uniform app IDs without replacement',seeds=SEEDS[:3],bandwidths=BANDWIDTHS,
            bandwidth_rationale='radii just above one, two, and four binary mismatches',
            cluster_all=True,max_iter=100),
        medoids=dict(restarts=3,max_iter=40,frequent_candidates=16,random_candidates=32,metric='jaccard'),
        score_sample=dict(n=VAL_N,seed=SEED,method='uniform app IDs without replacement, shared by models within a scope'),
        pca='full A via 15x15 sample covariance, centered original binary features',
        tsne=dict(profile_sample=700,n_neighbors_for_score=10,perplexities=(15,45),max_iter=650,seeds=SEEDS[:2],
                  profile_sample_method='distinct profiles sampled without replacement proportional to frequency'),
        centroid_cluster_ids=[mapping[v] for v in range(k)],centroids=model.cluster_centers_.tolist(),
        software=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
                      scikit_learn=sklearn.__version__,sqlite=sqlite3.sqlite_version),
        blas_threads=1))
    after = {str(p.relative_to(root)):digest(p) for p in protected}
    if after != initial:
        raise RuntimeError('A protected input changed during execution.')
    write_json(out/'audit.json',{'input_sha256':initial,
                                'result_sha256':{p.name:digest(p) for p in sorted(out.iterdir())
                                                 if p.is_file() and p.name!='audit.json'}})


if __name__ == '__main__':
    main()
