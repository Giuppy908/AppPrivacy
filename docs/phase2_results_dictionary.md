# Scientific results dictionary

All files are produced by [analizza_privacy_fase2.py](../src/analizza_privacy_fase2.py). CSV uses UTF-8, an ordered header and LF line endings. Count, rank and ID columns are integers represented as text. Percentages are on a 0–100 scale and percentage-point fields are signed decimals. Undefined ratios are blank CSV fields. Counts of empty groups are zero. `pct()` rounds to eight decimal places, and `change()` subtracts the exported rates and rounds to seven. The primary key of each result below identifies its unit, independent of storage format. [Analysis and scope](scientific_analysis.md)

## Shared cohort fields

`aggregate()` counts app IDs by group and `metrics()` applies the checks and calculations below. These fields occur in the cohort, exact combination and Entertainment tables. All count fields are non-negative integers in app units.

| Field | Type, domain and definition |
|---|---|
| `total` | Count N of distinct apps in the group |
| `available` | Count V with at least one label row, 0 to N |
| `analyzable` | Count A with an interpretable and consistent consolidated label, 0 to V |
| `unobserved` | Count N − V without any observed label row |
| `ambiguous` | Count V − A with rows but unresolved type conflicts or invalid flags |
| `data_not_collected` | Count D of analyzable explicit Data Not Collected declarations, 0 to A |
| `tracking` | Count T of analyzable apps declaring tracking, 0 to A − D |
| `unknown_tracking` | Count U = N − A including the unobserved and ambiguous apps |
| `availability_pct` | Decimal 100V/N, undefined at N=0 |
| `analyzable_pct` | Decimal 100A/N, undefined at N=0 |
| `tracking_conditional_pct` | Decimal 100T/A, undefined at A=0 |
| `tracking_documented_min_pct` | Decimal 100T/N, undefined at N=0 |
| `tracking_compatible_max_pct` | Decimal 100(T+U)/N, undefined at N=0 |

## cohorts.csv

**12 rows.** One genre and rule per row. `export()` receives counts from `aggregate()` and checks them against the preparation JSON through `validate_baseline()`. `genre` is one of Games, Social Networking, Health & Fitness and Entertainment. `rule` is `exclusive`, `inclusive` or `added`. Both are required text. Remaining columns are the shared cohort fields. Games exclusive has N=120,406, A=55,486 and T=32,560. Coverage, tracking, sensitivity and bounds draw on these denominators in slides 8–10 and 12. [CSV](../results/phase2/cohorts.csv)

## exact_combinations.csv

**15 rows.** One nonempty subset of the four genre codes per row, including possible combinations with zero apps. `export()` enumerates subsets by size and configured genre order and calls `metrics()` on each exact group from `aggregate()`. `combination` is a required text label of selected genres joined by ` + `. `membership_count` is the integer 1–4. Remaining columns are the shared cohort fields. Games + Entertainment has N=58,698. Exact subsets partition the targeted union and support slides 5 and 6. [CSV](../results/phase2/exact_combinations.csv)

## pairwise_overlaps.csv

**6 rows.** One unordered genre pair in configured order. `export()` derives it from exact group counts and checks the intersection against the preparation JSON. `first` and `second` are distinct required genre names. `exact_two` counts apps whose selected membership is exactly that pair. `intersection` sums exact subset counts containing both genres. Both integers are non-negative. Games–Entertainment has 58,698 in each field. Slide 6 uses the exact pair bars and their share of all shared IDs. [CSV](../results/phase2/pairwise_overlaps.csv)

## tracking_sensitivity.csv

**4 rows.** One genre. `export()` compares exclusive and inclusive metrics. `genre` is required text. `added` = Nᵢ − Nₑ and `exclusive_analyzable` and `inclusive_analyzable` = Aₑ and Aᵢ are non-negative app counts. `exclusive_tracking_pct` and `inclusive_tracking_pct` = 100T/A for the named rule, each undefined at A=0. `tracking_delta_pp`, `coverage_delta_pp` and `documented_min_delta_pp` are inclusive minus exclusive in percentage points for tracking T/A, availability V/N and documented minimum T/N respectively. A difference is undefined when either rate is undefined. Entertainment adds 64,035 apps and gains 13.9178788 pp in conditional tracking. This supports slide 10 and the target change reconciled in slide 11. [CSV](../results/phase2/tracking_sensitivity.csv)

## entertainment_breakdown.csv

**4 rows.** One observed exact combination containing Entertainment. `export()` keeps exact groups with N>0 and computes their contributions. `combination` is required text as in the exact subset table. `weight_in_inclusive_analyzable_pct` is 100Aₛ/Aᵢ, undefined at Aᵢ=0. `contribution_vs_exclusive_pp` is weight percent × (subgroup tracking percent − exclusive tracking percent) / 100, rounded to seven decimals. A missing subgroup rate or zero or missing weight yields contribution zero. The current reference is defined. Remaining columns are shared cohort fields. Games + Entertainment contributes +13.933571 pp. Slide 11 and A1 derive values from the counts with exact fractions before display rounding. [CSV](../results/phase2/entertainment_breakdown.csv)

## linked_data.csv

**168 rows.** One genre × rule × source type, with 4 × 3 × 14 cells. `snapshot_labels()` builds linked masks and `aggregate()` counts mask frequencies among analyzable apps. `export()` sums the frequencies of masks with the relevant bit. `genre` and `rule` use the cohort domains. `data_type` is the required source suffix in the taxonomy below. `data_type_name` is its required figure label. `declared` is the integer app count with the bit set, from 0 to `analyzable`. `analyzable` is the applicable A. `linked_pct` = 100 × declared/A, undefined at A=0. Games exclusive Identifiers is 19,788/55,486 = 35.66305014%. Slide 14 shows the first five source fields and A2 covers all 14. [CSV](../results/phase2/linked_data.csv)

## linked_profiles.csv

**6,218 rows.** One observed exact mask per genre and rule. `snapshot_labels()`, `aggregate()` and `export()` supply masks, frequencies and ranked records. `genre` and `rule` use the cohort domains. `rank` is a positive integer giving sequential order within a cohort by decreasing frequency and increasing mask when counts tie. `profile` is a required text list of suffixes joined by ` + ` in source order, or `none_declared_linked` for the empty mask. `linked_type_count` is integer 0–14, the number of set bits. `apps` is a positive integer frequency. `analyzable` is integer A and `profile_pct` = 100 × apps/A. An empty cohort has no profile rows. Games exclusive rank 1 is the empty profile (32,116 of 55,486). These are counts of exact linked sets. The deck’s later clustering and distribution analyses derive their own results using additional inputs. [CSV](../results/phase2/linked_profiles.csv)

## linked_sensitivity.csv

**56 rows.** One genre × linked type. `export()` indexes `linked_data` rows by genre, rule and type, then calls `change()` and nested `rank_for()`. `genre` and `data_type` are the required keys defined above. `exclusive_pct` and `inclusive_pct` come from `linked_pct` for the same key and corresponding rule. `delta_pp` = inclusive minus exclusive and is missing when either rate is undefined. `exclusive_genre_rank` and `inclusive_genre_rank` are integer 1–4 or blank for undefined prevalence. Each is 1 plus the number of strictly greater defined prevalences for the same type and rule across genres. This gives equal ranks for ties. Games Identifiers changes by −1.3302052 pp and stays rank 3. This table supports the linked sensitivity discussion in the methodology and the signed changes checked by the visualization tests. The retained figure covers all 14 linked types in Entertainment. Slide 10 concerns tracking. [CSV](../results/phase2/linked_sensitivity.csv)

## streaming_comparison.csv

**2 rows.** One selected case, Prime Video or Disney+. `case_snapshot()` validates the baseline linkage and assembles raw label frequencies. `export_streaming()` checks the case key set and archive index, selects distinct types by section and appends the fields copied from `docs/streaming_evidence.json`. These rows support slide 13 and the case study notes. Each field below is a CSV string unless marked integer. Empty documented metadata indicate a missing or inapplicable value. [CSV](../results/phase2/streaming_comparison.csv)

| Code-generated field | Type and origin |
|---|---|
| `app_name` | Case display name from the baseline |
| `app_store_id`, `app_table_id` | Integer Store ID and representative internal ID from baseline app, reconciled with SQLite |
| `app_store_url` | App Store listing URL from baseline |
| `snapshot_timestamp` | Source insertion timestamp string, YYYY-MM-DD HH:MM:SS |
| `label_rows` | Integer original label rows consolidated for the app |
| `tracking_declared` | Integer binary tracking flag for the analyzable app, 0 or 1 |
| `linked_types`, `tracking_types`, `nonlinked_types` | Distinct source suffixes, pipe-separated, from the linked, tracking and nonlinked sections. Blank for an empty list |
| `associated_policy_url` | URL string from the validated baseline policy linkage |
| `figure_label` | Generated English summary, with tracking categories when present and count of linked types |

| Copied field | Type and meaning |
|---|---|
| `policy_index` | Integer archive ID, verified against the baseline. Prime Video 332845; Disney+ 101168 |
| `authors_archive_url`, `authors_archive_sha256` | Authors’ text source URL and SHA-256 hex digest |
| `authors_capture_date` | Per-policy date from the authors’ extract when available, blank for these cases |
| `authors_text_scope` | Human description of what the authors’ text contains |
| `historical_url`, `historical_html_sha256` | URL and SHA-256 hex digest of the separately consulted historical capture |
| `historical_capture_utc` | UTC ISO 8601 timestamp of that archival capture |
| `historical_updated`, `effective_date` | Document-reported update date and effective date as separate date strings when present |
| `exact_link_archive_url`, `exact_link_capture_utc`, `exact_link_html_sha256` | Archived evidence for the exact link when separately recorded, as URL, UTC timestamp and SHA-256 hex |
| `inspected_on` | Date the documentary evidence was inspected |
| `geographic_scope`, `service_scope` | Human geographic and product/service scope notes |
| `policy_description`, `coherent_elements` | Human policy summary and thematic correspondences |
| `granularity_difference`, `scope_difference` | Human differences in detail and scope between sources |
| `not_directly_comparable`, `ambiguity` | Human limitations on comparison and unresolved evidence gaps |
| `figure_archive`, `figure_conclusion` | Prepared text for figure context and takeaway |

Prime Video has ten linked suffixes, a blank `tracking_types` and flag 0. Disney+ has six linked suffixes, `usage_data` as tracking type and flag 1. Counts for a schematic can be reconstructed by splitting the nonempty list fields. The report preserves the supplied evidence text as documentary material.

## audit.json

**1 root object**, including **2 case objects**. `export()` combines verified release metadata, app counts from SQLite, the result of `snapshot_labels()` and case data from `case_snapshot()`. Keys and values retain their JSON types.

| Root key or child | Type and meaning |
|---|---|
| `source_revision` | String release commit from `REVISION` |
| `source_sha256` | Object with four string digests keyed by `apps.csv`, `app_genre.csv`, `app_store_labels.csv`, `app-to-policy.csv` |
| `population` | Object `target_k` → non-negative integer of app counts with k selected genres. Present classes are `target_0`=826780, `target_1`=346140 and `target_2`=66673. Classes absent in the SQL grouping are omitted |
| `unique_ios_apps` | Integer sum of population classes, 1,239,593 |
| `unique_target_apps` | Integer distinct IDs in at least one target genre, 412,813 |
| `inclusive_memberships` | Integer sum of inclusive N across genres, 479,486. The unit is app–genre membership |
| `linked_tally.valid_linked_rows` | Integer count of valid linked source rows mapped to union apps, 637,454 |
| `linked_tally.linked_rows_without_type` | Integer count of those rows with all category flags zero. The exporter requires zero |
| `data_type_count` | Integer number of `data_category_*` columns, 14 |
| `phase1_counts_match` | Boolean true once baseline count and partition checks pass. An invalid run fails before this audit is written |
| `streaming_snapshot` | Ordered array of case objects described below |

Each case has `case` (display-name string), `app` (baseline app object), `policy` (one verified baseline linkage object) and `label_types` (array of four section objects generated from `LABEL_TYPES`).

| `app` keys | Type and meaning |
|---|---|
| `app_id`, `app_table_id` | Integer Store ID and representative internal ID |
| `app_name`, `app_url` | Source display name and Store listing URL strings |
| `insert_timestamp` | Source timestamp string |
| `chart_genre_code`, `chart_genre_name` | Integer chart category code and corresponding source name, distinct from membership |
| `privacy_policy_url` | Source policy URL string |
| `source_records`, `target_genre_count` | Integer in-scope source row count and number of selected memberships |
| `label_rows`, `invalid_label_rows` | Integer original and invalid label row counts |
| `label_status` | Consolidated status string. Both cases are `analyzable` |
| `tracking_declared`, `data_not_collected` | Integer flags 0/1 when defined. SQLite NULL would serialize as JSON null |

| `policy` keys | Type and meaning |
|---|---|
| `app_table_id`, `app_store_id` | Integer joined internal and Store IDs |
| `privacy_policy_url` | Original linkage URL string |
| `privacy_policy_index` | Integer archive index or null if absent upstream. The streaming export checks against evidence |
| `url_matches_metadata` | Boolean comparing the linkage and metadata URL strings. True is required for case export |

| `label_types[]` keys | Type and meaning |
|---|---|
| `type` | One of Data Used to Track You, Data Linked to You, Data Not Linked to You, Data Not Collected |
| `data_categories` | Object from source category suffix to positive integer count of source rows with flag 1 in that section. Absent flags omit keys. An empty section can yield an empty object |
| `purposes` | Object with the same positive row-count convention for purpose suffixes: `app_functionality`, `analytics`, `product_personalization`, `third_party_advertising`, `developer_advertising_marketing`, `other` |

For example, Prime Video has `label_types[1].data_categories.identifiers=6`. This is a row frequency within that app and section. The case CSV counts one distinct type for the same six rows. The audit’s population fields support slide 5 and the case path supports slide 13. [JSON](../results/phase2/audit.json)

## Linked taxonomy

Each field uses flag strings 0 and 1 in the linked rows. This is the order in the pinned release header and in the bit mask. Category suffixes in case objects and profiles share it.

| CSV field | Bit | Figure name |
| --- | --- | --- |
| data_category_identifiers | 0 | Identifiers |
| data_category_diagnostics | 1 | Diagnostics |
| data_category_usage_data | 2 | Usage Data |
| data_category_contact_info | 3 | Contact Info |
| data_category_location | 4 | Location |
| data_category_user_content | 5 | User Content |
| data_category_purchases | 6 | Purchases |
| data_category_financial_info | 7 | Financial Info |
| data_category_other | 8 | Other |
| data_category_search_history | 9 | Search History |
| data_category_contacts | 10 | Contacts |
| data_category_health_fitness | 11 | Health & Fitness |
| data_category_sensitive | 12 | Sensitive |
| data_category_browsing_history | 13 | Browsing History |

