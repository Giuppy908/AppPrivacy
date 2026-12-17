#!/usr/bin/env python3
"""Prepara una base SQLite riproducibile per confrontare le dichiarazioni App Store.

L'unità dell'analisi è l'applicazione, identificata dal campo stabile `app_id`.
Il campo interno `id` di apps.csv, chiamato `app_table_id` nei file collegati,
identifica invece un record della raccolta. La base seleziona i record statunitensi
iOS di gennaio 2024, sceglie una riga di metadati per app e mantiene il raccordo
di tutti gli ID interni ammessi. In questo modo generi e dichiarazioni dei record
secondari contribuiscono alla stessa app, senza moltiplicarne il conteggio.

I quattro CSV sono conservati come fonte verificabile. SQLite materializza una
struttura riusabile con app, appartenenze e stati delle etichette, per evitare di
ripetere consolidamento e filtri a ogni analisi. I dettagli dei tipi linked e
delle finalità restano nei CSV e vengono riletti quando servono. Lo script
produce base_privacy.sqlite e verifica_privacy.json, con conteggi, confronti
dei denominatori e raccordi documentali per due casi illustrativi.

Input richiesti: apps.csv, app_genre.csv, app_store_labels.csv e app-to-policy.csv
alla revisione REVISION e con gli SHA-256 registrati in FILES. Dipendenze:
Python 3.11 o successivo e la libreria standard, incluso sqlite3 con supporto
a funzioni finestra, FILTER e UPDATE FROM. Da una directory di lavoro separata,
passare --input-dir, --output-dir e --summary-dir per rendere espliciti i percorsi.
Con --download si recuperano dal rilascio fissato soltanto i file mancanti.

Le etichette descrivono dichiarazioni raccolte nel dataset. L'assenza di una
riga e una dichiarazione esplicita di mancata raccolta sono stati distinti.
Le classificazioni operano sui quattro flag di sezione, senza verifica
indipendente del comportamento delle app o del contenuto delle informative.
I due output sono verificati in staging prima di due sostituzioni distinte.
"""

# argparse legge la CLI, csv interpreta record delimitati anche su più linee
# hashlib verifica i byte, json serializza l’audit e sqlite3 gestisce i dati relazionali
# urllib.request e shutil scaricano e copiano a blocchi; TemporaryDirectory isola gli intermedi
# Counter accumula conteggi, closing chiude SQLite, combinations enumera coppie e itemgetter proietta colonne
import argparse
import csv
import hashlib
import json
import shutil
import sqlite3
import urllib.request
from collections import Counter
from contextlib import closing
from itertools import combinations
from operator import itemgetter
from pathlib import Path
from tempfile import TemporaryDirectory

# La revisione identifica una versione del rilascio e SOURCE ne compone gli URL specifici
# I quattro digest sono quelli dei file d’ingresso convalidati per questa revisione
REVISION = "8d07b6a42ad85939b6ae22e094c1b32058fdce55"
SOURCE = f"https://huggingface.co/datasets/masoodali/apple-app-store-labels-policies/resolve/{REVISION}/app_store"
FILES = {
    "apps.csv": "b84b59bd99fdcb902e0a345e29b11f2279f570e985e478b5b1da534bf1f7f0fe",
    "app_genre.csv": "264777bf6d240c607a8cc77872488a7fce990b3bb2d4b9c3c698e76c0bc00d26",
    "app_store_labels.csv": "f3b6ed5dba29c8f43fafa5280fba39a81e808d57ee9643d6c591f10a0b390e4a",
    "app-to-policy.csv": "95624b91546f331a34d0dc0716fbc196c83e903c8bf1fad7fb2e971b53a7f1ac",
}
# I codici vengono dal rilascio; la selezione con questi quattro generi è del progetto
# I due ID App Store identificano casi illustrativi, indipendentemente dal nome visualizzato
GENRES = {6014: "Games", 6005: "Social Networking", 6013: "Health & Fitness", 6016: "Entertainment"}
CASES = {545519333: "Prime Video", 1446075923: "Disney+"}
# La tupla segue LABEL_FIELDS e ogni valore riconosciuto è una singola potenza di due
# La rappresentazione consente di unire più tipi validi di una stessa app tramite OR bit a bit
LABEL_PATTERNS = {
    ("1", "0", "0", "0"): 1,  # Data Used to Track You
    ("0", "1", "0", "0"): 2,  # Data Linked to You
    ("0", "0", "1", "0"): 4,  # Data Not Linked to You
    ("0", "0", "0", "1"): 8,  # Data Not Collected
}
LABEL_FIELDS = ("privacy_type_track", "privacy_type_linked",
                "privacy_type_not_linked", "privacy_type_not_collected")


def sha256(path):
    """Calcola il digest SHA-256 esadecimale dei byte di un file.
    `path` è un Path leggibile. Restituisce una stringa di 64 cifre esadecimali,
    senza modificare il file. Errori di apertura e lettura risalgono al chiamante.
    Il digest identifica l'artefatto osservato, non verifica la verità dei dati.
    """
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def verify_inputs(directory, download):
    """Verifica i quattro file richiesti e, su richiesta, acquisisce quelli mancanti.
    `directory` è il Path degli input e `download` un booleano. Non restituisce
    dati. Può creare la directory e file nuovi soltanto in modalità download.
    Un file assente senza download o un digest divergente solleva ValueError.
    Errori I/O e di rete propagano. Un file esistente con hash inatteso rimane
    al suo posto. Le promozioni dei quattro file avvengono separatamente.
    """
    if download:
        directory.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = directory / name
        if not path.exists():
            if not download:
                raise ValueError(f"{path} assente. Indicare --input-dir oppure usare --download.")
            # Lo staging è nella directory degli input, così il nome finale appare dopo il confronto dei byte
            with TemporaryDirectory(dir=directory) as staging:
                temporary = Path(staging) / name
                print(f"Download di {name}", flush=True)
                with urllib.request.urlopen(f"{SOURCE}/{name}", timeout=60) as response:
                    with temporary.open("wb") as file:
                        shutil.copyfileobj(response, file, length=1024 * 1024)
                if sha256(temporary) != expected:
                    raise ValueError(f"SHA-256 inatteso per {name} scaricato.")
                temporary.replace(path)
        # Un file già presente viene verificato anche quando è abilitato il download
        elif sha256(path) != expected:
            raise ValueError(f"SHA-256 inatteso per {path}. Usare la revisione {REVISION}.")


def read_columns(path, *columns):
    """Genera, nell'ordine richiesto, i valori di un sottoinsieme di colonne CSV.
    `path` identifica il file e `columns` contiene i nomi attesi nell'intestazione.
    I valori restano stringhe. Con più colonne ogni elemento è una tupla, con una
    sola colonna itemgetter produce una stringa. Il file rimane aperto durante
    l'iterazione. Colonne assenti o righe di larghezza errata causano ValueError,
    con errori CSV e I/O propagati. Le righe quotate possono occupare più linee.
    """
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        # L’intestazione lega ciascuna proiezione al nome del campo anziché all’ordine del rilascio
        header = next(reader)
        select = itemgetter(*(header.index(name) for name in columns))
        for row in reader:
            # reader.line_num conta le linee fisiche già lette, anche dentro un campo multilinea
            if len(row) != len(header):
                raise ValueError(f"{path.name}, riga fisica {reader.line_num}: colonne inattese.")
            yield select(row)


def load_apps(db, directory):
    """Importa i metadati e materializza una riga rappresentativa per app ammessa.
    `db` è la connessione SQLite di staging e `directory` contiene apps.csv.
    Restituisce un dizionario int→int da tutti gli ID interni ammessi agli ID
    App Store. Crea source_apps, scoped_source e apps nella connessione. Presume
    una base nuova e timestamp testuali nel formato ordinabile del rilascio.
    L'ordinamento sceglie i metadati più recenti, poi l'ID interno maggiore.
    Gli errori CSV, I/O e SQL propagano.
    """
    # I metadati grezzi restano temporanei e l’ID di riga sorgente funge da chiave
    db.execute("""CREATE TEMP TABLE source_apps (
        app_table_id INTEGER PRIMARY KEY, app_id INTEGER NOT NULL,
        app_name TEXT, app_url TEXT, insert_timestamp TEXT, country_code TEXT,
        app_flavor TEXT, run_id INTEGER, chart_genre_code INTEGER,
        chart_genre_name TEXT, privacy_policy_url TEXT
    )""")
    columns = ("id", "app_id", "app_name", "app_url", "insert_timestamp", "country_code",
               "app_flavor", "run_id", "app_store_genre_code", "app_store_genre_name",
               "privacy_policy_url")
    db.executemany("INSERT INTO source_apps VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   read_columns(directory / "apps.csv", *columns))
    # Il predicato usa gennaio intero e il rilascio verificato contiene catture dall’11 al 13
    # Con il formato testuale della fonte l’ordinamento lessicografico segue la data e l’ora
    scope = """country_code = 'us' AND app_flavor = 'iosSoftware'
               AND insert_timestamp >= '2024-01-01' AND insert_timestamp < '2024-02-01'"""
    db.execute(f"""CREATE TEMP VIEW scoped_source AS SELECT * FROM source_apps WHERE {scope}""")
    # Le funzioni finestra contano i record per app e assegnano una priorità nella stessa partizione
    # L’ordinamento discendente risolve i pari timestamp con l’ID interno maggiore
    db.executescript("""
        CREATE TABLE apps (
            app_id INTEGER PRIMARY KEY, app_table_id INTEGER NOT NULL UNIQUE,
            app_name TEXT, app_url TEXT, insert_timestamp TEXT, chart_genre_code INTEGER,
            chart_genre_name TEXT, privacy_policy_url TEXT, source_records INTEGER NOT NULL,
            target_genre_count INTEGER NOT NULL DEFAULT 0,
            label_rows INTEGER NOT NULL DEFAULT 0, invalid_label_rows INTEGER NOT NULL DEFAULT 0,
            label_status TEXT NOT NULL DEFAULT 'unobserved',
            tracking_declared INTEGER, data_not_collected INTEGER
        );
        INSERT INTO apps (app_id, app_table_id, app_name, app_url, insert_timestamp,
                          chart_genre_code, chart_genre_name, privacy_policy_url, source_records)
        SELECT app_id, app_table_id, app_name, app_url, insert_timestamp,
               chart_genre_code, chart_genre_name, privacy_policy_url, source_records
        FROM (
            SELECT *, COUNT(*) OVER (PARTITION BY app_id) AS source_records,
                   ROW_NUMBER() OVER (PARTITION BY app_id
                                      ORDER BY insert_timestamp DESC, app_table_id DESC) AS priority
            FROM scoped_source
        ) WHERE priority = 1;
    """)
    # Il raccordo include anche i record non scelti come fonte dei metadati rappresentativi
    return dict(db.execute("SELECT app_table_id, app_id FROM scoped_source"))


def load_genres(db, directory, source_to_store):
    """Consolida le appartenenze ai generi sull'identificativo stabile dell'app.
    `db` usa le strutture create da load_apps, `directory` contiene app_genre.csv
    e `source_to_store` mappa gli ID interni ammessi. Restituisce un Counter con
    righe associate, escluse, orfane e coppie distinte o duplicate. Crea i due
    archivi di genere, l'indice e target_counts. Aggiorna target_genre_count in
    apps. Preserva tutti i generi associati e conta soltanto i quattro selezionati.
    Conversioni di ID non valide e errori I/O o SQL propagano.
    """
    # La chiave composta impedisce due occorrenze della stessa coppia ma lascia più generi per app
    # genre_code in app_genres può essere esterno ai quattro selezionati e non ha FK verso target_genres
    db.executescript("""
        CREATE TABLE target_genres (genre_code INTEGER PRIMARY KEY, genre_name TEXT UNIQUE);
        CREATE TABLE app_genres (
            app_id INTEGER REFERENCES apps(app_id), genre_code INTEGER,
            PRIMARY KEY (app_id, genre_code)
        ) WITHOUT ROWID;
    """)
    db.executemany("INSERT INTO target_genres VALUES (?,?)", GENRES.items())
    audit = Counter(total_rows=0, matched_scope_rows=0, outside_scope_rows=0)
    # Il set di tutti gli ID distingue un record noto ma escluso da un riferimento orfano
    all_source_ids = set(row[0] for row in db.execute("SELECT app_table_id FROM source_apps"))
    audit["orphan_rows"] = 0

    def memberships():
        """Genera coppie di ID stabili e codici per le sole righe associabili.
        Usa il CSV, la mappa e il set di ID della funzione esterna. Aggiorna audit
        mentre SQLite consuma il generatore. Le righe fuori scope e orfane sono
        contate ma non prodotte. ID o codici non convertibili causano ValueError.
        """
        for source_id, genre_code in read_columns(directory / "app_genre.csv",
                                                  "app_table_id", "genre_code"):
            audit["total_rows"] += 1
            source_id = int(source_id)
            app_id = source_to_store.get(source_id)
            if app_id is not None:
                audit["matched_scope_rows"] += 1
                yield app_id, int(genre_code)
            elif source_id in all_source_ids:
                audit["outside_scope_rows"] += 1
            else:
                audit["orphan_rows"] += 1

    # Le coppie conflittuali sulla chiave composta vengono ignorate, mentre gli ID sorgente sono già validati
    # L’indice parte dal genere e il join interno limita target_counts ai quattro generi selezionati
    # Con UPDATE FROM si aggiornano solo le app con almeno un genere selezionato
    db.executemany("INSERT OR IGNORE INTO app_genres VALUES (?,?)", memberships())
    db.executescript("""
        CREATE INDEX app_genres_code ON app_genres (genre_code, app_id);
        CREATE TEMP TABLE target_counts AS
            SELECT app_id, COUNT(*) AS n FROM app_genres JOIN target_genres USING (genre_code)
            GROUP BY app_id;
        UPDATE apps SET target_genre_count = target_counts.n
        FROM target_counts WHERE apps.app_id = target_counts.app_id;
    """)
    audit["unique_scope_pairs"] = db.execute("SELECT COUNT(*) FROM app_genres").fetchone()[0]
    audit["duplicate_scope_pairs"] = audit["matched_scope_rows"] - audit["unique_scope_pairs"]
    return audit


def load_labels(db, directory, source_to_store):
    """Classifica le etichette dopo avere unito le righe per app stabile.
    `db` è la base in costruzione, `directory` contiene app_store_labels.csv e
    `source_to_store` comprende gli ID interni ammessi. Restituisce un dizionario
    di conteggi di righe, con l'istogramma dei pattern in scope. Aggiorna i campi
    di stato e i flag in apps. Una riga contribuisce ai tipi solo se i quattro
    flag corrispondono a un pattern esatto. Le app senza righe restano ai valori
    di default. Errori di lettura, conversione di ID o esecuzione SQL propagano.
    """
    audit = Counter(total_rows=0, matched_scope_rows=0, outside_scope_rows=0,
                    orphan_rows=0, invalid_rows_in_scope=0)
    all_source_ids = set(row[0] for row in db.execute("SELECT app_table_id FROM source_apps"))
    label_by_app = {}
    patterns = Counter()
    for source_id, *flags in read_columns(directory / "app_store_labels.csv",
                                          "app_table_id", *LABEL_FIELDS):
        audit["total_rows"] += 1
        source_id = int(source_id)
        app_id = source_to_store.get(source_id)
        if app_id is None:
            audit["outside_scope_rows" if source_id in all_source_ids else "orphan_rows"] += 1
            continue
        audit["matched_scope_rows"] += 1
        # Il pattern conserva l’ordine dei quattro flag; zero è il sentinella di un tipo non riconosciuto
        patterns["".join(flags)] += 1
        label_type = LABEL_PATTERNS.get(tuple(flags), 0)
        # Le posizioni sono [numero righe, righe con tipo non riconosciuto, maschera dei tipi validi]
        # setdefault restituisce la lista già associata all’app o inserisce una nuova lista inizializzata a zero
        counts = label_by_app.setdefault(app_id, [0, 0, 0])
        # In un’addizione True vale 1 e False vale 0: la seconda posizione cresce solo se il tipo vale zero
        counts[0] += 1
        counts[1] += label_type == 0
        # |= sostituisce la maschera con l’OR dei bit: 0010 | 0001 = 0011 e 0011 | 0010 resta 0011
        counts[2] |= label_type
        audit["invalid_rows_in_scope"] += label_type == 0

    def app_outcomes():
        """Produce i valori dell'UPDATE per ogni app osservata in label_by_app.
        Restituisce un iteratore di tuple con conteggi, stato, flag e ID. Applica
        prima il conflitto tra Data Not Collected e altri tipi, poi il controllo
        sulle righe invalide. Nei due esiti ambigui usa None per entrambi i flag.
        Non scrive autonomamente nella connessione.
        """
        for app_id, (rows, invalid, types) in label_by_app.items():
            # Il bit 8 indica Data Not Collected e la maschera 7 seleziona uno o più degli altri tipi
            # Esempio: 1001 & 1000 = 1000 e 1001 & 0111 = 0001, quindi entrambe le condizioni sono vere
            # Il conflitto prevale anche se l’app ha inoltre una riga con flag non interpretabili
            if types & 8 and types & 7:
                yield rows, invalid, "conflicting_types", None, None, app_id
            elif invalid:
                yield rows, invalid, "uninterpretable_rows", None, None, app_id
            else:
                # bool(types & 1) verifica il bit tracking: 0011 & 0001 vale 1, 0010 & 0001 vale 0
                # int converte il booleano in 1 o 0; types == 8 confronta l’intera maschera con 1000
                yield rows, invalid, "analyzable", int(bool(types & 1)), int(types == 8), app_id

    # Le app mai osservate non entrano nell’UPDATE e conservano conteggi zero e flag SQL NULL
    db.executemany("""UPDATE apps SET label_rows = ?, invalid_label_rows = ?, label_status = ?,
                      tracking_declared = ?, data_not_collected = ? WHERE app_id = ?""",
                   app_outcomes())
    return {**audit, "in_scope_patterns": patterns}


def policy_links(db, directory, source_to_store):
    """Raccoglie i metadati del raccordo per i due casi illustrativi.
    `db` contiene app e generi consolidati, `directory` contiene app-to-policy.csv,
    `source_to_store` valida le coppie di ID. Restituisce una lista con i dizionari dei due
    casi. Ogni dizionario contiene nome, riga app, generi e righe di raccordo.
    Ogni elemento contiene case e app, genres e mapping_rows. Le ultime due chiavi
    sono liste, perché la stessa app può avere più generi o righe di raccordo.
    Il lookup dei nomi contiene solo i generi del progetto e lascierebbe NULL
    per un codice esterno. Il match URL confronta due stringhe della stessa
    release e non visita l’URL. Un indice vuoto viene convertito in None.
    Presume che i due casi siano presenti nella base. Una coppia incoerente o un
    indice non numerico solleva ValueError. Errori SQL e I/O propagano.
    """
    cases = {}
    for app_id, name in CASES.items():
        app = db.execute("SELECT * FROM apps WHERE app_id = ?", (app_id,)).fetchone()
        cases[app_id] = {"case": name, "app": dict(app), "genres": [], "mapping_rows": []}
        # Il LEFT JOIN conserva anche i codici di genere esterni alla tabella con i quattro nomi
        cases[app_id]["genres"] = [dict(row) for row in db.execute("""
            SELECT genre_code, genre_name FROM app_genres LEFT JOIN target_genres USING (genre_code)
            WHERE app_id = ? ORDER BY genre_code
        """, (app_id,))]
    # Due chiavi di selezione intercettano anche una discordanza fra il riferimento Store e quello interno
    # La mappa dei record ammessi è il riscontro dell’identità prima di accettare il riferimento documentale
    case_source_ids = {row["app"]["app_table_id"] for row in cases.values()}
    fields = ("app_table_id", "app_store_id", "privacy_policy_url", "privacy_policy_index")
    for record in read_columns(directory / "app-to-policy.csv", *fields):
        source_id, store_id, url, index = record
        source_id, store_id = int(source_id), int(store_id)
        # Il collegamento usa gli ID prima di confrontare le due stringhe URL, senza aprire i documenti
        if store_id in cases or source_id in case_source_ids:
            if store_id != source_to_store.get(source_id):
                raise ValueError(f"Identificativi incoerenti nel riferimento: {record}")
            match = dict(zip(fields, (source_id, store_id, url, int(index) if index else None)))
            # La stessa pagina può ospitare più versioni, quindi l’uguaglianza dell’URL non data il testo
            match["url_matches_metadata"] = url == cases[store_id]["app"]["privacy_policy_url"]
            cases[store_id]["mapping_rows"].append(match)
    return list(cases.values())


def summarize(db):
    """Calcola conteggi e percentuali per genere con due regole di appartenenza.
    `db` deve avere le tabelle consolidate e restituire righe sqlite3.Row.
    Restituisce liste di dizionari per exclusive e membership, ordinate per codice.
    Le percentuali sono 0–100 e valgono None se la rispettiva base è zero.
    La query è di lettura. Solleva ValueError se le identità fra stati non tornano.
    La chiave composta evita duplicati entro un genere, anche nella membership.
    """
    result = {}
    for rule in ("exclusive", "membership"):
        # Il LEFT JOIN mantiene il genere anche se il sottogruppo è vuoto; COUNT(app_id) non conta la riga NULL
        result[rule] = [dict(row) for row in db.execute("""
            SELECT genre_code, genre_name,
                   COUNT(app_id) AS total,
                   COUNT(app_id) FILTER (WHERE a.label_rows > 0) AS available,
                   COUNT(app_id) FILTER (WHERE a.label_status = 'analyzable') AS analyzable,
                   COUNT(app_id) FILTER (WHERE a.label_status = 'unobserved') AS unobserved,
                   COUNT(app_id) FILTER (WHERE a.label_rows > 0
                                        AND a.label_status != 'analyzable') AS ambiguous,
                   COUNT(app_id) FILTER (WHERE a.data_not_collected = 1) AS data_not_collected,
                   COUNT(app_id) FILTER (WHERE a.tracking_declared = 1) AS tracking
            FROM target_genres AS t
            LEFT JOIN (
                SELECT g.genre_code, a.* FROM app_genres AS g JOIN apps AS a USING (app_id)
                WHERE ? = 'membership' OR a.target_genre_count = 1
            ) AS a USING (genre_code)
            GROUP BY genre_code, genre_name
            ORDER BY genre_code
        """, (rule,))]
        # Queste identità distinguono presenza della label, interpretabilità e positività dichiarata
        for row in result[rule]:
            total, analyzable, tracking = (row[k] for k in ("total", "analyzable", "tracking"))
            if not (total == row["available"] + row["unobserved"]
                    and row["available"] == analyzable + row["ambiguous"]
                    and tracking + row["data_not_collected"] <= analyzable):
                raise ValueError(f"Conteggi incoerenti: {rule}, {row}")
            # I primi due tassi usano tutte le app, il tracking condizionato usa solo le analizzabili
            row["pct_available_of_total"] = 100 * row["available"] / total if total else None
            row["pct_analyzable_of_total"] = 100 * analyzable / total if total else None
            row["pct_tracking_of_analyzable"] = 100 * tracking / analyzable if analyzable else None
            row["pct_tracking_of_total"] = 100 * tracking / total if total else None
    return result


def audit_database(db):
    """Riassume perimetro, molteplicità, metadati, stati e sei coppie di generi.
    Legge `db` con sqlite3.Row e richiede anche source_apps e scoped_source ancora
    disponibili nella connessione di costruzione. Restituisce un dizionario
    serializzabile, con conteggi a unità diverse esplicitate dalle query.
    Non altera le tabelle. Errori SQL propagano. Le intersezioni sono inclusive
    rispetto ad altri possibili generi, mentre l'audit conta separatamente le
    app in ciascuna classe di molteplicità.
    """
    def rows(sql):
        """Esegue una SELECT di audit e restituisce tutte le righe come dizionari.
        Usa `db` dalla funzione esterna. `sql` è una stringa interna del programma.
        La conversione conserva i NULL come None ed eventuali errori SQL propagano.
        """
        return [dict(row) for row in db.execute(sql)]

    # La self-join abbina due appartenenze dello stesso ID; combinations evita coppie inverse o con se stesse
    pairs = []
    for left, right in combinations(GENRES, 2):
        count = db.execute("""
            SELECT COUNT(*) FROM app_genres l JOIN app_genres r USING (app_id)
            WHERE l.genre_code = ? AND r.genre_code = ?
        """, (left, right)).fetchone()[0]
        pairs.append({"genres": [GENRES[left], GENRES[right]], "shared_apps": count})

    # Gli inventari del sorgente usano righe grezze, quelli su apps usano ID stabili
    # SUM delle condizioni può dare NULL quando tutti i flag del gruppo sono NULL
    return {
        "source_scope": rows("""SELECT country_code, app_flavor, substr(insert_timestamp,1,7) AS month,
            run_id, COUNT(*) AS source_rows, MIN(insert_timestamp) AS first_timestamp,
            MAX(insert_timestamp) AS last_timestamp FROM source_apps GROUP BY 1,2,3,4"""),
        "source_store_ids": db.execute("SELECT COUNT(DISTINCT app_id) FROM source_apps").fetchone()[0],
        "scope_app_ids_and_multiplicity": rows("""
            SELECT source_records, COUNT(*) AS apps FROM apps GROUP BY source_records
        """),
        "chart_metadata": rows("""
            SELECT COUNT(*) FILTER (WHERE chart_genre_code > 0) AS populated,
                   COUNT(*) FILTER (WHERE chart_genre_code = 0) AS zero
            FROM scoped_source
        """)[0],
        "target_codes_in_chart_metadata": rows("""
            SELECT chart_genre_code, chart_genre_name, COUNT(*) AS source_rows
            FROM scoped_source JOIN target_genres ON genre_code = chart_genre_code GROUP BY 1,2
        """),
        "target_membership_distribution": rows("""
            SELECT target_genre_count, COUNT(*) AS apps FROM apps GROUP BY target_genre_count
        """),
        "label_status_distribution": rows("""
            SELECT label_status, COUNT(*) AS apps, SUM(data_not_collected = 1) AS data_not_collected,
                   SUM(tracking_declared = 1) AS tracking FROM apps GROUP BY label_status
        """),
        "overlaps": pairs,
    }


def main():
    """Interpreta la CLI e costruisce i due output in aree temporanee separate. Legge sys.argv
    tramite argparse. I default di input e output sono relativi alla directory corrente. Non
    restituisce dati. Verifica gli input prima di preparare le destinazioni, abilita le chiavi
    esterne, esegue il caricamento e controlla coerenza e integrità prima di promuovere i due
    file. Gli errori CLI causano SystemExit, le anomalie e gli errori I/O o SQL propagano. Le
    sostituzioni finali sono distinte e non offrono rollback di coppia.

    L'opzione --verify-only si ferma dopo il controllo delle quattro impronte; si può
    combinare con --download per acquisire soltanto gli input. Nel percorso completo
    integrity_check controlla la struttura SQLite e foreign_key_check verifica i riferimenti
    tra tabelle prima della sostituzione dei due file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("data/raw"),
                        help="cartella dei quattro CSV originali")
    parser.add_argument("--output-dir", type=Path,
                        help="cartella del database SQLite (predefinita: data/processed)")
    parser.add_argument("--summary-dir", type=Path,
                        help="cartella del JSON (predefinita: results/phase1, o --output-dir se indicata)")
    parser.add_argument("--download", action="store_true", help="scarica i CSV mancanti dalla revisione fissata")
    parser.add_argument("--verify-only", action="store_true", help="controlla gli input senza costruire SQLite")
    args = parser.parse_args()
    verify_inputs(args.input_dir, args.download)
    if args.verify_only:
        print(f"SHA-256 verificati per {len(FILES)} file della revisione {REVISION}")
        return
    output_dir = args.output_dir or Path("data/processed")
    summary_dir = args.summary_dir or args.output_dir or Path("results/phase1")
    for directory in (output_dir, summary_dir):
        directory.mkdir(parents=True, exist_ok=True)
    # Si produce il database in una posizione temporanea sullo stesso volume della destinazione
    with TemporaryDirectory(dir=output_dir) as staging, TemporaryDirectory(dir=summary_dir) as summary_staging:
        database = Path(staging) / "base_privacy.sqlite"
        summary = Path(summary_staging) / "verifica_privacy.json"
        with closing(sqlite3.connect(database)) as db:
            # sqlite3.Row rende accessibili i risultati anche per nome di colonna
            # foreign_keys attiva i vincoli sulla connessione; temp_store FILE consente staging SQLite su disco
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA temp_store = FILE")
            source_to_store = load_apps(db, args.input_dir)
            genre_audit = load_genres(db, args.input_dir, source_to_store)
            label_audit = load_labels(db, args.input_dir, source_to_store)
            result = {
                "revision": REVISION,
                "sha256": FILES,
                "audit": audit_database(db),
                "genres": genre_audit,
                "labels": label_audit,
                "comparison": summarize(db),
                "policy_mapping": policy_links(db, args.input_dir, source_to_store),
            }
            # integrity_check verifica la struttura del database; foreign_key_check copre i vincoli referenziali
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Database SQLite non integro.")
            if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("Appartenenza a un genere senza app corrispondente.")
            db.commit()
        # I due artefatti sono pronti prima della prima sostituzione, ma le due replace non sono un’operazione unica
        summary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        database.replace(output_dir / database.name)
        summary.replace(summary_dir / summary.name)
    print(f"Database in {output_dir}, riepilogo in {summary_dir}")


if __name__ == "__main__":
    main()
