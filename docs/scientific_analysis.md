# Scientific analysis of App Store privacy disclosures

## Study population and units

The analysis uses the pinned public release of Ali et al., revision `8d07b6a42ad85939b6ae22e094c1b32058fdce55`. The filtered U.S. iOS data contain records dated January 11–13, 2024. The stable App Store ID is the unit of analysis. The source record ID matches `app_table_id` in the label CSV. The input database supplies consolidated metadata, memberships and label states, while the original label rows supply data categories and purposes. The script verifies the raw file hashes and reconciles cohort counts with the preparation JSON. [Public dataset revision](https://huggingface.co/datasets/masoodali/apple-app-store-labels-policies/commit/8d07b6a42ad85939b6ae22e094c1b32058fdce55) · [Ali et al.](https://petsymposium.org/popets/2024/popets-2024-0111.php) · [Results dictionary](phase2_results_dictionary.md)

There are 1,239,593 distinct iOS apps. The union of Games, Social Networking, Health & Fitness and Entertainment contains 412,813 app IDs. Of these, 346,140 belong to exactly one selected genre and 66,673 to exactly two. Each inclusive genre counts an app once per selected membership, yielding 479,486 memberships across the four genres. The primary exclusive comparison uses disjoint genre cohorts. An exclusive app can still belong to other App Store genres outside the four selected categories. The inclusive comparison retains shared apps and assesses sensitivity to the membership rule. Both use the same release. The added group within each genre is its inclusive cohort minus its exclusive cohort. [Population audit](../results/phase2/audit.json)

## RQ1. How many apps have an analyzable label?

For each group, let N be its distinct apps, V the apps with at least one observed label row, A the apps with an analyzable label and T the analyzable apps declaring tracking. Availability is 100V/N. Analyzability is 100A/N. Observed but internally inconsistent labels enter V and leave A. Labels with no observed rows are a separate state. An explicit, consistent Data Not Collected declaration enters A. No ambiguous labels occur in these cohorts, so V and A coincide here.

For exclusive Games, V = A = 55,486 and N = 120,406, giving 46.08%. The 64,920 unobserved apps are a different group from the 14,126 explicit Data Not Collected declarations. Each exclusive genre has less than half its apps with an analyzable label. The denominator for the Data Not Collected segment of the coverage figure is N. The denominator for its conditional prevalence among analyzable labels would be A. [Cohort results](../results/phase2/cohorts.csv)

## RQ2. Which genres declare tracking most often?

A positive outcome requires a valid Data Used to Track You declaration within an analyzable app label. The main rate is 100T/A. The lower compatible proportion across all eligible apps is 100T/N. Let U = N − A. Assigning a positive outcome to all U unknown labels gives the upper compatible proportion, 100(T+U)/N. The bounds summarize extreme assignments of the unknowns and carry no sampling confidence level.

For example, exclusive Entertainment yields 8,663/33,288 = 26.02% conditional on analyzable labels. Across all 89,068 apps, the endpoints are 8,663/89,068 = 9.73% and (8,663 + 55,780)/89,068 = 72.35%. The declarations describe what developers report in the label. Runtime tracking and user permission under App Tracking Transparency require distinct evidence. [Cohort results](../results/phase2/cohorts.csv) · [Apple definitions](https://developer.apple.com/app-store/app-privacy-details/)

## RQ3. Which linked data types do developers declare?

The 14 `data_category_*` columns belong to the pinned release taxonomy. The analysis selects valid Data Linked to You rows and unions the active category flags across every admitted source record of an app. A data type identifies what is declared, a purpose describes its stated use and a label section specifies the disclosure context. Profiles and marginal type prevalences use the analyzable apps in the corresponding study group.

For a type j, prevalence is 100 times the count of analyzable apps whose profile contains j divided by A. In exclusive Games, 19,788/55,486 = 35.66% declare Identifiers as linked. Multiple types can appear in the same profile, so marginal prevalences can sum above 100%. The exact-profile frequencies partition A. For example, 32,116/55,486 = 57.88% of exclusive Games apps have an empty linked profile. An analyzable empty profile can arise from explicit Data Not Collected or from declarations in other sections. [Type results](../results/phase2/linked_data.csv) · [Exact profiles](../results/phase2/linked_profiles.csv)

## RQ4. How sensitive are the results to genre overlap?

A pairwise intersection contains every app with both selected memberships. An exact pair contains only those two memberships within the selected set. All exact triples and the exact quadruple are empty in this snapshot. The six intersections therefore equal their corresponding exact pair counts. Games–Entertainment accounts for 58,698 of 66,673 shared IDs (88.0%). [Exact combinations](../results/phase2/exact_combinations.csv) · [Pairwise overlap](../results/phase2/pairwise_overlaps.csv)

Subtracting the exclusive conditional tracking rate from the inclusive rate gives the change in percentage points. The rank order remains Games, Entertainment, Social Networking, Health & Fitness. Entertainment has the largest change, 26.02439317% to 39.94227201%, or +13.9178788 percentage points. The added apps change the composition of the analyzable population.

Let S range over the disjoint exact membership groups containing Entertainment. Let Aₛ be each subgroup’s analyzable count, Tₛ its tracking count and Aᵢ = ΣAₛ. With rₛ = 100Tₛ/Aₛ, wₛ = Aₛ/Aᵢ and r₀ the exclusive rate, the inclusive rate is Σwₛrₛ. Since Σwₛ = 1, the difference equals Σwₛ(rₛ − r₀). The Games–Entertainment subgroup contributes +13.9335710 percentage points after export rounding, with smaller signed contributions from the other overlaps. This is a decomposition of observed group composition. [Tracking sensitivity](../results/phase2/tracking_sensitivity.csv) · [Entertainment decomposition](../results/phase2/entertainment_breakdown.csv)

Linked-type sensitivity compares the same type and genre under the two rules. Each rate uses its own A. Of 56 genre–type comparisons, 46 have absolute changes below one percentage point and seven reach two percentage points, all in Entertainment. Entertainment Usage Data rises by 6.09 percentage points and Contact Info falls by 3.43. These thresholds describe the magnitudes. [Linked sensitivity](../results/phase2/linked_sensitivity.csv)

## Exploratory profiles and illustrative cases

An exact profile is the set of linked types in one analyzable app. Profiles are tabulated by count and sorted by frequency. In Entertainment, the empty profile accounts for 23,637/33,288 exclusive labels and 39,024/58,204 inclusive labels. The most frequent positive profile shifts from Contact Info alone to Identifiers, Diagnostics, Usage Data and Location together. [Exact profiles](../results/phase2/linked_profiles.csv)

Prime Video (545519333) has 10 linked types and no tracking declaration in its analyzable label. Disney+ (1446075923) has six linked types and declares Usage Data in its tracking section. Source rows supply the categories. The preparation output links the cases to the policy metadata, which the export joins with separately prepared documentary evidence by case ID and archive index. The two cases illustrate disclosure structure and documentary scope. [Streaming comparison](../results/phase2/streaming_comparison.csv)

## Interpretation

Coverage varies by genre and the missing labels may differ systematically from observed labels. These results pertain to the release, store, time window and selected genres. The membership sensitivity comparison reassigns group eligibility within a fixed snapshot and supports descriptive interpretation. Developer-reported data, user-level consent, actual collection and observed runtime tracking are separate quantities.

## Cohort counts

| Genre | Rule | N | V | A | Unobserved | Ambiguous | Data Not Collected | T |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Games | exclusive | 120406 | 55486 | 55486 | 64920 | 0 | 14126 | 32560 |
| Games | inclusive | 180703 | 79172 | 79172 | 101531 | 0 | 19365 | 46952 |
| Games | added | 60297 | 23686 | 23686 | 36611 | 0 | 5239 | 14392 |
| Social Networking | exclusive | 41017 | 15199 | 15199 | 25818 | 0 | 4263 | 2626 |
| Social Networking | inclusive | 47289 | 17679 | 17679 | 29610 | 0 | 4759 | 3257 |
| Social Networking | added | 6272 | 2480 | 2480 | 3792 | 0 | 496 | 631 |
| Health & Fitness | exclusive | 95649 | 42097 | 42097 | 53552 | 0 | 11935 | 5444 |
| Health & Fitness | inclusive | 98391 | 43467 | 43467 | 54924 | 0 | 12257 | 5716 |
| Health & Fitness | added | 2742 | 1370 | 1370 | 1372 | 0 | 322 | 272 |
| Entertainment | exclusive | 89068 | 33288 | 33288 | 55780 | 0 | 13914 | 8663 |
| Entertainment | inclusive | 153103 | 58204 | 58204 | 94899 | 0 | 19477 | 23248 |
| Entertainment | added | 64035 | 24916 | 24916 | 39119 | 0 | 5563 | 14585 |


## Exclusive tracking compatibility bounds

| Genre | N | A | T | U | Lower (%) | Upper (%) |
| --- | --- | --- | --- | --- | --- | --- |
| Games | 120406 | 55486 | 32560 | 64920 | 27.04184177 | 80.95942063 |
| Social Networking | 41017 | 15199 | 2626 | 25818 | 6.40222347 | 69.34685618 |
| Health & Fitness | 95649 | 42097 | 5444 | 53552 | 5.6916434 | 61.67968301 |
| Entertainment | 89068 | 33288 | 8663 | 55780 | 9.72627655 | 72.35258454 |


## Tracking sensitivity

| Genre | Added apps | Exclusive (%) | Inclusive (%) | Tracking (pp) | Availability (pp) | Minimum (pp) |
| --- | --- | --- | --- | --- | --- | --- |
| Games | 60297 | 58.6814692 | 59.30379427 | 0.6223251 | -2.2690921 | -1.0588752 |
| Social Networking | 6272 | 17.27745246 | 18.42298773 | 1.1455353 | 0.3296482 | 0.4852133 |
| Health & Fitness | 2742 | 12.93203791 | 13.1502059 | 0.218168 | 0.1658607 | 0.117831 |
| Entertainment | 64035 | 26.02439317 | 39.94227201 | 13.9178788 | 0.6425454 | 5.4582724 |

