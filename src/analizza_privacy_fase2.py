#!/usr/bin/env python3
"""Ricostruisce le coorti privacy e produce gli indicatori descrittivi.

Legge SQLite in sola lettura per identità, appartenenze e stati consolidati.
Rilegge i CSV con impronte fissate per tipi e finalità, che non sono stati
materializzati nel database. Confronta i conteggi con il JSON di preparazione
e integra una fonte separata già compilata per i due casi illustrativi.

Scrive nove CSV e un audit JSON nella directory di output. Eseguire con
destinazioni esplicite per preservare risultati esistenti.
"""

import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from itertools import combinations
from pathlib import Path

from verifica_base_privacy import CASES, FILES, GENRES, LABEL_FIELDS, LABEL_PATTERNS
from verifica_base_privacy import REVISION, read_columns, verify_inputs

# L’ordine dei codici proviene dalla configurazione della base e fissa l’ordine dei confronti e delle
# tuple
ORDER = list(GENRES)
# Added è la parte dell’inclusivo che appartiene a più di un genere selezionato
RULES = ("exclusive", "inclusive", "added")
# Campi di conteggio comuni al JSON di preparazione e alle coorti esportate
SCHEMA = ("available", "analyzable", "unobserved", "ambiguous", "data_not_collected", "tracking")
# I valori 1, 2, 4 e 8 sono bit distinti della maschera delle sezioni Apple
LABEL_TYPES = {1: "Data Used to Track You", 2: "Data Linked to You",
               4: "Data Not Linked to You", 8: "Data Not Collected"}
# Eccezioni editoriali alla conversione automatica del nome sorgente
TITLES = {"health_fitness": "Health & Fitness", "usage_data": "Usage Data",
          "contact_info": "Contact Info", "user_content": "User Content"}


def require(condition, message):
    """Valida una condizione interna. Riceve un valore valutabile come booleano e il
    messaggio da mostrare. Restituisce None se il controllo passa e solleva ValueError
    altrimenti."""
    if not condition:
        raise ValueError(message)


def pct(numerator, denominator):
    """Converte un rapporto in percentuale sulla scala 0–100. Riceve numeratore e
    denominatore numerici. Restituisce un float arrotondato a otto decimali oppure None
    per una base zero."""
    return round(100 * numerator / denominator, 8) if denominator else None


def write_csv(directory, name, rows):
    """Scrive una sequenza non vuota di dizionari omogenei nella directory indicata. Il
    nome è lo stem del CSV. L’ordine delle chiavi della prima riga fissa l’intestazione.
    Restituisce None e sostituisce l’eventuale file esistente. Errori di I/O e una
    sequenza vuota interrompono il chiamante."""
    with (directory / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def cohort_apps(db):
    """Ricostruisce l’unione dei generi selezionati su una connessione con righe
    sqlite3.Row. Restituisce un dizionario ID Store → (tupla ordinata dei codici target,
    riga app). Verifica copertura reciproca delle due tabelle e cardinalità per app.
    Legge il database e solleva ValueError se le appartenenze non quadrano."""
    # I codici interpolati nella query provengono dalla configurazione interna e limitano le letture
    # ai quattro generi
    codes = ",".join(map(str, ORDER))
    memberships = defaultdict(list)
    for app_id, code in db.execute(f"""
        SELECT app_id, genre_code FROM app_genres
        WHERE genre_code IN ({codes}) ORDER BY app_id, genre_code
    """):
        memberships[app_id].append(code)
    apps = {}
    for row in db.execute("""
        SELECT app_id, app_table_id, target_genre_count, label_rows, label_status,
               tracking_declared, data_not_collected
        FROM apps WHERE target_genre_count > 0 ORDER BY app_id
    """):
        app_id = row["app_id"]
        # La comprehension produce una tupla nell’ordine condiviso anche se l’ordine fisico delle
        # righe cambia
        combo = tuple(code for code in ORDER if code in memberships[app_id])
        require(len(combo) == row["target_genre_count"], f"Appartenenze incoerenti per {app_id}.")
        apps[app_id] = (combo, row)
    require(apps.keys() == memberships.keys(), "Disallineamento fra le due tabelle della fase 1.")
    return apps


def snapshot_labels(raw, apps):
    """Ricollega le righe originali alle app ammesse da SQLite. Riceve la directory dei CSV e il
    dizionario prodotto da cohort_apps. Restituisce, nell’ordine, colonne dei tipi, colonne
    delle finalità, maschere linked per app, contatori dei due casi per coppia (sezione,
    campo) e contatori di righe linked. Legge i CSV e verifica contro gli stati consolidati.
    Una tassonomia assente, codici non binari nei campi controllati o conteggi incoerenti
    causano ValueError.

    Le maschere dei tipi linked codificano presenza, quindi la ripetizione di una riga non
    aumenta il numero di tipi distinti. I contatori dei due casi conservano invece il numero
    di occorrenze delle righe, utile nel confronto documentale."""
    path = raw / "app_store_labels.csv"
    with path.open(newline="", encoding="utf-8-sig") as file:
        fields = next(csv.reader(file))
    # Le due liste conservano l’ordine dell’intestazione, che definisce la posizione dei flag nel
    # record e nella maschera
    data = [key for key in fields if key.startswith("data_category_")]
    purposes = [key for key in fields if key.startswith("purpose_")]
    require(bool(data) and bool(purposes), "Tassonomia assente dai CSV.")
    # Il raccordo rilegge tutti gli ID interni ammessi, anche quelli dei duplicati non scelti come metadati
    source = {
        int(key): int(store) for key, store, country, flavor, timestamp in read_columns(
            raw / "apps.csv", "id", "app_id", "country_code", "app_flavor", "insert_timestamp"
        ) if country == "us" and flavor == "iosSoftware"
        and timestamp.startswith("2024-01-") and int(store) in apps
    }
    # Le maschere linked e dei tipi privacy partono da zero, mentre i Counter contano righe o
    # occorrenze
    linked = defaultdict(int)
    records = Counter()
    types = defaultdict(int)
    observed = Counter()
    case_flags = defaultdict(Counter)
    for source_id, *values in read_columns(path, "app_table_id", *LABEL_FIELDS, *data, *purposes):
        app_id = source.get(int(source_id))
        if app_id is None:
            continue
        records[app_id] += 1
        # La prima slice contiene soltanto i flag di sezione, distinti dai tipi e dalle finalità
        kind = LABEL_PATTERNS.get(tuple(values[:len(LABEL_FIELDS)]), 0)
        # L’OR conserva tutte le sezioni valide incontrate, anche quando una sezione si ripete
        types[app_id] |= kind
        if kind == 2:
            # La seconda slice contiene i flag categoria e viene valutata solo nelle righe Data Linked
            # to You
            bits = values[len(LABEL_FIELDS):len(LABEL_FIELDS) + len(data)]
            require(set(bits) <= {"0", "1"}, f"Codifica dei tipi collegati non binaria per {app_id}.")
            if "1" not in bits:
                observed["linked_rows_without_type"] += 1
            # Invertire il vettore fa corrispondere la colonna i a 1 << i, perché la cifra a destra è
            # il bit meno significativo
            linked[app_id] |= int("".join(reversed(bits)), 2)
            observed["valid_linked_rows"] += 1
        if app_id in CASES:
            # Per i casi, zip riaccoppia ciascun nome di colonna al valore, mantenendo categorie e
            # finalità distinguibili
            flags = values[len(LABEL_FIELDS):]
            require(set(flags) <= {"0", "1"}, f"Codifica non binaria per il caso {app_id}.")
            for key, value in zip([*data, *purposes], flags):
                if value == "1":
                    case_flags[app_id][kind, key] += 1

    # La verifica confronta tutte le app nel perimetro con il conteggio consolidato, comprese quelle
    # senza righe
    for app_id, (_, row) in apps.items():
        require(records[app_id] == row["label_rows"], f"Righe etichetta divergenti per {app_id}.")
        if row["label_status"] == "analyzable":
            require(bool(types[app_id] & 1) == row["tracking_declared"]
                    and (types[app_id] == 8) == row["data_not_collected"],
                    f"Esito etichetta divergente per {app_id}.")
    require(observed["linked_rows_without_type"] == 0,
            "Almeno una riga di dati collegati non indica il tipo. Ridefinire il denominatore.")
    return data, purposes, linked, case_flags, observed


def aggregate(apps, linked):
    """Conta app e profili per genere o combinazione esatta. Riceve le app e le maschere linked.
    Restituisce due dizionari con chiave (regola, codice o tupla di codici). Il primo contiene
    conteggi per stato, il secondo frequenze per maschera limitate alle app analizzabili. Il
    profilo zero rappresenta un insieme linked vuoto.

    Una combinazione è definita soltanto sui quattro codici target. In una coorte inclusiva
    ogni ID contribuisce una volta per genere associato, mentre la chiave di combinazione
    esatta conta l'ID una volta sola nell'unione."""
    groups = defaultdict(Counter)
    profiles = defaultdict(Counter)
    for app_id, (combo, row) in apps.items():
        exclusive = len(combo) == 1
        # Una sola chiave esatta per app e due chiavi per ciascun suo genere: inclusiva più esclusiva
        # oppure aggiunta
        keys = [("exact", combo)]
        for code in combo:
            keys.extend([("inclusive", code), ("exclusive" if exclusive else "added", code)])
        status = row["label_status"]
        analyzable = status == "analyzable"
        for key in keys:
            count = groups[key]
            count["total"] += 1
            # Sommare un booleano aggiunge 1 solo quando la relativa condizione vale
            count["available"] += row["label_rows"] > 0
            count["analyzable"] += analyzable
            count["unobserved"] += status == "unobserved"
            count["ambiguous"] += not analyzable and status != "unobserved"
            count["data_not_collected"] += row["data_not_collected"] == 1
            count["tracking"] += row["tracking_declared"] == 1
            # Il profilo zero è definito sulle label analizzabili, gli esiti ignoti restano fuori dai
            # profili
            if analyzable:
                profiles[key][linked.get(app_id, 0)] += 1
    return groups, profiles


def metrics(count):
    """Trasforma il Counter di un gruppo in un dizionario con conteggi e indicatori.
    Verifica le partizioni delle label e l’esclusione reciproca fra tracking e mancata
    raccolta esplicita. Usa total come base dei bounds e analyzable come base del
    tracking condizionato. Restituisce None per le singole percentuali con base nulla.
    Un’incoerenza causa ValueError."""
    total, valid, positive = (count[key] for key in ("total", "analyzable", "tracking"))
    require(total == count["available"] + count["unobserved"]
            and count["available"] == valid + count["ambiguous"]
            and positive + count["data_not_collected"] <= valid, "Conteggi etichetta incoerenti.")
    # U = N − A comprende gli esiti ignoti, che entrano solo nello scenario massimo compatibile
    return dict(total=total, **{key: count[key] for key in SCHEMA},
                unknown_tracking=total-valid,
                availability_pct=pct(count["available"], total),
                analyzable_pct=pct(valid, total),
                tracking_conditional_pct=pct(positive, valid),
                tracking_documented_min_pct=pct(positive, total),
                tracking_compatible_max_pct=pct(positive + total - valid, total))


def validate_baseline(groups, baseline):
    """Confronta le coorti ricostruite e le impronte del rilascio con il dizionario del
    JSON di preparazione. Il nome membership nel JSON corrisponde a inclusive qui.
    Controlla la partizione inclusive = exclusive + added per tutti gli stati.
    Restituisce None e interrompe l’analisi con ValueError se le verifiche falliscono."""
    require(baseline["revision"] == REVISION and baseline["sha256"] == FILES,
            "La verifica JSON della fase 1 non coincide con la revisione fissata.")
    # Confronto per genere con gli stessi conteggi, anche se la seconda regola ha nome diverso
    for rule in ("exclusive", "membership"):
        for earlier in baseline["comparison"][rule]:
            key = ("inclusive" if rule == "membership" else rule, earlier["genre_code"])
            actual = metrics(groups[key])
            require(all(actual[k] == earlier[k] for k in ("total", *SCHEMA)),
                    f"Conteggi della fase 1 divergenti per {key}.")
    # La partizione entro un genere deve ricomporre ogni contatore, non soltanto il totale
    for code in ORDER:
        for field in ("total", *SCHEMA):
            require(groups["inclusive", code][field] == groups["exclusive", code][field]
                    + groups["added", code][field], f"Partizione incoerente per {GENRES[code]}.")


def change(right, left):
    """Calcola la differenza destra meno sinistra fra due percentuali, in punti percentuali
    con sette decimali. Restituisce None quando uno degli estremi è indefinito."""
    return round(right - left, 7) if right is not None and left is not None else None


def case_snapshot(baseline, apps, case_flags, data, purposes):
    """Costruisce la lista dei due casi dall’identità nel JSON di preparazione e dai
    contatori delle righe label originali. Riceve baseline, dizionario app, contatori
    per app e coppia (tipo, campo), colonne dei tipi e delle finalità. Verifica ID
    interno e unicità del raccordo. Restituisce metadati, mappa policy e conteggi
    positivi per sezione, senza leggere il testo delle informative."""
    # Il JSON di preparazione fissa l’identità e il raccordo; apps verifica il record rappresentativo
    # Ogni elemento della lista in uscita separa metadati app, riferimento policy e conteggi della label
    cases = []
    for case in baseline["policy_mapping"]:
        app_id = case["app"]["app_id"]
        _, app = apps[app_id]
        require(app["app_table_id"] == case["app"]["app_table_id"],
                f"ID interno del caso divergente per {app_id}.")
        require(len(case["mapping_rows"]) == 1 and case["mapping_rows"][0]["url_matches_metadata"],
                f"Raccordo univoco assente per {app_id}.")
        # La comprehension mantiene solo campi con almeno una riga positiva e conserva il conteggio
        # per campo
        # Le chiavi (tipo, campo) distinguono la stessa categoria in due sezioni della medesima label
        # I valori dei dizionari annidati sono conteggi di righe; la presenza della chiave indica un tipo distinto
        case = {
            "app": case["app"], "case": case["case"], "policy": case["mapping_rows"][0],
            "label_types": [{
                "type": title,
                "data_categories": {key.removeprefix("data_category_"): case_flags[app_id][kind, key]
                                    for key in data if case_flags[app_id][kind, key]},
                "purposes": {key.removeprefix("purpose_"): case_flags[app_id][kind, key]
                             for key in purposes if case_flags[app_id][kind, key]},
            } for kind, title in LABEL_TYPES.items()],
        }
        cases.append(case)
    return cases


def export_streaming(out, snapshots, path):
    """Combina la lista dei casi con il file JSON di evidenze documentali indicate da path.
    Verifica insieme degli ID e indice della policy. Le descrizioni documentali sono
    copiate, mentre il testo sintetico sulla label è derivato dai tipi osservati. Scrive
    streaming_comparison.csv e restituisce None. Errori di schema o di I/O interrompono
    l’export."""
    # Il JSON contiene letture umane e metadati già predisposti, indicizzati per ID Store come stringa
    # Il lettore verifica ID e indice ma non apre pagine, interpreta testo o ricontrolla gli hash documentali
    evidence = json.loads(path.read_text(encoding="utf-8"))
    require(evidence.keys() == {str(app_id) for app_id in CASES}, "Casi documentali inattesi.")
    rows = []
    for snapshot in snapshots:
        app, policy = snapshot["app"], snapshot["policy"]
        details = evidence[str(app["app_id"])]
        require(details["policy_index"] == policy["privacy_policy_index"],
                f"Indice documentale divergente per {app['app_name']}.")
        # Qui servono le chiavi dei dizionari, poiché il testo riassume i tipi distinti e non le
        # frequenze delle righe
        categories = {entry["type"]: list(entry["data_categories"])
                      for entry in snapshot["label_types"]}
        # I tre elenchi hanno categorie deduplicate; il CSV restituisce le chiavi nell’ordine dei campi sorgente
        # La presenza di una categoria tracking e il flag della sezione coincidono nei due casi osservati
        tracking = categories["Data Used to Track You"]
        linked = categories["Data Linked to You"]
        not_linked = categories["Data Not Linked to You"]
        figure_label = (f"Tracking: {', '.join(tag.replace('_', ' ').title() for tag in tracking)}."
                        if tracking else "No tracking section in the label.")
        figure_label += f" {len(linked)} linked types."
        # L’espansione di details copia le valutazioni e i metadati documentali nella riga senza
        # ricalcolarli
        rows.append(dict(app_name=snapshot["case"], app_store_id=app["app_id"],
                         app_table_id=app["app_table_id"], app_store_url=app["app_url"],
                         snapshot_timestamp=app["insert_timestamp"], label_rows=app["label_rows"],
                         tracking_declared=app["tracking_declared"], linked_types=" | ".join(linked),
                         tracking_types=" | ".join(tracking), nonlinked_types=" | ".join(not_linked),
                         associated_policy_url=policy["privacy_policy_url"],
                         figure_label=figure_label, **details))
    # Le liste vuote diventano stringhe vuote e i None documentali diventano celle vuote nel CSV
    # La riga mantiene distinti i campi derivati dalle label e le annotazioni copiate fuori dalla pipeline numerica
    write_csv(out, "streaming_comparison", rows)


def export(out, db, apps, groups, profiles, data, purposes, case_flags, observed, baseline, evidence):
    """Genera i dieci risultati nella directory out già creata. Usa db per la distribuzione
    completa delle appartenenze, apps per gli ID unici, groups e profiles per tassi e
    combinazioni, data e purposes per le tassonomie e case_flags e observed per l’audit.
    baseline offre controlli e raccordo, evidence fornisce i metadati documentali.
    Restituisce None. Scrive in sequenza dopo i controlli principali, con ulteriori
    verifiche prima dell’ultimo CSV."""
    # GROUP BY conta tutte le app iOS per numero di generi target, inclusa la classe zero fuori dalla
    # coorte
    population = {f"target_{row[0]}": row[1] for row in db.execute("""
        SELECT target_genre_count, COUNT(*) FROM apps GROUP BY target_genre_count
    """)}
    total = sum(population.values())
    require(len(apps) == total - population["target_0"], "Unione dei quattro generi incoerente.")
    cohorts = []
    sens = []
    linked_rows = []
    profile_rows = []
    # La coorte è la base condivisa di tassi e profili, con un denominatore A specifico per genere e regola
    for code in ORDER:
        genre = GENRES[code]
        # Ogni gruppo ha la propria base analizzabile, condivisa da tutte le frequenze di tipi e
        # profili
        for rule in RULES:
            key = (rule, code)
            summary = metrics(groups[key])
            cohorts.append(dict(genre=genre, rule=rule, **summary))
            denominator = summary["analyzable"]
            counts = profiles[key]
            require(sum(counts.values()) == denominator, f"Denominatore dei profili incoerente per {key}.")
            for i, field in enumerate(data):
                tag = field.removeprefix("data_category_")
                # Il test AND con una potenza di due seleziona i profili con quel bit, poi somma le
                # loro frequenze
                count = sum(count for mask, count in counts.items() if mask & (1 << i))
                linked_rows.append(dict(genre=genre, rule=rule, data_type=tag,
                                        data_type_name=TITLES.get(tag, tag.replace("_", " ").title()),
                                        declared=count, analyzable=denominator,
                                        linked_pct=pct(count, denominator)))
            # Ordine decrescente di frequenza con maschera crescente per risolvere i pari merito fra
            # profili
            for rank, (mask, count) in enumerate(sorted(counts.items(), key=lambda item: (-item[1], item[0])), 1):
                pattern = " + ".join(field.removeprefix("data_category_") for i, field in enumerate(data)
                                     if mask & (1 << i)) or "none_declared_linked"
                profile_rows.append(dict(genre=genre, rule=rule, rank=rank, profile=pattern,
                                         linked_type_count=mask.bit_count(), apps=count,
                                         analyzable=denominator, profile_pct=pct(count, denominator)))
        # Lo scarto mantiene come riferimento l’esclusiva e misura l’effetto descrittivo di ammettere anche le app condivise
        ex, inc = (metrics(groups[rule, code]) for rule in ("exclusive", "inclusive"))
        sens.append(dict(genre=genre, added=inc["total"]-ex["total"],
                         exclusive_analyzable=ex["analyzable"], inclusive_analyzable=inc["analyzable"],
                         exclusive_tracking_pct=ex["tracking_conditional_pct"],
                         inclusive_tracking_pct=inc["tracking_conditional_pct"],
                         tracking_delta_pp=change(inc["tracking_conditional_pct"], ex["tracking_conditional_pct"]),
                         coverage_delta_pp=change(inc["availability_pct"], ex["availability_pct"]),
                         documented_min_delta_pp=change(inc["tracking_documented_min_pct"],
                                                         ex["tracking_documented_min_pct"])))
    exact = []
    # Genera anche combinazioni vuote: quattro generi producono 15 sottoinsiemi non vuoti
    for size in range(1, len(ORDER)+1):
        for combo in combinations(ORDER, size):
            exact.append(dict(combination=" + ".join(GENRES[code] for code in combo),
                              membership_count=size, **metrics(groups["exact", combo])))
    require(sum(row["total"] for row in exact) == len(apps), "Combinazioni esatte non esaustive.")
    pairs = []
    for left, right in combinations(ORDER, 2):
        # Una coppia è presente anche in eventuali triple o quadruple: si sommano le loro celle esatte
        # disgiunte
        intersections = sum(count["total"] for (rule, members), count in groups.items()
                            if rule == "exact" and left in members and right in members)
        pairs.append(dict(first=GENRES[left], second=GENRES[right],
                          exact_two=groups["exact", (left, right)]["total"], intersection=intersections))
    reference = {frozenset(row["genres"]): row["shared_apps"] for row in baseline["audit"]["overlaps"]}
    require(all(row["intersection"] == reference[frozenset((row["first"], row["second"]))]
                for row in pairs), "Sovrapposizioni divergenti dalla fase 1.")
    # Le celle esatte che contengono Entertainment partizionano l’inclusiva e permettono di sommare contributi senza duplicati
    ent_code = ORDER[-1]
    ent = []
    ent_all = metrics(groups["inclusive", ent_code])
    ent_ref = metrics(groups["exclusive", ent_code])["tracking_conditional_pct"]
    for combo_size in range(1, len(ORDER)+1):
        for combo in combinations(ORDER, combo_size):
            if ent_code in combo and groups["exact", combo]["total"]:
                row = metrics(groups["exact", combo])
                # Il peso usa solo le label analizzabili, come il tasso inclusivo da ricostruire
                weight = pct(row["analyzable"], ent_all["analyzable"])
                rate = row["tracking_conditional_pct"]
                # Il peso percentuale diviso per 100 moltiplica uno scarto in punti percentuali
                contribution = weight * (rate - ent_ref) / 100 if rate is not None and weight else 0
                ent.append(dict(combination=" + ".join(GENRES[code] for code in combo),
                                weight_in_inclusive_analyzable_pct=weight,
                                contribution_vs_exclusive_pp=round(contribution, 7), **row))
    # La tolleranza qui assorbe gli arrotondamenti delle percentuali e dei contributi esportati
    require(abs(sum(row["contribution_vs_exclusive_pp"] for row in ent)
                - (ent_all["tracking_conditional_pct"] - ent_ref)) < 0.00001,
            "La scomposizione Entertainment non ricostruisce il cambiamento.")
    # Indice a tre chiavi per ritrovare percentuali senza scandire nuovamente tutte le righe
    indexed = {(x["genre"], x["rule"], x["data_type"]): x for x in linked_rows}
    def rank_for(rule, tag, genre):
        """Restituisce uno più il numero di generi con percentuale strettamente maggiore
        nella stessa regola e per lo stesso tipo. Usa indexed dalla funzione esterna,
        assegna lo stesso rango ai pari merito e restituisce None per un valore
        indefinito."""
        value = indexed[genre, rule, tag]["linked_pct"]
        higher = [indexed[other, rule, tag]["linked_pct"] for other in GENRES.values()]
        return 1 + sum(other is not None and other > value for other in higher) if value is not None else None
    linked_delta = []
    # Confronta lo stesso tipo e genere dopo il cambio di regola, usando la base A propria di ciascuna coorte
    for code in ORDER:
        genre = GENRES[code]
        for field in data:
            tag = field.removeprefix("data_category_")
            ex, inc = (indexed[genre, rule, tag] for rule in ("exclusive", "inclusive"))
            linked_delta.append(dict(genre=genre, data_type=tag, exclusive_pct=ex["linked_pct"],
                                     inclusive_pct=inc["linked_pct"],
                                     delta_pp=change(inc["linked_pct"], ex["linked_pct"]),
                                     exclusive_genre_rank=rank_for("exclusive", tag, genre),
                                     inclusive_genre_rank=rank_for("inclusive", tag, genre)))

    # I CSV condividono chiavi e conteggi, ma sono serializzati separatamente per usare la tabella adatta a ogni confronto
    for name, contents in {
        "cohorts": cohorts, "exact_combinations": exact, "pairwise_overlaps": pairs,
        "tracking_sensitivity": sens, "entertainment_breakdown": ent,
        "linked_data": linked_rows, "linked_sensitivity": linked_delta, "linked_profiles": profile_rows,
    }.items():
        write_csv(out, name, contents)
    payload = dict(source_revision=REVISION, source_sha256=FILES, population=population,
                   unique_ios_apps=total, unique_target_apps=len(apps),
                   inclusive_memberships=sum(row["total"] for row in cohorts if row["rule"] == "inclusive"),
                   linked_tally={"valid_linked_rows": observed["valid_linked_rows"],
                                 "linked_rows_without_type": observed["linked_rows_without_type"]},
                   data_type_count=len(data), phase1_counts_match=True,
                   streaming_snapshot=case_snapshot(baseline, apps, case_flags, data, purposes))
    (out / "audit.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                                  encoding="utf-8")
    export_streaming(out, payload["streaming_snapshot"], evidence)


def main():
    """Interpreta le opzioni CLI, verifica i CSV senza download, apre SQLite in sola
    lettura e legge il JSON di preparazione. Un percorso esplicito per database o
    baseline prevale su --phase1. Calcola e controlla i gruppi, crea la destinazione e
    invoca export. Restituisce None, stampa la destinazione a completamento e propaga
    gli errori."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--phase1", type=Path, help="directory legacy con database e JSON insieme")
    parser.add_argument("--database", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("results/phase2"))
    parser.add_argument("--streaming-evidence", type=Path, default=Path("docs/streaming_evidence.json"))
    args = parser.parse_args()
    verify_inputs(args.input_dir, download=False)
    # --phase1 indica la disposizione legacy con entrambi gli input nella stessa directory
    baseline_dir = args.phase1 or Path("results/phase1")
    database_dir = args.phase1 or Path("data/processed")
    baseline_path = args.baseline or baseline_dir / "verifica_privacy.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    db_path = (args.database or database_dir / "base_privacy.sqlite").resolve()
    # mode=ro impedisce scritture sulla base e closing chiude la connessione anche in caso di errore
    with closing(sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        apps = cohort_apps(db)
        data, purposes, linked, case_flags, observed = snapshot_labels(args.input_dir, apps)
        groups, profiles = aggregate(apps, linked)
        validate_baseline(groups, baseline)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        export(args.output_dir, db, apps, groups, profiles, data, purposes, case_flags, observed,
               baseline, args.streaming_evidence)
    print(f"Analisi di fase 2 salvate in {args.output_dir}")


if __name__ == "__main__":
    main()
