# Distribution of declared linked data types

## Question and unit of analysis

How many distinct data types do developers declare as linked to the user per app? The analysis uses the pinned January 2024 U.S. iOS release from Ali et al. Each observation is a distinct App Store ID with an analyzable privacy label in the relevant genre cohort. The exclusive rule requires exactly one of the four selected genres. An app may still belong to other App Store genres. The inclusive rule counts the app once in each selected genre it belongs to. The resulting cohorts share observations and refer to the same snapshot. [Project scope](methodology_phase2.md) · [Source article](https://petsymposium.org/popets/2024/popets-2024-0111.php)

The pipeline merges valid Data Linked to You rows by App Store ID and unions their category flags. Each of the 14 categories contributes at most one unit to the app’s count. Records for the same app or repeated declarations for different purposes therefore do not increase that type’s contribution. Labels with an unobserved or ambiguous outcome are outside the distribution. A zero is an analyzable label with no linked types. It includes both explicit Data Not Collected and other analyzable disclosures without linked types. [Data and field dictionary](linked_distribution_results_dictionary.md)

## Empirical summaries

For a cohort with A analyzable apps, let nₖ be the number declaring exactly k linked types. The empirical mass at k is nₖ/A and the empirical cumulative distribution function is F(k)=Σⱼ≤ₖ nⱼ/A. Plotting 100F(k) gives the percentage declaring at most k types. The curve is constant between successive integers and jumps by nₖ/A at k. The mean is Σₖ k nₖ/A, in types per app. For p in {0.25, 0.50, 0.75}, the reported quantile is the smallest k with F(k)≥p, equivalently the observation at rank ceil(Ap). The pipeline implements this inverse empirical convention without interpolation. For an even number of observations, the reported median can differ from the average of the two central observations. For example, the inverse-ECDF median of 0, 0, 3, 8 is 0, while averaging the central observations yields 1.5. [ECDF definition](https://www.stat.ethz.ch/R-manual/R-devel/library/stats/help/summary.ecdf.html) · [Empirical quantile conventions](https://stat.ethz.ch/R-manual/R-devel/library/stats/help/quantile.html)

| Genre | Rule | A | Zero apps | Zero (%) | Explicit DNC | Other zero | Q1 / median / Q3 | Mean | Maximum |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Games | exclusive | 55486 | 32116 | 57.88 | 14126 | 17990 | 0 / 0 / 3 | 1.4826 | 14 |
| Games | inclusive | 79172 | 46898 | 59.24 | 19365 | 27533 | 0 / 0 / 3 | 1.4493 | 14 |
| Social Networking | exclusive | 15199 | 7270 | 47.83 | 4263 | 3007 | 0 / 1 / 3 | 1.8280 | 14 |
| Social Networking | inclusive | 17679 | 8310 | 47.00 | 4759 | 3551 | 0 / 1 / 3 | 1.8821 | 14 |
| Health & Fitness | exclusive | 42097 | 17947 | 42.63 | 11935 | 6012 | 0 / 1 / 5 | 2.3475 | 14 |
| Health & Fitness | inclusive | 43467 | 18556 | 42.69 | 12257 | 6299 | 0 / 1 / 5 | 2.3423 | 14 |
| Entertainment | exclusive | 33288 | 23637 | 71.01 | 13914 | 9723 | 0 / 0 / 1 | 0.8456 | 14 |
| Entertainment | inclusive | 58204 | 39024 | 67.05 | 19477 | 19547 | 0 / 0 / 2 | 1.0736 | 14 |


## Observed results

Zero has the highest mass in every cohort. In all four genres, the maximum value of 14 occurs under both rules. Health & Fitness has an exclusive median of 1, equal to Social Networking, and a higher Q3 of 5 versus 3. Its greater upper-quartile extent does not require a different maximum. The corresponding exclusive means are 2.3475 and 1.8280. Games and Entertainment both have an exclusive median of 0, yet zero accounts for 57.88% and 71.01% respectively and their Q3 values are 3 and 1.

Under inclusive membership, Entertainment retains its median of 0 while Q3 rises to 2. Its zero share drops by 3.9606 percentage points. At k=3, 29,730/33,288 exclusive apps and 49,336/58,204 inclusive apps are at or below the threshold (89.3115% and 84.7639%, approximately). The largest gap is a descriptive maximum over integers 0–14. The distance is expressed in percentage points, with the signed difference below computed as inclusive minus exclusive. No significance test was performed.

| Genre | k of max gap | Exclusive count / A | Inclusive count / A | Signed gap (pp) | Absolute gap (pp) |
| --- | --- | --- | --- | --- | --- |
| Games | 0 | 32,116/55,486 | 46,898/79,172 | +1.3543 | 1.35 |
| Social Networking | 1 | 8,720/15,199 | 9,987/17,679 | -0.8814 | 0.88 |
| Health & Fitness | 4 | 30,911/42,097 | 32,013/43,467 | +0.2209 | 0.22 |
| Entertainment | 3 | 29,730/33,288 | 49,336/58,204 | -4.5475 | 4.55 |


## Visual encoding and limits

The historical F12 uses aligned discrete bar panels with a common 0–80% scale. The full first bar is the share with zero linked types. The hatched section shows explicit Data Not Collected as a share of A. The released slide 15 uses a redesigned vector version with annotations for the median and Q3. The historical F13 uses paired step curves on a 0–100% scale with solid and dashed strokes. Release appendix A2 builds editable curves from the distribution table and labels each maximum gap. Mass shows where apps occur, while the cumulative view answers threshold questions and supports comparison between membership rules.

The summaries concern breadth of declared types among analyzable labels in the fixed release. They do not measure volume of data, intensity of use, privacy risk, runtime behavior or regulatory compliance. The conditional population and the unobserved labels limit generalization. [Raw output tables](../results/linked_distribution) · [Full study documentation](linked_distribution_results_dictionary.md)

The distribution script requires Python 3.10 or later for `int.bit_count()`. The documented replay used Python 3.12.16 and SQLite 3.53.1. [Python integer methods](https://docs.python.org/3/library/stdtypes.html#int.bit_count)
