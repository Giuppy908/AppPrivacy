# Scientific visualization of App Store disclosures

We compare developer disclosures in four App Store genres from one US iOS snapshot. The main questions concern label coverage, recurring declarations, and sensitivity to the cohort definition. The [visual trace](figure_traceability.csv) records a source, generator, reading and denominator for each of the 26 pages.

| Pages | Encoding and scientific purpose | Scope |
|---|---|---|
| 5, 8, 9 | Common baselines support length comparisons. The coverage stack uses redundant hatching for explicit Data Not Collected. | Coverage uses all eligible IDs. Tracking prevalence uses analyzable labels. |
| 14, A2, 17, A5 | Sequential lightness exposes prevalence patterns. Cell text, column bases and a fixed 0–100% domain support comparison. | Each cell is a marginal. One app can contribute to multiple rows. |
| 15, A3 | Small multiples align discrete linked-count distributions and empirical cumulative distributions. | A median hides spread and mass at zero. The ECDF gap is descriptive. |
| 16 | Two axes and equal aspect preserve projected coordinates. Cluster hue, centroid shapes and a separate area layer indicate identity and frequency. | The original fit uses 15 features. The two axes retain 60.4% of feature variance. |
| 6, 18 | A dot matrix connects exact sets to counts. Alluvial band widths preserve the counts between two classifications. | Exact intersections use the four selected genres. Bands connect groupings of the same distinct IDs. |
| 10–12, A1 | Common positions show rate deltas, signed contributions, and identification endpoints. | Membership affects denominators. The waterfall is an arithmetic decomposition. The endpoints have no confidence level. |
| A4 | Small diagnostic panels keep unlike metrics on separate axes. The shared legend identifies the analysis populations. | Resampling stability and sensitivity to modeling choices are separate properties. |

Position on a common scale supports fine judgments. Bars add a meaningful zero reference, while disc area shows broad multiplicity in a dense point map. A numeric scale and examples are required to read those areas. Hue identifies categorical clusters and sequential lightness indicates a quantity. Direct numbers, line styles, marks, and names carry information that could otherwise depend on colour alone. Proximity, alignment and connectedness help a reader match an UpSet combination to its bar or follow a cohort across two endpoint estimates. Sparse reference marks and sign baselines carry analytical meaning.

The two streaming cases illustrate declarations and documentary scope. Actual behaviour, consent and compliance require separate evidence. The documentary comparison is limited to these two cases and cannot be generalized to all four genres. The existing exploratory PCA uses covariance on centred binary indicators without unit-variance scaling.

References include [Cleveland and McGill, graphical perception](https://faculty.washington.edu/aragon/classes/hcde411/w13/readings/cleveland84.pdf), [Lex et al., UpSet](https://upset.app/) and [Harrower and Brewer, ColorBrewer](https://www.tandfonline.com/doi/abs/10.1179/000870403235002042). 
