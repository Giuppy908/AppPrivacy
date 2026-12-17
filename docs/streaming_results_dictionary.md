# Streaming evidence and results dictionary

`streaming_evidence.json` contains an object keyed by the two stable Store IDs as decimal strings. The values contain the 24 manually prepared evidence fields below. `streaming_comparison.csv` contains two rows keyed by `app_store_id`, with 12 derived columns followed by those same 24 evidence fields in JSON insertion order. `case_snapshot()` gathers verified identity, linkage and counts. `export_streaming()` checks the evidence keys and indices, emits its 12 columns and copies the evidence fields. It neither evaluates document semantics nor verifies hashes online. JSON null becomes a blank CSV cell. Unless a missing convention is listed, values are required in the two observed records. Text and identifiers have no measurement unit. The field meanings agree with the project’s earlier Phase 2 results dictionary. The broader methods are described in [Phase 2 methodology](methodology_phase2.md).

## Automatically derived columns of streaming_comparison.csv

| Field | Type and domain | Origin or calculation | Real example | Figure |
|---|---|---|---|---|
| `app_name` | text, required | Display case name from Phase 1 case record. Separate from store metadata app_name. | Prime Video | Slide 9 card title |
| `app_store_id` | integer ID, required | Stable App Store ID; key used to look up evidence object. | 545519333 | Case identity and source trace |
| `app_table_id` | integer ID, required | Snapshot’s representative internal record ID. Checked against SQLite. | 130813836 | Trace into the labels CSV |
| `app_store_url` | URL, required for these cases | App listing URL from Phase 1 app metadata. | https://apps.apple.com/us/app/disney/id1446075923 | Source identity rather than a historical version |
| `snapshot_timestamp` | text YYYY-MM-DD HH:MM:SS, required | Timestamp from app insertion metadata. The source supplies no offset. | 2024-01-12 06:08:23 | Slide 9 shows calendar date |
| `label_rows` | integer row count, non-negative | Consolidated rows of all sections under the App Store ID, verified against original rows. | 42 | Schematic source and audit |
| `tracking_declared` | integer 0/1 for analyzable cases | Consolidated tracking flag from Phase 1. An unknown upstream may be nullable. | 1 (Disney+) | Slide 9 and trace |
| `linked_types` | pipe-separated slug string; blank if empty | Distinct category names whose valid Data Linked to You rows contain the flag. Categories remain in source-header order. | identifiers  /  usage_data  /  contact_info  /  location  /  purchases  /  search_history (Disney+) | Slide 9 counts distinct tokens |
| `tracking_types` | pipe-separated slug string; blank if empty | Distinct types in tracking section. Separate from tracking_declared, as a recognized row could lack category flags in other releases. | usage_data (Disney+) | Tracking card label |
| `nonlinked_types` | pipe-separated slug string; blank if empty | Distinct categories in Data Not Linked to You. | diagnostics (Disney+) | Audit, not shown on slide 13 |
| `associated_policy_url` | URL, required for these cases | Phase 1 mapping URL confirmed to equal app metadata URL. | https://www.primevideo.com/ww-av-legal-home | Case provenance |
| `figure_label` | English text, generated | Summary assembled from tracking category labels and the integer number of distinct linked types. | No tracking section in the label. 10 linked types. | Historical figure and support text; canonical slide constructs own schematic |

## Manual fields of streaming_evidence.json and copied CSV columns

The top-level key is the Store ID string, not an array index or archive ID. The export validates that the key set is exactly the two expected cases and that the archive index matches the Phase 1 linkage. It leaves the remaining field values as supplied. Every field below occurs once per case.

| Field | Type and missing convention | Documentary meaning and origin | Real example | Use |
|---|---|---|---|---|
| `policy_index` | integer archive ID | Expected index copied from supplied evidence and checked against Phase 1. | 332845 | Case identity |
| `authors_archive_url` | URL | Pinned Hugging Face URL of text collected by the paper’s authors. | …/part_1/101168.txt | Provenance |
| `authors_archive_sha256` | SHA-256 hexadecimal string | Digest of exact extract bytes, manually supplied from source verification. | 7577368e…99d8 (Disney+) | Integrity only |
| `authors_capture_date` | date or null; null in both | Individual acquisition date by the dataset authors, if documented. | null | Capture-date limitation |
| `authors_text_scope` | narrative text | Prepared assessment of content of authors’ extract. | U.S. entry in Prime Video legal hub | Case-study documentation |
| `historical_url` | Wayback URL | Chosen historical notice, including replay timestamp and original target. | …/20240113184755id_/https://www.amazon.com/… | A6 |
| `historical_html_sha256` | SHA-256 hexadecimal string | Digest of decoded HTML payload, independent of gzip transport. | 1928a05d…f5c575 (Amazon) | Integrity only |
| `historical_capture_utc` | UTC ISO 8601 timestamp | Archive capture time, not stated update or app record time. | 2024-01-13T18:47:55Z | A6 |
| `historical_updated` | ISO date | Update/last modified date printed in the chosen historical notice. | 2023-08-11 | Document provenance |
| `effective_date` | ISO date or null; null in both | Separate effective date field. A printed update is not mapped here. | null | Temporal limits |
| `exact_link_archive_url` | Wayback URL or null | Additional captured U.S. link known from the Prime Video hub. Disney already uses its associated URL for the main historical document. | …/20240121093238id_/…nodeId=201909010&pop-up=1 | Supporting source in Case-study notes |
| `exact_link_capture_utc` | UTC ISO 8601 timestamp or null | Capture timestamp of this additional link. | 2024-01-21T09:32:38Z | Supporting chronology |
| `exact_link_html_sha256` | SHA-256 string or null | Digest of decoded HTML payload for the additional capture. | 288dd3ac…a2c6af | Integrity only |
| `inspected_on` | ISO date | Date the evidence was originally inspected, as recorded by the project. | 2026-12-11 | Review trace, separate from historical record |
| `geographic_scope` | narrative text | Market applicability and limitations described in review. | Amazon hub has a U.S. entry | Case-study scope |
| `service_scope` | narrative text | Services and scope described in the selected document. | Amazon.com notice covers multiple services | Document scope |
| `policy_description` | narrative text | Human summary of relevant sections. | Automatic Information and Advertising | Documented reading |
| `coherent_elements` | narrative text | Human assessment of themes that can be compared cautiously. | Location and usage themes (Amazon) | Documented reading |
| `granularity_difference` | narrative text | Human comparison of category detail and narrative detail. | Playback examples vs Apple category fields | Case-study scope |
| `scope_difference` | narrative text | Human comparison of corporate document vs the iOS app/store context. | Disney notice covers multiple services and markets | slide 13 and its notes |
| `not_directly_comparable` | narrative text | Prepared limit where semantic or scope bridging is insufficient. | Nielsen option does not identify a tracking mechanism (Disney+) | slide 13 and its notes |
| `ambiguity` | narrative text | Prepared unresolved temporal, device or scope details. | Authors’ file preserves the hub, not the notice body (Amazon) | Case-study notes |
| `figure_archive` | English display text | Prepared short wording about archived sources. | Amazon.com Privacy Notice, captured Jan 13. U.S. legal-hub link captured Jan 21. | Historical figure input |
| `figure_conclusion` | English display text | Prepared bounded conclusion copied unchanged. | Location and usage themes align. Amazon's multi-service notice cannot resolve Apple tracking for this app. | Historical figure input |

## Supporting raw taxonomy

The linked schema has these 14 `data_category_` suffixes in source order: identifiers, diagnostics, usage_data, contact_info, location, user_content, purchases, financial_info, other, search_history, contacts, health_fitness, sensitive, browsing_history. Purpose suffixes are app_functionality, analytics, product_personalization, third_party_advertising, developer_advertising_marketing and other. The four raw section flags are `privacy_type_track`, `privacy_type_linked`, `privacy_type_not_linked` and `privacy_type_not_collected`. Each recognized row has one valid section. App-level sections can coexist across rows. The CSV output counts neither rows with a given purpose nor frequencies; these appear in the supporting fields of `results/phase2/audit.json`, with `streaming_snapshot[].label_types[].data_categories` and `purposes` mapping suffixes to positive row counts. [CSV](../results/phase2/streaming_comparison.csv) · [Evidence JSON](streaming_evidence.json)
