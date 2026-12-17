# AppPrivacy · What Do Our Apps Say They Collect?

Giuseppe Corasaniti, Giuseppe Favata and Matteo Toso. Scientific Visualization, University of Milan.

## Project overview

This project studies what app developers disclose in Apple’s U.S. iOS App Store. It uses a historical snapshot to compare label coverage, declared tracking and linked data across four genres. The App Store labels are developer disclosures. The dataset does not observe an app’s network traffic, actual data access, consent decisions or compliance.

Start with the [presentation PDF](presentation/AppPrivacy.pdf), [methodology](docs/scientific_analysis.md), and [tables and dictionaries](docs/results_index.md).

## Research questions

1. What share of apps have a label that can be analyzed?
2. Which genres report tracking most often among analyzable labels?
3. Which linked data types do developers declare and how do their counts vary across apps?
4. How do these comparisons change under different genre membership rules?
5. Which multidimensional disclosure profiles recur, and how sensitive are they to modeling choices?

## Dataset and provenance

The [dataset of Ali et al.](https://huggingface.co/datasets/masoodali/apple-app-store-labels-policies) is pinned to [8d07b6a42ad85939b6ae22e094c1b32058fdce55](https://huggingface.co/datasets/masoodali/apple-app-store-labels-policies/commit/8d07b6a42ad85939b6ae22e094c1b32058fdce55). The selected snapshot was captured on January 11–13, 2024. The source release contains 1,239,593 in-scope U.S. iOS App Store IDs. The [data guide](data/README.md) lists the required files, sizes and SHA-256 digests.

## Selected app genres

The four genres are Games, Social Networking, Health & Fitness and Entertainment. An **exclusive** app has exactly one of these four memberships. It can still belong to an App Store genre outside our selection. In the **inclusive** comparison, an app counts once in each of its selected genres. The genre totals may therefore overlap. The union contains 412,813 distinct IDs, including 346,140 exclusive IDs.

## Methodology

We preserve the store ID as the unit of analysis and reconcile it across the app, genre and label tables. N counts all eligible apps in a genre and rule. A counts apps with analyzable labels, including explicit *Data Not Collected*. T counts positive tracking declarations among A. Coverage is A/N and declared tracking prevalence is T/A. An absent observation in the release is distinct from explicit *Data Not Collected*. Linked-type proportions use A and can co-occur. [Data preparation](docs/data_preparation.md) · [Analysis](docs/scientific_analysis.md) · [Linked distributions and ECDF](docs/linked_distribution.md)

## Main findings

| Exclusive genre | N | A | Coverage A/N | T | Declared tracking T/A |
|---|---:|---:|---:|---:|---:|
| Games | 120,406 | 55,486 | 46.1% | 32,560 | 58.7% |
| Social Networking | 41,017 | 15,199 | 37.1% | 2,626 | 17.3% |
| Health & Fitness | 95,649 | 42,097 | 44.0% | 5,444 | 12.9% |
| Entertainment | 89,068 | 33,288 | 37.4% | 8,663 | 26.0% |

Fewer than half of apps in each exclusive genre have analyzable labels. Games has the highest declared tracking rate under both membership rules. Exact Games–Entertainment overlap accounts for 58,698 of 66,673 shared IDs. Entertainment’s observed tracking rate changes from 26.0% to 39.9% when its membership becomes inclusive, a difference of 13.92 percentage points using unrounded rates. The overlap explains the shift arithmetically. Linked distributions can differ even when their medians agree. [Cohorts](results/phase2/cohorts.csv) · [Exact memberships](results/phase2/exact_combinations.csv) · [Rate decomposition](results/phase2/entertainment_breakdown.csv)

## Scientific visualizations

![Label coverage by exclusive genre](figures/coverage.png)

Each stack separates other analyzable labels, explicit Data Not Collected and unobserved labels. Compare its N denominator with T/A on the [tracking chart](figures/tracking.svg). The [visual guide](docs/scientific_visualization.md) explains the heatmaps, distributions, UpSet plot, PCA, alluvial diagram and sensitivity charts. The [figure trace](docs/figure_traceability.csv) connects the visuals to source tables, functions and slides.

## Multidimensional analysis

The exploratory reference population consists of **146,070** analyzable exclusive apps and **1,939** distinct binary profiles. K-means summarizes one tracking flag and 14 linked indicators in five groups. **63,230** apps share the single all-zero profile. Two PCA axes explain **60.4%** of feature variance and display projected profiles and centers. The model uses the original 15 features. The plotted discs use nominal area proportional to profile frequency, while foreground profile dots have fixed size. [Clustering method](docs/clustering_methodology.md) · [PCA and marker scale](docs/pca_marker_scale.md) · [PCA figure](figures/pca_dual.svg)

## Streaming case studies

Prime Video and Disney+ illustrate how to read individual label declarations. In this snapshot they disclose 10 and 6 distinct linked types respectively. Prime Video has no tracking entry in its analyzable label, while Disney+ lists *Usage Data* for tracking. The historical notices cover broader services and sometimes markets beyond U.S. iOS. The documentary comparison is limited to these two cases. [Case studies, dates and references](docs/streaming_case_studies.md)

## Limitations

Unobserved labels may differ systematically from analyzable ones. Identification bounds give extreme allocations of unresolved cases and carry no confidence level. The clustering is exploratory and sensitive to population, features or weights. A two-dimensional PCA view discards part of the feature variance. A two-app document comparison cannot be generalized to the four genres or establish behavior or compliance. The snapshot describes one market and time period.

## Repository structure

| Path | Contents |
|---|---|
| [data](data/README.md) | Pinned input list, acquisition and schema |
| [src](src/) | Preparation, analysis and figure generators |
| [results](results/) | Validated aggregate outputs and illustrative case records |
| [figures](figures/) | Scientific figure set and recorded values |
| [presentation](presentation/README.md) | Approved slide deck, PDF, navigation and font resources |
| [docs](docs/) | Scientific methods, dictionaries, and claim and figure traceability |
| [tests](tests/) | Public checks and tests with external-data preconditions |
| [manifests](manifests/) | Scientific results and presentation digests |

## Installation and execution

~~~sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -c constraints-verified.txt -r requirements-validation.txt
work=$(mktemp -d)
python -B src/genera_grafici.py "$PWD" "$work/figures"
python -B -m unittest discover -s tests -v
~~~

The figure generator uses the published aggregates and writes to the selected output directory. The [reproduction guide](docs/reproducibility.md) covers dataset acquisition, SQLite, the analyses and the tests that require local data. The [presentation guide](presentation/README.md) records the approved order and PDF rendering caveats.

## Presentation

To export a fresh PDF from the approved PowerPoint, install LibreOffice and Poppler as described in the [presentation guide](docs/presentation_pipeline.md), then run:

~~~sh
python -B src/export_presentation_pdf.py
~~~

The validated export is written to `build/AppPrivacy.pdf`.

[Read the PDF](presentation/AppPrivacy.pdf) or [download the PowerPoint](presentation/AppPrivacy.pptx) with 20 main slides and six appendices. The approved PowerPoint has empty speaker-note placeholders. [Presentation and navigation](presentation/README.md) · [Claim ledger](docs/slide_claims_traceability.csv)

## References and acknowledgements

We credit Mir Masood Ali, David G. Balash, Monica Kodwani, Chris Kanich and Adam J. Aviv for the source data and article, *Honesty is the Best Policy: On the Accuracy of Apple Privacy Labels Compared to Apps’ Privacy Policies*, PoPETs 2024(4), 142–166. [Article and DOI](https://doi.org/10.56553/popets-2024-0111)

The definitions of privacy labels and ATT follow Apple’s developer documentation. [App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/) · [User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/)

## Authors

Giuseppe Corasaniti, Giuseppe Favata and Matteo Toso.

## Licensing and third-party materials

The pinned source release lists GPL-3.0. Original datasets, full third-party notices and course materials remain with their respective sources. The results are aggregate statistics and two individually cited illustrative records. Inter is distributed with its [SIL Open Font License](presentation/fonts/OFL.txt). The authors have not assigned a license to the original project code. See the [third-party notices](docs/third_party_materials.md).
