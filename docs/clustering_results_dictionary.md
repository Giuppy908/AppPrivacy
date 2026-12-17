# Clustering results dictionary

The source is [analizza_clustering_privacy.py](../src/analizza_clustering_privacy.py). A is the exclusive analyzable cohort, B its nonzero subset and I the unique inclusive analyzable cohort. Exclusivity refers to the four selected genres. The cluster field uses 1–5 for the published A solution unless otherwise specified. An aggregate cluster 0 denotes the full A baseline, not a fitted cluster. Integers refer to app IDs, counts or zero-based indices as specified. Percentages use 0–100, proportions and Jaccard overlaps use 0–1, and deltas use percentage points. Values are required unless a missing convention is listed. CSV encodes types as text, with blank cells for undefined or inapplicable values. Example cells below quote the first official row and are rounded for display when needed. Full precision is retained in the source files.

## assignments.csv (generated locally)

**146,070 data rows.** One exclusive analyzable app, keyed by app_id. Produced by `describe_solution`. PCA reconstruction, heatmaps, zero-vector claims on slides 16–18 and A5.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `app_id` | integer App Store ID; one eligible ID per row | `281935788` |
| `genre` | string; the app’s sole selected genre | `Health & Fitness` |
| `cluster` | integer 1–5; published label in descending app count, stable order for ties | `3` |
| `feature_mask` | integer 0–32767; 15-bit tracking-first encoding. Bit 0 holds tracking | `18174` |
| `data_not_collected` | integer 0/1; explicit DNC from SQLite | `0` |

## binary_profiles.csv

**5,907 data rows.** One observed distinct mask per scope, keyed by (scope, mask). Produced by `features_report`. Profile multiplicities, projection and zero-vector reconciliation.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `scope` | enum A, B or I; population definition below | `A` |
| `mask` | integer 0–32767; binary profile mask | `0` |
| `bits_tracking_first` | string of 15 binary digits in feature order, including leading zeroes | `000000000000000` |
| `n` | positive integer; number of app IDs with this profile in the scope | `63230` |
| `denominator` | positive integer; scope app count | `146070` |
| `percent` | real percentage 100n/denominator | `43.287465` |

## cluster_profiles.csv

**6 data rows.** One cluster or baseline, keyed by cluster. Produced by `describe_solution`. Cluster sizes, zero-vector claims and centroid legend.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `cluster` | integer 0–5; 0 means all A | `0` |
| `apps` | integer; apps in group | `146070` |
| `population_pct` | percentage 100apps/146070 | `100` |
| `zero` | integer; apps with all 15 features zero in group | `63230` |
| `dnc` | integer; explicit DNC apps in group, a subset of zero | `44238` |
| `other_zero` | integer zero − dnc | `18992` |
| `dnc_pct` | percentage 100dnc/apps in the row | `30.28548` |

## cluster_top_profiles.csv

**60 data rows.** One top profile in a cluster or baseline, keyed by (cluster, rank). Produced by `describe_solution`. Interpretation of repeated signatures, including the zero signature.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `cluster` | integer 0–5; 0 means all A | `0` |
| `rank` | integer 1–10 where available, descending frequency then ascending mask | `1` |
| `mask` | integer profile encoding 0–32767 | `0` |
| `apps` | integer apps with the profile in the indicated group | `63230` |
| `denominator` | integer apps in group | `146070` |
| `pct` | percentage 100apps/denominator | `43.287465` |

## cluster_heatmap.csv

**90 data rows.** One feature in a cluster or baseline, keyed by (cluster, feature). Produced by `describe_solution`. Slide 17 and A5, including baseline and range selection.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `cluster` | integer 0–5; 0 means all A | `0` |
| `feature` | string; one of the 15 names in configuration.feature_order | `tracking_declared` |
| `positive` | integer apps with feature bit 1 in the row group | `49293` |
| `denominator` | integer apps in that group | `146070` |
| `pct` | percentage 100positive/denominator | `33.746149` |
| `population_pct` | percentage of that feature across all A | `33.746149` |
| `delta_pp` | signed percentage points, pct − population_pct | `0` |

## cluster_linked_distribution.csv

**90 data rows.** One linked-type count bin per cluster or baseline, keyed by (cluster, linked_count). Produced by `describe_solution`. Cluster-level linked breadth. Slide 11 distribution is a separate genre-based output.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `cluster` | integer 0–5; 0 means all A | `0` |
| `linked_count` | integer 0–14; number of linked bits, tracking excluded | `0` |
| `apps` | integer number of apps in the group at exactly that k | `80970` |
| `denominator` | integer total apps in the group | `146070` |
| `pct` | percentage 100apps/denominator | `55.432327` |

## cluster_genres.csv

**24 data rows.** One genre per cluster or baseline, keyed by (cluster, genre). Produced by `describe_solution`. Slide 18 flows and both conditional denominators.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `cluster` | integer 0–5; 0 means all A | `0` |
| `genre` | string; one of the four selected genre names | `Games` |
| `count` | integer intersection of genre and group | `55486` |
| `cluster_n` | integer app count in group | `146070` |
| `genre_n` | integer app count of that genre in A | `55486` |
| `pct_genre_in_cluster` | percentage 100count/cluster_n, P(genre given cluster) | `37.985897` |
| `pct_cluster_in_genre` | percentage 100count/genre_n, P(cluster given genre) | `100` |
| `base_genre_pct` | percentage 100genre_n/146070 | `37.985897` |
| `genre_lift` | unitless ratio (count/cluster_n)/(genre_n/146070) | `1` |

## feature_statistics.csv

**225 data rows.** One feature for a scope and subgroup, keyed by (scope, genre, feature). Produced by `features_report`. Feature prevalence, constants and sparse-column context.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `scope` | enum A, B or I | `A` |
| `genre` | string; All or selected genre. I genre rows can overlap | `All` |
| `feature` | string; feature column from configuration | `tracking_declared` |
| `positive` | integer apps with bit 1 in that row’s scope and group | `49293` |
| `n` | integer apps in scope/group | `146070` |
| `percent` | percentage 100positive/n | `33.746149` |
| `constant` | boolean; positive is either 0 or n | `False` |
| `rare_or_nearly_universal` | boolean; min(positive,n−positive)/n < 0.01 | `False` |

## feature_phi.csv

**450 data rows.** One ordered pair of features per A or B, keyed by (scope, feature_a, feature_b). Produced by `features_report`. Descriptive feature association, distinct from PCA coefficients.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `scope` | enum A or B | `A` |
| `feature_a` | string; left feature name | `tracking_declared` |
| `feature_b` | string; right feature name, diagonal retained | `tracking_declared` |
| `phi` | unitless Pearson correlation for binary columns in [−1,1]. Blank for constant columns. Centered dot product divided by square root of the product of centered sums of squares | `1` |

## pca_coordinates.csv

**1,939 data rows.** One lexicographically ordered distinct vector in A. The ordinal row is the identity in this table. Produced by `evaluate_projections`. Slide 12. Reconstruct the mask order by unique rows of unpacked assignments, not by numeric mask sort.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `pc1` | real score in original binary-feature units projected on PC1 | `-0.62888946` |
| `pc2` | real score likewise on PC2 | `-0.084796848` |
| `cluster` | integer C1–C5 identifier already assigned in 15D | `1` |
| `apps` | positive integer profile multiplicity in A, denominator for relative visualization is A | `63230` |

## pca_loadings.csv

**15 data rows.** One feature, keyed by feature. Produced by `evaluate_projections`. All component loadings are available in this table.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `feature` | string; matches configuration.feature_order | `tracking_declared` |
| `PC1` | signed real in [−1,1], coefficient of this feature in unit eigenvector 1; sign fixed by largest absolute coefficient | `0.22525766` |
| `PC2` | signed real in [−1,1], coefficient of this feature in unit eigenvector 2; sign fixed by largest absolute coefficient | `0.68831243` |
| `PC3` | signed real in [−1,1], coefficient of this feature in unit eigenvector 3; sign fixed by largest absolute coefficient | `0.64862473` |
| `PC4` | signed real in [−1,1], coefficient of this feature in unit eigenvector 4; sign fixed by largest absolute coefficient | `0.12788792` |
| `PC5` | signed real in [−1,1], coefficient of this feature in unit eigenvector 5; sign fixed by largest absolute coefficient | `0.095610148` |
| `PC6` | signed real in [−1,1], coefficient of this feature in unit eigenvector 6; sign fixed by largest absolute coefficient | `0.096532482` |
| `PC7` | signed real in [−1,1], coefficient of this feature in unit eigenvector 7; sign fixed by largest absolute coefficient | `-0.075657386` |
| `PC8` | signed real in [−1,1], coefficient of this feature in unit eigenvector 8; sign fixed by largest absolute coefficient | `0.098176175` |
| `PC9` | signed real in [−1,1], coefficient of this feature in unit eigenvector 9; sign fixed by largest absolute coefficient | `-0.010358162` |
| `PC10` | signed real in [−1,1], coefficient of this feature in unit eigenvector 10; sign fixed by largest absolute coefficient | `0.060868551` |
| `PC11` | signed real in [−1,1], coefficient of this feature in unit eigenvector 11; sign fixed by largest absolute coefficient | `0.023407549` |
| `PC12` | signed real in [−1,1], coefficient of this feature in unit eigenvector 12; sign fixed by largest absolute coefficient | `0.0093192943` |
| `PC13` | signed real in [−1,1], coefficient of this feature in unit eigenvector 13; sign fixed by largest absolute coefficient | `-0.0080322442` |
| `PC14` | signed real in [−1,1], coefficient of this feature in unit eigenvector 14; sign fixed by largest absolute coefficient | `-0.0083710813` |
| `PC15` | signed real in [−1,1], coefficient of this feature in unit eigenvector 15; sign fixed by largest absolute coefficient | `-0.0034030837` |

## pca_variance.csv

**15 data rows.** One principal component, keyed by component. Produced by `evaluate_projections`. Axis percentages in slide 16.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `component` | integer 1–15 in decreasing eigenvalue order | `1` |
| `variance_explained` | fraction 0–1; λ_j divided by sum of all 15 eigenvalues | `0.4120244` |
| `cumulative` | fraction 0–1; sum of explained fractions up through component | `0.4120244` |

## inclusive_projection.csv

**60 data rows.** One membership cell keyed by (subset, model_A_cluster, genre). Produced by `compare_scope`. Inclusive sensitivity, fixed A model without refitting.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `subset` | enum exclusive, added or inclusive | `exclusive` |
| `model_A_cluster` | integer mapped C1–C5 from the fixed model | `1` |
| `genre` | string selected genre name | `Games` |
| `membership_rows` | integer apps in subset with this genre bit and the fixed-model cluster | `20639` |
| `unique_cluster_apps` | integer apps in subset and fixed cluster, counted once even if they have multiple genre bits | `65889` |
| `genre_apps` | integer apps in subset with the genre bit | `55486` |
| `pct_cluster_with_genre` | percentage 100membership_rows/unique_cluster_apps, blank if denominator zero | `31.323893` |
| `pct_genre_assigned` | percentage 100membership_rows/genre_apps, blank if denominator zero | `37.19677` |

## inclusive_centroid_match.csv

**5 data rows.** One reference centroid, keyed by model_A_cluster. Produced by `compare_scope`. Geometry of fixed versus inclusive refit, independent nearest neighbor.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `model_A_cluster` | integer published C1–C5 | `4` |
| `nearest_refit_cluster_index` | integer raw 0-based index of closest inclusive refit center. This operation is not one-to-one | `2` |
| `l2_distance` | non-negative Euclidean distance in the 15 original features | `0.12278937` |
| `refit_apps` | integer inclusive apps assigned to that raw refit cluster | `23874` |
| `projected_apps` | integer inclusive apps assigned to this fixed A cluster | `22015` |
| `same_fit_apps` | integer total inclusive ID count, repeated across rows | `172296` |

## sensitivity_profile_matches.csv

**44 data rows.** One matched cluster pair per configuration, keyed by (configuration, model_A_cluster). Produced by `compare_scope.add`. Post hoc label pairing for interpretation, separate from the ARI in sensitivity.json.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `configuration` | string sensitivity scenario key | `nonzero_refit_same_k` |
| `model_A_cluster` | integer C1–C5 reference label | `4` |
| `paired_cluster_raw_index` | integer comparison label, raw zero-based index or coarse baseline code | `4` |
| `intersection_apps` | integer shared IDs assigned to both named groups | `10831` |
| `union_apps` | integer IDs assigned to either group on the comparison population | `17233` |
| `overlap_jaccard` | fraction intersection_apps/union_apps, 0–1 | `0.62850345` |

## algorithm_comparison.csv

**27 data rows.** One model setting per scope, keyed by (scope, method, setting). Produced by `run from benchmark_kmeans / benchmark_alternatives / measures`. Diagnostics in A4 and model selection.

| Field | Type, domain, meaning and denominator | Official example |
|---|---|---|
| `scope` | enum A or B | `A` |
| `method` | enum K-Means, Jaccard medoids, Mean Shift sample | `K-Means` |
| `setting` | string holding K or bandwidth depending on method | `2` |
| `fit_apps` | integer app count in training, 1200 for Mean Shift | `146070` |
| `eval_population` | integer number of predicted app IDs, full scope. Internal scores use a fixed sample of 2000 within it | `146070` |
| `clusters` | integer number of labels occupied on evaluation population | `2` |
| `inertia` | non-negative real weighted squared L2 objective; blank outside K-Means | `143329.24` |
| `jaccard_cost` | non-negative real sum of weighted Jaccard distances to assigned medoid; blank outside medoids | `blank` |
| `sil_euclidean` | real −1 to 1, silhouette from Euclidean distances across sampled app IDs; blank for degenerate sampled partition | `0.50330581` |
| `sil_jaccard` | real −1 to 1, silhouette from Jaccard distances for same IDs; blank if degenerate | `0.38136592` |
| `davies_bouldin_euclidean` | non-negative real, mean worst scatter/separation ratio on sample; blank if degenerate | `1.261411` |
| `calinski_harabasz_euclidean` | non-negative real, ratio of between/within dispersions adjusted for degrees of freedom; blank if degenerate | `1089.4842` |
| `min_share` | fraction 0–1, smallest cluster app count divided by full scope size | `0.28949819` |
| `max_share` | fraction 0–1, largest cluster app count divided by full scope size | `0.71050181` |
| `median_initial_ari` | real, median agreement with full-fit initializations where available; blank for Mean Shift | `1` |
| `median_resample_ari` | real, median agreement across applicable sampling fits; blank for medoids | `0.99997173` |
| `iterations` | positive integer, original selected fit iteration count, first fit for Mean Shift | `7` |
| `limit_hit` | boolean from comparison of iteration count with method’s cap | `False` |


## population.json

One object from `features_report()`. `cohorts` is an array of three records keyed by `scope` (A, B, I). `database_target_label_status` maps each observed label status to a non-negative integer number of distinct IDs in the four-genre union before A filtering. Actual keys are `analyzable` (172,296) and `unobserved` (240,517); missing states are not materialized. `genres` maps Games, Social Networking, Health & Fitness and Entertainment to the four validated exclusive analyzable counts.

| Cohort member | Type, domain and definition | A example |
|---|---|---:|
| `scope` | enum A/B/I | A |
| `n` | integer distinct app IDs | 146070 |
| `zero` | integer all-zero vector apps | 63230 |
| `dnc` | integer explicit DNC among group | 44238 |
| `other_zero` | integer zero − dnc | 18992 |
| `positive` | integer n − zero, at least one bit active | 82840 |
| `distinct` | integer number of distinct masks | 1939 |
| `duplicate_excess` | integer n − distinct | 144131 |
| `apps_in_repeated` | integer sum of multiplicities for profiles with frequency >1 | 145226 |
| `repeated_profiles` | integer count of profiles with frequency >1 | 1095 |
| `sparsity` | fraction of zero cells over n × 15 cells | 0.869328 |
| `top5_share` | fraction of apps in the five most frequent profiles | 0.654933 |

## validation_metrics.json

Array of 27 model-setting objects keyed by `(scope, method, setting)`, from the benchmark functions and `measures()`. The common keys below supply A4 and the model rule. Defaults and missing values differ between estimators.

| Field | Type, domain and meaning |
|---|---|
| `scope`, `method`, `setting` | Strings matching algorithm comparison keys |
| `clusters`, `n_apps` | Integers: occupied groups in predictions and app count on the full comparison scope |
| `minimum_share`, `largest_share` | Fractions of n_apps held by the smallest and largest groups |
| `silhouette_euclidean`, `silhouette_jaccard` | Real in [−1,1] or null, over the same 2,000 sampled ID rows. Null for degenerate sampled labels |
| `db_euclidean`, `ch_euclidean` | Non-negative real or null; Davies–Bouldin and Calinski–Harabasz indices on the original sample features |
| `iterations`, `iteration_limit_hit` | Positive integer iterations and boolean comparison with the algorithm’s cap |
| `inertia` | K-Means only, real weighted squared L2 objective |
| `cost_jaccard` | Medoids only, real sum of weighted distances |
| `initial_ari` | Array of ARI values, 5 one-start K-Means fits or 4 additional medoid seeds compared to reference; absent for Mean Shift |
| `resample_ari` | Array of ARI values, 5 80% K-Means refits or 2 Mean Shift resamples compared to first fit; absent for medoids |
| `fit_n` | Mean Shift only, integer 1200 training apps per fit |
| `cluster_counts_from_fit` | Mean Shift only, array of three positive integers giving centers discovered by each sample before prediction |

A/K-Means/5 reports inertia 87,270.48975, Euclidean silhouette 0.5704363 and minimum share 0.101602. A/Mean Shift/2.01 reports [1,1,1] centers and null silhouette.

## configuration.json

A single object written by `run()`. Unless stated otherwise, the values are mandatory. These keys describe the chosen model, parameters, feature interpretation and software.

| Field | Type and official value or definition |
|---|---|
| `revision` | String pinned public release commit SHA, begins 8d07b6a |
| `feature_order` | Array of 15 strings: tracking_declared, then the 14 source category column names in header order |
| `excluded_metadata` | Array of strings: app_id, app_name, developer, genre, linked_type_count, data_not_collected |
| `seed`, `seeds` | Integer 42026 and array 42026–42030 |
| `k_grid` | Integer array 2–9 inclusive |
| `selected_A_K`, `selected_B_K` | Integer 5 and 9 respectively |
| `selection_rule`, `selected_for` | Strings recording the admissibility and parsimony rule and the exploratory purpose |
| `kmeans.n_init`, `kmeans.init` | Integer 12 and string k-means++, the library default used |
| `kmeans.max_iter`, `kmeans.tol`, `kmeans.lloyd` | Integer 300, real 0.0001, boolean true |
| `kmeans.tolerance_context` | String recording the compact unweighted dispersion used to scale tolerance |
| `kmeans.initial_diagnostics_n_init`, `kmeans.refit_fraction` | Integer 1, proportion 0.8 |
| `weighting` | String recording frequency weighting of unique profiles in K-Means and medoids |
| `tracking_squared_weight_sensitivity` | Array [0.5, 2.0], weights in squared Euclidean distance |
| `mean_shift.training_sample`, `mean_shift.sample_method` | Integer 1200; string uniform app IDs without replacement |
| `mean_shift.seeds` | Array of first three integer seeds |
| `mean_shift.bandwidths`, `mean_shift.bandwidth_rationale` | Real array [1.01,1.42,2.01] in Euclidean units; string relating radii to one, two or four mismatches |
| `mean_shift.cluster_all`, `mean_shift.max_iter` | Boolean true and integer 100 |
| `medoids.restarts`, `medoids.max_iter` | Integers 3 and 40 |
| `medoids.frequent_candidates`, `medoids.random_candidates` | Integers 16 and 32 maximum candidates of each type, plus incumbent |
| `medoids.metric` | String jaccard |
| `score_sample.n`, `score_sample.seed`, `score_sample.method` | Integers 2000, 42026 and text documenting the same sample across models within scope |
| `pca` | String describing the full A sample covariance of centered binary features |
| `tsne.profile_sample`, `tsne.n_neighbors_for_score` | Integers 700 profiles and 10 neighbors |
| `tsne.perplexities`, `tsne.seeds`, `tsne.max_iter` | Arrays [15,45], [42026,42027], and integer 650 |
| `tsne.profile_sample_method` | String describing distinct profiles sampled without replacement with selection weights proportional to frequency |
| `centroid_cluster_ids` | Array of integer mapped cluster IDs in raw model centroid row order, [4,1,3,5,2] |
| `centroids` | 5×15 nested real array, using configuration feature order and raw centroid row order. Values represent binary means up to numerical and final-label convergence effects |
| `software.python`, `software.numpy`, `software.scipy`, `software.scikit_learn`, `software.sqlite` | Version strings 3.12.16, 2.2.6, 1.18.1, 1.7.2, 3.53.1 |
| `blas_threads` | Integer 1, threadpool limit applied to the analysis |

## sensitivity.json

Array of nine comparisons, keyed by `configuration`, from `compare_scope.add()`. `configuration` is a string naming the population, feature weight or alternative. `fit_apps` is the fitting population size in apps, or the evaluated size for the fixed four-state descriptive baseline. `comparison_apps` is the number of common IDs whose paired labels enter ARI. `ari` is the chance-adjusted Rand agreement [-1,1]. `cluster_sizes_on_comparison` is an array of positive integer predicted group sizes in sorted raw label order, summing to comparison_apps. `meaning` is a string describing the reference comparison. For example, inclusive_refit_same_k_on_overlap fits 172,296 IDs and evaluates 146,070 common A IDs, with ARI about 0.815.

## tsne_diagnostics.json

Array of four records keyed by `(perplexity, seed)`, from `evaluate_projections()`. `perplexity` is integer 15 or 45, `seed` is 42026 or 42027, and `n` is 700 distinct profiles. `kl` is the non-negative final KL divergence. `trustworthiness_10` is a fraction 0–1 measuring neighborhood preservation at 10 neighbors. `mean_neighbor_jaccard_vs_first` is 0–1, the unweighted mean across profiles of Jaccard overlap between 10-neighbor sets in this embedding and the first. The first run reports KL 2.0340, trustworthiness 0.9511 and mean neighbor overlap 1.0 versus itself. No embedding coordinates are exported.

## audit.json

Object from `run()` with two objects of SHA-256 hexadecimal strings. `input_sha256` maps the four CSV relative paths, the official SQLite path and two presentation paths to pre-run hashes, with an in-run check that they remain unchanged. The preserved scientific audit refers to the then-current 4D deck. `result_sha256` maps the other 21 result filenames to their hashes; the audit does not hash itself. Example: the pinned database digest is `6304c1e3799ea38f0d14df71688acd6820e654df4a5a13b68beae51061700296`.

## Tables supporting the figures

The tables below are in `results/figure_inputs/`. Data outside the clustering/PCA branch concern overlap, linked changes, streaming and the Entertainment waterfall. For the visual release, `src/genera_grafici.py` also emits `figures/figure_values.json`, whose tests use the chosen palette, coordinate limits, per-profile mark scale, matrices and centers.

| File and data rows | Fields, units and origin | Visual use |
|---|---|---|
| `alluvial_flows.csv`, 20 | `genre` string and `cluster` integer label key the matrix, `apps` is their intersection count, `right_order` is receptor order for drawing | Band widths and layout of genre–cluster transitions |
| `genre_conditionals.csv`, 20 | `genre`, `cluster`, `apps` as above, `p_cluster_given_genre_pct` = 100apps/genre total and `p_genre_given_cluster_pct` = 100apps/cluster total | Compares both marginal denominators. Games–C4 is 12,725 cases |
| `heatmap_selected_features.csv`, 8 | `rank` integer display order, `feature` display label, `range_pp` = max−min across C1–C5, no baseline in the range | Tracking is included first; seven linked types with the largest range follow |
| `population.csv`, 5 | `cohort` display label and `apps` integer count. Includes snapshot, any selected genre, exclusive, shared and exclusive analyzable | Population graphic context and clarity of denominators |
| `projected_centroids.csv`, 5 | `cluster` ordered C label, `pc1`, `pc2` scores computed by subtracting A means and multiplying by the fixed loading matrix, `apps` count of assigned IDs | Centroid markers, used for cross-checking the 4F asset |

The cohort and clustering summaries regenerate these tables from the published results and verified label source. For the final figures the selected features, counts and projections are also recomputed from the clustering outputs and cross-checked against the preserved tables.
