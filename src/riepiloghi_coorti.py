"""Riconcilia i risultati delle coorti con le tabelle di supporto alle figure."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path

from genera_figure_clustering_privacy import FEATURES, read_csv

NAMES = dict(zip(('identifiers','diagnostics','usage_data','contact_info','location',
                  'user_content','purchases','financial_info','other','search_history',
                  'contacts','health_fitness','sensitive','browsing_history'),FEATURES[1:]))

def write_csv(path,columns,rows):
    """Serializza intestazione e righe nel percorso indicato, con codifica UTF-8 e terminatori
    LF."""
    with path.open('w',newline='',encoding='utf-8') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(rows)


def case_fingerprint(root):
    """Rilegge le label per i due ID interni e confronta numero di righe e insiemi di tipi con
    il CSV di fase 2. Restituisce casi e insiemi osservati, senza ricampionare app."""
    cases=read_csv(root/'results/phase2/streaming_comparison.csv')
    wanted={r['app_table_id']:set() for r in cases}
    track={key:set() for key in wanted}
    recorded={key:0 for key in wanted}
    with (root/'data/raw/app_store_labels.csv').open(newline='',encoding='utf-8-sig') as file:
        reader=csv.reader(file,strict=True)
        header=next(reader)
        index=[header.index('data_category_'+key) for key in NAMES]
        for row in reader:
            key=row[0]
            if key not in wanted: continue
            recorded[key]+=1
            targets=[n for n,i in zip(NAMES,index,strict=True) if row[i]=='1']
            if row[2]=='1': wanted[key].update(targets)
            if row[1]=='1': track[key].update(targets)
    for row in cases:
        key=row['app_table_id']
        assert recorded[key]==int(row['label_rows']) and wanted[key]==set(row['linked_types'].split(' | '))
        assert track[key]==set(filter(None,row['tracking_types'].split(' | ')))
    return cases,wanted,track


def source_data(root):
    """Legge gli input di fase 2, verifica popolazioni, overlap e decomposizione, calcola con
    Fraction gli scarti ponderati e restituisce (popolazione, celle esclusive, coppie,
    risultato Entertainment, scarti linked). I risultati alimentano le figure sulle coorti.

    I rapporti di conteggi vengono mantenuti come frazioni fino alla verifica della cascata.
    Questo consente di controllare l'identità tra differenza totale e contributi prima che le
    etichette vengano arrotondate."""
    p=root/'results/phase2'
    audit=json.loads((p/'audit.json').read_text())
    combinations=read_csv(p/'exact_combinations.csv')
    exclusive=[r for r in combinations if int(r['membership_count'])==1]
    overlap=[r for r in combinations if int(r['membership_count'])==2]
    all_apps=int(audit['unique_ios_apps'])
    ex=sum(int(r['total']) for r in exclusive)
    sh=sum(int(r['total']) for r in overlap)
    analyzable=sum(int(r['analyzable']) for r in exclusive)
    assert all(int(r['total'])==0 for r in combinations if int(r['membership_count'])>2)
    assert [all_apps,ex+sh,ex,sh,analyzable]==[1239593,412813,346140,66673,146070]
    pairwise={frozenset((r['first'],r['second'])):int(r['exact_two'])
              for r in read_csv(p/'pairwise_overlaps.csv')}
    assert all(pairwise[frozenset(r['combination'].split(' + '))]==int(r['total']) for r in overlap)
    decomp=read_csv(p/'entertainment_breakdown.csv')
    n=sum(int(r['analyzable']) for r in decomp)
    start=Fraction(int(decomp[0]['tracking']),int(decomp[0]['analyzable']))*100
    end=Fraction(sum(int(r['tracking']) for r in decomp),n)*100
    weighted=[]
    for row in decomp[1:]:
        a,t=int(row['analyzable']),int(row['tracking'])
        w,rate=Fraction(a,n),Fraction(t,a)*100
        # La media ponderata usa A per ciascun sottogruppo; Fraction evita che gli arrotondamenti
        # della tabella si propaghino nelle altezze
        step=w*(rate-start)
        assert abs(float(step)-float(row['contribution_vs_exclusive_pp']))<1e-7
        weighted.append((row['combination'].split(' + ')[0],w,rate,step,t,a))
    assert start+sum(r[3] for r in weighted)==end and n==58204
    delta=[]
    for row in read_csv(p/'linked_sensitivity.csv'):
        if row['genre']!='Entertainment': continue
        v=float(row['delta_pp'])
        assert abs(v-(float(row['inclusive_pct'])-float(row['exclusive_pct'])))<6e-8
        delta.append((row['data_type'],v))
    assert set(dict(delta))==set(NAMES)
    return (all_apps,ex+sh,ex,sh,analyzable),exclusive,overlap,(start,end,weighted),delta


def run(root, derived):
    """Ricostruisce le tabelle per popolazioni, overlap, waterfall e casi studio.
    root contiene input verificati, derived riceve CSV aggregati con intestazione."""
    derived.mkdir(parents=True,exist_ok=True)
    pop,ex,overlap,decomp,delta=source_data(root)
    cases,wanted,tracking=case_fingerprint(root)
    assert [len(wanted[r['app_table_id']]) for r in cases]==[10,6]
    assert [tracking[r['app_table_id']] for r in cases]==[set(),{'usage_data'}]
    write_csv(derived/'population.csv',('cohort','apps'),zip(['US iOS','selected','exclusive','shared','exclusive analyzable'],pop))
    write_csv(derived/'upset.csv',('set','members','n'),((r['combination'],r['membership_count'],r['total']) for r in ex+overlap))
    write_csv(derived/'waterfall.csv',('term','weight','rate_pct','contribution_pp','tracking','analyzable'),
              [(name,float(w),float(rate),float(c),t,n) for name,w,rate,c,t,n in decomp[2]])
    write_csv(derived/'streaming_fingerprint.csv',('app','data_type','linked','tracking_declared_for_type'),
              ((r['app_name'],name,int(name in wanted[r['app_table_id']]),int(name in tracking[r['app_table_id']]))
               for r in cases for name in NAMES))
    write_csv(derived/'entertainment_linked_deltas.csv',('data_type','delta_pp'),delta)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    settings=parser.parse_args()
    run(settings.root,settings.output)
