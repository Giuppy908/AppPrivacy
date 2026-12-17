# Figure generation from validated results

The [figure register](figure_traceability.csv) gives each page's source tables, generator, denominator and embedded asset digest. Eleven charts enter the approved slide deck as SVG. Six carry the original Python PDF payload inside Office EMF containers. The companion [figures](../figures/) directory includes all 17 chart sets and the linked-data sensitivity plot.

Run from the root with the documented plotting environment and a fresh output directory.

~~~sh
work=$(mktemp -d)
export MPLCONFIGDIR="$work/mpl"
python -B src/genera_grafici.py "$PWD" "$work/figures"
~~~

The generator uses published aggregates. It indexes cohorts by membership rule, reads linked prevalences and distributions, and reconstructs the projected profile geometry from the saved coordinates and centers. The figure receipt records the population counts, heatmap arrays, centers, profile frequencies and waterfall contributions.

The chart canvas is 12 × 4.84 inches. Axes use data units and carry common domains within each comparison. Percentage label rounding is applied after calculations. SVG and PDF preserve vector geometry, while PNG supports previews. The approved PowerPoint keeps its native schematics and the two small supplementary image annotations created during manual composition.
