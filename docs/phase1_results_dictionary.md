# Dictionary for verifica_privacy.json

The [preparation script](../src/verifica_base_privacy.py) generates `results/phase1/verifica_privacy.json` alongside the [SQLite database](database_schema.md). The summary records provenance, the snapshot audit, genre and label ingest, two cohort baselines and the policy links of two cases. It is a structured baseline for downstream consistency checks. The values describe the pinned release and its selected cohort.

Types below are JSON types. A count is a non-negative integer. IDs and codes are integers used as identifiers. The four valid flag patterns described below use strings because the leading zeroes matter. Percentages use 0–100, and SQL NULL or an undefined percentage becomes JSON `null`.

## Top level

| Field | Type | Origin and use |
|---|---|---|
| `revision` | String | Exact 40-character source revision from `REVISION`. Identifies the release shared with the analysis |
| `sha256` | Object, filename → string | Expected 64-digit hexadecimal SHA-256 digests, keyed by `apps.csv`, `app_genre.csv`, `app_store_labels.csv`, `app-to-policy.csv`. The loader accepts inputs after comparing their actual bytes to these values. See [input provenance](../data/README.md) |
| `audit` | Object | Preserves population accounting and cross-checks from `audit_database()`. Fields below |
| `genres` | Object | Source-row accounting from `load_genres()`. Counts in rows, except for distinct app–genre pairs |
| `labels` | Object | Source-row accounting from `load_labels()`. App outcomes are reported separately in `audit.label_status_distribution` |
| `comparison` | Object | `exclusive` and `membership` each contain an array of cohort records. The downstream cohort export uses these for reconciliation and labels membership as inclusive |
| `policy_mapping` | Array of objects | Two illustrative cases from `policy_links()`. Used to reconcile case identity and the policy linkage |

## audit

| Object or array | Fields, types and units | Source, calculation and interpretation |
|---|---|---|
| `source_scope[]` | `country_code`, `app_flavor`, `month` are strings or null. `run_id` is an integer or null. `source_rows` is a row count. `first_timestamp`, `last_timestamp` are timestamp strings or null | Groups the **unfiltered** temporary `source_apps` by country, flavor, first seven timestamp characters and run ID. Timestamps are group min/max. Empty flavor is a source value distinct from null. This accounts for the 43 omitted records without treating run ID as a filter |
| `source_store_ids` | Integer, distinct Store IDs | `COUNT(DISTINCT app_id)` over all `source_apps`. This precedes iOS filtering and is not the final database size |
| `scope_app_ids_and_multiplicity[]` | `source_records` positive integer, records per app. `apps` integer, app count | Group permanent `apps` by `source_records`. The unweighted sum of `apps` gives 1,239,593, and weighting by records gives 1,239,599 admitted records |
| `chart_metadata` | `populated`, `zero` are counts of source records | In `scoped_source`, tests `chart_genre_code > 0` and `= 0` respectively. These are chart metadata counts. Other values would fall outside those predicates |
| `target_codes_in_chart_metadata[]` | `chart_genre_code` integer, `chart_genre_name` source text or null, `source_rows` count | Inner join of chart codes to selected genres. Groups by both metadata fields. Use to inspect chart metadata, not to infer the study membership |
| `target_membership_distribution[]` | `target_genre_count` integer 0–4, `apps` integer | Counts apps by number of unique selected genres. In this snapshot 0, 1 and 2 occur. Counts at 1 and 2 support the case for exclusive versus inclusive scope |
| `label_status_distribution[]` | `label_status` one of the four stored states, `apps` integer. `data_not_collected`, `tracking` counts or null | Groups permanent `apps` by state and sums the respective `flag = 1` conditions. If every flag in a group is NULL, SQL SUM returns NULL, as observed for `unobserved`. The recognized states are `analyzable`, `unobserved`, `conflicting_types` and `uninterpretable_rows` |
| `overlaps[]` | `genres` array of two selected genre names, `shared_apps` count of distinct app IDs | A self-join on app ID and two genre predicates. Pairwise overlap can include apps with additional selected genres. In this snapshot there are no higher-order overlaps, so these pair counts equal the exact pairs |

## genres and labels

| Field | Object | Type, origin and meaning |
|---|---|---|
| `total_rows` | Both | Integer, all logical CSV data rows read from that file |
| `matched_scope_rows` | Both | Integer, source rows whose internal ID maps to an admitted app. Different rows may map to the same app |
| `outside_scope_rows` | Both | Integer, source rows whose internal ID appears in raw `apps.csv` but not in the admitted crosswalk |
| `orphan_rows` | Both | Integer, source rows whose internal ID is absent from raw `apps.csv`. The three source-row categories partition `total_rows` |
| `unique_scope_pairs` | Genres | Integer, number of rows in consolidated `app_genres` including nonselected codes |
| `duplicate_scope_pairs` | Genres | Integer, `matched_scope_rows − unique_scope_pairs`. Counts surplus membership rows removed by the compound key |
| `invalid_rows_in_scope` | Labels | Integer, mapped label rows whose exact four-flag tuple is not recognized. It is a row count, distinct from the number of apps whose labels are ambiguous |
| `in_scope_patterns` | Labels | Object, concatenated literal flag strings → row count. The four valid keys are `1000` tracking, `0100` linked, `0010` not linked, `0001` Data Not Collected. Any unmatched tuple contributes to invalid-row accounting. The key concatenates the raw strings, so it is a compact audit rather than an injective encoding of arbitrary malformed input |

## comparison.exclusive[] and comparison.membership[]

An exclusive row counts stable IDs in one selected genre only. A membership row counts each stable ID once within the specified genre, even if also counted in another genre. Summing membership across genres yields app–genre memberships. The name `membership` maps to the downstream `inclusive` rule.

| Field | Type, denominator and interpretation |
|---|---|
| `genre_code`, `genre_name` | Integer and string from selected genres, returned in code order |
| `total` | Integer N, apps in the specified genre under the rule |
| `available` | Integer, apps with `label_rows > 0` |
| `analyzable` | Integer A, apps with `label_status = 'analyzable'` |
| `unobserved` | Integer, apps without observed label rows |
| `ambiguous` | Integer, observed apps whose label status is not analyzable |
| `data_not_collected` | Integer, apps with explicit Data Not Collected and an analyzable label |
| `tracking` | Integer T, apps with a positive declared tracking flag |
| `pct_available_of_total` | Number or null. `100 × available/N` |
| `pct_analyzable_of_total` | Number or null. `100 × A/N` |
| `pct_tracking_of_analyzable` | Number or null. `100 × T/A`, share among analyzable labels |
| `pct_tracking_of_total` | Number or null. `100 × T/N`, documented minimum among the full cohort. It treats an unknown outcome as a possible nonpositive for the lower bound without reclassifying the underlying app |

A null percentage means its denominator is zero. The procedure checks `total = available + unobserved`, `available = analyzable + ambiguous` and `tracking + data_not_collected ≤ analyzable`. This JSON does not contain a compatible upper bound. The downstream analysis derives it from `T + N − A`.

## policy_mapping[]

| Field or structure | Type, origin and interpretation |
|---|---|
| `case` | String, display name from the two fixed case IDs |
| `app` | Object copied from `apps`. It contains all 15 columns, with the names, types and meanings in the [apps schema](database_schema.md#apps--1239593-rows) |
| `genres[]` | Objects with integer `genre_code` from all consolidated memberships and `genre_name` from the selected-genre lookup as string or null. Null means no name in that lookup, not absence of a membership |
| `mapping_rows[].app_table_id` | Integer, internal record ID in `app-to-policy.csv` used for the crosswalk check |
| `mapping_rows[].app_store_id` | Integer, stable Store ID in that CSV. Must equal the crosswalk result |
| `mapping_rows[].privacy_policy_url` | String, URL field from the mapping row, preserved as read |
| `mapping_rows[].privacy_policy_index` | Integer archive index or null for an empty source field |
| `mapping_rows[].url_matches_metadata` | Boolean from exact string equality between mapped and representative URLs |

The mapping is evidence of association. A matching URL does not establish the date, geographic scope, relevance or text content of a policy. Those questions require document evidence beyond this JSON.
