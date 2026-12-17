# Linked data distribution results dictionary

[Code](../src/analizza_distribuzione_linked.py) · [Scientific definitions](linked_distribution.md)

The output directory contains **three files**. CSV fields use decimal integers or percentages represented as text in UTF-8. Percentages use a 0–100 scale and up to eight decimal places in the CSV. Display percentages in the examples are rounded to two decimals, and means to five decimals. A count is in apps unless the field states otherwise. A is positive in all exported groups. The analysis raises an error for an empty analyzable cohort, so the current outputs have no undefined percentage fields or blank cells. Other unknown outcomes are recorded as counts and do not enter the bins. Both tables use Games, Social Networking, Health & Fitness and Entertainment in configured order, each with `exclusive` then `inclusive`.

## distribution.csv

**120 data rows**. Logical key `(genre, rule, linked_type_count)`. One row is one cohort and one integer k from 0 to 14, including zero-frequency bins. `count_distribution()` supplies the exact counts and `summary_and_bins()` creates the rows. `validate_outputs()` reconciles every mass with the Phase 2 profiles and the sum of k times its count with the Phase 2 type marginals. `main()` serializes with the shared CSV writer.

| Field | Type, domain and unit | Definition and example | Presentation use |
|---|---|---|---|
| `genre` | Required string, four selected genre names | Cohort genre, e.g. Entertainment | Panel grouping |
| `rule` | Enum string `exclusive` or `inclusive` | Membership rule, e.g. exclusive | F12/slide 15 use exclusive. F13/A3 compare both |
| `linked_type_count` | Integer 0–14, types per app | Exact count k and also the ECDF threshold, e.g. 3 | Horizontal category or threshold |
| `apps` | Integer 0–A, app IDs | nₖ at exactly k, e.g. 23,637 at Entertainment exclusive k=0 | F12 mass, slide 15 |
| `analyzable` | Positive integer, app IDs | A, repeated for every k within a group, e.g. 33,288 | Denominator, printed in A3 |
| `pct` | Decimal 0–100% | 100nₖ/A, e.g. 71.01% at Entertainment exclusive k=0 | F12 bar. Slide 11 asset recalculates from counts |
| `cumulative_apps` | Integer 0–A, app IDs | Cₖ=Σⱼ≤ₖ nⱼ, e.g. 29,730 at Entertainment exclusive k=3 | Reconstructs F13/A3 values and maximum gap from counts |
| `cumulative_pct` | Decimal 0–100% | 100Cₖ/A, e.g. 89.31% at Entertainment exclusive k=3 | F13 and A3 step height |
| `zero_data_not_collected` | Integer 0–nₖ, app IDs | DNC within k=0, 0 at all positive k. Entertainment exclusive has 13,914 | Hatched bar segment, normalized by A |
| `zero_other` | Integer 0–nₖ, app IDs | n₀−DNC at k=0, 0 otherwise. Entertainment exclusive has 9,723 | Complement within the zero bar |

## summary.csv

**8 data rows**, one per `(genre, rule)`. `summary_and_bins()` derives all summaries from the status counts and the same bin vector. `validate_outputs()` reconciles population counts and DNC against Phase 2 cohorts. The quantile fields record types per app.

| Field | Type, domain and unit | Definition and example |
|---|---|---|
| `genre` | Required string, four selected genres | Same key as the distribution |
| `rule` | Enum string | Same rule as the distribution |
| `total` | Positive integer, app IDs | N, all eligible-by-membership app IDs in the group. Entertainment exclusive 89,068 |
| `analyzable` | Positive integer ≤N, app IDs | A=Σnₖ. Entertainment exclusive 33,288 |
| `unknown` | Integer 0–N, app IDs | N−A, unobserved and ambiguous apps. Entertainment exclusive 55,780 |
| `unobserved` | Integer 0–unknown, app IDs | Apps whose label status is unobserved, 55,780 for Entertainment exclusive. Coincides with unknown in this snapshot |
| `zero` | Integer 0–A, app IDs | n₀ among A, 23,637 for Entertainment exclusive |
| `zero_pct` | Decimal 0–100% | 100n₀/A, 71.01% for Entertainment exclusive |
| `zero_data_not_collected` | Integer 0–zero, app IDs | DNC subset of n₀, 13,914 for Entertainment exclusive |
| `zero_other` | Integer 0–zero, app IDs | zero−DNC, 9,723 for Entertainment exclusive |
| `q1` | Integer 0–14, types per app | First k with Cₖ≥ceil(A/4), 0 for Entertainment exclusive |
| `median` | Integer 0–14, types per app | First k with Cₖ≥ceil(A/2), 0 for Entertainment exclusive |
| `q3` | Integer 0–14, types per app | First k with Cₖ≥ceil(3A/4), 1 for Entertainment exclusive and 2 inclusive |
| `max_observed` | Integer 0–14, types per app | Largest observed k in the counted frequencies, 14 in each group |
| `mean` | Decimal 0–14, types per app | Σk nₖ/A rounded to eight decimals. 0.84559 for Entertainment exclusive |

F12 prints the n, median and zero share. F13 prints both n and places markers at the zero shares. The slide 15 vector uses zero percentage, median and Q3. A3 obtains denominators for its labels from the corresponding Phase 2 cohorts, which are reconciled to this table.

## audit.json

**1 JSON object**, generated in `main()` after the analysis and checks. It is an audit of this specific run path, without timestamp or environment-dependent file paths. It provides provenance and conventions for the CSVs and the analysis behind the figures.

| Field | Type and allowed values | Origin and interpretation |
|---|---|---|
| `revision` | Required hexadecimal string, fixed dataset commit | Imported `REVISION`: `8d07b6a42ad85939b6ae22e094c1b32058fdce55` |
| `taxonomy` | Array of 14 required strings, no duplicates in the verified header | Ordered `data_category_*` suffixes after stripping the prefix. Index is the mask position |
| `eligible_state` | String `analyzable` | Label state required for mass, cumulation and summaries |
| `quartile_method` | String `smallest count with empirical CDF >= p` | Inverse empirical definition. p is 1/4, 1/2 or 3/4 in summary |
| `checks` | Required array of the four string labels below | Verification stages that precede audit creation |
| `checks[0]` | `raw hashes` | `verify_inputs` compares pinned raw input digests before analysis |
| `checks[1]` | `cohort counts` | Phase 2 N, A, unobserved and DNC reconcile |
| `checks[2]` | `profile bins` | Every k count equals the sum of exact profiles of size k |
| `checks[3]` | `sum of linked marginals` | Σk nₖ matches the sum of the 14 Phase 2 marginal declared counts |

No field is nullable in the official audit. The taxonomy is recorded in masking order. The category labels are documented with their source columns below.

| Position | Source column | Label |
| --- | --- | --- |
| 0 | data_category_identifiers | Identifiers |
| 1 | data_category_diagnostics | Diagnostics |
| 2 | data_category_usage_data | Usage Data |
| 3 | data_category_contact_info | Contact Info |
| 4 | data_category_location | Location |
| 5 | data_category_user_content | User Content |
| 6 | data_category_purchases | Purchases |
| 7 | data_category_financial_info | Financial Info |
| 8 | data_category_other | Other |
| 9 | data_category_search_history | Search History |
| 10 | data_category_contacts | Contacts |
| 11 | data_category_health_fitness | Health & Fitness |
| 12 | data_category_sensitive | Sensitive |
| 13 | data_category_browsing_history | Browsing History |

