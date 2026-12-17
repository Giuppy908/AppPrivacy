"""Costruisce la distribuzione empirica dei tipi distinti Data Linked to You per app iOS. Usa
SQLite in sola lettura per coorti e stati e i CSV con revisione fissata per i singoli tipi.
Conta solo le label analizzabili nei bin, confronta esclusiva e inclusiva e riconcilia tutti
i bin con la fase 2 prima di scrivere due CSV e un audit JSON. Richiede almeno Python 3.10 per
int.bit_count() e i moduli locali di preparazione e analisi."""
import argparse
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from fractions import Fraction
from itertools import accumulate
from math import ceil
from pathlib import Path

from analizza_privacy_fase2 import cohort_apps, pct, require, snapshot_labels, write_csv
from verifica_base_privacy import GENRES, REVISION, verify_inputs

# Le app con un solo genere entrano in entrambe le analisi di quel genere, le condivise soltanto
# nell’inclusiva
RULES = ("exclusive", "inclusive")


def count_distribution(apps, linked, taxonomy_size):
    """Riceve app indicizzate per ID con coppie (tupla dei generi target, riga SQLite),
    maschere linked per ID e numero dei tipi. Restituisce due defaultdict di Counter
    indicizzati da (nome genere, regola): frequenze per numero di bit e conteggi per stato.
    Solleva ValueError per maschere fuori tassonomia o con tipi linked insieme a Data Not
    Collected in un’app analizzabile. Non scrive su disco."""
    # defaultdict(Counter) crea un contatore alla prima chiave assente
    # Un Counter restituisce zero quando si legge un conteggio ancora assente
    # I due indici condividono la chiave di coorte, ma i bin contano solo esiti interpretabili e
    # gli stati includono tutta la coorte
    buckets = defaultdict(Counter)
    statuses = defaultdict(Counter)
    for app_id, (genres, row) in apps.items():
        eligible = row["label_status"] == "analyzable"
        data_not_collected = row["data_not_collected"] == 1
        # L’assenza di voci linked fornisce una maschera zero, usata come osservazione soltanto
        # quando la label è analizzabile
        mask = linked.get(app_id, 0)
        if eligible:
            # Con 14 tipi, 1 << 14 è la prima maschera che richiede un bit fuori dai 14 consentiti
            require(0 <= mask < 1 << taxonomy_size, f"Tipo collegato fuori tassonomia per {app_id}.")
            require(not (data_not_collected and mask), f"Stati incompatibili per {app_id}.")
        for genre in genres:
            # L’iterabile condizionale determina in quali gruppi entra ciascun ID una sola volta
            # per genere
            for rule in RULES if len(genres) == 1 else ("inclusive",):
                key = GENRES[genre], rule
                statuses[key]["total"] += 1
                if eligible:
                    # bit_count conta i tipi distinti già uniti, quindi righe ripetute con gli
                    # stessi bit non aumentano k
                    buckets[key][mask.bit_count()] += 1
                    statuses[key]["data_not_collected"] += data_not_collected
                else:
                    # Gli stati ignoti contribuiscono al totale di coorte lasciando invariata la
                    # distribuzione condizionata
                    statuses[key][row["label_status"]] += 1
    return buckets, statuses


def summary_and_bins(genre, rule, count, status, taxonomy_size):
    """Riceve chiavi di gruppo, Counter delle frequenze, Counter degli stati e dimensione della
    tassonomia. Restituisce (dizionario di sintesi, lista di dizionari per soglia) con
    conteggi e percentuali condizionati ad A. Calcola i quantili empirici con il rango
    superiore esatto e la media ponderata dai bin. Richiede almeno una label analizzabile e
    stati coerenti. I Counter forniscono zero per i valori mancanti.

    La cumulata F(k) conta app con al massimo k tipi, cioè somma le frequenze da zero a k e
    divide per A. Il quartile è il primo k che raggiunge la soglia richiesta e non interpola
    valori fra due conteggi interi."""
    key = dict(genre=genre, rule=rule)
    # Ogni k intero indicizza il Counter anche se non ha osservazioni
    # si materializzano anche i bin vuoti, per conservare la stessa griglia di interi nelle due
    # regole
    freq = [count[k] for k in range(taxonomy_size + 1)]
    analyzed = sum(freq)
    require(analyzed > 0, f"Nessuna etichetta analizzabile per {genre}, {rule}.")
    # accumulate restituisce in ordine le somme parziali di freq
    # Ogni somma parziale include il valore k corrente, perché l’ECDF misura al massimo k
    cdf = list(accumulate(freq))
    # Fraction(1, 4), Fraction(1, 2) e Fraction(3, 4) rappresentano le soglie come rapporti esatti
    # enumerate fornisce coppie (k, cumulata) a partire da zero
    # Fraction e ceil calcolano il primo rango intero raggiungibile senza errore di
    # rappresentazione; next trova la prima soglia che lo include
    quartiles = [
        next(k for k, seen in enumerate(cdf) if seen >= ceil(analyzed * p))
        for p in (Fraction(1, 4), Fraction(1, 2), Fraction(3, 4))
    ]
    total = status["total"]
    dnc = status["data_not_collected"]
    require(total == analyzed + sum(v for k, v in status.items()
                                    if k not in {"total", "data_not_collected"}), "Stati incoerenti.")
    # DNC è un sottoinsieme del bin zero e deve restare distinguibile dagli altri zeri
    # analizzabili
    require(dnc <= freq[0], "Gli zeri non contengono tutti i Data Not Collected.")
    # Il numeratore della media è la somma dei k pesati per frequenza, equivalente a sommare la
    # variabile sulle singole app
    summary = dict(**key, total=total, analyzable=analyzed, unknown=total-analyzed,
                   unobserved=status["unobserved"], zero=freq[0], zero_pct=pct(freq[0], analyzed),
                   zero_data_not_collected=dnc, zero_other=freq[0]-dnc,
                   q1=quartiles[0], median=quartiles[1], q3=quartiles[2],
                   max_observed=max(count), mean=round(sum(k*v for k, v in enumerate(freq))/analyzed, 8))
    # Il segmento DNC entra soltanto a k=0 e usa la stessa base A della barra intera
    bins = [dict(**key, linked_type_count=k, apps=value, analyzable=analyzed,
                 pct=pct(value, analyzed), cumulative_apps=cdf[k], cumulative_pct=pct(cdf[k], analyzed),
                 zero_data_not_collected=dnc if k == 0 else 0,
                 zero_other=value-dnc if k == 0 else 0)
            for k, value in enumerate(freq)]
    return summary, bins


def validate_outputs(summary, distribution, phase2, taxonomy_size):
    """Controlla sintesi e lista dei bin contro i CSV di fase 2 in phase2. Verifica app
    totali, analizzabili, non osservate, DNC, esatte frequenze per k, somma delle
    occorrenze marginali e tassonomia. Restituisce None. Legge soltanto i CSV e propaga
    errori di validazione, parsing e I/O."""
    def read(name):
        """Carica il CSV identificato dallo stem nella directory di confronto. Restituisce una
        lista di dizionari con intestazioni come chiavi e celle testuali. Chiude il file al
        termine della lettura."""
        with (phase2 / f"{name}.csv").open(newline="", encoding="utf-8") as file:
            return list(csv.DictReader(file))

    cohorts = {(r["genre"], r["rule"]): r for r in read("cohorts")}
    profiles = Counter()
    marginal = Counter()
    for r in read("linked_profiles"):
        # Si collassano profili con tipi diversi che hanno la stessa cardinalità
        profiles[r["genre"], r["rule"], int(r["linked_type_count"])] += int(r["apps"])
    for r in read("linked_data"):
        marginal[r["genre"], r["rule"]] += int(r["declared"])
    total_linked = Counter()
    for row in distribution:
        g, rule, k = (row["genre"], row["rule"], row["linked_type_count"])
        require(row["apps"] == profiles[g, rule, k], f"Discordanza con il profilo di {g}, {rule}, {k}.")
        # Ogni app con k tipi apporta k occorrenze: la somma deve coincidere con quella delle
        # colonne marginali
        total_linked[g, rule] += k * row["apps"]
    for row in summary:
        key = row["genre"], row["rule"]
        reference = cohorts[key]
        for field in ("total", "analyzable", "unobserved"):
            require(row[field] == int(reference[field]), f"Discordanza coorte {key}, {field}.")
        require(row["zero_data_not_collected"] == int(reference["data_not_collected"]),
                f"Discordanza Data Not Collected per {key}.")
        require(total_linked[key] == marginal[key], f"Discordanza con i tipi marginali per {key}.")
    require(taxonomy_size == 14, "La tassonomia non coincide con la revisione fissata.")


def main():
    """Legge --root per gli input e --output-dir per gli output. Verifica gli hash, apre il
    database in sola lettura e riusa l’estrazione delle coorti e delle maschere. Itera sui
    quattro generi e sulle due regole, confronta i risultati con le tabelle precedenti, poi
    scrive tutti gli output in sequenza. Restituisce None e propaga gli errori."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    root = args.root
    raw = root / "data/raw"
    # Specificare la destinazione durante un replay preserva gli output già pubblicati
    output = args.output_dir or root / "results/linked_distribution"
    verify_inputs(raw, download=False)
    uri = (root / "data/processed/base_privacy.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        apps = cohort_apps(db)
        # Da questa tupla servono solo colonne dei tipi e maschere per app, mentre l’estrazione
        # riconcilia comunque gli stati
        fields, _, linked, _, _ = snapshot_labels(raw, apps)
    buckets, statuses = count_distribution(apps, linked, len(fields))
    summary, distribution = [], []
    for genre in GENRES.values():
        for rule in RULES:
            key = (genre, rule)
            stats, bins = summary_and_bins(*key, buckets[key], statuses[key], len(fields))
            summary.append(stats)
            # extend aggiunge le singole righe nell’ordine dei k, con struttura piatta per il CSV
            distribution.extend(bins)
    # I confronti con le tabelle già validate avvengono prima della prima scrittura
    validate_outputs(summary, distribution, root / "results/phase2", len(fields))
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output, "summary", summary)
    write_csv(output, "distribution", distribution)
    audit = dict(revision=REVISION, taxonomy=[x.removeprefix("data_category_") for x in fields],
                 eligible_state="analyzable", quartile_method="smallest count with empirical CDF >= p",
                 checks=["raw hashes", "cohort counts", "profile bins", "sum of linked marginals"])
    (output / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
