# Data preparation for AppPrivacy

The AppPrivacy database provides a reproducible population for studying developer disclosures in the U.S. iOS App Store. It consolidates app metadata, genre membership and privacy label status from a pinned January 2024 snapshot. One row in the main table represents one App Store app. The source CSVs remain available for analyses that require individual linked data categories or purposes. [Origin, input digests and acquisition](../data/README.md) · [Preparation source](../src/verifica_base_privacy.py).

## Inputs and identifiers

| File | Role | Identifier used by the preparation script |
|---|---|---|
| `apps.csv` | Internal records with app metadata, country, platform and capture timestamps | `id` is the internal record identifier, while `app_id` is the stable App Store identifier within the project |
| `app_genre.csv` | Genre memberships | `app_table_id` refers to `apps.csv.id` |
| `app_store_labels.csv` | Rows of privacy declarations | `app_table_id` refers to `apps.csv.id`. This stage reads the four privacy-type flags |
| `app-to-policy.csv` | Association to a policy URL and archive entry | `app_table_id` is checked against the stored crosswalk to `app_store_id` for two illustrative cases |

The script verifies the SHA-256 digest of each required file against the expected bytes for the pinned Hugging Face revision. A match establishes input identity for the run. Whether the content accurately describes an app is a separate question. With `--download`, a missing file is downloaded into a temporary directory, checked and moved to its final input path. An incorrect existing input causes an error. For an offline replay, omit `--download` and use the previously verified files. The CSV parser projects columns by header name, accepts quoted fields and embedded newlines, and checks each logical record has the expected number of fields. [Pinned revision and checksums](../data/README.md).

## Scope and application consolidation

The SQL predicate is `country_code = 'us'`, `app_flavor = 'iosSoftware'` and `insert_timestamp >= '2024-01-01' AND insert_timestamp < '2024-02-01'`. Timestamps use the sortable text representation in the release. The observed dates in the admitted records span January 11–13. The predicate covers the full calendar month, and the script records `run_id` in the audit without using it as a filter.

| Step | Unit | Count |
|---|---|---:|
| Original `apps.csv` | Internal records | 1,239,642 |
| Omitted because the platform field is empty | Internal records | 43 |
| Admitted U.S. iOS records | Internal records | 1,239,599 |
| Admitted apps with one source record | App Store IDs | 1,239,587 |
| Admitted apps with two source records | App Store IDs | 6 |
| Consolidated SQLite apps | App Store IDs | 1,239,593 |

The timestamp and then the internal ID are sorted descending within each `app_id`. The top row supplies display metadata. The window count stores the number of admitted records behind that app. All admitted internal IDs are retained in a transient crosswalk for the membership and label joins. This preserves relevant observations attached to a nonrepresentative record.

## Genre membership and cohorts

The project selects Games (6014), Social Networking (6005), Health & Fitness (6013) and Entertainment (6016). The membership file supplies the list of genres. `chart_genre_code` is a separate metadata field that is often zero in this snapshot. Each distinct `(app_id, genre_code)` is inserted once. The database retains genres outside the selection and counts only matches to `target_genres` in `target_genre_count`.

An exclusive app has exactly one selected genre. In the inclusive comparison, called `membership` in the baseline JSON, an app counts once in each applicable selected genre. An app with a selected genre and other genres outside the project can still be exclusive. The released database contains 346,140 apps with one selected genre and 66,673 with two. The union contains 412,813 distinct apps, and 146,070 of the exclusive apps have analyzable labels.

## Privacy label state

The four flag positions are tracking, linked, not linked and Data Not Collected, in that order. A recognized row has exactly one flag `1` and three exact `0` strings. The implementation converts the four valid patterns to bits 1, 2, 4 and 8. Bitwise OR combines types across an app's rows. Repeating a type changes the row count but leaves its presence flag unchanged.

| Observations for an app | Stored status | Tracking flag | Data Not Collected flag |
|---|---|---|---|
| No assigned label rows | `unobserved` | NULL | NULL |
| Valid Data Not Collected type plus any valid type 1, 2 or 4, even if an invalid row is also present | `conflicting_types` | NULL | NULL |
| At least one invalid pattern and no valid-type conflict | `uninterpretable_rows` | NULL | NULL |
| Observed, every pattern valid and no conflict | `analyzable` | 1 if tracking bit is present, otherwise 0 | 1 if the aggregate contains only bit 8, otherwise 0 |

Available means at least one row is present. The summary uses `ambiguous` for the two observed statuses that fail analysis. In an analyzable label, a tracking flag of zero describes the absence of that declaration. Data Not Collected is an explicit declaration. Neither supplies independent observation of app behavior. This stage stores aggregate states and leaves the per-type content and purposes in the original labels CSV.

## Policy associations

The script records associations for Prime Video and Disney+ using both identifiers. It checks consistency against the crosswalk and records whether the associated URL equals the metadata URL exactly. `privacy_policy_index` identifies an entry in the source policy archive. The operation reads the mapping CSV, with no request to a policy URL and no assessment of document scope or content. Cases are illustrative.

## Outputs and safe replay

`base_privacy.sqlite` contains the three permanent tables documented in the [schema](database_schema.md). `verifica_privacy.json` contains the input digests, population audit, source-row accounting, comparator baselines and case mappings. Later analyses use SQLite in read-only mode and reconstruct selected detailed label features from the original CSVs when needed. [JSON dictionary](phase1_results_dictionary.md) · [Analysis context](methodology_phase2.md).

From the repository root, use Python 3.11+ with SQLite features for window functions, aggregate `FILTER` and `UPDATE FROM`. The script uses the Python standard library. Choose an isolated work directory and pass explicit output paths to avoid replacing the reference files.

```sh
WORK_DIR="$(mktemp -d)"
python3 -B src/verifica_base_privacy.py \
  --input-dir data/raw \
  --output-dir "$WORK_DIR/db" \
  --summary-dir "$WORK_DIR/summary"
```

The program opens the existing CSVs for reading when download is disabled. SQLite builds the new database in staging. The program validates summary arithmetic, runs `integrity_check` and `foreign_key_check`, commits remaining writes and writes the staged JSON. It then replaces the database and JSON paths individually. A failure between the replacements can leave outputs from different runs. There is no shared transaction for the two published paths. The documentation-only review compares both outputs against the official baseline without replacing either.
