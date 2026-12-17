# AppPrivacy SQLite schema

`data/processed/base_privacy.sqlite` stores a row per stable App Store ID in `apps`, a row per distinct app–genre membership in `app_genres` and the four selected genre codes in `target_genres`. This schema was read from the database, including its declared constraints and indexes. [Preparation source](../src/verifica_base_privacy.py) · [JSON output dictionary](phase1_results_dictionary.md).

```mermaid
erDiagram
  APPS ||--o{ APP_GENRES : "foreign key app_id"
  APPS {
    int app_id PK
    int app_table_id UK
    text label_status
    int target_genre_count
  }
  APP_GENRES {
    int app_id PK, FK
    int genre_code PK
  }
  TARGET_GENRES {
    int genre_code PK
    text genre_name UK
  }
```

`app_genres.genre_code = target_genres.genre_code` is a logical match used to restrict queries to the four study genres. The schema declares no foreign key for that match. Membership codes outside the selected four are allowed. The diagram shows the enforced relationship and the table keys.

## apps · 1,239,593 rows

`load_apps()` creates and inserts the table. `load_genres()` fills selected-genre counts and `load_labels()` updates label status fields. The preparation script reads it for `summarize()`, `audit_database()` and `policy_links()`. Downstream code reads it for the analysis population, denominators and tracking flags.

| Column | Declared type and constraint | Meaning |
|---|---|---|
| `app_id` | INTEGER PRIMARY KEY | Stable Store ID. An INTEGER PRIMARY KEY in this rowid table is the rowid alias |
| `app_table_id` | INTEGER NOT NULL UNIQUE | Internal ID of the representative source record |
| `app_name` | TEXT, nullable | Display name from that record |
| `app_url` | TEXT, nullable | Store URL from that record |
| `insert_timestamp` | TEXT, nullable by schema | Capture timestamp from that record. Scope admission requires a timestamp passing the predicate |
| `chart_genre_code` | INTEGER, nullable | Chart metadata code, including 0 in the release |
| `chart_genre_name` | TEXT, nullable | Genre name in chart metadata |
| `privacy_policy_url` | TEXT, nullable | Policy URL in app metadata. It may be empty in the source |
| `source_records` | INTEGER NOT NULL | Number of admitted source records sharing the stable ID |
| `target_genre_count` | INTEGER NOT NULL DEFAULT 0 | Count of distinct memberships in the selected four genres |
| `label_rows` | INTEGER NOT NULL DEFAULT 0 | Number of mapped label rows, including invalid patterns |
| `invalid_label_rows` | INTEGER NOT NULL DEFAULT 0 | Number of mapped rows with unrecognized four-flag pattern |
| `label_status` | TEXT NOT NULL DEFAULT 'unobserved' | Convention used by the script: `unobserved`, `analyzable`, `conflicting_types`, `uninterpretable_rows` |
| `tracking_declared` | INTEGER, nullable | 1 or 0 for analyzable labels, NULL for an unknown result |
| `data_not_collected` | INTEGER, nullable | 1 for explicit Data Not Collected, 0 for other analyzable labels, NULL for an unknown result |

SQLite uses declared types as affinities in these non-STRICT tables. The status vocabulary and binary flag values are enforced by preparation logic and audited results. There are no SQL CHECK constraints for them. The implicit unique index `sqlite_autoindex_apps_1` supports the `app_table_id` uniqueness constraint. The table stores the representative record only. The crosswalk used to consolidate additional internal IDs exists during preparation.

## app_genres · 2,253,304 rows

`app_id` and `genre_code` are INTEGER and form the ordered composite primary key. Both are non-null in this `WITHOUT ROWID` table. `app_id` references `apps(app_id)`, with default `NO ACTION` on update and delete. The primary-key B-tree orders rows by app then genre. `app_genres_code(genre_code, app_id)` provides the reverse access order for lookups or joins starting with genre. `load_genres()` creates and fills the table. `summarize()`, `audit_database()`, `policy_links()` and downstream analysis queries read it.

## target_genres · 4 rows

`genre_code` is an INTEGER PRIMARY KEY and rowid alias. `genre_name` is TEXT UNIQUE and nullable by declaration. The four populated rows have non-null names. `sqlite_autoindex_target_genres_1` enforces name uniqueness. `load_genres()` inserts the four definitions. The selected-genre count uses an inner join, the cohort summary starts from these four rows, and the case lookup uses a left join so other membership codes are preserved with a null lookup name.

## Temporary objects

| Object | Kind and lifetime | Contents and use |
|---|---|---|
| `source_apps` | TEMP table attached to the build connection | Projection of 11 CSV metadata fields. Its `app_table_id` key is the source `id`. It includes all source records, supports audit groups and distinguishes known excluded IDs from orphan references |
| `scoped_source` | TEMP view over `source_apps` | Filtered U.S. iOS records in January 2024. The window queries and crosswalk read the same predicate |
| `target_counts` | TEMP table materialized from an aggregate query | One row for each app with at least one selected genre. Drives the UPDATE of `apps.target_genre_count` |
| `source_to_store` | Python dictionary | Admitted internal IDs mapped to stable IDs. This is in process memory, outside SQLite |

A table stores rows, a view stores a query and an index provides an access path that can also enforce uniqueness. TEMP SQLite objects are scoped to the connection. The permanent database does not contain those temporary tables or the view even though some audit queries use them during construction.

## Read-only inspection

Use a URI with `mode=ro`. Use `immutable=1` only for a frozen copy that cannot be changed by another process, because it allows SQLite to omit change detection. `PRAGMA query_only=ON` adds a connection-level guard for inspection. [SQLite URI modes](https://www.sqlite.org/uri.html).

```python
from pathlib import Path
import sqlite3

uri = Path("data/processed/base_privacy.sqlite").resolve().as_uri() + "?mode=ro"
with sqlite3.connect(uri, uri=True) as db:
    db.execute("PRAGMA query_only=ON")
    print(db.execute("PRAGMA table_info(apps)").fetchall())
    print(db.execute("PRAGMA foreign_key_list(app_genres)").fetchall())
    print(db.execute("PRAGMA index_list(app_genres)").fetchall())
```

To audit an isolated replay, compare the catalog definitions and all rows in primary-key order. Physical file bytes may depend on the SQLite build or layout even when logical data match. For example, a stable comparison orders `apps` by `app_id`, `app_genres` by `app_id, genre_code` and `target_genres` by `genre_code`.
