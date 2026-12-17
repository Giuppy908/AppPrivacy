# Results and field dictionaries

| Folder or artifact | Contents and reading guide |
|---|---|
| [results/phase1](../results/phase1/) | Baseline scope, provenance, coverage and case metadata. [All JSON fields](phase1_results_dictionary.md) |
| [results/phase2](../results/phase2/) | Cohorts, exact combinations, pairwise overlap, tracking sensitivity, decomposition, linked types and profiles. [Phase 2 dictionary](phase2_results_dictionary.md) |
| [streaming_comparison.csv](../results/phase2/streaming_comparison.csv) and [streaming_evidence.json](streaming_evidence.json) | Two source-linked cases. [Streaming dictionaries](streaming_results_dictionary.md) |
| [results/linked_distribution](../results/linked_distribution/) | Counts, ECDF and weighted summaries. [Distribution dictionary](linked_distribution_results_dictionary.md) |
| [results/clustering](../results/clustering/) | Aggregated profiles, marginal and conditional prevalences, diagnostics and recorded projections. [Clustering and figure inputs dictionary](clustering_results_dictionary.md) |
| [results/figure_inputs](../results/figure_inputs/) | Intermediate counts, flows, contrasts and projection readouts. [Shared dictionary](clustering_results_dictionary.md#tables-supporting-the-figures) |
| [figure_values.json](../figures/figure_values.json) | Exact values carried into the published figures, described below |

Per-app clustering assignments are generated locally from the pinned input. The public graphics use A’s anonymous histogram in binary_profiles.csv and get the same frequency and mean per feature. An app-level listing of the 146,070 IDs and masks is therefore unnecessary for figures and remains outside this copy. The two streaming cases retain their public store identifiers and source keys because they are required to identify the examples. No user-level tracking events are present.

## Figure values receipt

The value receipt comes from src/genera_grafici.py. The population array is ordered from all iOS IDs, selected union and exclusive union to shared and exclusive-analyzable counts. Flow is the 4-by-5 table of counts for the four listed genres and C1–C5. Cluster_count and cluster_zero contain app counts for those five clusters. Pca_profiles counts distinct binary vectors. Projected_centroids and pca_limits hold PC1/PC2 scores or score boundaries. Explained_pct stores the variance shares on a 0–100 scale. Pca_marker_scale_pt2_per_app is 0.019. Palettes map palette names to five cluster colours. Selected_palette and selected_pca identify the release variants.

Waterfall start_pct and end_pct use analyzable Entertainment apps under each rule. Contributions_pp are weighted subgroup differences in percentage points on the inclusive base. Linked_percent has 14 feature rows and four exclusive genre columns, each using its own analyzable denominator. Cluster_percent holds the global A row and five cluster rows on the 15-feature order, normalized by each row population. Cluster_selection gives tracking and the seven linked types shown in slide 13. [Figure trace](figure_traceability.csv)

The [claim ledger](slide_claims_traceability.csv) records a displayed value, population, numerator and denominator when applicable, source path and columns, formula, rounding, visual role and verification note per claim. The [visual trace](figure_traceability.csv) records the position in the narrative, question, source, denominator or unit, encoding, interpretation, limits, related pages, generator and embedded asset.
